from qgis_plugin.grid_drop import is_geosoft_grd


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

    assert is_geosoft_grd(geosoft)
    assert not is_geosoft_grd(surfer)
    assert not is_geosoft_grd(esri)
    assert not is_geosoft_grd(tiff)
    assert not is_geosoft_grd(empty)
    assert not is_geosoft_grd(tmp_path / "missing.grd")
