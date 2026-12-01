
"""Portable processing history without GIS host dependencies."""

import base64
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import platform
import re
from time import perf_counter
import uuid
import zlib


SCHEMA = "terraworkbench-provenance"
VERSION = 1
DOMAIN = "TERRAWORKBENCH"
KINDS = frozenset("source database job grid filter hillshade import_grid inversion external".split())
COMPRESSION_LIMIT = 48 * 1024
_MAX_LOG = 5 * 1024 * 1024
MAX_DOCUMENT_SIZE = 32 * 1024 * 1024
_PATH = re.compile(
    r"(?<![\w./-])(?:file:/+|[A-Za-z]:[\\/]|[\\/]{2}|/(?=[\w.~-]))"
    r"[^\r\n\"'<>|;,(){}\[\]]*"
)
_PRIVATE_KEYS = frozenset(
    "username user hostname host machine computer computername author creator owner operator userid "
    "tifftagartist artist tifftagcopyright copyright softwareuser".split()
)


def now():
    """Return an ISO 8601 timestamp in UTC."""
    return datetime.now(timezone.utc).isoformat()


def basename(path):
    """Return a portable filename from a Windows or POSIX source."""
    return PureWindowsPath(str(path).split("|", 1)[0].rstrip("/\\")).name


def sanitize(value, *, full_paths=False):
    """Make host values JSON-safe and remove local identity and absolute paths."""
    identities = {
        os.environ.get(key, "") for key in ("USER", "USERNAME", "LOGNAME", "COMPUTERNAME", "HOSTNAME")
    } | {platform.node()}
    identity = "|".join(re.escape(word) for word in sorted(identities, key=len, reverse=True) if word)
    pattern = re.compile(rf"(?<!\w)(?:{identity})(?!\w)", re.IGNORECASE) if identity else None

    def clean(item):
        if isinstance(item, dict):
            return {
                clean(str(key)): clean(val) for key, val in item.items()
                if re.sub(r"[^a-z]", "", str(key).casefold()) not in _PRIVATE_KEYS
            }
        if isinstance(item, (list, tuple)):
            return [clean(member) for member in item]
        if item is None or isinstance(item, (int, bool)):
            return item
        if isinstance(item, float):
            return item if math.isfinite(item) else str(item)
        item = str(item)
        if not full_paths:
            item = _PATH.sub(lambda match: basename(match.group()), item)
            if pattern:
                item = pattern.sub("[redacted]", item)
        return item

    return clean(value)


def file_reference(path, **details):
    """Describe an input and hash its bytes when it is a readable file."""
    name = basename(path)
    entry = {"name": str(path), "format": Path(name).suffix.lstrip(".").lower(), **details}
    if not str(path).startswith("/vsi"):
        try:
            with Path(path).open("rb") as stream:
                digest = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
                entry["sha256"] = digest.hexdigest()
        except (OSError, ValueError):
            pass
    return entry


def step(kind, title, tool="", **fields):
    """Create one timeline item with default fields for optional evidence."""
    stamp = now()
    return {
        "id": uuid.uuid4().hex, "kind": kind, "title": title, "tool": tool,
        "inputs": [], "parameters": {}, "outputs": [], "started": stamp,
        "finished": stamp, "duration_s": 0.0, "warnings": [], "log": "", "run_id": "",
        **fields,
    }


def document(product, steps=(), *, parents=(), software=None, full_paths=False):
    """Create a product history and merge parent timelines in their supplied order."""
    parents = list({parent["id"]: parent for parent in parents}.values())
    inherited = [
        dict(item, id=f"p{index}/{item['id']}") if len(parents) > 1 else item
        for index, parent in enumerate(parents, 1) for item in parent["steps"]
    ]
    result = sanitize({
        "schema": SCHEMA, "version": VERSION, "id": str(uuid.uuid4()), "created": now(),
        "product": product, "software": software or {"python": platform.python_version()},
        "steps": [*inherited, *steps], "parents": [parent["id"] for parent in parents],
    }, full_paths=full_paths)
    return validate(result)


def validate(value):
    """Reject unsupported schemas, malformed steps and duplicate step identifiers."""
    if not isinstance(value, dict) or value.get("schema") != SCHEMA or value.get("version") != VERSION:
        raise ValueError("Unsupported processing history schema.")
    if any(not isinstance(value.get(key), kind) for key, kind in (
        ("id", str), ("created", str), ("product", dict), ("software", dict), ("steps", list), ("parents", list),
    )):
        raise ValueError("Invalid processing history document.")
    ids = set()
    for item in value["steps"]:
        if not isinstance(item, dict) or item.get("kind") not in KINDS or not isinstance(item.get("title"), str):
            raise ValueError("Invalid processing history step.")
        key = item.get("id")
        if not isinstance(key, str) or not key or key in ids:
            raise ValueError("Invalid processing history step identifier.")
        ids.add(key)
        for field, expected in (("parameters", dict), ("inputs", list), ("outputs", list),
                                ("warnings", list), ("log", str), ("started", str)):
            if field in item and not isinstance(item[field], expected):
                raise ValueError(f"Invalid history step field: {field}.")
    if any(not isinstance(parent, str) or not parent for parent in value["parents"]):
        raise ValueError("Invalid processing history parent identifier.")
    return value


def dumps(value, *, pretty=False):
    """Serialize a validated history as strict JSON."""
    return json.dumps(validate(value), ensure_ascii=False, allow_nan=False,
                      indent=2 if pretty else None, separators=None if pretty else (",", ":"))


def loads(payload):
    """Parse a versioned history from JSON text or bytes."""
    return validate(json.loads(payload))


def encode(value):
    """Encode large compact payloads with zlib and Base64."""
    payload = dumps(value).encode("utf-8")
    if len(payload) > COMPRESSION_LIMIT:
        return base64.b64encode(zlib.compress(payload)).decode("ascii"), "zlib-base64"
    return payload.decode("utf-8"), "json"


def decode(payload, encoding="json"):
    """Decode a bounded embedded history and validate the document."""
    if encoding == "zlib-base64":
        stream = zlib.decompressobj()
        payload = stream.decompress(base64.b64decode(payload, validate=True), MAX_DOCUMENT_SIZE + 1)
        if not stream.eof or len(payload) > MAX_DOCUMENT_SIZE or stream.unused_data:
            raise ValueError("Invalid compressed processing history.")
    elif encoding not in ("", "json", None):
        raise ValueError("Unknown processing history encoding.")
    return loads(payload)


def sidecar(path):
    """Return the path to the portable JSON companion."""
    path = Path(path)
    if path.suffix.lower() in {".tif", ".tiff"}:
        return path.with_name(path.name + ".provenance.json")
    return path.with_suffix(".provenance.json")


def external(path, **metadata):
    """Represent an input that has no recorded parent history."""
    return document({"name": basename(path), "kind": "external"}, [
        step("external", basename(path), inputs=[file_reference(path, metadata=metadata)]),
    ])


def workspace_steps(events):
    """Project existing database evidence into timeline steps in insertion order."""
    for event in events:
        details = json.loads(event["details"])
        action = event["action"]
        stamp = event["created"]
        source = details.get("source") or details.get("path")
        inputs = [{"name": source}] if isinstance(source, str) else []
        if inputs:
            inputs[0].update({key: details[key] for key in ("sha256", "rows") if key in details})
        is_source = action.startswith("import") or action == "gdb_open_archive"
        yield step(
            "source" if is_source else "database", action.replace("_", " "),
            "terraworkbench:" + action, id=f"event-{event['id']}", started=stamp, finished=stamp,
            parameters=details, inputs=inputs, run_id=details.get("run_id", ""),
            log=details.get("log", ""),
        )



def metadata(value):
    """Return the GeoTIFF metadata keys for this history."""
    payload, encoding = encode(value)
    return {
        "TW_PROVENANCE": payload, "TW_PROVENANCE_ID": value["id"],
        "TW_PROVENANCE_VERSION": str(VERSION), "TW_PROVENANCE_ENCODING": encoding,
    }


def read_raster_history(path, dataset=None):
    """Prefer embedded GDAL metadata and fall back to the sibling document."""
    if dataset is not None:
        tags = dataset.GetMetadata(DOMAIN) or {}
        if tags.get("TW_PROVENANCE"):
            try:
                return decode(tags["TW_PROVENANCE"], tags.get("TW_PROVENANCE_ENCODING"))
            except (ValueError, zlib.error, RecursionError):
                pass
    if not str(path).startswith("/vsi"):
        legacy = Path(path).with_suffix(".provenance.json")
        for companion in dict.fromkeys((sidecar(path), legacy)):
            try:
                return loads(companion.read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError):
                pass
    return None


def write_sidecar(path, value):
    """Publish portable JSON by replacing its sibling file after writing."""
    if str(path).startswith("/vsi"):
        return
    target = sidecar(path)
    staging = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
    try:
        staging.write_text(dumps(value, pretty=True) + "\n", encoding="utf-8")
        staging.replace(target)
    finally:
        staging.unlink(missing_ok=True)


def array_digest(arrays):
    """Hash stored band bytes in little-endian row-major order."""
    import numpy as np

    digest = hashlib.sha256()
    for values in arrays:
        stored = np.asarray(values)
        little_endian = np.ascontiguousarray(stored, dtype=stored.dtype.newbyteorder("<"))
        digest.update(memoryview(little_endian).cast("B"))
    return digest.hexdigest()


def raster_product(path, *, arrays, unit="", crs="", cell_size=None, name=None):
    """Describe georeferencing and the hash of the stored raster values."""
    return {
        "name": name or basename(path), "kind": "raster", "unit": unit,
        "crs": crs, "cell_size": cell_size, "data_sha256": array_digest(arrays),
    }


def _sanitize_gdal_metadata(owner, full_paths):
    for domain in owner.GetMetadataDomainList() or ():
        if domain == DOMAIN or domain in {"IMAGE_STRUCTURE", "DERIVED_SUBDATASETS"}:
            continue
        tags = owner.GetMetadata(domain)
        if isinstance(tags, dict):
            clean = sanitize(tags, full_paths=full_paths)
            if clean != tags:
                owner.SetMetadata(clean, domain)
        elif tags and not full_paths:
            # An opaque inherited metadata domain can contain arbitrary identity or paths.
            owner.SetMetadata(None, domain)


def write_gdal_history(dataset, path, value, *, full_paths=False):
    """Attach to an already-open output GDAL dataset and write the sibling."""
    _sanitize_gdal_metadata(dataset, full_paths)
    for index in range(1, dataset.RasterCount + 1):
        band = dataset.GetRasterBand(index)
        _sanitize_gdal_metadata(band, full_paths)
        description = band.GetDescription()
        if description:
            band.SetDescription(sanitize(description, full_paths=full_paths))
        unit = band.GetUnitType()
        if unit:
            band.SetUnitType(sanitize(unit, full_paths=full_paths))
    if dataset.SetMetadata(metadata(value), DOMAIN) != 0:
        raise OSError("Cannot write embedded raster processing history.")
    write_sidecar(path, value)


class Run:
    """One execution, with bounded local logs and a shared identifier for its steps."""

    def __init__(self, title, folder=None, *, keep_open=False):
        """Create a run identifier and start buffering records."""
        self.id = uuid.uuid4().hex
        self.started = now()
        self.clock = perf_counter()
        self.filename = self.started[:19].replace(":", "").replace("-", "") + "_" + self.id + ".log"
        self.path = None
        self.relative = ""
        self.pending = bytearray()
        self.size = 0
        self.rotated = False
        self.warnings = []
        self.keep_open = keep_open
        self._stream = None
        self.write("START", title)
        if folder is not None:
            self.bind(folder)

    def bind(self, folder):
        """Select the local log directory and persist buffered records."""
        if self.path is not None:
            return
        directory = Path(folder) / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / self.filename
        self.relative = "logs/" + self.filename
        self.path.write_bytes(self.pending)
        self.pending.clear()

    def write(self, level, message):
        """Append one UTF-8 record with bounded rotation."""
        line = f"{now()} [{level}] {message}\n".encode("utf-8", errors="replace")
        if level in ("WARNING", "ERROR") and len(self.warnings) < 100:
            self.warnings.append(str(message)[:2000])
        terminal = level in ("END", "FAILED", "CANCELLED")
        reserved = min(4096, _MAX_LOG // 4)
        limit = _MAX_LOG if terminal else _MAX_LOG - reserved
        if self.size + len(line) > limit and self.path is not None and not self.rotated:
            self.close()
            self.path.replace(self.path.with_suffix(".1.log"))
            self.size = 0
            self.rotated = True
        available = limit - self.size
        if len(line) > available:
            if not terminal or available <= 1:
                return
            line = line[:available - 1].decode("utf-8", errors="ignore").encode("utf-8") + b"\n"
        if self.path is None:
            self.pending.extend(line)
        elif self.keep_open:
            if self._stream is None:
                self._stream = self.path.open("ab", buffering=0)
            self._stream.write(line)
        else:
            with self.path.open("ab") as stream:
                stream.write(line)
        self.size += len(line)

    def close(self):
        """Close a retained append handle and allow the run to rotate or finish."""
        if self._stream is not None:
            self._stream.close()
            self._stream = None

    def fields(self):
        """Return the timing and log information for a history step."""
        return dict(
            started=self.started, finished=now(), duration_s=round(perf_counter() - self.clock, 6),
            run_id=self.id, log=self.relative, warnings=list(self.warnings),
        )





def workspace_document(store, database, *, full_paths=False, include_results=False):
    """Read database events and optionally expand published job manifests."""
    database_row = next(row for row in store.databases() if row["id"] == database)
    events = store.history(database)
    if not include_results:
        events = [event for event in events if event["action"] != "processing_result"]
    timeline = []
    for event, item in zip(events, workspace_steps(events)):
        timeline.append(item)
        if event["action"] != "processing_result":
            continue
        details = item["parameters"]
        for relative in details.get("outputs", {}).values():
            path = store._path(relative)
            if path.name != "job.json":
                continue
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(job, dict) or not isinstance(job.get("recipe"), dict):
                continue
            planned = {entry["id"]: entry for entry in job["recipe"].get("steps", [])}
            for result in job.get("steps", []):
                spec = planned.get(result.get("id"))
                if spec is None:
                    continue
                operation = spec["operation"]
                timeline.append(step(
                    "job", operation.replace("_", " "), "terraworkbench:survey_job",
                    parameters=spec.get("parameters", {}),
                    inputs=[{"name": name} for name in spec["channels"].values()],
                    outputs=[{"name": name} for name in result.get("details", {}).values() if isinstance(name, str)
                             and name.startswith("results/")],
                    started=result.get("started", job.get("created", event["created"])), finished=result.get("finished", event["created"]),
                    run_id=item.get("run_id") or job.get("id", ""), log=item.get("log", ""),
                ))
    database_metadata = json.loads(database_row["metadata"])
    archive = database_metadata.get("archive_provenance") or {}
    original = archive.get("source_path") or database_metadata.get("source_dataset")
    for item in timeline:
        if item["kind"] != "source":
            continue
        if original:
            input_entry = file_reference(original) if not archive.get("source_sha256") else {
                "name": original, "format": "gdb", "sha256": archive["source_sha256"],
            }
            item["inputs"] = [input_entry, *item["inputs"]] if item["inputs"] else [input_entry]
        for entry in item["inputs"]:
            entry.setdefault("rows", database_row["rows"])
            if not entry.get("sha256") and entry.get("name") != original:
                entry.update(file_reference(entry["name"]))
    return document({"name": database_row["name"], "kind": "database"}, timeline, full_paths=full_paths)


_JOB_SCOPE = ContextVar("survey_job_provenance", default=None)


@contextmanager
def job_scope(source, branch, item, full_paths):
    """Pass recipe lineage to product writers for the current job step."""
    token = _JOB_SCOPE.set((source, branch, item, full_paths))
    try:
        yield
    finally:
        _JOB_SCOPE.reset(token)


def job_raster_history(path, arrays, crs, cell_size, unit, *, include_step=True):
    """Build the product history for the current survey job grid."""
    scope = _JOB_SCOPE.get()
    if scope is None:
        return document(raster_product(path, arrays=arrays, crs=crs, cell_size=cell_size, unit=unit),
                        [step("grid", "Workspace grid", "terraworkbench:survey_job")])
    source, branch, item, full_paths = scope
    return document(raster_product(path, arrays=arrays, crs=crs, cell_size=cell_size, unit=unit),
                    [*branch, item] if include_step else branch, parents=[source], full_paths=full_paths)
