import json
import sqlite3
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from compat.survey_store import Formula, SurveyStore
from terraworkbench_core.survey_store import available_name


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("line,x,y,mag,base\n001,10,20,100,5\n002,11,21,110,6\n001,12,22,,7\n", encoding="utf-8")
    store = SurveyStore(tmp_path / "project", create=True)
    database = store.import_file(source)
    return store, database, source


def values(store, database, names, **kwargs):
    return pa.Table.from_batches(list(store.batches(database, names, **kwargs))).to_pydict()


def test_import_selection_filter_and_reopen(survey):
    store, database, source = survey
    assert store.databases()[0]["rows"] == 3
    assert values(store, database, ["line"], batch_size=1) == {"line": ["001", "002", "001"]}
    assert values(store, database, ["mag"], filters={"line": ["002"]}) == {"mag": ["110"]}
    reopened = SurveyStore(store.root)
    assert len(reopened.channels(database)) == 5
    assert source.read_text().startswith("line,x,y,mag,base")


def test_processing_result_is_reopened_with_relative_paths(survey):
    store, database, _ = survey
    output = store.root / "results" / "run" / "grid.tif"
    output.parent.mkdir()
    output.write_bytes(b"existing algorithm output")
    recipe = {"algorithm": "terraworkbench:grid_survey_points", "filters": {"line": ["001"]}}
    store.record_processing_result(database, recipe, {"OUTPUT": "results/run/grid.tif"})
    event = SurveyStore(store.root).history(database)[-1]
    assert event["action"] == "processing_result"
    assert json.loads(event["details"]) == {
        "recipe": recipe,
        "outputs": {"OUTPUT": "results/run/grid.tif"},
    }
    with pytest.raises(ValueError):
        store.record_processing_result(database, recipe, {"OUTPUT": "../input.csv"})
    assert SurveyStore(store.root).history(database)[-1] == event


def test_filtered_batches_keep_original_row_identity(survey):
    store, database, _ = survey
    versions = {row["name"]: row["version_id"] for row in store.channels(database)}
    scanned = []
    batches = list(store.batches(
        database, ["mag"], batch_size=1, filters={"line": ["001"]},
        row_key="source_row", expected_versions=versions, scanned=scanned.append,
    ))
    assert scanned == [1, 2, 3]
    assert pa.Table.from_batches(batches).to_pydict() == {
        "mag": ["100", None], "source_row": [0, 2],
    }
    versions["mag"] = "stale"
    with pytest.raises(ValueError, match="versions changed"):
        list(store.batches(database, ["mag"], expected_versions=versions))


def test_versioned_formula_and_nulls(survey):
    store, database, _ = survey
    result = store.derive(database, "corrected", 'c("mag") - c("base")', unit="nT")
    assert result["invalid_rows"] == 1
    assert values(store, database, ["corrected"]) == {"corrected": [95., 104., None]}
    first = next(c for c in store.channels(database) if c["name"] == "corrected")
    result = store.derive(database, "corrected", 'c("mag") * 2', unit="nT")
    assert result["version"] == 2 and (store.root / first["path"]).exists()
    assert pq.read_table(store.root / first["path"])["value"].to_pylist() == [95., 104., None]
    assert len(store.history(database)) == 3
    with pytest.raises(ValueError, match="immutable"):
        store.derive(database, "mag", 'c("mag") + 1')


def test_rename_duplicate_and_export(survey, tmp_path):
    store, database, _ = survey
    store.duplicate_channel(database, "line", "line_copy")
    store.rename_channel(database, "mag", "field", "nT")
    assert values(store, database, ["line_copy", "field"])["line_copy"] == ["001", "002", "001"]
    output = tmp_path / "selected.csv"
    assert store.export_csv(database, ["x", "field"], output, filters={"line": ["001"]}) == 2
    assert '"x","field"' in output.read_text()
    with pytest.raises(FileExistsError):
        store.export_csv(database, ["x"], output)


def test_parquet_block_alignment(survey, tmp_path):
    store, _, _ = survey
    source = tmp_path / "large.parquet"
    pq.write_table(pa.table({"x": np.arange(150003), "line": np.arange(150003) % 3}), source, row_group_size=173)
    database = store.import_file(source)
    store.derive(database, "twice", 'c("x") * 2')
    batches = list(store.batches(database, ["x", "twice"], batch_size=10001))
    assert max(map(len, batches)) <= 10001
    assert sum(map(len, batches)) == 150003
    for batch in batches:
        np.testing.assert_array_equal(batch.column(1), np.asarray(batch.column(0))*2)


def test_cancel_and_conflicts_leave_original_untouched(survey, tmp_path):
    store, database, source = survey
    before = list((store.root / "databases").rglob("*.parquet"))
    with pytest.raises(InterruptedError):
        store.derive(database, "canceled", 'c("mag") + 1', canceled=lambda: True)
    with pytest.raises(InterruptedError):
        store.import_file(source, "cancel", canceled=lambda: True)
    with pytest.raises(ValueError, match="database name is already in use"):
        store.import_file(source)
    assert list((store.root / "databases").rglob("*.parquet")) == before
    assert not list(store.root.rglob("*.partial"))
    with pytest.raises(ValueError):
        SurveyStore(tmp_path, create=True)


def test_archived_names_reserved_for_import_rename_and_duplicate(survey):
    store, database, source = survey
    second = store.import_file(source, "input_2")
    store.archive(database)
    used = {row["name"] for row in store.databases(include_archived=True)}
    assert available_name("input", used) == "input_3"
    for operation in (
        lambda: store.import_file(source),
        lambda: store.rename_database(second, "input"),
        lambda: store.duplicate_database(second, "input"),
    ):
        with pytest.raises(ValueError, match="including archived entries"):
            operation()
    store.archive(second, "base")
    for operation in (store.rename_channel, store.duplicate_channel):
        with pytest.raises(ValueError, match="channel name is already in use"):
            operation(second, "mag", "base")


def test_delete_archived_channel_preserves_shared_data_and_lineage(survey):
    store, database, _ = survey
    store.derive(database, "adjusted", 'c("mag") - c("base")')
    store.derive(database, "child", 'c("adjusted") * 2')
    paths = {row["name"]: store.root / row["path"] for row in store.channels(database)}
    with pytest.raises(ValueError, match="Archive the channel"):
        store.delete_archived_channel(database, "mag")
    store.archive(database, "mag")
    store.delete_archived_channel(database, "mag")
    assert paths["mag"].is_file()
    assert "mag" not in {row["name"] for row in store.channels(database, include_archived=True)}
    store.archive(database, "adjusted")
    store.delete_archived_channel(database, "adjusted")
    assert not paths["adjusted"].exists()
    assert values(store, database, ["child"])["child"] == [190., 208., None]
    pipeline = store.channel_pipeline(database, "child")
    assert {row["name"] for row in pipeline["nodes"].values() if row.get("deleted")} == {"mag", "adjusted"}


def test_delete_archived_database_preserves_shared_versions_and_source(survey):
    store, database, source = survey
    path = store.root / store.channels(database)[0]["path"]
    duplicate = store.duplicate_database(database, "copy")
    relative_map = f"results/survey_{database}_123456789a.gpkg"
    linked_map = store.root / relative_map
    linked_map.write_bytes(b"map shared through a processing record")
    store.record_processing_result(database, {"algorithm": "map"}, {"OUTPUT": relative_map})
    store.record_processing_result(duplicate, {"algorithm": "map"}, {"OUTPUT": relative_map})
    own_map = store.root / f"results/survey_{database}_23456789ab.gpkg"
    own_map.write_bytes(b"map exclusive to the original database")
    with pytest.raises(ValueError, match="Archive the database"):
        store.delete_archived_database(database)
    with sqlite3.connect(store.catalogue) as db:
        db.execute("CREATE TABLE gdb_lines(database_id TEXT)")
        db.executemany("INSERT INTO gdb_lines VALUES(?)", [(database,), (duplicate,)])
    store.archive(database)
    store.delete_archived_database(database)
    assert store.history(database) == store.channels(database, include_archived=True) == []
    with sqlite3.connect(store.catalogue) as db:
        assert db.execute("SELECT database_id FROM gdb_lines").fetchall() == [(duplicate,)]
    assert path.exists() and source.exists()
    assert linked_map.exists() and not own_map.exists()
    assert values(store, duplicate, ["mag"])["mag"] == ["100", "110", None]
    store.archive(duplicate)
    store.delete_archived_database(duplicate)
    assert not path.exists() and not linked_map.exists() and source.exists()


def test_delete_rolls_back_catalogue_and_previously_removed_files(survey, monkeypatch):
    store, database, _ = survey
    store.derive(database, "new", 'c("mag") - c("base")')
    output = store.root / "results" / "grid.tif"
    output.write_bytes(b"registered result")
    store.record_processing_result(database, {"algorithm": "grid"}, {"OUTPUT": "results/grid.tif"})
    paths = list((store.root / "databases").rglob("*.parquet")) + [output]
    before = {path: path.read_bytes() for path in paths}
    store.archive(database)
    history = store.history(database)
    unlink = Path.unlink

    def fail_last_file(path, *args, **kwargs):
        if path == output:
            raise PermissionError("locked on disk")
        return unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_last_file)
        with pytest.raises(PermissionError, match="locked on disk"):
            store.delete_archived_database(database)
    assert {path: path.read_bytes() for path in paths} == before
    assert store.history(database) == history
    assert store.databases() == []
    assert store.databases(include_archived=True)[0]["id"] == database
    store.delete_archived_database(database)
    assert not any(path.exists() for path in paths)


@pytest.mark.parametrize("expression", ["__import__('os')", "c('x').sum()", "[x for x in c('x')]", "c('x') ** 100", "1+2"])
def test_formula_is_not_python_execution(expression):
    with pytest.raises(ValueError):
        Formula(expression)


def test_invalid_math_becomes_null(survey):
    store, database, _ = survey
    result = store.derive(database, "invalid", 'sqrt(c("mag") * 0 - 1)')
    assert result["invalid_rows"] == 3
    assert values(store, database, ["invalid"]) == {"invalid": [None, None, None]}
    provenance = json.loads(next(c for c in store.channels(database) if c["name"] == "invalid")["provenance"])
    assert provenance["inputs"]["mag"]


def test_append_file_preserves_versions_and_fills_missing_channels(survey, tmp_path):
    from terraworkbench_core.api import SurveyStore as PublicStore

    store, database, _ = survey
    before = store.channels(database)
    original = store.root / before[0]["path"]
    contents = original.read_bytes()
    source = tmp_path / "next.csv"
    source.write_text("x,line,y\n13,003,24\n14,004,25\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Missing"):
        PublicStore(store.root).append_file(database, source)
    result = PublicStore(store.root).append_file(database, source, allow_missing_channels=True)
    assert original.read_bytes() == contents
    assert result["rows_before"] == 3 and result["rows_added"] == 2
    assert result["previous_versions"] == {c["name"]: c["version_id"] for c in before}
    after = store.channels(database)
    assert result["new_versions"] == {c["name"]: c["version_id"] for c in after}
    assert all(c["number"] == 2 for c in after)
    assert values(store, database, ["line", "mag"]) == {
        "line": ["001", "002", "001", "003", "004"],
        "mag": ["100", "110", None, None, None],
    }
    assert store.databases()[0]["rows"] == 5
    assert [e["action"] for e in store.history(database)] == ["import", "append_file"]


def test_append_parquet_validation_cancellation_and_atomicity(tmp_path, monkeypatch):
    from terraworkbench_core.api import ColumnSpec, TextImportOptions

    store = SurveyStore(tmp_path / "project", create=True)
    csv_source = tmp_path / "origin.csv"
    csv_source.write_text("line,Z\n1,10.5\n", encoding="utf-8")
    database = store.import_file(csv_source, text_options=TextImportOptions(columns=[
        ColumnSpec("line", "integer"), ColumnSpec("Z", "float", unit="m"),
    ]))
    prior = store.channels(database)
    folder = store.root / "databases" / database
    files = set(folder.iterdir())
    source = tmp_path / "second.parquet"

    def write(z, unit):
        table = pa.table({"Z": pa.array(z), "line": pa.array([2], type=pa.int32())})
        pq.write_table(table.cast(pa.schema([
            pa.field("Z", table["Z"].type, metadata={b"unit": unit}), table.schema.field("line"),
        ])), source)

    write(["20"], b"m")
    with pytest.raises(ValueError, match="Incompatible type"):
        store.append_file(database, source)
    write([20.0], b"ft")
    with pytest.raises(ValueError, match="Incompatible unit"):
        store.append_file(database, source)
    write([20.0], b"m")
    seen = []
    with pytest.raises(InterruptedError):
        store.append_file(database, source, canceled=lambda: bool(seen), progress=seen.append)
    assert seen == [1]

    def fail(*args):
        raise RuntimeError("simulated write failure")

    with monkeypatch.context() as patch:
        patch.setattr(store, "_event", fail)
        with pytest.raises(RuntimeError, match="simulated"):
            store.append_file(database, source)
    assert store.channels(database) == prior
    assert store.databases()[0]["rows"] == 1
    assert set(folder.iterdir()) == files
    assert [e["action"] for e in store.history(database)] == ["import"]
    store.append_file(database, source)
    assert values(store, database, ["line", "Z"]) == {"line": [1, 2], "Z": [10.5, 20.0]}
    store.archive(database)
    with pytest.raises(ValueError, match="active"):
        store.append_file(database, source)


def test_append_invalidates_concurrent_row_aligned_calculation(survey, tmp_path):
    store, database, _ = survey
    source = tmp_path / "next.csv"
    source.write_text("line,x,y,mag,base\n003,13,24,130,7\n", encoding="utf-8")

    def progress(rows):
        assert rows == 3
        store.append_file(database, source)

    with pytest.raises(ValueError, match="row count changed"):
        store.derive(database, "corrected", "c('mag') - c('base')", progress=progress)
    assert store.databases()[0]["rows"] == 4
    assert "corrected" not in {c["name"] for c in store.channels(database)}
    assert values(store, database, ["mag"]) == {"mag": ["100", "110", None, "130"]}



def test_append_detects_competing_append_before_publication(survey, tmp_path):
    store, database, _ = survey
    source = tmp_path / "outer.csv"
    competing = tmp_path / "inner.csv"
    header = "line,x,y,mag,base\n"
    source.write_text(header + "003,13,24,130,7\n", encoding="utf-8")
    competing.write_text(header + "004,14,25,140,6\n", encoding="utf-8")

    def progress(rows):
        assert rows == 1
        SurveyStore(store.root).append_file(database, competing)

    with pytest.raises(ValueError, match="destination changed"):
        store.append_file(database, source, progress=progress)
    assert store.databases()[0]["rows"] == 4
    assert [e["action"] for e in store.history(database)] == ["import", "append_file"]
    assert values(store, database, ["line"]) == {"line": ["001", "002", "001", "004"]}
    assert not list((store.root / "databases" / database).glob("*.partial"))
