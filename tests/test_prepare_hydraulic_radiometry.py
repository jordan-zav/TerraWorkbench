"""Check Hydraulic CSV projection, sparse samples and reproducibility."""

import csv

from scripts.prepare_hydraulic_radiometry import FIELDS, WINDOWS, prepare, sha256


def test_hydraulic_csv_preserves_source_rows_and_real_zero(tmp_path):
    source = tmp_path / "source.csv"
    with source.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, ("LINE", *reversed(FIELDS)))
        writer.writeheader()
        writer.writerows([
            {"LINE": "L70040", "EASTING": "567000", "R_POT": "NaN", "F_POT": "-1e32"},
            {"LINE": "L70040", **dict.fromkeys(WINDOWS, "0"), "R_LIVE": "999", "F_RUT": "0"},
            {"LINE": "T79010", **dict.fromkeys(WINDOWS, "4"), "R_LIVE": "998", "F_RUT": "*"},
        ])
    output = tmp_path / "full.csv"
    result = prepare(source, output)
    assert result["source_rows"] == result["output_rows"] == 3
    assert result["gamma_rows"] == 2
    assert result["traverse_gamma_rows"] == result["tie_gamma_rows"] == result["l70040_gamma_rows"] == 1
    assert result["source_sha256"] == sha256(source)
    assert result["output_sha256"] == prepare(source, tmp_path / "copy.csv")["output_sha256"]
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["EASTING"] == "567000"
    assert rows[0]["R_POT"] == rows[0]["F_POT"] == ""
    assert rows[1]["R_POT"] == rows[1]["F_RUT"] == "0"
    assert rows[2]["line"] == "79010" and rows[2]["line_type"] == "tie"
    gamma = tmp_path / "gamma.csv"
    assert prepare(source, gamma, gamma_only=True)["output_rows"] == 2
    with gamma.open(newline="", encoding="utf-8") as stream:
        assert [row["source_row"] for row in csv.DictReader(stream)] == ["2", "3"]
