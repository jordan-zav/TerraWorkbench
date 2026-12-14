"""Offline regression for the Carson public-source preparation."""
import csv
from datetime import date
import hashlib
import json
from zipfile import ZipFile

from scripts import prepare_carson_sink as carson


def test_prepare_preserves_reference_datum_and_station_keys(tmp_path, monkeypatch):
    source = tmp_path / "daily"
    source.mkdir()
    archive = tmp_path / "survey.zip"
    published = []
    with ZipFile(archive, "w") as survey:
        for day in range(1, 20):
            stem = f"CG5_CK_{day:02}May2013"
            survey.writestr(carson.DAILY + f"CK_{day:02}May2013.gdb", b"fixture")
            fractional_year = 2013 + (date(2013, 5, day) - date(2013, 1, 1)).days / 365
            with (source / f"{stem}.csv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(carson.GX_FIELDS)
                writer.writerow([2490, 1, fractional_year, 8, 351000, 4380000, 1200, 1176,
                                 0.1, 0.01, 3456, -0.02, 0.03])
                if day == 1:
                    writer.writerow([9, 0, fractional_year, 7, "", "", "", "", 0.2, 0.03, 3500, 0, 0])
                    writer.writerow([9002, 0, fractional_year, 7, "", "", "", "", 0.2, 0.03, 3500, 0, 0])
            published.append(f"2490,{stem},2013/05/{day:02},08:00:00,979730,-25,-160,-158.5,1.5,*")
        header = ",".join(("/Station", "Source", "Date", "Time", *carson.PUBLISHED))
        survey.writestr(carson.PRINCIPAL, "/\n" * 5 + header + "\n" + "\n".join(published))
    monkeypatch.setattr(carson, "ARCHIVE_SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())

    destination = tmp_path / "result"
    summary = carson.prepare(archive, destination, gx_csv=source)
    assert (summary["raw_occupations"], summary["occupations"], summary["stations"]) == (21, 20, 2)
    assert summary["circuits"] == summary["matched_published_occupations"] == 19
    assert summary["omitted_by_station"] == {"9002": 1}
    with (destination / carson.OCCUPATIONS).open(encoding="utf-8", newline="") as stream:
        field, base, *_ = csv.DictReader(stream)
    assert float(field["meter_at_mark_mgal"]) == 3456 + 0.3086 * 0.1
    assert (field["ground_m"], field["ellipsoid_m"]) == ("1200.0", "1176.0")
    assert (field["time_s"], field["utc"]) == ("54000", "2013-05-01T15:00:00+00:00")
    assert float(field["published_tide_down_mgal"]) == -0.03
    assert base["grid_x"] == base["grid_y"] == ""
    with (destination / carson.REFERENCE).open(encoding="utf-8", newline="") as stream:
        match, = csv.DictReader(stream)
    assert (match["station_id"], match["occupation_count"], match["published_cba_mgal"]) == ("2490", "19", "-158.5")
    assert match["published_curv_density1_mgal"] == ""
    manifest = destination / "CarsonSink_CG5.summary.json"
    assert json.loads(manifest.read_text(encoding="utf-8")) == summary
    assert carson.prepare(archive, tmp_path / "repeat", gx_csv=source) == summary



def test_dem_crop_preserves_cell_heights_and_checks_vertical_reference(tmp_path):
    import numpy as np
    import pytest

    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    source = tmp_path / "source.tif"
    profile = dict(driver="GTiff", count=1, width=4, height=4, dtype="float32",
                   crs=carson.CRS, transform=from_origin(300000, 4400000, 400, 400))
    cells = np.arange(16, dtype="float32").reshape(4, 4)
    with rasterio.open(source, "w", **profile) as raster:
        raster.write(cells, 1)
        raster.update_tags(VERTICAL_REFERENCE="NAVD88")
    target = tmp_path / "crop.tif"
    summary = carson.prepare_dem(source, target, (300400, 4398800, 301200, 4399600))
    assert (summary["width"], summary["height"], summary["cell_m"]) == (2, 2, 400)
    with rasterio.open(target) as raster:
        np.testing.assert_array_equal(raster.read(1), cells[1:3, 1:3])
        assert raster.crs.to_epsg() == 26911 and raster.units == ("m",)
    with rasterio.open(source, "r+") as raster:
        raster.update_tags(VERTICAL_REFERENCE="ellipsoid")
    refused = tmp_path / "refused.tif"
    with pytest.raises(ValueError, match="NAVD88"):
        carson.prepare_dem(source, refused, None)
    assert not refused.exists()
