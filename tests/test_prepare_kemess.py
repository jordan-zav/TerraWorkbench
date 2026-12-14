import hashlib
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_kemess", ROOT / "scripts/prepare_kemess.py")
prepare_kemess = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_kemess)

HEADER = "line flight date fiducial x_nad83_9n y_nad83_9n mag_tmi\n"
INSIDE_X, INSIDE_Y = 630000.0, 6320000.0


def write_sources(folder):
    rows = {
        prepare_kemess.SOURCE_NAMES[0]: [
            f"10020 1 20170701 100.0 {INSIDE_X} {INSIDE_Y} 57000.1",
            f"10020 1 20170701 100.1 {INSIDE_X} {INSIDE_Y} 57000.2",  # odd tenth: dropped
            f"10020 1 20170701 100.2 {INSIDE_X + 10} {INSIDE_Y} 57000.3",
            f"10030 1 20170701 100.4 600000.0 {INSIDE_Y} 57000.4",  # outside: dropped
        ],
        prepare_kemess.SOURCE_NAMES[1]: [
            f"13500 2 20170702 200.0 {INSIDE_X} {INSIDE_Y + 5} 57001.0",
        ],
        prepare_kemess.SOURCE_NAMES[2]: [
            f"19010 3 20170703 300.0 {INSIDE_X} {INSIDE_Y - 5} 57002.0",
        ],
    }
    folder.mkdir()
    for name, lines in rows.items():
        (folder / name).write_text(HEADER + "\n".join(lines) + "\n", encoding="ascii")


def test_crop_writes_csv_and_metadata(tmp_path, monkeypatch, capsys):
    source = tmp_path / "ascii"
    write_sources(source)
    output = tmp_path / "out" / prepare_kemess.OUTPUT_NAME
    output.parent.mkdir()
    monkeypatch.setattr(sys, "argv", ["prepare_kemess.py", str(source), "-o", str(output)])
    prepare_kemess.main()

    rows = output.read_text(encoding="ascii").splitlines()
    assert rows[0] == "line,flight,date,fiducial,x_nad83_9n,y_nad83_9n,mag_tmi,date_iso,line_type"
    assert len(rows) == 5
    assert rows[-1].endswith(",2017-07-03,tie")
    assert rows[1].endswith(",2017-07-01,flight")

    metadata = output.with_name("Kemess_SearchIII_30km_5Hz.metadata.txt")
    text = metadata.read_text(encoding="utf-8")
    csv_sha = hashlib.sha256(output.read_bytes()).hexdigest()
    first_sha = hashlib.sha256((source / prepare_kemess.SOURCE_NAMES[0]).read_bytes()).hexdigest()
    assert f"sha256: {csv_sha}" in text
    assert f"bytes: {output.stat().st_size}" in text
    assert f"sha256: {first_sha}" in text
    assert "Samples: 4" in text
    assert "Flight lines: 2" in text
    assert "Tie lines: 1" in text
    assert "Acquisition dates: 2017-07-01 to 2017-07-03 (3 days)" in text
    assert "EPSG:26909" in text and "Geoscience BC Report 2018-02" in text
    assert "Wrote metadata to" in capsys.readouterr().out


def test_existing_metadata_is_not_overwritten(tmp_path, monkeypatch):
    source = tmp_path / "ascii"
    write_sources(source)
    output = tmp_path / prepare_kemess.OUTPUT_NAME
    metadata = output.with_name("Kemess_SearchIII_30km_5Hz.metadata.txt")
    metadata.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["prepare_kemess.py", str(source), "-o", str(output)])
    with pytest.raises(SystemExit):
        prepare_kemess.main()
    assert metadata.read_text(encoding="utf-8") == "keep"
    assert not output.exists()
