"""Open dropped Geosoft binary grids as temporary GeoTIFF imports."""

from pathlib import Path

# Other .grd formats that QGIS/GDAL already open natively keep their own reader.
_OTHER_GRD_HEADERS = (b"DSAA", b"DSBB", b"DSRB", b"ncol", b"NCOL")


def is_geosoft_grd(path):
    """Return True for a .grd file that is not a Surfer or Esri ASCII grid."""
    path = Path(path)
    if path.suffix.casefold() != ".grd" or not path.is_file():
        return False
    try:
        with path.open("rb") as stream:
            head = stream.read(4)
    except OSError:
        return False
    return len(head) == 4 and head not in _OTHER_GRD_HEADERS


def create_drop_handler(import_temporary):
    """Build a QGIS drop handler; import_temporary(path) performs the import."""
    from qgis.gui import QgsCustomDropHandler

    class GeosoftGridDropHandler(QgsCustomDropHandler):
        def customUriProviderKey(self):
            return "terraworkbench_geosoft_grd"

        def handleFileDrop(self, file):
            if not is_geosoft_grd(file):
                return False
            import_temporary(file)
            return True

    return GeosoftGridDropHandler()
