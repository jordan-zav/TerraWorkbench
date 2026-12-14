"""Recognize local survey files without importing a graphical host."""

from collections import deque
import json
from pathlib import Path
import re

# Other .grd formats that QGIS/GDAL already open natively keep their own reader.
_NATIVE_GRID_HEADERS = (b"DSAA", b"DSBB", b"DSRB", b"CDF\x01", b"CDF\x02", b"CDF\x05",
                        b"\x89HDF\r\n\x1a\n")
GEOSOFT_GDB_SIGNATURE = b"!CBD"
INVERSION_MODEL_NAMES = ("inversion_model.npz", "joint_inversion_model.npz", "model.npz")


def is_geosoft_grd(path):
    """Recognize .grd candidates for Harmonica, excluding native raster formats."""
    path = Path(path)
    if path.suffix.casefold() != ".grd" or not path.is_file():
        return False
    try:
        with path.open("rb") as stream:
            head = stream.read(256)
    except OSError:
        return False
    prefix = head.removeprefix(b"\xef\xbb\xbf").lstrip()
    return len(head) >= 4 and not (
        head.startswith(_NATIVE_GRID_HEADERS) or prefix.lower().startswith(b"ncol")
    )


def is_geosoft_gdb(path):
    """Return True for a single-file Geosoft .gdb database (!CBD header)."""
    path = Path(path)
    if path.suffix.casefold() != ".gdb" or not path.is_file():
        return False
    try:
        with path.open("rb") as stream:
            head = stream.read(4)
    except OSError:
        return False
    return head == GEOSOFT_GDB_SIGNATURE


_GXF_HEADER = re.compile(r"^#(?:TITLE|GRID|POINTS)(?:\s|$)", re.I)
_XYZ_SECTION = re.compile(r"(?:LINE|TIE(?:_?LINE)?)\s+\S+", re.I)


def _text_header(path, suffix):
    path = Path(path)
    if path.suffix.casefold() != suffix or not path.is_file():
        return ""
    try:
        with path.open("rb") as stream:
            return stream.read(16384).decode("utf-8-sig", errors="replace").lstrip("\ufeff \t\r\n")
    except OSError:
        return ""


def is_geosoft_gxf(path):
    """Recognize the opening keyword of a text GXF grid."""
    return bool(_GXF_HEADER.match(_text_header(path, ".gxf")))


def is_geosoft_survey_xyz(path):
    """Recognize a Geosoft Line/Tie section near the start of an XYZ file."""
    has_column_header = False
    for line in _text_header(path, ".xyz").splitlines()[:40]:
        line = line.strip()
        if line.startswith("/") and not line.startswith("//") and len(line[1:].split()) >= 2:
            has_column_header = True
        if _XYZ_SECTION.fullmatch(line):
            identifier = line.split()[-1]
            if has_column_header or any(character.isdigit() for character in identifier):
                return True
    return False


def _json_object(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def is_open_archive(path):
    """Recognize the manifest and files of a verified TerraWorkbench archive."""
    path = Path(path)
    if path.is_dir():
        path = path / "archive.json"
    if path.name.casefold() != "archive.json" or path.parent.suffix.casefold() == ".gdb":
        return False
    manifest = _json_object(path)
    if (manifest.get("format") != "TerraWorkbench GDB open archive"
            or manifest.get("schema_version") != 1
            or not isinstance(manifest.get("database_id"), str)
            or not manifest["database_id"]
            or not re.fullmatch(r"[0-9a-f]{64}", str(manifest.get("parquet_sha256", "")))):
        return False
    report = _json_object(path.parent / "verification.json")
    return (report.get("verified") is True and report.get("status") == "verified"
            and (path.parent / "catalog.sqlite").is_file()
            and (path.parent / "databases/samples.parquet").is_file())


def is_inversion_manifest(path):
    """Recognize TerraWorkbench viewer metadata; the viewer validates model arrays."""
    path = Path(path)
    if path.name.casefold() != "viewer_manifest.json":
        return False
    manifest = _json_object(path)
    kind = manifest.get("kind", manifest.get("inversion"))
    return (kind in ("gravity", "susceptibility", "mvi", "joint")
            and manifest.get("schema", "terraworkbench-inversion-viewer-1") == "terraworkbench-inversion-viewer-1"
            and isinstance(manifest.get("crs", ""), str))


def find_existing_open_archive(gdb_path, extra_dirs=()):
    """Find the verified sibling archive, then look in the supplied directories."""
    gdb_path = Path(gdb_path)
    if gdb_path.suffix.casefold() != ".gdb" or gdb_path.is_dir():
        return None
    for directory in (gdb_path.parent, *extra_dirs):
        manifest = Path(directory) / (gdb_path.stem + ".twarchive") / "archive.json"
        if is_open_archive(manifest):
            return manifest
    return None


def style_imported_grid(layer, source):
    """Apply automatic styling without interrupting a successful import."""
    from .georamp import apply_inferred_ramp

    try:
        return apply_inferred_ramp(layer, source)
    except (ValueError, RuntimeError) as error:
        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(str(error), "TerraWorkbench", Qgis.MessageLevel.Warning)
        return None


def style_native_grids(layers):
    """Style grids loaded by QGIS's own GRD/GXF reader in the default renderer."""
    from qgis.core import QgsRasterLayer

    from .georamp import PRESET_PROPERTY

    for layer in layers:
        if not isinstance(layer, QgsRasterLayer) or not layer.isValid():
            continue
        source = layer.source().split("|", 1)[0]
        renderer = layer.renderer()
        if (Path(source).suffix.casefold() in {".grd", ".gxf"}
                and renderer is not None and renderer.type() == "singlebandgray"
                and not layer.customProperty(PRESET_PROPERTY, "")):
            style_imported_grid(layer, source)


class SequentialDropQueue:
    """Defer drops to the GUI event loop and serialize synchronous or async imports."""

    def __init__(self, schedule, busy):
        self._schedule = schedule
        self._busy = busy
        self._pending = deque()
        self._scheduled = self._running = self._closed = False

    def enqueue(self, callback, path):
        if not self._closed:
            self._pending.append((callback, path))
            self.resume()

    def resume(self):
        """Wake after the host signals that an asynchronous import has ended."""
        if self._pending and not self._scheduled and not self._running and not self._busy():
            self._scheduled = True
            self._schedule(self._dispatch)

    def _dispatch(self):
        self._scheduled = False
        if not self._pending or self._busy():
            return
        callback, path = self._pending.popleft()
        self._running = True
        try:
            callback(path)
        finally:
            self._running = False
            self.resume()

    def clear(self):
        self._pending.clear()

    def close(self):
        self._closed = True
        self.clear()


def create_drop_handler(
    import_temporary, import_gdb=None, *, import_archive=None, import_survey_xyz=None, open_inversion=None,
):
    """Build a QGIS drop handler and leave unrecognized files to the host."""
    from qgis.gui import QgsCustomDropHandler

    routes = (
        (is_geosoft_grd, import_temporary),
        (is_geosoft_gxf, import_temporary),
        (is_geosoft_gdb, import_gdb),
        (is_open_archive, import_archive),
        (is_geosoft_survey_xyz, import_survey_xyz),
        (is_inversion_manifest, open_inversion),
    )

    class GeosoftGridDropHandler(QgsCustomDropHandler):
        def customUriProviderKey(self):
            return "terraworkbench_geosoft_grd"

        def handleFileDrop(self, file):
            for matches, callback in routes:
                if callback is not None and matches(file):
                    callback(file)
                    return True
            return False

    return GeosoftGridDropHandler()
