import json
import sys
from types import ModuleType

import pytest

from qgis_plugin.grid_drop import (
    SequentialDropQueue,
    create_drop_handler,
    find_existing_open_archive,
    is_geosoft_gdb,
    is_geosoft_grd,
    is_geosoft_gxf,
    is_geosoft_survey_xyz,
    is_inversion_manifest,
    is_open_archive,
)


def test_geosoft_grd_is_claimed_and_other_grids_are_left_to_qgis(tmp_path):
    geosoft = tmp_path / "magnetics.GRD"
    geosoft.write_bytes(b"\x04\x00\x00\x00" + bytes(508))
    surfer = tmp_path / "surfer.grd"
    surfer.write_bytes(b"DSBB" + bytes(60))
    esri = tmp_path / "esri.grd"
    esri.write_text("ncols 2\nnrows 2\n")
    tiff = tmp_path / "grid.tif"
    tiff.write_bytes(b"II*\x00")
    empty = tmp_path / "empty.grd"
    empty.write_bytes(b"")

    esri_bom = tmp_path / "esri_bom.grd"
    esri_bom.write_text("  Ncols 2\nnrows 2\n", encoding="utf-8-sig")

    assert is_geosoft_grd(geosoft)
    assert not is_geosoft_grd(esri_bom)
    assert not is_geosoft_grd(surfer)
    assert not is_geosoft_grd(esri)
    assert not is_geosoft_grd(tiff)
    assert not is_geosoft_grd(empty)
    assert not is_geosoft_grd(tmp_path / "missing.grd")


@pytest.mark.parametrize("header", [b"CDF\x01", b"CDF\x02", b"CDF\x05", b"\x89HDF\r\n\x1a\n"])
def test_netcdf_grd_is_left_to_native_raster_reader(tmp_path, header):
    grid = tmp_path / "relief.grd"
    grid.write_bytes(header + bytes(504))
    assert not is_geosoft_grd(grid)


def test_geosoft_gdb_is_claimed_and_esri_or_other_gdb_are_left_to_qgis(tmp_path):
    geosoft_lower = tmp_path / "survey.gdb"
    geosoft_lower.write_bytes(b"!CBD" + bytes(60))
    geosoft_upper = tmp_path / "SURVEY.GDB"
    geosoft_upper.write_bytes(b"!CBD" + bytes(16))

    esri_dir = tmp_path / "esri_filegdb.gdb"
    esri_dir.mkdir()
    (esri_dir / "gdb").write_bytes(b"!CBD")

    other_gdb = tmp_path / "other.gdb"
    other_gdb.write_bytes(b"SQLi" + bytes(60))
    empty_gdb = tmp_path / "empty.gdb"
    empty_gdb.write_bytes(b"")
    non_gdb = tmp_path / "not_gdb.bin"
    non_gdb.write_bytes(b"!CBD" + bytes(16))

    assert is_geosoft_gdb(geosoft_lower)
    assert is_geosoft_gdb(geosoft_upper)
    assert not is_geosoft_gdb(esri_dir)
    assert not is_geosoft_gdb(other_gdb)
    assert not is_geosoft_gdb(empty_gdb)
    assert not is_geosoft_gdb(non_gdb)
    assert not is_geosoft_gdb(tmp_path / "missing.gdb")


@pytest.fixture
def fake_qgis_drop_handler(monkeypatch):
    class FakeDropHandler:
        pass

    qgis_gui = ModuleType("qgis.gui")
    qgis_gui.QgsCustomDropHandler = FakeDropHandler
    if "qgis" not in sys.modules:
        qgis_pkg = ModuleType("qgis")
        qgis_pkg.gui = qgis_gui
        monkeypatch.setitem(sys.modules, "qgis", qgis_pkg)
    monkeypatch.setitem(sys.modules, "qgis.gui", qgis_gui)

def test_drop_handler_dispatches_grd_and_gdb_without_claiming_esri_gdb(tmp_path, fake_qgis_drop_handler):
    geosoft_grd = tmp_path / "mag.grd"
    geosoft_grd.write_bytes(b"\x04\x00\x00\x00" + bytes(60))
    surfer_grd = tmp_path / "surfer.grd"
    surfer_grd.write_bytes(b"DSBB" + bytes(60))
    geosoft_gdb = tmp_path / "line_data.gdb"
    geosoft_gdb.write_bytes(b"!CBD" + bytes(60))
    esri_dir = tmp_path / "esri.gdb"
    esri_dir.mkdir()
    other_gdb = tmp_path / "other.gdb"
    other_gdb.write_bytes(b"MsRcf" + bytes(60))

    grd_calls = []
    gdb_calls = []
    handler = create_drop_handler(grd_calls.append, import_gdb=gdb_calls.append)

    assert handler.handleFileDrop(str(geosoft_grd)) is True
    assert handler.handleFileDrop(str(geosoft_gdb)) is True
    assert handler.handleFileDrop(str(esri_dir)) is False
    assert handler.handleFileDrop(str(surfer_grd)) is False
    assert handler.handleFileDrop(str(other_gdb)) is False
    assert grd_calls == [str(geosoft_grd)]
    assert gdb_calls == [str(geosoft_gdb)]

    grd_only_calls = []
    grd_only_handler = create_drop_handler(grd_only_calls.append)
    assert grd_only_handler.handleFileDrop(str(geosoft_gdb)) is False
    assert grd_only_handler.handleFileDrop(str(geosoft_grd)) is True
    assert grd_only_calls == [str(geosoft_grd)]


def write_open_archive(folder, *, verified=True):
    (folder / "databases").mkdir(parents=True)
    (folder / "databases/samples.parquet").touch()
    (folder / "catalog.sqlite").touch()
    (folder / "verification.json").write_text(json.dumps({
        "verified": verified, "status": "verified" if verified else "incomplete",
    }), encoding="utf-8")
    manifest = folder / "archive.json"
    manifest.write_text(json.dumps({
        "format": "TerraWorkbench GDB open archive", "schema_version": 1,
        "database_id": "sample", "parquet_sha256": "f" * 64,
    }), encoding="utf-8")
    return manifest


def test_open_archive_requires_verified_layout_and_leaves_esri_gdb_alone(tmp_path):
    manifest = write_open_archive(tmp_path / "survey.twarchive")
    plain_folder = write_open_archive(tmp_path / "renamed")
    esri = write_open_archive(tmp_path / "esri.GDB")
    unverified = write_open_archive(tmp_path / "partial.twarchive", verified=False)
    invalid = tmp_path / "bad.twarchive"
    invalid.mkdir()
    (invalid / "archive.json").write_text("{invalid", encoding="utf-8")

    for valid in (manifest, plain_folder):
        assert is_open_archive(valid)
        assert is_open_archive(valid.parent)
    for rejected in (esri, esri.parent, unverified, invalid, tmp_path / "missing.twarchive"):
        assert not is_open_archive(rejected)


def test_find_existing_open_archive_checks_sibling_then_extra_directories(tmp_path):
    source = tmp_path / "source" / "survey.gdb"
    extra = write_open_archive(tmp_path / "extra" / "survey.twarchive")
    assert find_existing_open_archive(source) is None
    assert find_existing_open_archive(str(source), (tmp_path / "missing", str(extra.parent.parent))) == extra
    sibling = write_open_archive(source.parent / "survey.twarchive")
    assert find_existing_open_archive(source, (extra.parent.parent,)) == sibling
    source.mkdir()
    assert find_existing_open_archive(source, (extra.parent.parent,)) is None


@pytest.mark.parametrize(("name", "content", "expected"), [
    ("survey.GXF", "  #TITLE Survey\n#POINTS 2\n", True),
    ("survey.gxf", "\ufeff \n#GRID\n", True),
    ("survey.gxf", "#POINTS 2\n", True),
    ("survey.gxf", "#TITLES unrelated\n", False),
    ("survey.txt", "#TITLE Survey\n", False),
])
def test_gxf_header(tmp_path, name, content, expected):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    assert is_geosoft_gxf(path) is expected
    assert not is_geosoft_gxf(tmp_path / "missing.gxf")


@pytest.mark.parametrize(("name", "content", "expected"), [
    ("survey.XYZ", "\ufeff/ X Y MAG\n  LINE 0100\n1 2 3\n", True),
    ("survey.xyz", "Line L100\n", True),
    ("survey.xyz", "TIE 900\n", True),
    ("survey.xyz", "/ X Y MAG\nTieLine NORTH\n1 2 3\n", True),
    ("survey.xyz", "0 0 4\n1 0 7\n", False),
    ("survey.xyz", "Line chart\n", False),
    ("survey.xyz", "Line numbers can appear in prose\n", False),
    ("survey.xyz", "x y line\n1 2 3\n", False),
    ("survey.txt", "LINE 0100\n", False),
])
def test_geosoft_sectioned_xyz(tmp_path, name, content, expected):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    assert is_geosoft_survey_xyz(path) is expected


@pytest.mark.parametrize(("content", "expected"), [
    ('{"kind":"gravity","crs":"EPSG:32718"}', True),
    ('{"inversion":"mvi"}', True),
    ('{"kind":"joint","schema":"terraworkbench-inversion-viewer-1"}', True),
    ('{"kind":"joint","schema":"other"}', False),
    ('{"kind":"gravity","crs":32718}', False),
    ('{"kind":"unrelated"}', False),
    ("{}", False),
    ("[]", False),
    ("{invalid", False),
])
def test_inversion_manifest(tmp_path, content, expected):
    path = tmp_path / "viewer_manifest.json"
    path.write_text(content, encoding="utf-8-sig")
    assert is_inversion_manifest(path) is expected
    assert not is_inversion_manifest(tmp_path / "run.json")


def test_drop_handler_routes_optional_formats(tmp_path, fake_qgis_drop_handler):
    archive = write_open_archive(tmp_path / "survey.twarchive")
    xyz = tmp_path / "survey.xyz"
    xyz.write_text("Line 100\n", encoding="utf-8")
    manifest = tmp_path / "viewer_manifest.json"
    manifest.write_text('{"kind":"gravity"}', encoding="utf-8")
    gxf = tmp_path / "survey.gxf"
    gxf.write_text("#TITLE Survey\n", encoding="utf-8")
    grd_calls, archive_calls, xyz_calls, inversion_calls = [], [], [], []
    handler = create_drop_handler(
        grd_calls.append, import_archive=archive_calls.append, import_survey_xyz=xyz_calls.append,
        open_inversion=inversion_calls.append,
    )
    for path in (archive, archive.parent, xyz, manifest, gxf):
        assert handler.handleFileDrop(str(path))
    assert archive_calls == [str(archive), str(archive.parent)]
    assert xyz_calls == [str(xyz)]
    assert inversion_calls == [str(manifest)]
    assert grd_calls == [str(gxf)]

    legacy = create_drop_handler(grd_calls.append)
    assert not any(legacy.handleFileDrop(str(path)) for path in (archive, xyz, manifest))


def test_drop_queue_defers_and_preserves_order_through_async_imports():
    pending, calls = [], []
    busy = False
    queue = SequentialDropQueue(pending.append, lambda: busy)

    def import_gdb(path):
        nonlocal busy
        calls.append(path)
        queue.enqueue(calls.append, "another.grd")
        assert not pending  # A modal callback can run a nested event loop.
        busy = True

    queue.enqueue(import_gdb, "survey.gdb")
    queue.enqueue(calls.append, "survey.twarchive")
    queue.enqueue(calls.append, "grid.grd")
    assert not calls
    assert len(pending) == 1
    pending.pop(0)()
    assert not pending
    queue.resume()
    assert not pending

    busy = False
    queue.resume()
    while pending:
        pending.pop(0)()
    assert calls == ["survey.gdb", "survey.twarchive", "grid.grd", "another.grd"]


def test_drop_queue_pause_failure_and_unload():
    pending, calls = [], []
    busy = True
    queue = SequentialDropQueue(pending.append, lambda: busy)

    def fail(_path):
        raise OSError("cannot open")

    queue.enqueue(fail, "first")
    queue.enqueue(calls.append, "second")
    assert not pending
    busy = False
    queue.resume()
    busy = True
    pending.pop(0)()
    assert not pending
    busy = False
    queue.resume()
    with pytest.raises(OSError, match="cannot open"):
        pending.pop(0)()
    pending.pop(0)()
    queue.enqueue(calls.append, "unloaded")
    queue.close()
    queue.enqueue(calls.append, "ignored")
    pending.pop(0)()
    assert calls == ["second"]
