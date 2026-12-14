import json

import pyarrow as pa
import pytest

from compat.survey_store import SurveyStore
from compat.text_import import (ColumnSpec, TextImportOptions, arrow_batches, inspect_text,
                         parsed_rows, preview, suggest_columns)


def test_sparse_initial_occupations_keep_navigation_header(tmp_path):
    source = tmp_path / "occupations.csv"
    source.write_text(
        "station_id,circuit_id,time_s,x,y,a,b,c,d,e,f,g\n"
        + "".join(f"{i},C1,{i},500000,4300000,,,,,,,\n" for i in range(7))
        + "".join(f"{i},C1,{i},500100,4300100,1,2,3,4,5,6,7\n" for i in range(7, 50)),
        encoding="utf-8",
    )
    options, _, _ = inspect_text(source)
    assert (options.header_row, options.data_row) == (1, 2)
    assert len(list(parsed_rows(source, options))) == 50


@pytest.mark.parametrize("separator", [",", ";", "\t", "|"])
def test_detect_metadata_header_roles_and_separator(tmp_path, separator):
    path = tmp_path / "survey.txt"
    path.write_text("Survey export\n# instrument A\n" + separator.join(["Line", "Sensor ID", "X [m]", "Y [m]", "Mag [nT]"]) + "\n" +
                    "\n".join(separator.join(row) for row in [
                        ["001", "02", "500000", "4000000", "3.5"],
                        ["002", "02", "500001", "4000001", "4.5"],
                        ["003", "02", "500002", "4000002", "5.5"]]), encoding="utf-8")
    options, warnings, _ = inspect_text(path)
    assert options.delimiter == separator and options.mode == "delimited"
    assert (options.header_row, options.data_row) == (3, 4)
    assert [c.role for c in options.columns] == ["line", "sensor", "x", "y", ""]
    assert [c.data_type for c in options.columns] == ["text", "text", "integer", "integer", "float"]
    assert options.columns[-1].unit == "nT" and warnings
    assert preview(path, options)[0][1] == ["001", "02", 500000, 4000000, 3.5]


def test_decimal_comma_encoding_nulls_and_store_metadata(tmp_path):
    path = tmp_path / "survey.csv"
    path.write_bytes("Línea;X;Y;Mag [nT]\n001;1,5;2,5;-99,9\n002;2,5;3,5;4,5\n".encode("cp1252"))
    options, _, _ = inspect_text(path)
    assert options.encoding == "cp1252" and options.decimal == ","
    options.null_values = ("", "-99,9")
    store = SurveyStore(tmp_path / "project", create=True)
    database = store.import_file(path, text_options=options)
    data = pa.Table.from_batches(list(store.batches(database, ["Línea", "X", "Mag [nT]"]))).to_pydict()
    assert data == {"Línea": ["001", "002"], "X": [1.5, 2.5], "Mag [nT]": [None, 4.5]}
    assert next(c for c in store.channels(database) if c["name"] == "Mag [nT]")["unit"] == "nT"
    assert json.loads(store.databases()[0]["metadata"])["text_import"]["encoding"] == "cp1252"


def test_magnetic_csv_suggests_numeric_clock_and_editable_units(tmp_path):
    path = tmp_path / "magnetics.csv"
    path.write_text(
        "line,time,fiducial,mag_tmi,mag_rmi [uT],igrf,diurnal_cor,gpsz,altrad_heli\n"
        "001,43100.2,100.2,56000,0.2,55900,8,840,90\n"
        "001,43100.4,100.4,56001,0.3,55900,9,841,91\n",
        encoding="utf-8",
    )
    options, _, _ = inspect_text(path)
    columns = {column.name: column for column in options.columns}
    assert columns["time"].data_type == "float"
    assert columns["time"].role == "time"
    assert columns["time"].unit == "s"
    assert columns["fiducial"].unit == ""
    assert columns["line"].data_type == "text"
    assert columns["mag_rmi [uT]"].unit == "uT"
    assert all(columns[name].unit == "nT" for name in ("mag_tmi", "igrf", "diurnal_cor"))
    assert all(columns[name].unit == "m" for name in ("gpsz", "altrad_heli"))
    columns["gpsz"].unit = "ft"
    store = SurveyStore(tmp_path / "project", create=True)
    database = store.import_file(path, text_options=options)
    assert next(c["unit"] for c in store.channels(database) if c["name"] == "gpsz") == "ft"
    assert pa.Table.from_batches(store.batches(database, ["time"]))["time"].to_pylist() == [43100.2, 43100.4]


def test_padded_numeric_clock_preserves_identifiers_and_explicit_height_units(tmp_path):
    path = tmp_path / "padded_clock.csv"
    path.write_text(
        "line,time,agl,h_ell,h_ort,height [ft]\n"
        "001,000010,90,840,800,2500\n"
        "002,000011,91,841,801,2501\n",
        encoding="utf-8",
    )
    options, _, _ = inspect_text(path)
    columns = {column.name: column for column in options.columns}
    assert columns["line"].data_type == "text"
    assert columns["time"].data_type == "integer" and columns["time"].unit == "s"
    assert all(columns[name].unit == "m" for name in ("agl", "h_ell", "h_ort"))
    assert columns["height [ft]"].unit == "ft"
    assert preview(path, options)[0][1][:2] == ["001", 10]


def test_no_header_whitespace_scientific_numbers(tmp_path):
    path = tmp_path / "survey.xyz"
    path.write_text("# field export\n500000 4000000 1.2e-3\n500001\t4000001   -2.3E+2\n", encoding="utf-8")
    options, _, _ = inspect_text(path)
    assert options.header_row == 0 and options.data_row == 2
    assert options.mode == "whitespace"
    assert [c.name for c in options.columns] == ["channel_1", "channel_2", "channel_3"]
    assert preview(path, options)[1][1] == [500001, 4000001, -230.]


def test_utf16_bom_and_quotes(tmp_path):
    path = tmp_path / "quoted.csv"
    path.write_text('line,x,label\n001,1,"a,b"\n002,2,"first\n# not a comment"\n', encoding="utf-16", newline="\n")
    options = TextImportOptions(encoding="utf-16", columns=[ColumnSpec("line"), ColumnSpec("x", "integer"), ColumnSpec("label")])
    values = preview(path, options)
    assert values[0] == (2, ["001", 1, "a,b"])
    assert values[1] == (3, ["002", 2, "first\n# not a comment"])
    detected, _, _ = inspect_text(path)
    assert detected.encoding == "utf-16"


def test_fixed_width_and_no_silent_truncation(tmp_path):
    path = tmp_path / "fixed.dat"
    path.write_text("001   10.5   -2.5\n002   11.5   -3.5\n", encoding="utf-8")
    options = TextImportOptions(mode="fixed", header_row=0, data_row=1, widths=(3, 7, 7),
                                columns=[ColumnSpec("line"), ColumnSpec("x", "float"), ColumnSpec("y", "float")])
    assert preview(path, options)[0][1] == ["001", 10.5, -2.5]
    options.widths = (3, 7, 2)
    with pytest.raises(ValueError, match="truncate"):
        preview(path, options)


def test_skipped_units_row_comments_and_blank_lines(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("X,Y,Mag\nm,m,nT\n\n# note\n1,2,3\n// another note\n2,3,4\n", encoding="utf-8")
    options = TextImportOptions(header_row=1, data_row=5)
    options.columns = suggest_columns(path, options)
    assert [n for n, _ in preview(path, options)] == [5, 7]


def test_errors_beyond_preview_roll_back_import(tmp_path):
    path = tmp_path / "invalid.csv"
    path.write_text("x,y\n" + "1,2\n" * 45 + "3,broken\n", encoding="utf-8")
    options = TextImportOptions(columns=[ColumnSpec("x", "integer"), ColumnSpec("y", "float")])
    assert len(preview(path, options)) == 30
    store = SurveyStore(tmp_path / "project", create=True)
    with pytest.raises(ValueError, match="Line 47, channel 'y'"):
        store.import_file(path, text_options=options)
    assert store.databases() == []
    assert not list((store.root / "databases").iterdir())


def test_header_replacements_and_type_override(tmp_path):
    path = tmp_path / "repeat.csv"
    path.write_text("value,value,\n001,2,3\n002,3,4\n", encoding="utf-8")
    options = TextImportOptions()
    options.columns = suggest_columns(path, options)
    assert [c.name for c in options.columns] == ["value", "channel_2", "channel_3"]
    assert options.columns[0].data_type == "text"
    options.columns[0] = ColumnSpec("number", "integer")
    assert preview(path, options)[0][1][0] == 1


def test_batch_limits_and_cancellation(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("x,y\n" + "1,2\n" * 11)
    options = TextImportOptions(columns=[ColumnSpec("x", "integer"), ColumnSpec("y", "integer")])
    schema, batches = arrow_batches(path, options, batch_size=4)
    assert [len(b) for b in batches] == [4, 4, 3] and schema.names == ["x", "y"]
    with pytest.raises(InterruptedError):
        list(parsed_rows(path, options, canceled=lambda: True))


def test_block_conversion_matches_preview_bits_and_preserves_channels(tmp_path):
    path = tmp_path / "precision.xyz"
    path.write_text(
        '001 9007199254740993 0.10000000000000001 "first label"\n'
        "002 -9223372036854775808 -0 *\n"
        "003 +9223372036854775807 5e-324 plain\n"
        "004 0007 1.7976931348623157e308 retained\n",
        encoding="utf-8",
    )
    options = TextImportOptions(
        mode="whitespace", header_row=0, data_row=1, null_values=("*",),
        columns=[ColumnSpec("line"), ColumnSpec("id", "integer"),
                 ColumnSpec("mag", "float"), ColumnSpec("label")],
    )
    expected = [row for _, row in parsed_rows(path, options)]
    schema, batches = arrow_batches(path, options, batch_size=2)
    table = pa.Table.from_batches(batches, schema=schema)
    assert table["line"].to_pylist() == [row[0] for row in expected]
    assert table["id"].to_pylist() == [row[1] for row in expected]
    assert [v.hex() for v in table["mag"].to_pylist()] == [row[2].hex() for row in expected]
    assert table["label"].to_pylist() == [row[3] for row in expected]


def test_block_conversion_reports_the_first_invalid_value(tmp_path):
    path = tmp_path / "broken.csv"
    path.write_text("id,mag\n1,1e400\n9223372036854775808,1.0\n", encoding="utf-8")
    options = TextImportOptions(columns=[ColumnSpec("id", "integer"), ColumnSpec("mag", "float")])
    with pytest.raises(ValueError, match="Line 2, channel 'mag': Non-finite"):
        list(arrow_batches(path, options)[1])


def test_numeric_batch_fallback_preserves_nulls_and_error_boundaries(tmp_path, monkeypatch):
    import pyarrow.compute as pc

    monkeypatch.delattr(pc, "match_substring_regex", raising=False)
    path = tmp_path / "tokens.csv"
    options = TextImportOptions(
        columns=[ColumnSpec("id", "integer"), ColumnSpec("mag", "float")],
        null_values=("", "*"),
    )
    path.write_text("id,mag\n+7,1.25e-2\n*,*\n-3,-0\n", encoding="utf-8")
    schema, batches = arrow_batches(path, options, batch_size=2)
    table = pa.Table.from_batches(batches, schema=schema)
    assert table["id"].to_pylist() == [7, None, -3]
    assert [value.hex() if value is not None else None for value in table["mag"].to_pylist()] == [
        float("1.25e-2").hex(), None, "-0x0.0p+0",
    ]
    for bad_token in ("1\x002", '"2\n3"'):
        path.write_text("id,mag\n7,1\n8," + bad_token + "\n9,broken\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Line 3, channel 'mag'"):
            list(arrow_batches(path, options)[1])


def test_cancel_after_first_batch_keeps_source_and_catalogue(tmp_path):
    path = tmp_path / "cancel.csv"
    content = b"id,mag\n" + b"007,123.456789\n" * 100_000
    path.write_bytes(content)
    options = TextImportOptions(columns=[ColumnSpec("id"), ColumnSpec("mag", "float")])
    store = SurveyStore(tmp_path / "survey", create=True)
    written = []
    with pytest.raises(InterruptedError):
        store.import_file(path, text_options=options, progress=written.append, canceled=lambda: bool(written))
    assert 0 < written[0] < 100_000
    assert store.databases() == []
    assert not list((store.root / "databases").iterdir())
    assert path.read_bytes() == content


def test_writer_combines_parser_batches_without_oversized_row_groups(tmp_path):
    import pyarrow.parquet as pq

    path = tmp_path / "groups.csv"
    channel_count = 20
    rows = 21_000
    record = b"12345.678," * (channel_count - 1) + b"12345.678\n"
    path.write_bytes(record * rows)
    columns = [ColumnSpec(f"m{i}", "float") for i in range(channel_count)]
    options = TextImportOptions(header_row=0, data_row=1, columns=columns)
    expected_groups = len(list(arrow_batches(path, options)[1]))
    store = SurveyStore(tmp_path / "survey", create=True)
    database = store.import_file(path, text_options=options)
    with pq.ParquetFile(store.root / "databases" / database / "original.parquet") as parquet:
        assert parquet.metadata.num_rows == rows
        assert parquet.metadata.num_row_groups < expected_groups
        assert all(
            parquet.metadata.row_group(index).num_rows <= 65_536
            for index in range(parquet.metadata.num_row_groups)
        )


def test_modified_source_after_review_is_rejected(tmp_path):
    path = tmp_path / "modified.csv"
    path.write_text("x,y\n1,2\n")
    options, _, _ = inspect_text(path)
    stat = path.stat()
    options.source_size, options.source_mtime_ns = stat.st_size, stat.st_mtime_ns
    path.write_text("x,y\n1,2\n3,4\n")
    store = SurveyStore(tmp_path / "project", create=True)
    with pytest.raises(ValueError, match="changed since"):
        store.import_file(path, text_options=options)
    assert store.databases() == []


def test_whitespace_quotes_and_literal_backslashes(tmp_path):
    path = tmp_path / "paths.txt"
    literal = r"field files\raw"
    path.write_text(f'1 2 "{literal}"\n')
    options = TextImportOptions(mode="whitespace", header_row=0, data_row=1,
        columns=[ColumnSpec("x", "integer"), ColumnSpec("y", "integer"), ColumnSpec("path")])
    assert preview(path, options)[0][1][2] == literal


def test_roles_survive_channel_rename(tmp_path):
    path = tmp_path / "coordinates.csv"
    path.write_text("X,Y,Line\n1,2,001\n3,4,002\n")
    options, _, _ = inspect_text(path)
    store = SurveyStore(tmp_path / "project", create=True)
    database = store.import_file(path, text_options=options)
    role_id = json.loads(store.databases()[0]["metadata"])["channel_roles"]["x"]
    store.rename_channel(database, "X", "Easting")
    assert next(c for c in store.channels(database) if c["id"] == role_id)["name"] == "Easting"


def test_acquisition_roles_and_nulls_persist(tmp_path):
    path = tmp_path / "flight.csv"
    path.write_text(
        "FlightID,line,line_type,sensor,acquisition_date,time,agl,h_ell,h_ort\n"
        "001,01,tie,S1,2020-07-30,1596117600,NaN,70,45\n"
        "002,01,traverse,S2,2020-07-31,1596204000,15,72,47\n",
        encoding="utf-8",
    )
    options, _, _ = inspect_text(path)
    options.null_values = ("", "NaN")
    options.time_scale = "POSIX"
    for index, role in enumerate(
        ("height_agl", "height_ellipsoidal", "height_orthometric"), start=6
    ):
        options.columns[index].role = role
        options.columns[index].data_type = "float"
    assert preview(path, options)[0][1][6] is None
    store = SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(path, text_options=options)
    store.rename_channel(database, "FlightID", "Flight")
    metadata = json.loads(store.databases()[0]["metadata"])
    assert metadata["text_import"]["time_scale"] == "POSIX"
    channels = {channel["name"]: channel["id"] for channel in store.channels(database)}
    assert metadata["channel_roles"] == {
        column.role: channels["Flight" if column.name == "FlightID" else column.name]
        for column in options.columns
    }
    assert metadata["channel_roles"]["flight"] != metadata["channel_roles"]["line"]


def test_ambiguous_roles_and_large_identifiers(tmp_path):
    path = tmp_path / "id.csv"
    path.write_text("X,Easting,id\n1,2,123456789012345678901234\n2,3,123456789012345678901235\n")
    options = TextImportOptions()
    options.columns = suggest_columns(path, options)
    assert [c.role for c in options.columns] == ["", "", ""]
    assert options.columns[-1].data_type == "text"


@pytest.mark.parametrize("options", [TextImportOptions(header_row=2, data_row=2),
    TextImportOptions(mode="fixed", widths=(0,)), TextImportOptions(columns=[ColumnSpec("same"), ColumnSpec("same")])])
def test_invalid_configuration(options):
    with pytest.raises(ValueError):
        options.validate()


@pytest.mark.parametrize(("last", "kind"), [
    ("10020", "integer"), ("-9223372036854775808", "integer"),
    ("9223372036854775807", "integer"), ("", "integer"),
    ("001", "text"), ("L10", "text"), ("Tie_1", "text"),
    ("1010.1", "text"), ("9223372036854775808", "text"),
])
def test_inspect_checks_line_ids_beyond_preview(tmp_path, last, kind):
    path = tmp_path / "line.csv"
    path.write_text("linea,x,y\n" + "10010,10,20\n" * 110 + f"{last},11,21\n", encoding="utf-8")
    options, _, _ = inspect_text(path)
    assert options.columns[0].role == "line"
    assert options.columns[0].data_type == kind
