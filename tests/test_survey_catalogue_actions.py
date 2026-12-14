"""Catalogue management keeps immutable files and independent histories."""
import hashlib
import json

import pyarrow as pa
import pytest

from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_map import survey_map_channels


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("line,x,y,mag\nL1,10,20,100\nT2,11,21,110\n")
    store = SurveyStore(tmp_path / "project", create=True)
    database = store.import_file(source)
    store.configure_geometry(database, "x", "y", "EPSG:4326", line="line")
    return store, database, source


def fingerprints(store):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in store.root.rglob("*.parquet")}


def test_database_rename_duplicate_and_independent_versions(survey):
    store, database, source = survey
    before = fingerprints(store)
    original = source.read_bytes()
    store.derive(database, "double", 'c("mag") * 2')
    store.derive(database, "double", 'c("mag") * 3')
    store.rename_database(database, "Renamed")
    duplicate = store.duplicate_database(database, "Independent")
    assert survey_map_channels(store, duplicate)[0].x == "x"
    assert survey_map_channels(store, duplicate)[0].line == "line"
    store.derive(duplicate, "double", 'c("mag") * 4')
    assert next(c for c in store.channels(database) if c["name"] == "double")["number"] == 2
    assert next(c for c in store.channels(duplicate) if c["name"] == "double")["number"] == 3
    assert all(fingerprints(store)[p] == digest for p, digest in before.items())
    assert source.read_bytes() == original
    assert store.history(duplicate)[0]["action"] == "duplicate_database"
    with pytest.raises(ValueError, match="database name is already in use"):
        store.duplicate_database(database, "Renamed")
    assert len(store.databases()) == 2


def test_database_delete_restore_is_persistent_and_lossless(survey):
    store, database, _ = survey
    before = fingerprints(store)
    store.archive(database)
    reopened = SurveyStore(store.root)
    assert not reopened.databases()
    assert reopened.databases(include_archived=True)[0]["id"] == database
    reopened.archive(database, archived=False)
    assert reopened.databases()[0]["id"] == database
    assert fingerprints(store) == before
    assert [e["action"] for e in reopened.history(database)][-2:] == ["archive", "restore"]


def test_channel_delete_restore_protects_geometry_and_keeps_values(survey):
    store, database, _ = survey
    before = fingerprints(store)
    store.archive(database, "mag")
    assert "mag" not in [c["name"] for c in store.channels(database)]
    assert "mag" not in [c["name"] for c in store._sheet_channels(database)]
    assert "mag" in [c["name"] for c in store.channels(database, include_archived=True)]
    with pytest.raises(ValueError, match="assigned role"):
        store.archive(database, "x")
    store.archive(database, "mag", archived=False)
    assert pa.Table.from_batches(list(store.batches(database, ["mag"]))).to_pydict() == {"mag": ["100", "110"]}
    assert fingerprints(store) == before


def test_line_type_preserves_source_and_records_previous_value(survey):
    store, database, source = survey
    before = fingerprints(store)
    store.set_line_type(database, "L1", "tie")
    store.set_line_type(database, "L1", "traverse")
    metadata = json.loads(store.databases()[0]["metadata"])
    assert metadata["line_metadata"]["L1"]["kind"] == "traverse"
    assert json.loads(store.history(database)[-1]["details"])["before"]["kind"] == "tie"
    assert fingerprints(store) == before
    assert source.read_text().startswith("line,x,y,mag")
    with pytest.raises(ValueError):
        store.set_line_type(database, "L1", "invented")
