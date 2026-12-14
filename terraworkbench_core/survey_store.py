"""Standalone versioned, column-selective storage (SQLite catalogue + Parquet).

No QGIS imports. Original files are read-only inputs; published Parquet files
are immutable. Catalogue transactions expose complete files only. A crash
before publication can leave an unreferenced file, never a partial channel.
"""

from contextlib import closing, contextmanager, ExitStack
from bisect import bisect_left, bisect_right
import ast
import csv
from datetime import datetime, timezone
import json
from itertools import zip_longest
import operator
from pathlib import Path, PurePosixPath
import re
import sqlite3
import uuid

import numpy as np

BATCH_SIZE = 65536
FORMAT_VERSION = 1


def _arrow():
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as error:
        raise RuntimeError(
            "Survey storage requires terraworkbench-core[storage] (pyarrow)."
        ) from error
    return pa, pq


def _now():
    return datetime.now(timezone.utc).isoformat()


def _name(value):
    value = str(value).strip()
    if not value or len(value) > 200 or "\x00" in value:
        raise ValueError("Names must contain 1–200 characters and no NUL.")
    return value


def available_name(base, used):
    """Suggest a unique catalogue name, including reserved archived names."""
    base = _name(base)
    suffix, candidate = 2, base
    while candidate in used:
        ending = f"_{suffix}"
        candidate = base[:200 - len(ending)] + ending
        suffix += 1
    return candidate


def _check_name(db, table, name, *, database=None, exclude=None):
    if table == "databases":
        query, args = "SELECT id FROM databases WHERE name=?", (name,)
    elif table == "channels":
        if database is None:
            query, args = "SELECT id FROM channels WHERE name=?", (name,)
        else:
            query, args = "SELECT id FROM channels WHERE name=? AND database_id=?", (name, database)
    else:
        raise ValueError(f"Unknown catalogue table: {table}")
    if any(row[0] != exclude for row in db.execute(query, args)):
        kind = "database" if table == "databases" else "channel"
        raise ValueError(f"This {kind} name is already in use (including archived entries).")


def _check_cancel(canceled):
    if canceled and canceled():
        raise InterruptedError("Operation canceled; original data unchanged.")


def _text_row_groups(pa, schema, batches, canceled):
    """Combine parser batches into bounded Parquet row groups."""
    pending = []
    rows = size = 0
    for batch in batches:
        _check_cancel(canceled)
        if pending and (
            rows + batch.num_rows > BATCH_SIZE or size + batch.nbytes > 8 * 1024**2
        ):
            yield pa.Table.from_batches(pending, schema=schema)
            pending = []
            rows = size = 0
        pending.append(batch)
        rows += batch.num_rows
        size += batch.nbytes
    if pending:
        yield pa.Table.from_batches(pending, schema=schema)


def _verify_row_count(db, database_id, rows):
    current = db.execute("SELECT rows FROM databases WHERE id=?", (database_id,)).fetchone()
    if current is None or current["rows"] != rows:
        raise ValueError("The database row count changed during processing; output not published.")


def _verify_input_versions(snapshot, expected):
    if (
        expected is not None
        and {row["name"]: row["version_id"] for row in snapshot} != expected
    ):
        raise ValueError(
            "Input versions changed since parameter review; review the recipe again"
        )


class Formula:
    """Small arithmetic language with channel references, conditions and nulls.

    Parses an allowlisted AST; never uses Python eval or executes user code.
    """

    functions = {"abs": np.abs, "sqrt": np.sqrt, "log10": np.log10,
                 "log": np.log, "exp": np.exp, "sin": np.sin, "cos": np.cos,
                 "isnull": np.isnan, "where": np.where,
                 "minimum": np.minimum, "maximum": np.maximum}
    comparisons = {ast.Lt: operator.lt, ast.LtE: operator.le,
                   ast.Gt: operator.gt, ast.GtE: operator.ge,
                   ast.Eq: operator.eq, ast.NotEq: operator.ne}
    operations = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
    }

    def __init__(self, expression):
        if len(expression) > 2048:
            raise ValueError("Formula is too long.")
        try:
            self.tree = ast.parse(expression, mode="eval").body
        except SyntaxError as error:
            raise ValueError("Invalid formula syntax.") from error
        if sum(1 for _ in ast.walk(self.tree)) > 128:
            raise ValueError("Formula is too complex.")
        self.channels = set()
        self._validate(self.tree)
        if not self.channels:
            raise ValueError(
                "Formula must reference at least one channel using c('name')."
            )

    def _validate(self, node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if not np.isfinite(float(node.value)):
                raise ValueError("Constants must be finite.")
        elif isinstance(node, ast.UnaryOp) and isinstance(
            node.op, (ast.UAdd, ast.USub)
        ):
            self._validate(node.operand)
        elif isinstance(node, ast.BinOp) and type(node.op) in self.operations:
            if isinstance(node.op, ast.Pow) and not (
                isinstance(node.right, ast.Constant)
                and type(node.right.value) in (int, float)
                and 0 <= node.right.value <= 16
            ):
                raise ValueError("Power must be a constant between 0 and 16.")
            self._validate(node.left)
            self._validate(node.right)
        elif isinstance(node, ast.Name) and node.id == "null":
            pass
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in self.comparisons:
            self._validate(node.left)
            self._validate(node.comparators[0])
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and not node.keywords
        ):
            if (
                node.func.id == "c"
                and len(node.args) == 1
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                self.channels.add(node.args[0].value)
            elif node.func.id in self.functions and len(node.args) == (
                3 if node.func.id == "where" else 2 if node.func.id in ("minimum", "maximum") else 1
            ):
                for argument in node.args:
                    self._validate(argument)
            else:
                raise ValueError("Use c('channel'), null, comparisons or supported numeric functions.")
        else:
            raise ValueError("Unsupported formula expression.")

    def calculate(self, arrays):
        def visit(node):
            if isinstance(node, ast.Name):
                return np.nan
            if isinstance(node, ast.Compare):
                left, right = visit(node.left), visit(node.comparators[0])
                # Missing operands never satisfy a comparison, including !=.
                return self.comparisons[type(node.ops[0])](left, right) & np.isfinite(left) & np.isfinite(right)
            if isinstance(node, ast.Constant):
                return float(node.value)
            if isinstance(node, ast.UnaryOp):
                return (
                    -visit(node.operand)
                    if isinstance(node.op, ast.USub)
                    else visit(node.operand)
                )
            if isinstance(node, ast.BinOp):
                return self.operations[type(node.op)](
                    visit(node.left), visit(node.right)
                )
            if node.func.id == "c":
                return arrays[node.args[0].value]
            return self.functions[node.func.id](*(visit(arg) for arg in node.args))

        with np.errstate(all="ignore"):
            result = np.asarray(visit(self.tree), dtype=float)
            return np.where(np.isfinite(result), result, np.nan)


class SurveyStore:
    def __init__(self, root, create=False):
        self.root = Path(root).expanduser().resolve()
        self.catalogue = self.root / "catalog.sqlite"
        if not self.catalogue.exists():
            if not create:
                raise ValueError("This folder is not a TerraWorkbench survey project.")
            self.root.mkdir(parents=True, exist_ok=True)
            # Never claim an existing populated directory as a new project.
            if any(self.root.iterdir()):
                raise ValueError(
                    "Choose an empty folder to create a new survey project."
                )
            with self._connection() as db:
                db.executescript("""
                    CREATE TABLE project(format_version INTEGER NOT NULL);
                    INSERT INTO project VALUES (1);
                    CREATE TABLE databases(id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL,
                      rows INTEGER NOT NULL, source TEXT NOT NULL, metadata TEXT NOT NULL, created TEXT NOT NULL);
                    CREATE TABLE channels(id TEXT PRIMARY KEY, database_id TEXT NOT NULL REFERENCES databases(id),
                      name TEXT NOT NULL, unit TEXT NOT NULL, UNIQUE(database_id, name));
                    CREATE TABLE versions(id TEXT PRIMARY KEY, channel_id TEXT NOT NULL REFERENCES channels(id),
                      number INTEGER NOT NULL, path TEXT NOT NULL, field TEXT NOT NULL,
                      data_type TEXT NOT NULL, provenance TEXT NOT NULL, created TEXT NOT NULL,
                      UNIQUE(channel_id, number));
                    CREATE INDEX version_channel ON versions(channel_id, number);
                    CREATE TABLE events(id INTEGER PRIMARY KEY, database_id TEXT NOT NULL,
                      action TEXT NOT NULL, details TEXT NOT NULL, created TEXT NOT NULL);
                """)
            for folder in ("databases", "grids", "results", "recipes"):
                (self.root / folder).mkdir()
        with self._connection() as db:
            if (
                db.execute("SELECT format_version FROM project").fetchone()[0]
                != FORMAT_VERSION
            ):
                raise ValueError("Unsupported project format version.")
        if (self.root / ".survey-delete").exists():
            self._recover_deletions()

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.catalogue, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def _path(self, relative):
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError("Catalogue path escapes the project.")
        return path

    def databases(self, include_archived=False):
        with self._connection() as db:
            return [
                dict(row) for row in db.execute("SELECT * FROM databases ORDER BY name")
                if include_archived or not json.loads(row["metadata"]).get("archived", False)
            ]

    def channels(self, database_id, include_archived=False):
        with self._connection() as db:
            record = db.execute("SELECT metadata FROM databases WHERE id=?", (database_id,)).fetchone()
            metadata = json.loads(record[0]) if record else {}
            hidden = metadata.get("archived_channels", [])
            from .survey_jobs import _channel_display_rows
            return _channel_display_rows([
                dict(row, display_format=metadata.get("channel_formats", {}).get(row["id"], {}))
                for row in self._channel_records(db, database_id)
                if include_archived or row["id"] not in hidden
            ])

    @staticmethod
    def _channel_records(db, database_id):
        return db.execute(
            """
            SELECT c.*, v.id AS version_id, v.number, v.path, v.field, v.data_type, v.provenance, v.created
            FROM channels c JOIN versions v ON c.id=v.channel_id
            WHERE c.database_id=? AND v.number=(SELECT MAX(number) FROM versions WHERE channel_id=c.id)
            ORDER BY c.name""",
            (database_id,),
        ).fetchall()

    def channel_versions(self, database_id):
        """Read the immutable channel versions, including archived channels."""
        with self._connection() as db:
            return [dict(row) for row in db.execute(
                """SELECT v.*, c.name, c.unit FROM versions v
                JOIN channels c ON c.id=v.channel_id WHERE c.database_id=?
                ORDER BY c.name, v.number""",
                (database_id,),
            )]

    def rename_database(self, database_id, name):
        """Rename the catalogue entry, retaining immutable source paths."""
        name = _name(name)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT name FROM databases WHERE id=?", (database_id,)).fetchone()
            if old is None:
                raise ValueError("Unknown database")
            _check_name(db, "databases", name, exclude=database_id)
            db.execute("UPDATE databases SET name=? WHERE id=?", (name, database_id))
            self._event(db, database_id, "rename_database", {"old": old[0], "new": name})

    def duplicate_database(self, database_id, name):
        """Independent catalogue and version history sharing immutable Parquet files."""
        identifier = uuid.uuid4().hex
        name = _name(name)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            _check_name(db, "databases", name)
            source = db.execute("SELECT * FROM databases WHERE id=?", (database_id,)).fetchone()
            if source is None:
                raise ValueError("Unknown database")
            channels = list(db.execute("SELECT * FROM channels WHERE database_id=?", (database_id,)))
            remap = {row["id"]: uuid.uuid4().hex for row in channels}
            def translated(value):
                if isinstance(value, dict):
                    return {k: translated(v) for k, v in value.items()}
                if isinstance(value, list):
                    return [translated(v) for v in value]
                return remap.get(value, value) if isinstance(value, str) else value
            metadata = translated(json.loads(source["metadata"]))
            metadata.pop("archived", None)
            db.execute("INSERT INTO databases VALUES(?,?,?,?,?,?)", (
                identifier, name, source["rows"], source["source"], json.dumps(metadata), _now()))
            for channel in channels:
                db.execute("INSERT INTO channels VALUES(?,?,?,?)", (
                    remap[channel["id"]], identifier, channel["name"], channel["unit"]))
                for version in list(db.execute("SELECT * FROM versions WHERE channel_id=?", (channel["id"],))):
                    db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)", (
                        uuid.uuid4().hex, remap[channel["id"]], version["number"], version["path"],
                        version["field"], version["data_type"], version["provenance"], version["created"]))
            self._path("databases/" + identifier).mkdir()
            self._event(db, identifier, "duplicate_database", {"source_database": database_id,
                        "source_versions": {c["id"]: [v[0] for v in db.execute(
                            "SELECT id FROM versions WHERE channel_id=?", (c["id"],))] for c in channels}})
        return identifier

    def delete_archived_database(self, database_id):
        """Permanently remove an archived database and its exclusively held versions."""
        self._delete_archived(database_id)

    def delete_archived_channel(self, database_id, channel):
        """Remove an archived channel, retaining any shared Parquet file intact."""
        self._delete_archived(database_id, channel)

    def _recover_deletions(self):
        """Restore files after rollback or finish releasing files after commit."""
        parent = self.root / ".survey-delete"
        with self._connection() as db:
            db.execute("BEGIN EXCLUSIVE")
            for journal in sorted(parent.glob("*/paths.json")):
                state = json.loads(journal.read_text(encoding="utf-8"))
                database_survived = db.execute("SELECT 1 FROM databases WHERE id=?", (state["database"],)).fetchone()
                for index, relative in enumerate(state["paths"]):
                    backup = journal.parent / str(index)
                    if not backup.exists():
                        continue
                    path = self._path(relative)
                    referenced = database_survived or db.execute(
                        "SELECT 1 FROM versions WHERE path=? LIMIT 1", (relative,)
                    ).fetchone()
                    if referenced and not path.exists():
                        backup.replace(path)
                    else:
                        backup.unlink()
                journal.unlink()
                journal.parent.rmdir()
            if parent.exists() and not any(parent.iterdir()):
                parent.rmdir()

    def _delete_archived(self, database_id, channel=None):
        journal = None
        try:
            with self._connection() as db:
                db.execute("BEGIN EXCLUSIVE")
                row = db.execute("SELECT metadata FROM databases WHERE id=?", (database_id,)).fetchone()
                if row is None:
                    raise ValueError("Unknown database")
                metadata = json.loads(row[0])
                args = (database_id,)
                if channel is not None:
                    item = db.execute("SELECT id FROM channels WHERE database_id=? AND name=?",
                                      (database_id, channel)).fetchone()
                    if item is None or item[0] not in metadata.get("archived_channels", ()):
                        raise ValueError("Archive the channel before permanently deleting it.")
                    channel_id = item[0]
                    if channel_id in (*metadata.get("geometry", {}).values(),
                                      *metadata.get("channel_roles", {}).values()):
                        raise ValueError("Channel has an assigned role; assign a replacement first")
                    metadata["archived_channels"].remove(channel_id)
                    metadata.get("channel_formats", {}).pop(channel_id, None)
                    channel_args = (channel_id,)
                    paths = {row[0] for row in db.execute(
                        "SELECT DISTINCT path FROM versions WHERE channel_id=?", channel_args)}
                    fields = {row[0] for row in db.execute(
                        """SELECT DISTINCT field FROM versions WHERE channel_id=?
                        AND json_extract(provenance, '$.operation')='gdb_open_archive'""", channel_args)}
                    removed = [dict(version, name=channel, database_id=database_id) for version in db.execute(
                        """SELECT v.id, v.number, v.provenance, v.created, c.unit
                        FROM versions v JOIN channels c ON c.id=v.channel_id WHERE v.channel_id=?""",
                        channel_args)]
                    db.execute("DELETE FROM versions WHERE channel_id=?", channel_args)
                    db.execute("DELETE FROM channels WHERE id=?", channel_args)
                else:
                    if not metadata.get("archived"):
                        raise ValueError("Archive the database before permanently deleting it.")
                    paths = {row[0] for row in db.execute(
                        """SELECT DISTINCT path FROM versions WHERE channel_id IN
                        (SELECT id FROM channels WHERE database_id=?)""", args)}
                    paths.update(self._database_result_paths(db, database_id))
                    fields = None
                    db.execute("""DELETE FROM versions WHERE channel_id IN
                        (SELECT id FROM channels WHERE database_id=?)""", args)
                    db.execute("DELETE FROM channels WHERE database_id=?", args)
                self._delete_gdb_rows(db, database_id, fields)
                if channel is None:
                    db.execute("DELETE FROM events WHERE database_id=?", args)
                    db.execute("DELETE FROM databases WHERE id=?", args)
                else:
                    db.execute("UPDATE databases SET metadata=? WHERE id=?", (json.dumps(metadata), database_id))
                    db.execute(
                        """DELETE FROM events WHERE database_id=? AND action IN ('archive', 'restore')
                        AND json_extract(details, '$.channel')=?""", (database_id, channel),
                    )
                    self._event(db, database_id, "delete_archived_channel", {"versions": removed})
                exclusive = [
                    relative for relative in sorted(paths)
                    if not db.execute("SELECT 1 FROM versions WHERE path=? LIMIT 1", (relative,)).fetchone()
                    and self._path(relative).is_file()
                ]
                if exclusive:
                    folder = self.root / ".survey-delete" / uuid.uuid4().hex
                    folder.mkdir(parents=True)
                    staging = folder / "paths.partial"
                    staging.write_text(json.dumps({
                        "paths": exclusive, "database": database_id if channel is None else None,
                    }), encoding="utf-8")
                    journal = staging.replace(folder / "paths.json")
                    for index, relative in enumerate(exclusive):
                        path = self._path(relative)
                        (folder / str(index)).hardlink_to(path)
                        path.unlink()
        finally:
            if journal is not None:
                self._recover_deletions()
        if channel is None:
            folder = self._path(f"databases/{database_id}")
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()

    def _database_result_paths(self, db, database_id):
        """Find managed artifacts and retain those referenced by another database."""
        results = self._path("results")
        map_name = re.compile(rf"survey_{re.escape(database_id)}_[a-f0-9]{{10}}\.gpkg")
        paths = {path.relative_to(self.root).as_posix() for path in results.glob("survey_*.gpkg")
                 if map_name.fullmatch(path.name)}
        for event in db.execute(
            """SELECT action,details FROM events WHERE database_id=?
            AND action IN ('processing_result', 'magnetic_grid_pipeline')""", (database_id,),
        ):
            details = json.loads(event["details"])
            if event["action"] == "processing_result":
                outputs = details["outputs"]
                manifest = outputs.get("JOB", "")
                managed = ("results", "survey_job_", "job.json")
                if details["recipe"].get("algorithm") != "terraworkbench:survey_job":
                    manifest = ""
            else:
                manifest = details["recipe"]
                outputs = {"RECIPE": manifest}
                managed = ("grids", "", "recipe.json")
            for relative in outputs.values():
                if PurePosixPath(relative).parts[:1] in (("results",), ("grids",)):
                    paths.add(relative)
            parts = PurePosixPath(manifest).parts
            if (len(parts) == 3 and parts[0] == managed[0] and parts[2] == managed[2]
                    and re.fullmatch(managed[1] + r"[a-f0-9]{32}", parts[1])):
                paths.update(path.relative_to(self.root).as_posix()
                             for path in self._path(manifest).parent.rglob("*")
                             if path.is_file() and not path.is_symlink())
        shared = {row[0] for row in db.execute(
            """SELECT entry.value FROM events, json_tree(events.details) AS entry
            WHERE events.database_id<>? AND entry.type='text'
            AND (entry.value LIKE 'results/%' OR entry.value LIKE 'grids/%')""", (database_id,),
        )}
        return paths - shared

    @staticmethod
    def _delete_gdb_rows(db, database_id, fields):
        """Attached archives predate foreign keys to the survey catalogue."""
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if fields is None:
            queries = {
                "gdb_archives": "DELETE FROM gdb_archives WHERE database_id=?",
                "gdb_channels": "DELETE FROM gdb_channels WHERE database_id=?",
                "gdb_lines": "DELETE FROM gdb_lines WHERE database_id=?",
                "gdb_channel_lines": "DELETE FROM gdb_channel_lines WHERE database_id=?",
            }
            for table, query in queries.items():
                if table in tables:
                    db.execute(query, (database_id,))
            return
        if not fields or "gdb_archives" not in tables:
            return
        manifest = db.execute("SELECT metadata_json FROM gdb_archives WHERE database_id=?",
                              (database_id,)).fetchone()
        if manifest:
            channels = [(database_id, entry["name"]) for entry in json.loads(manifest[0])["channels"]
                        if entry["archive_field"] in fields]
            queries = {
                "gdb_channels": "DELETE FROM gdb_channels WHERE database_id=? AND name=?",
                "gdb_channel_lines": "DELETE FROM gdb_channel_lines WHERE database_id=? AND channel=?",
            }
            for table, query in queries.items():
                if table in tables:
                    db.executemany(query, channels)

    def archive(self, database_id, channel=None, *, archived=True):
        """Reversible catalogue removal; source files and all versions are retained."""
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT metadata FROM databases WHERE id=?", (database_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown database")
            metadata = json.loads(row[0])
            if channel is None:
                metadata["archived"] = archived
            else:
                item = db.execute("SELECT id FROM channels WHERE database_id=? AND name=?", (database_id, channel)).fetchone()
                if item is None:
                    raise ValueError("Unknown channel")
                hidden = set(metadata.get("archived_channels", []))
                if archived:
                    geometry = metadata.get("geometry", {})
                    roles = metadata.get("channel_roles", {})
                    if item[0] in (*geometry.values(), *roles.values()):
                        raise ValueError("Channel has an assigned role; assign a replacement first")
                    hidden.add(item[0])
                else:
                    hidden.discard(item[0])
                metadata["archived_channels"] = sorted(hidden)
            db.execute("UPDATE databases SET metadata=? WHERE id=?", (json.dumps(metadata), database_id))
            self._event(db, database_id, "archive" if archived else "restore", {"channel": channel})

    def set_line_type(self, database_id, line, kind):
        """Record an explicit line classification without changing observations."""
        if kind not in ("traverse", "tie", "other"):
            raise ValueError("Unknown line type")
        with self._connection() as db:
            row = db.execute("SELECT metadata FROM databases WHERE id=?", (database_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown database")
            metadata = json.loads(row[0])
            detail = metadata.setdefault("line_metadata", {}).setdefault(str(line), {})
            before = dict(detail)
            detail["kind"] = kind
            db.execute("UPDATE databases SET metadata=? WHERE id=?", (json.dumps(metadata), database_id))
            self._event(db, database_id, "line_type", {"line": str(line), "before": before, "kind": kind})

    def _archive_line_ranges(self, database_id, name):
        """Physical ranges recorded at GDB import, valid for the original LINE version."""
        if name != "LINE":
            return None
        channel, = self._snapshot(database_id, [name])
        if channel["number"] != 1 or json.loads(channel["provenance"]).get("operation") != "gdb_open_archive":
            return None
        with self._connection() as db:
            rows = db.execute(
                "SELECT name, metadata_json FROM gdb_lines WHERE database_id=? ORDER BY rowid",
                (database_id,),
            ).fetchall()
        ranges = []
        for name, raw in rows:
            detail = json.loads(raw)
            start, count = detail["row_offset"], detail["rows"]
            if count:
                ranges.append((name, start, start + count))
        return ranges

    def _sheet_channels(self, database_id):
        """Latest versions in catalogue insertion order, for the survey sheet."""
        channels = {channel["id"]: channel for channel in self.channels(database_id)}
        with self._connection() as db:
            return [
                channels[row["id"]]
                for row in db.execute(
                    "SELECT id FROM channels WHERE database_id=? ORDER BY rowid",
                    (database_id,),
                )
                if row["id"] in channels
            ]

    def _sheet_rows(self, snapshot, positions):
        """Read sorted zero-based row positions with bounded Parquet batches."""
        pa, pq = _arrow()
        files = {}
        for channel in snapshot:
            files.setdefault(channel["path"], []).append(channel)
        output = {channel["name"]: [] for channel in snapshot}
        for path, columns in files.items():
            fields = sorted({channel["field"] for channel in columns})
            with pq.ParquetFile(self._path(path)) as reader:
                boundaries = [0]
                for group in range(reader.num_row_groups):
                    boundaries.append(boundaries[-1] + reader.metadata.row_group(group).num_rows)
                if not positions:
                    continue
                if positions[-1] >= boundaries[-1]:
                    raise ValueError("Channel lengths disagree; project data is damaged.")
                index = 0
                while index < len(positions):
                    group = bisect_right(boundaries, positions[index]) - 1
                    offset = boundaries[group]
                    end = bisect_left(positions, boundaries[group + 1], index)
                    for batch in reader.iter_batches(
                        batch_size=4096, row_groups=[group], columns=fields
                    ):
                        stop = offset + len(batch)
                        next_index = bisect_left(positions, stop, index, end)
                        if next_index > index:
                            take = pa.array(
                                [row - offset for row in positions[index:next_index]],
                                type=pa.int32(),
                            )
                            for channel in columns:
                                array = batch.column(batch.schema.get_field_index(channel["field"]))
                                output[channel["name"]].extend(array.take(take).to_pylist())
                        offset, index = stop, next_index
                        if index == end:
                            break
        return output

    def history(self, database_id):
        with self._connection() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM events WHERE database_id=? ORDER BY id",
                    (database_id,),
                )
            ]

    def record_processing_result(self, database_id, recipe, outputs, *, run_id=None, log=None):
        """Record a completed Processing run and its workspace-relative outputs."""
        if not outputs:
            raise ValueError("At least one workspace output is required.")
        for relative in outputs.values():
            if Path(relative).is_absolute() or not self._path(relative).exists():
                raise ValueError(f"Processing output does not exist: {relative}")
        with self._connection() as db:
            if not db.execute("SELECT 1 FROM databases WHERE id=?", (database_id,)).fetchone():
                raise ValueError("Unknown survey database.")
            details = {"recipe": recipe, "outputs": outputs}
            if run_id:
                details.update(run_id=run_id, log=log or "")
            self._event(db, database_id, "processing_result", details)

    @staticmethod
    def _event(db, database_id, action, details):
        db.execute(
            "INSERT INTO events(database_id,action,details,created) VALUES(?,?,?,?)",
            (database_id, action, json.dumps(details, ensure_ascii=False), _now()),
        )

    def channel_pipeline(self, database_id, channel, limit=200):
        """Resolve immutable version ancestry, including formulas and aliases.

        Labels use current channel names; edges use exact historical version IDs.
        Permanently deleted inputs retain their textual lineage.
        """
        root = self._snapshot(database_id, [channel])[0]["version_id"]
        nodes, edges, pending = {}, [], [root]
        with self._connection() as db:
            removed = {version["id"]: version for event in db.execute(
                "SELECT details FROM events WHERE database_id=? AND action='delete_archived_channel'",
                (database_id,)) for version in json.loads(event[0])["versions"]}
            while pending:
                version = pending.pop()
                if version in nodes:
                    continue
                if len(nodes) >= limit:
                    raise ValueError(
                        f"Pipeline exceeds the {limit}-node display limit."
                    )
                row = db.execute(
                    """SELECT v.*, c.name, c.unit, c.database_id FROM versions v
                    JOIN channels c ON c.id=v.channel_id WHERE v.id=?""",
                    (version,),
                ).fetchone()
                if row is None and version in removed:
                    row = dict(removed[version], deleted=True)
                if row is None or row["database_id"] != database_id:
                    raise ValueError(
                        "Pipeline references a missing or foreign channel version."
                    )
                node = dict(row)
                node["provenance"] = json.loads(node["provenance"])
                nodes[version] = node
                provenance = node["provenance"]
                inputs = dict(provenance.get("inputs", {}))
                if "input_version" in provenance:
                    inputs["source"] = provenance["input_version"]
                for name, parent in inputs.items():
                    edges.append(
                        {"source": parent, "target": version, "input_name": name}
                    )
                    pending.append(parent)
        return {"root": root, "nodes": nodes, "edges": edges}

    def import_file(
        self,
        source,
        name=None,
        delimiter=",",
        metadata=None,
        canceled=None,
        progress=None,
        text_options=None,
    ):
        _check_cancel(canceled)
        pa, pq = _arrow()
        source = Path(source).resolve()
        name = _name(name or source.stem)
        with self._connection() as db:
            _check_name(db, "databases", name)
        before = source.stat()
        if (
            text_options is not None
            and text_options.source_size >= 0
            and (text_options.source_size, text_options.source_mtime_ns)
            != (before.st_size, before.st_mtime_ns)
        ):
            raise ValueError(
                "Source changed since the reviewed preview; inspect it again before importing."
            )
        database_id = uuid.uuid4().hex
        folder = self._path("databases/" + database_id)
        folder.mkdir(parents=True)
        staging, target = folder / "original.partial", folder / "original.parquet"
        if __package__:
            from .provenance import Run, file_reference
        else:
            from provenance import Run, file_reference

        run = Run("Import survey table", self.root)
        run.write("INFO", str(source))
        rows = 0
        try:
            with ExitStack() as stack:
                if source.suffix.lower() == ".parquet":
                    if text_options is not None:
                        raise ValueError("Text options do not apply to Parquet inputs.")
                    reader = stack.enter_context(pq.ParquetFile(source))
                    schema, batches = (
                        reader.schema_arrow,
                        reader.iter_batches(batch_size=BATCH_SIZE),
                    )
                elif text_options is not None:
                    if __package__:
                        from .survey_text_import import arrow_batches
                    else:
                        from text_import import arrow_batches
                    schema, batches = arrow_batches(
                        source, text_options, canceled=canceled
                    )
                    stack.callback(batches.close)
                    batches = _text_row_groups(pa, schema, batches, canceled)
                    stack.callback(batches.close)
                else:
                    import pyarrow.csv as arrow_csv

                    if delimiter not in (",", ";", "\t"):
                        raise ValueError("Choose comma, semicolon or tab as delimiter.")
                    with source.open(encoding="utf-8-sig", newline="") as handle:
                        names = next(csv.reader(handle, delimiter=delimiter))
                    if (
                        not names
                        or any(not n.strip() for n in names)
                        or len(set(names)) != len(names)
                    ):
                        raise ValueError("CSV requires unique, non-empty header names.")
                    reader = stack.enter_context(
                        arrow_csv.open_csv(
                            source,
                            parse_options=arrow_csv.ParseOptions(delimiter=delimiter),
                            convert_options=arrow_csv.ConvertOptions(
                                column_types={n: pa.string() for n in names},
                                strings_can_be_null=True,
                                null_values=[""],
                            ),
                        )
                    )
                    schema, batches = reader.schema, reader
                if len(set(schema.names)) != len(schema.names) or not len(schema):
                    raise ValueError("Input requires unique channel names.")
                for field in schema:
                    _name(field.name)
                    if pa.types.is_nested(field.type):
                        raise ValueError(
                            "Nested Parquet columns are not supported as survey channels."
                        )
                writer = stack.enter_context(
                    pq.ParquetWriter(staging, schema, compression="zstd")
                )
                for batch in batches:
                    _check_cancel(canceled)
                    writer.write(batch, row_group_size=BATCH_SIZE)
                    rows += batch.num_rows
                    if progress:
                        progress(rows)
            if rows == 0:
                raise ValueError("The input contains no observations.")
            source_reference = file_reference(source)
            after = source.stat()
            if (before.st_size, before.st_mtime_ns) != (
                after.st_size,
                after.st_mtime_ns,
            ):
                raise ValueError(
                    "Source changed during import; retry from a stable copy."
                )
            _check_cancel(canceled)
            staging.replace(target)
            provenance = {
                "operation": "import",
                "source": str(source),
                "source_bytes": before.st_size,
                "sha256": source_reference.get("sha256"),
                "rows": rows,
                "run_id": run.id,
                "log": run.relative,
                "source_mtime_ns": before.st_mtime_ns,
                "csv_columns": "UTF-8 strings, numeric conversion on calculation",
            }
            if source.suffix.lower() == ".parquet":
                provenance.pop("csv_columns")
                provenance["format"] = "Parquet"
            import_metadata = dict(metadata or {})
            from . import __version__
            import_metadata['terraworkbench_version'] = __version__
            import_metadata['imported_at'] = _now()
            if text_options is not None:
                provenance.pop("csv_columns")
                provenance["text_import"] = text_options.to_dict()
                import_metadata["text_import"] = text_options.to_dict()
                import_metadata["channel_roles"] = {}
            units = (
                {c.name: c.unit for c in text_options.columns}
                if text_options is not None
                else {}
            )
            roles = (
                {c.name: c.role for c in text_options.columns if c.role}
                if text_options is not None
                else {}
            )
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _check_name(db, "databases", name)
                db.execute(
                    "INSERT INTO databases VALUES(?,?,?,?,?,?)",
                    (
                        database_id,
                        name,
                        rows,
                        str(source),
                        json.dumps(import_metadata),
                        _now(),
                    ),
                )
                for field in schema:
                    channel_id = uuid.uuid4().hex
                    if field.name in roles:
                        import_metadata["channel_roles"][roles[field.name]] = channel_id
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (
                            channel_id,
                            database_id,
                            field.name,
                            units.get(field.name, ""),
                        ),
                    )
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (
                            uuid.uuid4().hex,
                            channel_id,
                            1,
                            target.relative_to(self.root).as_posix(),
                            field.name,
                            str(field.type),
                            json.dumps(provenance),
                            _now(),
                        ),
                    )
                db.execute(
                    "UPDATE databases SET metadata=? WHERE id=?",
                    (json.dumps(import_metadata), database_id),
                )
                self._event(db, database_id, "import", provenance)
            run.write("END", f"{rows} rows")
            return database_id
        except BaseException as error:
            run.write("FAILED", str(error))
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            folder.rmdir()
            raise

    def append_file(
        self, database_id, path, *, text_options=None, canceled=None,
        progress=None, allow_missing_channels=False,
    ):
        """Append aligned observations and return their count and new version IDs.

        Source names must match current channel names. Declare matching units in
        text column options or Parquet field metadata (unit). Missing channels
        receive typed nulls only when explicitly allowed.
        """
        from .gdb_archive import file_sha256
        from .survey_text_import import _inspect_text, _suggest_unit, arrow_batches

        _check_cancel(canceled)
        pa, pq = _arrow()
        import pyarrow.compute as pc
        with self._connection() as db:
            db.execute("BEGIN")
            original = db.execute(
                "SELECT rows,metadata FROM databases WHERE id=?", (database_id,)
            ).fetchone()
            if original is None or json.loads(original["metadata"]).get("archived"):
                raise ValueError("Select an existing, active survey database.")
            snapshot = self._channel_records(db, database_id)
        if not snapshot:
            raise ValueError("The destination has no survey channels.")

        source = Path(path).resolve()
        before = source.stat()
        rows_before = original["rows"]
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        relative = target.relative_to(self.root).as_posix()
        added = 0
        try:
            with ExitStack() as stack:
                schemas = {
                    path: pq.read_schema(self._path(path))
                    for path in dict.fromkeys(c["path"] for c in snapshot)
                }
                fields = [schemas[c["path"]].field(c["field"]).with_name(c["name"]).with_nullable(True)
                          for c in snapshot]
                schema = pa.schema(fields)
                if source.suffix.lower() == ".parquet":
                    if text_options is not None:
                        raise ValueError("Text options do not apply to Parquet inputs.")
                    reader = stack.enter_context(pq.ParquetFile(source))
                    incoming, batches = reader.schema_arrow, reader.iter_batches(batch_size=BATCH_SIZE)
                    units = {f.name: (f.metadata or {}).get(b"unit", b"").decode("utf-8") for f in incoming}
                else:
                    if text_options is None:
                        text_options, _, _ = _inspect_text(source, canceled)
                        # Legacy CSV imports kept raw UTF-8 values in every channel.
                        stored_text = {f.name for f in schema if pa.types.is_string(f.type)}
                        for column in text_options.columns:
                            if column.name in stored_text:
                                column.data_type = "text"
                        # Unit inference is advisory. A header that declares a
                        # unit or reviewed options supplies actual source units.
                        for column in text_options.columns:
                            column.unit = _suggest_unit(column.name, "text")
                    if text_options.source_size >= 0 and (
                        text_options.source_size, text_options.source_mtime_ns
                    ) != (before.st_size, before.st_mtime_ns):
                        raise ValueError("Source changed since the reviewed preview; inspect it again before appending.")
                    incoming, batches = arrow_batches(source, text_options, canceled=canceled)
                    stack.callback(batches.close)
                    units = {col.name: col.unit for col in text_options.columns}

                extra = set(incoming.names) - set(schema.names)
                missing = set(schema.names) - set(incoming.names)
                if len(set(incoming.names)) != len(incoming) or not set(incoming.names) & set(schema.names):
                    raise ValueError("Append requires unique source names and at least one matching channel.")
                if extra or (missing and not allow_missing_channels):
                    raise ValueError(f"Append channel mismatch. Unexpected: {sorted(extra)}. Missing: {sorted(missing)}.")
                for channel, field in zip(snapshot, schema):
                    if field.name in missing:
                        continue
                    source_type = incoming.field(field.name).type
                    target_type = field.type
                    if not (
                        source_type == target_type
                        or pa.types.is_null(source_type)
                        or pa.types.is_integer(source_type) and (
                            pa.types.is_integer(target_type) or pa.types.is_floating(target_type)
                        )
                        or pa.types.is_floating(source_type) and pa.types.is_floating(target_type)
                            and source_type.bit_width < target_type.bit_width
                    ):
                        raise ValueError(f"Incompatible type for {field.name}: {source_type} to {target_type}.")
                    declared = channel["unit"] or (field.metadata or {}).get(b"unit", b"").decode("utf-8")
                    if units.get(field.name, "").strip() != declared.strip():
                        raise ValueError(f"Incompatible unit for {field.name}: expected {declared!r}.")

                with pq.ParquetWriter(staging, schema, compression="zstd") as writer:
                    for batch in self._batches(snapshot, canceled=canceled, expected_rows=rows_before):
                        writer.write_batch(pa.RecordBatch.from_arrays(batch.columns, schema=schema))
                    incoming_positions = {name: i for i, name in enumerate(incoming.names)}
                    for batch in batches:
                        _check_cancel(canceled)
                        columns = []
                        for field in schema:
                            if field.name in missing:
                                array = pa.nulls(batch.num_rows, type=field.type)
                            else:
                                try:
                                    array = pc.cast(batch.column(incoming_positions[field.name]), field.type, safe=True)
                                except (pa.ArrowInvalid, pa.ArrowNotImplementedError) as error:
                                    raise ValueError(f"Incompatible values for {field.name}: {error}") from error
                            columns.append(array)
                        writer.write_batch(pa.RecordBatch.from_arrays(columns, schema=schema))
                        added += batch.num_rows
                        if progress:
                            progress(added)
            if not added:
                raise ValueError("The input contains no observations.")
            _check_cancel(canceled)
            digest = file_sha256(source, progress=lambda _done, _total: _check_cancel(canceled))
            after = source.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError("Source changed during append; retry from a stable copy.")

            versions = {c["name"]: uuid.uuid4().hex for c in snapshot}
            previous = {c["name"]: c["version_id"] for c in snapshot}
            event = {
                "operation": "append_file", "source": str(source), "sha256": digest,
                "rows_before": rows_before, "rows_added": added, "rows": rows_before + added,
                "previous_versions": previous, "new_versions": versions,
                "missing_channels": sorted(missing),
            }
            if text_options is not None:
                event["text_import"] = text_options.to_dict()
            metadata = json.loads(original["metadata"])
            metadata["last_append"] = {key: event[key] for key in ("source", "sha256", "rows_added")}
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                current = db.execute(
                    "SELECT rows,metadata FROM databases WHERE id=?", (database_id,)
                ).fetchone()
                if current != original or self._channel_records(db, database_id) != snapshot:
                    raise ValueError("The destination changed during append; review it and retry.")
                _check_cancel(canceled)
                staging.replace(target)
                for c in snapshot:
                    _check_cancel(canceled)
                    lineage = {"inputs": {c["name"]: c["version_id"]}, **event}
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (versions[c["name"]], c["id"], c["number"] + 1, relative,
                         c["name"], c["data_type"], json.dumps(lineage), _now()),
                    )
                db.execute(
                    "UPDATE databases SET rows=?,metadata=? WHERE id=?",
                    (event["rows"], json.dumps(metadata), database_id),
                )
                self._event(db, database_id, "append_file", event)
                _check_cancel(canceled)
            return event
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def _snapshot(self, database_id, names):
        available = {row["name"]: row for row in self.channels(database_id)}
        if not names or len(set(names)) != len(names):
            raise ValueError("Select at least one channel, without duplicates.")
        if any(name not in available for name in names):
            raise ValueError("Unknown channel selected.")
        return [available[name] for name in names]

    def _batches(self, snapshot, batch_size=BATCH_SIZE, canceled=None, *, expected_rows=None):
        pa, pq = _arrow()
        if not 1 <= batch_size <= BATCH_SIZE:
            raise ValueError("Batch size must be between 1 and 65536.")
        groups = {}
        for channel in snapshot:
            groups.setdefault(channel["path"], set()).add(channel["field"])
        with ExitStack() as stack:
            readers = {
                path: stack.enter_context(pq.ParquetFile(self._path(path)))
                for path in groups
            }
            if expected_rows is None:
                with self._connection() as db:
                    expected_rows = db.execute(
                        "SELECT rows FROM databases WHERE id=?",
                        (snapshot[0]["database_id"],),
                    ).fetchone()[0]
            if any(r.metadata.num_rows != expected_rows for r in readers.values()):
                raise ValueError("Channel lengths disagree; project data is damaged.")
            iterators = [
                readers[path].iter_batches(
                    batch_size=batch_size, columns=sorted(fields)
                )
                for path, fields in groups.items()
            ]
            for chunks in zip_longest(*iterators):
                _check_cancel(canceled)
                if (
                    any(chunk is None for chunk in chunks)
                    or len({len(chunk) for chunk in chunks}) != 1
                ):
                    raise ValueError("Channel batches are not row-aligned.")
                by_path = dict(zip(groups, chunks))
                yield pa.RecordBatch.from_arrays(
                    [
                        by_path[c["path"]].column(
                            by_path[c["path"]].schema.get_field_index(c["field"])
                        )
                        for c in snapshot
                    ],
                    names=[c["name"] for c in snapshot],
                )

    def batches(
        self, database_id, names, batch_size=BATCH_SIZE, filters=None, canceled=None,
        *, row_key=None, expected_versions=None, scanned=None,
    ):
        """Only selected columns plus filter columns are read. Row order is stable.

        The optional scanned callback receives the cumulative unfiltered row count.
        Filters are membership tests, e.g. {'line': ['L1', 'L2']}. They scan
        their selected columns; this is not yet a spatial or line index.
        """
        import pyarrow.compute as pc

        pa, _ = _arrow()
        filters = filters or {}
        if not names or len(set(names)) != len(names):
            raise ValueError("Select at least one channel, without duplicates.")
        snapshot = self._snapshot(database_id, list(dict.fromkeys([*names, *filters])))
        if expected_versions:
            _verify_input_versions(snapshot, {row["name"]: expected_versions[row["name"]] for row in snapshot})
        if row_key in names or row_key in filters:
            raise ValueError("Source row key conflicts with a survey channel")
        offset = 0
        for batch in self._batches(snapshot, batch_size, canceled):
            if row_key:
                batch = batch.append_column(row_key, pa.array(range(offset, offset + batch.num_rows)))
            offset += batch.num_rows
            if scanned is not None:
                scanned(offset)
            for name, values in filters.items():
                array = batch.column(batch.schema.get_field_index(name))
                choices = pa.array(values).cast(array.type)
                batch = batch.filter(pc.is_in(array, value_set=choices))
            if batch.num_rows:
                yield batch.select([*names, row_key] if row_key else names)

    def publish_channels(
        self,
        database_id,
        values,
        *,
        units,
        inputs,
        provenance,
        max_bytes=256 * 1024**2,
        canceled=None,
    ):
        """Atomically publish row-aligned numerical outputs and exact input versions.

        inputs maps channel names to the versions actually used by the caller.
        New outputs cannot replace any channel. NaN is stored as null; infinities
        are errors. Publication checks versions again under the catalogue lock.
        """
        import hashlib

        if (
            not isinstance(values, dict)
            or not values
            or not isinstance(inputs, dict)
            or not inputs
        ):
            raise ValueError("Provide output arrays and exact input version IDs")
        if not isinstance(units, dict) or set(units) != set(values):
            raise ValueError("Declare a unit for every output channel")
        if (
            not isinstance(provenance, dict)
            or not isinstance(provenance.get("operation"), str)
            or not provenance["operation"].strip()
        ):
            raise ValueError("An explicit processing operation is required")
        if {"inputs", "unit", "output", "invalid_rows"}.intersection(provenance):
            raise ValueError(
                "Input lineage and output metadata are assigned by the store"
            )
        recipe = json.loads(json.dumps(provenance, allow_nan=False))
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("A positive array byte budget is required")
        snapshot = self._snapshot(database_id, list(inputs))
        _verify_input_versions(snapshot, inputs)
        with self._connection() as db:
            rows = db.execute(
                "SELECT rows FROM databases WHERE id=?", (database_id,)
            ).fetchone()[0]
        if rows * len(values) * 8 > max_bytes:
            raise ValueError("Computed channels exceed the declared array byte budget")
        existing = {row["name"] for row in self.channels(database_id)}
        pa, pq = _arrow()
        arrays = {}
        for name, value in values.items():
            if _name(name) != name or name in existing:
                raise ValueError("Computed outputs require new canonical channel names")
            if (
                not isinstance(units[name], str)
                or len(units[name]) > 200
                or "\x00" in units[name]
            ):
                raise ValueError("Channel units must be strings")
            if isinstance(value, (pa.Array, pa.ChunkedArray)) and pa.types.is_string(value.type):
                array = value.combine_chunks() if isinstance(value, pa.ChunkedArray) else value
                if len(array) != rows:
                    raise ValueError("Computed channels require aligned rows")
            else:
                numeric = np.ma.asarray(value, dtype=float).filled(np.nan)
                if numeric.shape != (rows,) or np.isinf(numeric).any():
                    raise ValueError("Computed channels require aligned rows without infinities")
                array = pa.array(numeric, mask=~np.isfinite(numeric))
            arrays[name] = array
        if sum(array.nbytes for array in arrays.values()) > max_bytes:
            raise ValueError("Computed channels exceed the declared array byte budget")
        _check_cancel(canceled)
        pa, pq = _arrow()
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        schema = pa.schema([pa.field(name, array.type) for name, array in arrays.items()])
        published = {}
        try:
            with pq.ParquetWriter(staging, schema, compression="zstd") as writer:
                for first in range(0, rows, BATCH_SIZE):
                    _check_cancel(canceled)
                    parts = [
                        value[first : first + BATCH_SIZE] for value in arrays.values()
                    ]
                    writer.write_batch(
                        pa.record_batch(
                            parts,
                            schema=schema,
                        )
                    )
            _check_cancel(canceled)
            staging.replace(target)
            digest = hashlib.sha256()
            with target.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            checksum = digest.hexdigest()
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _verify_row_count(db, database_id, rows)
                current = db.execute(
                    """SELECT c.name,v.id AS version_id FROM channels c
                    JOIN versions v ON c.id=v.channel_id WHERE c.database_id=?
                    AND v.number=(SELECT MAX(number) FROM versions WHERE channel_id=c.id)""",
                    (database_id,),
                ).fetchall()
                current = {row["name"]: row["version_id"] for row in current}
                if any(
                    current.get(name) != version for name, version in inputs.items()
                ):
                    raise ValueError(
                        "Input versions changed before channel publication"
                    )
                if set(arrays).intersection(current):
                    raise ValueError("Output channel appeared before publication")
                for name, value in arrays.items():
                    channel_id, version_id = uuid.uuid4().hex, uuid.uuid4().hex
                    record = {
                        **recipe,
                        "inputs": dict(inputs),
                        "output": name,
                        "unit": units[name],
                        "invalid_rows": value.null_count,
                    }
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (channel_id, database_id, name, units[name]),
                    )
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (
                            version_id,
                            channel_id,
                            1,
                            target.relative_to(self.root).as_posix(),
                            name,
                            "string" if pa.types.is_string(value.type) else "double",
                            json.dumps(record, allow_nan=False),
                            _now(),
                        ),
                    )
                    published[name] = version_id
                self._event(
                    db,
                    database_id,
                    "publish_channels",
                    {**recipe, "inputs": inputs, "outputs": published},
                )
            return {
                "rows": rows,
                "outputs": published,
                "path": str(target),
                "sha256": checksum,
            }
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def derive(
        self,
        database_id,
        output_name,
        expression,
        unit="",
        canceled=None,
        progress=None,
        *,
        expected_versions=None,
        reused_from=None,
        new_channel_only=False,
    ):
        pa, pq = _arrow()
        formula, output_name = Formula(expression), _name(output_name)
        snapshot = self._snapshot(database_id, sorted(formula.channels))
        _verify_input_versions(snapshot, expected_versions)
        version_id = uuid.uuid4().hex
        target = self._path(f"databases/{database_id}/{version_id}.parquet")
        staging = target.with_suffix(".partial")
        schema = pa.schema([pa.field("value", pa.float64())])
        rows, invalid = 0, 0
        try:
            with pq.ParquetWriter(staging, schema, compression="zstd") as writer:
                for batch in self._batches(snapshot, canceled=canceled):
                    arrays = {
                        name: batch.column(i)
                        .cast(pa.float64())
                        .to_numpy(zero_copy_only=False)
                        for i, name in enumerate(batch.schema.names)
                    }
                    result = formula.calculate(arrays)
                    mask = ~np.isfinite(result)
                    invalid += int(mask.sum())
                    writer.write_batch(
                        pa.record_batch([pa.array(result, mask=mask)], schema=schema)
                    )
                    rows += len(result)
                    if progress:
                        progress(rows)
            _check_cancel(canceled)
            staging.replace(target)
            provenance = {
                "operation": "formula",
                "reused_from_version": reused_from,
                "expression": expression,
                "inputs": {c["name"]: c["version_id"] for c in snapshot},
                "invalid_rows": invalid,
                "unit": unit,
            }
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _verify_row_count(db, database_id, rows)
                existing = db.execute(
                    "SELECT id FROM channels WHERE database_id=? AND name=?",
                    (database_id, output_name),
                ).fetchone()
                if existing:
                    if new_channel_only:
                        raise ValueError("Recipe output must be a new channel")
                    channel_id = existing[0]
                    first = db.execute(
                        "SELECT provenance FROM versions WHERE channel_id=? AND number=1",
                        (channel_id,),
                    ).fetchone()
                    if json.loads(first[0])["operation"] == "import":
                        raise ValueError(
                            "Original channels are immutable; choose a new output name."
                        )
                    number = db.execute(
                        "SELECT MAX(number)+1 FROM versions WHERE channel_id=?",
                        (channel_id,),
                    ).fetchone()[0]
                    db.execute(
                        "UPDATE channels SET unit=? WHERE id=?", (unit, channel_id)
                    )
                else:
                    channel_id, number = uuid.uuid4().hex, 1
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (channel_id, database_id, output_name, unit),
                    )
                db.execute(
                    "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                    (
                        version_id,
                        channel_id,
                        number,
                        target.relative_to(self.root).as_posix(),
                        "value",
                        "double",
                        json.dumps(provenance),
                        _now(),
                    ),
                )
                self._event(
                    db,
                    database_id,
                    "derive",
                    {**provenance, "output": output_name, "version": number},
                )
            return {
                "name": output_name,
                "version": number,
                "rows": rows,
                "invalid_rows": invalid,
            }
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def filter_channel(
        self,
        database_id,
        channel,
        output_name,
        options,
        canceled=None,
        progress=None,
        *,
        expected_versions=None,
        reused_from=None,
    ):
        """Filter one channel into a new immutable channel, with full provenance."""
        if __package__:
            from .channel_filters import filtered_runs
        else:
            from channel_filters import filtered_runs
        import scipy

        options.validate()
        output_name = _name(output_name)
        if output_name in {c["name"] for c in self.channels(database_id)}:
            raise ValueError("Filter output must use a new channel name.")
        names = list(
            dict.fromkeys(
                [
                    channel,
                    *[n for n in (options.axis, options.group, options.sensor) if n],
                ]
            )
        )
        snapshot = self._snapshot(database_id, names)
        _verify_input_versions(snapshot, expected_versions)
        pa, pq = _arrow()
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        schema = pa.schema([("value", pa.float64())])
        stats = {
            "rows": 0,
            "output_null_rows": 0,
            "segments": 0,
            "short_segments": 0,
            "spikes_replaced": 0,
            "input_null_rows": 0,
            "gap_splits": 0,
        }
        try:
            with ExitStack() as stack:
                writer = stack.enter_context(
                    pq.ParquetWriter(staging, schema, compression="zstd")
                )
                batches = self._batches(snapshot, canceled=canceled)
                stack.callback(batches.close)
                runs = filtered_runs(batches, channel, options, stats, canceled)
                stack.callback(runs.close)
                for result in runs:
                    for start in range(0, len(result), BATCH_SIZE):
                        _check_cancel(canceled)
                        values = result[start : start + BATCH_SIZE]
                        mask = ~np.isfinite(values)
                        writer.write_batch(
                            pa.record_batch(
                                [pa.array(values, mask=mask)], schema=schema
                            )
                        )
                        stats["rows"] += len(values)
                        stats["output_null_rows"] += int(mask.sum())
                        if progress:
                            progress(stats["rows"])
            _check_cancel(canceled)
            if stats["rows"] == stats["output_null_rows"]:
                raise ValueError(
                    "No filterable samples: all segments are missing or too short for these settings."
                )
            provenance = {
                "operation": "channel_filter",
                "signal": channel,
                "reused_from_version": reused_from,
                "parameters": options.to_dict(),
                "inputs": {c["name"]: c["version_id"] for c in snapshot},
                "statistics": stats,
                "libraries": {"numpy": np.__version__, "scipy": scipy.__version__},
                "ordering": "original rows, contiguous line/sensor runs; no sorting or resampling",
                "edges": "complete centered windows; Butterworth odd padding, forward-backward SOS",
            }
            staging.replace(target)
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                expected = db.execute(
                    "SELECT rows FROM databases WHERE id=?", (database_id,)
                ).fetchone()[0]
                if stats["rows"] != expected:
                    raise ValueError("Filter changed row count; output not published.")
                channel_id = uuid.uuid4().hex
                db.execute(
                    "INSERT INTO channels VALUES(?,?,?,?)",
                    (channel_id, database_id, output_name, snapshot[0]["unit"]),
                )
                db.execute(
                    "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                    (
                        uuid.uuid4().hex,
                        channel_id,
                        1,
                        target.relative_to(self.root).as_posix(),
                        "value",
                        "double",
                        json.dumps(provenance),
                        _now(),
                    ),
                )
                self._event(
                    db,
                    database_id,
                    "channel_filter",
                    {**provenance, "output": output_name},
                )
            return {"output": output_name, **stats}
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def correct_magnetic(
        self,
        database_id,
        value,
        time_channel,
        track,
        sensor,
        options,
        prefix="mag",
        time_scale=1.0,
        azimuth=None,
        base_time=None,
        base_value=None,
        base_reference=None,
        canceled=None,
    ):
        """Atomically publish magnetic correction terms with version provenance.

        time_scale converts the survey time channel to seconds. Base arrays must
        already be seconds on the same clock. Bounded to three million rows.
        """
        import hashlib

        if __package__:
            from .survey_correction_pipeline import correct_magnetic_arrays
        else:
            from survey_correction_pipeline import correct_magnetic_arrays
        options.validate()
        if not np.isfinite(time_scale) or time_scale <= 0:
            raise ValueError("Time scale must be positive seconds per input unit.")
        database = next(d for d in self.databases() if d["id"] == database_id)
        if database["rows"] > 3_000_000:
            raise ValueError("Correction workspace is limited to three million rows.")
        names = [value, time_channel, track, sensor] + ([azimuth] if azimuth else [])
        snapshot = self._snapshot(database_id, list(dict.fromkeys(names)))
        pa, pq = _arrow()
        parts = {c["name"]: [] for c in snapshot}
        with closing(self._batches(snapshot, canceled=canceled)) as batches:
            for batch in batches:
                for name in parts:
                    parts[name].append(
                        batch.column(name).to_numpy(zero_copy_only=False)
                    )
        arrays = {name: np.concatenate(chunks) for name, chunks in parts.items()}
        outputs, recipe = correct_magnetic_arrays(
            arrays[value],
            arrays[time_channel].astype(float) * time_scale,
            arrays[track],
            arrays[sensor],
            options,
            base_time,
            base_value,
            base_reference,
            arrays[azimuth] if azimuth else None,
            canceled,
        )
        if not recipe["valid_output_rows"]:
            raise ValueError("No valid corrected observations; nothing published.")
        output_names = {key: _name(prefix + "__" + key) for key in outputs}
        if set(output_names.values()).intersection(
            c["name"] for c in self.channels(database_id)
        ):
            raise ValueError("Correction outputs must use new channel names.")
        recipe.update(
            operation="magnetic_corrections",
            time_scale=time_scale,
            inputs={c["name"]: c["version_id"] for c in snapshot},
            numpy=np.__version__,
        )
        if base_time is not None:
            base_data = np.column_stack((base_time, base_value)).astype("<f8")
            recipe["base_sha256"] = hashlib.sha256(base_data.tobytes()).hexdigest()
            # Preserve the exact external observations, not just a fingerprint.
            recipe["base_observations_seconds_value"] = base_data.tolist()
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        try:
            table = pa.table(
                {
                    output_names[k]: pa.array(v, mask=~np.isfinite(v))
                    for k, v in outputs.items()
                }
            )
            pq.write_table(table, staging, compression="zstd")
            _check_cancel(canceled)
            staging.replace(target)
            unit = next(c["unit"] for c in snapshot if c["name"] == value)
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _verify_row_count(db, database_id, table.num_rows)
                for role, name in output_names.items():
                    channel_id = uuid.uuid4().hex
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (channel_id, database_id, name, unit),
                    )
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (
                            uuid.uuid4().hex,
                            channel_id,
                            1,
                            target.relative_to(self.root).as_posix(),
                            name,
                            "double",
                            json.dumps(
                                {**recipe, "output_role": role}, allow_nan=False
                            ),
                            _now(),
                        ),
                    )
                self._event(
                    db,
                    database_id,
                    "magnetic_corrections",
                    {**recipe, "outputs": output_names},
                )
            return {"outputs": output_names, "recipe": recipe}
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def level_lines(
        self,
        database_id,
        value_channel,
        line_channel,
        crossovers,
        correction_name,
        corrected_name,
        outlier_sigma=4.5,
        canceled=None,
        progress=None,
    ):
        """Solve crossover constants and atomically publish correction/value channels.

        Crossovers are explicit (traverse, tie, residual) observations supplied by
        the crossover backend. Their hash, constants, QC and input version IDs
        are saved; original channels and active coordinates are untouched.
        """
        import hashlib

        if __package__:
            from .line_processing import robust_line_corrections, residual_statistics
        else:
            from line_processing import robust_line_corrections, residual_statistics
        rows = [(str(a), str(b), float(r)) for a, b, r in crossovers]
        if not rows or not all(np.isfinite(r) and a != b for a, b, r in rows):
            raise ValueError("Finite crossovers between distinct lines are required.")
        if not np.isfinite(outlier_sigma) or outlier_sigma <= 0:
            raise ValueError("Outlier sigma must be positive and finite.")
        names = [_name(correction_name), _name(corrected_name)]
        if len(set(names)) != 2 or set(names).intersection(
            c["name"] for c in self.channels(database_id)
        ):
            raise ValueError("Two distinct new output channel names are required.")
        snapshot = self._snapshot(database_id, [value_channel, line_channel])
        _check_cancel(canceled)
        constants, accepted = robust_line_corrections(rows, outlier_sigma)
        statistics = residual_statistics(rows, constants, accepted)
        if not constants:
            raise ValueError("No constrained line corrections could be solved.")
        pa, pq = _arrow()
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        schema = pa.schema([(name, pa.float64()) for name in names])
        count = 0
        try:
            with ExitStack() as stack:
                writer = stack.enter_context(
                    pq.ParquetWriter(staging, schema, compression="zstd")
                )
                batches = self._batches(snapshot, canceled=canceled)
                stack.callback(batches.close)
                for batch in batches:
                    values = batch.column(0).cast(pa.float64())
                    line_values = batch.column(1).to_pylist()
                    if any(v is None or str(v) not in constants for v in line_values):
                        raise ValueError(
                            "A database line is missing from the constrained solution; no implicit zero correction."
                        )
                    correction = np.array([constants[str(v)] for v in line_values])
                    raw = values.to_numpy(zero_copy_only=False)
                    nulls = values.is_null().to_numpy(zero_copy_only=False)
                    if np.any(~np.isfinite(raw) & ~nulls):
                        raise ValueError(
                            "Nonfinite source values; no corrected channels published."
                        )
                    corrected = raw + correction
                    if np.any(~np.isfinite(corrected) & ~nulls):
                        raise ValueError("Corrected channel overflow.")
                    writer.write_batch(
                        pa.record_batch(
                            [pa.array(correction), pa.array(corrected, mask=nulls)],
                            schema=schema,
                        )
                    )
                    count += len(batch)
                    if progress:
                        progress(count)
            _check_cancel(canceled)
            provenance = {
                "operation": "line_leveling",
                "inputs": {c["name"]: c["version_id"] for c in snapshot},
                "outlier_sigma": outlier_sigma,
                "line_constants": constants,
                "statistics": statistics,
                "crossovers_count": len(rows),
                "crossovers_sha256": hashlib.sha256(
                    json.dumps(rows).encode()
                ).hexdigest(),
                "crossovers_source": "explicit caller-supplied observations",
                "numpy": np.__version__,
                "model": "constant line corrections with zero-mean anchor",
                "rows": count,
            }
            staging.replace(target)
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _verify_row_count(db, database_id, count)
                for name in names:
                    channel_id = uuid.uuid4().hex
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (channel_id, database_id, name, snapshot[0]["unit"]),
                    )
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (
                            uuid.uuid4().hex,
                            channel_id,
                            1,
                            target.relative_to(self.root).as_posix(),
                            name,
                            "double",
                            json.dumps(
                                {
                                    **provenance,
                                    "output_role": "correction"
                                    if name == names[0]
                                    else "corrected_signal",
                                }
                            ),
                            _now(),
                        ),
                    )
                self._event(
                    db, database_id, "line_leveling", {**provenance, "outputs": names}
                )
            return {"outputs": names, "statistics": statistics, "rows": count}
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def magnetic_grid_pipeline(
        self,
        database_id,
        template_path,
        x,
        y,
        line,
        correction,
        options,
        sample_step_cells=4.0,
        sigma_cells=2.0,
        input_precision="float64",
        canceled=None,
    ):
        """Database correction channels -> template -> versioned magnetic products.

        GDAL is loaded only on demand; no GUI is constructed or accessed.
        """
        if __package__:
            from .survey_grid_pipeline import run_magnetic_grid_pipeline
        else:
            from survey_grid_pipeline import run_magnetic_grid_pipeline
        return run_magnetic_grid_pipeline(
            self,
            database_id,
            template_path,
            x,
            y,
            line,
            correction,
            options,
            sample_step_cells,
            sigma_cells,
            input_precision,
            canceled,
        )

    def rename_channel(self, database_id, old, new, unit=None):
        new = _name(new)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id,unit FROM channels WHERE database_id=? AND name=?",
                (database_id, old),
            ).fetchone()
            if row is None:
                raise ValueError("Unknown channel.")
            _check_name(db, "channels", new, database=database_id, exclude=row[0])
            db.execute(
                "UPDATE channels SET name=?,unit=? WHERE id=?",
                (new, row[1] if unit is None else unit, row[0]),
            )
            self._event(
                db, database_id, "rename", {"old": old, "new": new, "unit": unit}
            )

    def duplicate_channel(self, database_id, source_name, output_name):
        """Zero-copy alias of one immutable version; future versions are independent."""
        output_name = _name(output_name)
        channel_id = uuid.uuid4().hex
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            _check_name(db, "channels", output_name, database=database_id)
            source = self._snapshot(database_id, [source_name])[0]
            provenance = {"operation": "duplicate", "input_version": source["version_id"]}
            db.execute(
                "INSERT INTO channels VALUES(?,?,?,?)",
                (channel_id, database_id, output_name, source["unit"]),
            )
            db.execute(
                "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                (
                    uuid.uuid4().hex,
                    channel_id,
                    1,
                    source["path"],
                    source["field"],
                    source["data_type"],
                    json.dumps(provenance),
                    _now(),
                ),
            )
            self._event(
                db, database_id, "duplicate", {**provenance, "output": output_name}
            )

    def configure_geometry(self, database_id, x, y, crs, *, line=None):
        if x == y or not str(crs).strip():
            raise ValueError("Distinct X/Y channels and an explicit CRS are required.")
        channels = self._snapshot(database_id, [x, y])
        geometry = {
            "x_channel_id": channels[0]["id"],
            "y_channel_id": channels[1]["id"],
            "crs": str(crs),
        }
        if line:
            geometry["line_channel_id"] = self._snapshot(database_id, [line])[0]["id"]
        with self._connection() as db:
            metadata = json.loads(
                db.execute(
                    "SELECT metadata FROM databases WHERE id=?", (database_id,)
                ).fetchone()[0]
            )
            metadata["geometry"] = geometry
            db.execute(
                "UPDATE databases SET metadata=? WHERE id=?",
                (json.dumps(metadata), database_id),
            )
            self._event(db, database_id, "geometry", geometry)

    def reproject_coordinates(
        self,
        database_id,
        x,
        y,
        source_crs,
        target_crs,
        output_x,
        output_y,
        transform,
        unit="",
        details=None,
        canceled=None,
        progress=None,
    ):
        """Publish a transformed XY pair and active geometry in one transaction.

        transform receives finite NumPy XY arrays and returns two arrays. Null
        pairs remain null; malformed/nonfinite coordinates abort the operation.
        The caller supplies and validates the CRS engine, not this storage layer.
        """
        pa, pq = _arrow()
        names = [_name(output_x), _name(output_y)]
        if names[0] == names[1] or not source_crs or not target_crs:
            raise ValueError(
                "Distinct output names and explicit source/target CRS are required."
            )
        if set(names).intersection(c["name"] for c in self.channels(database_id)):
            raise ValueError("Coordinate outputs must be new channels.")
        snapshot = self._snapshot(database_id, [x, y])
        target = self._path(f"databases/{database_id}/{uuid.uuid4().hex}.parquet")
        staging = target.with_suffix(".partial")
        schema = pa.schema([(name, pa.float64()) for name in names])
        rows, missing = 0, 0
        try:
            with pq.ParquetWriter(staging, schema, compression="zstd") as writer:
                for batch in self._batches(snapshot, canceled=canceled):
                    arrays = [batch.column(i).cast(pa.float64()) for i in range(2)]
                    null = np.logical_or(
                        *[a.is_null().to_numpy(zero_copy_only=False) for a in arrays]
                    )
                    coords = [a.to_numpy(zero_copy_only=False) for a in arrays]
                    if any(np.any(~np.isfinite(a) & ~null) for a in coords):
                        raise ValueError(
                            f"Nonfinite coordinates in rows {rows + 1}–{rows + len(batch)}."
                        )
                    valid = ~null
                    result = [np.full(len(batch), np.nan) for _ in range(2)]
                    if valid.any():
                        converted = transform(coords[0][valid], coords[1][valid])
                        if len(converted) != 2:
                            raise ValueError(
                                "Transform must return two coordinate arrays."
                            )
                        for axis in range(2):
                            values = np.asarray(converted[axis], dtype=float)
                            if (
                                values.shape != (int(valid.sum()),)
                                or not np.isfinite(values).all()
                            ):
                                raise ValueError(
                                    "Coordinate transformation failed; no outputs published."
                                )
                            result[axis][valid] = values
                    writer.write_batch(
                        pa.record_batch(
                            [pa.array(a, mask=null) for a in result], schema=schema
                        )
                    )
                    rows += len(batch)
                    missing += int(null.sum())
                    if progress:
                        progress(rows)
            _check_cancel(canceled)
            staging.replace(target)
            provenance = {
                "operation": "reproject",
                "source_crs": source_crs,
                "target_crs": target_crs,
                "inputs": {c["name"]: c["version_id"] for c in snapshot},
                "null_pairs": missing,
                "engine": details or {},
                "unit": unit,
            }
            channel_ids = [uuid.uuid4().hex for _ in names]
            with self._connection() as db:
                db.execute("BEGIN IMMEDIATE")
                _verify_row_count(db, database_id, rows)
                for name, channel_id in zip(names, channel_ids):
                    db.execute(
                        "INSERT INTO channels VALUES(?,?,?,?)",
                        (channel_id, database_id, name, unit),
                    )
                    db.execute(
                        "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (
                            uuid.uuid4().hex,
                            channel_id,
                            1,
                            target.relative_to(self.root).as_posix(),
                            name,
                            "double",
                            json.dumps(provenance),
                            _now(),
                        ),
                    )
                metadata = json.loads(
                    db.execute(
                        "SELECT metadata FROM databases WHERE id=?", (database_id,)
                    ).fetchone()[0]
                )
                metadata["geometry"] = {
                    **metadata.get("geometry", {}),
                    "x_channel_id": channel_ids[0],
                    "y_channel_id": channel_ids[1],
                    "crs": target_crs,
                }
                db.execute(
                    "UPDATE databases SET metadata=? WHERE id=?",
                    (json.dumps(metadata), database_id),
                )
                self._event(
                    db, database_id, "reproject", {**provenance, "outputs": names}
                )
            return {"rows": rows, "null_pairs": missing, "outputs": names}
        except BaseException:
            staging.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise

    def export_csv(
        self,
        database_id,
        names,
        destination,
        filters=None,
        canceled=None,
        progress=None,
    ):
        import pyarrow.csv as arrow_csv

        destination = Path(destination).resolve()
        if destination.exists():
            raise FileExistsError("Export never overwrites an existing file.")
        staging = destination.with_name(
            destination.name + "." + uuid.uuid4().hex + ".partial"
        )
        rows = 0
        created_destination = False
        try:
            with ExitStack() as stack:
                writer = None
                for batch in self.batches(
                    database_id, names, filters=filters, canceled=canceled
                ):
                    if writer is None:
                        sink = stack.enter_context(staging.open("wb"))
                        writer = stack.enter_context(
                            arrow_csv.CSVWriter(sink, batch.schema)
                        )
                    writer.write_batch(batch)
                    rows += len(batch)
                    if progress:
                        progress(rows)
            if rows == 0:
                raise ValueError("No observations match the selection.")
            _check_cancel(canceled)
            # Exclusive creation protects existing user data, including races.
            with staging.open("rb") as source, destination.open("xb") as output:
                created_destination = True
                while chunk := source.read(1024 * 1024):
                    _check_cancel(canceled)
                    output.write(chunk)
            return rows
        except BaseException:
            if created_destination:
                destination.unlink(missing_ok=True)
            raise
        finally:
            staging.unlink(missing_ok=True)
