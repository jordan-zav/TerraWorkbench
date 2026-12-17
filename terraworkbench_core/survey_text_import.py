"""Standalone bounded survey text inspection and reproducible parsing.

Detection is heuristic. Physical line numbers are one-based, header 0 means
no header. The same parser serves preview and the full streaming import.
"""

import codecs
import csv
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
import math
from pathlib import Path
import re
import shlex
import unicodedata

MAX_LINE = 4 * 1024 * 1024
SAMPLE_BYTES = 256 * 1024
CHANNEL_ROLES = frozenset(
    (
        "",
        "x",
        "y",
        "latitude",
        "longitude",
        "time",
        "line",
        "sensor",
        "flight",
        "date",
        "magnetic",
        "igrf",
        "diurnal",
        "line_type",
        "height_agl",
        "height_ellipsoidal",
        "height_orthometric",
    )
)
TIME_SCALES = ("", "GPS", "UTC", "POSIX")


@dataclass
class ColumnSpec:
    name: str
    data_type: str = "text"
    role: str = ""
    unit: str = ""


@dataclass
class TextImportOptions:
    encoding: str = "utf-8-sig"
    mode: str = "delimited"
    delimiter: str = ","
    header_row: int = 1
    data_row: int = 2
    widths: tuple = ()
    decimal: str = "."
    comments: tuple = ("#", "//")
    null_values: tuple = ("",)
    trim: bool = True
    columns: list = field(default_factory=list)
    source_size: int = -1
    source_mtime_ns: int = -1
    time_scale: str = ""

    def to_dict(self):
        return asdict(self)

    def validate(self):
        codecs.lookup(self.encoding)
        if self.mode not in ("delimited", "whitespace", "fixed", "geosoft"):
            raise ValueError("Unknown text layout.")
        if self.mode == "delimited" and (
            len(self.delimiter) != 1 or self.delimiter in '\r\n"'
        ):
            raise ValueError("Choose a single delimiter, other than quote/newline.")
        if (
            not isinstance(self.header_row, int)
            or not isinstance(self.data_row, int)
            or not 0 <= self.header_row < self.data_row
        ):
            raise ValueError(
                "Header must precede the first data line; use header 0 for no header."
            )
        if self.decimal not in (".", ","):
            raise ValueError("Decimal separator must be dot or comma.")
        if self.mode == "fixed" and (
            not self.widths or any(type(w) is not int or w < 1 for w in self.widths)
        ):
            raise ValueError("Fixed-width input requires positive column widths.")
        names = [c.name for c in self.columns]
        if any(not n.strip() or len(n) > 200 or "\x00" in n for n in names) or len(
            set(names)
        ) != len(names):
            raise ValueError(
                "Channel names must be non-empty, unique and at most 200 characters."
            )
        roles = [c.role for c in self.columns if c.role]
        if len(set(roles)) != len(roles):
            raise ValueError("Assign each semantic role to at most one channel.")
        if self.time_scale not in TIME_SCALES:
            raise ValueError("Unknown time scale.")
        if self.time_scale and "time" not in roles:
            raise ValueError("Assign a time channel before declaring its scale.")
        for column in self.columns:
            if column.data_type not in ("text", "integer", "float"):
                raise ValueError("Supported types: text, integer, float.")
            if column.role not in CHANNEL_ROLES:
                raise ValueError("Unknown channel role.")


def _cancel(canceled):
    if canceled and canceled():
        raise InterruptedError("Text import canceled.")


class _PhysicalLines:
    def __init__(self, handle, start=0, canceled=None):
        self.handle, self.number = handle, start
        self.canceled = canceled

    def __iter__(self):
        return self

    def __next__(self):
        _cancel(self.canceled)
        value = self.handle.readline(MAX_LINE + 1)
        if not value:
            raise StopIteration
        self.number += 1
        if len(value) > MAX_LINE:
            raise ValueError(f"Line {self.number} exceeds the 4 MiB character limit.")
        return value


def _tokens(line, options):
    if options.mode == "delimited":
        return next(csv.reader([line], delimiter=options.delimiter, strict=True))
    if options.mode in ("whitespace", "geosoft"):
        # GX exports usually have plain space/tab-separated ASCII records.
        # Keep shlex for quotes and for whitespace with different split rules.
        if line.isascii() and not any(
            c in line for c in ("'", '"', "\v", "\f", "\x1c", "\x1d", "\x1e", "\x1f")
        ):
            return line.split()
        lexer = shlex.shlex(line, posix=True)
        lexer.whitespace_split, lexer.commenters, lexer.escape = True, "", ""
        return list(lexer)
    end, result = 0, []
    text = line.rstrip("\r\n")
    for width in options.widths:
        result.append(text[end : end + width])
        end += width
    if text[end:].strip():
        raise ValueError(
            "Nonblank text beyond configured fixed widths; refusing to truncate."
        )
    return result


def records(path, options, start=None, canceled=None):
    """Yield (physical first line, fields). Quoted CSV newlines are supported."""
    options.validate()
    if options.mode == "geosoft":
        yield from geosoft_records(path, options, canceled=canceled)
        return
    start = options.data_row if start is None else start
    with Path(path).open(
        encoding=options.encoding, errors="strict", newline=""
    ) as handle:
        lines = _PhysicalLines(handle, canceled=canceled)
        for _ in range(start - 1):
            try:
                next(lines)
            except StopIteration:
                return
        # Feed each first line plus continuation lines into the CSV parser.
        # Comments are skipped before parsing, not inside a quoted record.
        while True:
            try:
                line = next(lines)
            except StopIteration:
                return
            number = lines.number
            if not line.strip() or any(
                line.lstrip().startswith(p) for p in options.comments if p
            ):
                continue
            try:
                if options.mode == "delimited":
                    from itertools import chain

                    row = next(
                        csv.reader(
                            chain([line], lines),
                            delimiter=options.delimiter,
                            strict=True,
                        )
                    )
                else:
                    row = _tokens(line, options)
            except (csv.Error, ValueError) as error:
                raise ValueError(f"Line {number}: {error}") from error
            if options.trim:
                row = [value.strip() for value in row]
            yield number, row


def _xyz_header_fields(fields):
    if fields and fields[0] == "/":
        return fields[1:]
    if fields and fields[0].startswith("/"):
        return [fields[0][1:], *fields[1:]]
    return fields


def _header_names(path, options):
    if options.mode == "geosoft":
        with Path(path).open(encoding=options.encoding) as handle:
            for number, text in enumerate(handle, 1):
                if number == options.header_row:
                    names = _xyz_header_fields(_tokens(text, options))
                    if not names or len(set(names)) != len(names):
                        raise ValueError("Geosoft XYZ needs a unique column header")
                    if any(n in names for n in ("XYZ line", "XYZ line type")):
                        raise ValueError("Reserved XYZ section channel name in header")
                    return names + ["XYZ line", "XYZ line type"]
        raise ValueError("Geosoft XYZ header absent")
    if options.header_row:
        iterator = records(path, options, start=options.header_row)
        try:
            result = next(iterator, None)
            if result is None or result[0] != options.header_row:
                raise ValueError("Selected header line is blank, commented or absent.")
            names = [n.strip() for n in result[1]]
            if options.mode == "whitespace" and "Line " in options.comments:
                names = _xyz_header_fields(names)
            return names
        finally:
            iterator.close()
    iterator = records(path, options)
    try:
        first = next(iterator, None)
        if first is None:
            raise ValueError("No data at the selected first line.")
        return [f"channel_{i + 1}" for i in range(len(first[1]))]
    finally:
        iterator.close()


def _number(value, decimal):
    # Thousands separators are deliberately not inferred or removed.
    if decimal == ",":
        if "." in value:
            raise ValueError(
                "Dot found with decimal comma; thousands separators are unsupported."
            )
        value = value.replace(",", ".")
    elif "," in value:
        raise ValueError("Comma found with decimal dot.")
    if not re.fullmatch(
        r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value.strip()
    ):
        raise ValueError(
            "Expected a decimal or scientific-notation number without thousands separators."
        )
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(
            "Non-finite number; declare its text as a null marker or keep text type."
        )
    return result


def convert(value, column, options):
    if value in options.null_values:
        return None
    if column.data_type == "text":
        return value
    if column.data_type == "integer":
        if not re.fullmatch(r"[+-]?\d+", value):
            raise ValueError("Expected an integer (no decimal or grouping separator).")
        result = int(value)
        if not -(2**63) <= result < 2**63:
            raise ValueError("Integer exceeds int64; use text to preserve it exactly.")
        return result
    return _number(value, options.decimal)


def parsed_rows(path, options, canceled=None):
    options.validate()
    if not options.columns:
        raise ValueError("Configure channel names and types before importing.")
    for number, row in records(path, options, canceled=canceled):
        if len(row) != len(options.columns):
            raise ValueError(
                f"Line {number}: expected {len(options.columns)} fields, got {len(row)}."
            )
        yield number, _convert_row(number, row, options)


def _convert_row(number, row, options):
    result = []
    for value, column in zip(row, options.columns):
        try:
            result.append(convert(value, column, options))
        except (ValueError, OverflowError) as error:
            raise ValueError(
                f"Line {number}, channel '{column.name}': {error}"
            ) from error
    return result


def preview(path, options, limit=30):
    from itertools import islice

    iterator = parsed_rows(path, options)
    try:
        return list(islice(iterator, limit))
    finally:
        iterator.close()


def _all_tokens_match(pc, values, pattern, raw_tokens=None, raw_nulls=()):
    """Return True when every non-null token matches ``pattern``.

    Some PyArrow builds (for example the one shipped with QGIS on Windows)
    are compiled without RE2 and lack ``match_substring_regex``; those fall
    back to Python's ``re`` with identical full-token semantics.
    """
    if hasattr(pc, "match_substring_regex"):
        try:
            return not pc.any(pc.invert(pc.match_substring_regex(values, pattern))).as_py()
        except NotImplementedError:
            pass
    if raw_tokens is None:
        tokens = tuple(token for token in values.to_pylist() if token is not None)
    else:
        tokens = tuple(token for token in raw_tokens if token not in raw_nulls)
    if not tokens:
        return True
    # A numeric token cannot contain NUL. The separator count prevents NUL
    # embedded in a value from being accepted as a token boundary.
    joined = "\x00".join(tokens)
    return joined.count("\x00") == len(tokens) - 1 and bool(
        _numeric_batch_pattern(pattern).fullmatch(joined)
    )


@lru_cache(maxsize=2)
def _numeric_batch_pattern(pattern):
    token = pattern[1:-1]  # The caller's numeric patterns have ^ and $ anchors.
    return re.compile(rf"(?:{token})(?:\x00(?:{token}))*")


def arrow_batches(path, options, batch_size=65536, canceled=None):
    import pyarrow as pa
    import pyarrow.compute as pc

    types = {"text": pa.string(), "integer": pa.int64(), "float": pa.float64()}
    options.validate()
    schema = pa.schema([pa.field(c.name, types[c.data_type]) for c in options.columns])
    if not 1 <= batch_size <= 65536 or not options.columns:
        raise ValueError("Configure channels and a batch size from 1 to 65536.")

    nulls = pa.array(options.null_values, type=pa.string())
    raw_nulls = frozenset(options.null_values)
    integer = r"^[+-]?[0-9]+$"
    decimal = r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$"

    def batch(numbers, rows):
        arrays = []
        try:
            for column_field, tokens in zip(schema, zip(*rows)):
                _cancel(canceled)
                values = pa.array(tokens, type=pa.string())
                if len(nulls):
                    values = pc.if_else(pc.is_in(values, value_set=nulls), None, values)
                if not pa.types.is_string(column_field.type):
                    floating = pa.types.is_floating(column_field.type)
                    if floating:
                        if not options.trim or options.mode == "geosoft":
                            values = pc.utf8_trim_whitespace(values)
                        if options.decimal == ",":
                            if pc.any(pc.match_substring(values, ".")).as_py():
                                raise ValueError
                            values = pc.replace_substring(values, ",", ".")
                    pattern = decimal if floating else integer
                    unchanged = not floating or (
                        options.trim and options.mode != "geosoft" and options.decimal == "."
                    )
                    if not _all_tokens_match(
                        pc, values, pattern, tokens if unchanged else None, raw_nulls
                    ):
                        raise ValueError
                    values = pc.cast(values, column_field.type)
                    if floating and pc.any(pc.invert(pc.is_finite(values))).as_py():
                        raise ValueError
                arrays.append(values)
        except (ValueError, pa.ArrowInvalid, pa.ArrowNotImplementedError):
            # Replay exceptional tokens with the preview parser. This preserves
            # Unicode digits, exact diagnostics and the first failing record.
            converted = []
            for number, row in zip(numbers, rows):
                _cancel(canceled)
                converted.append(_convert_row(number, row, options))
            arrays = [
                pa.array(values, type=field.type)
                for field, values in zip(schema, zip(*converted))
            ]
        return pa.RecordBatch.from_arrays(arrays, schema=schema)

    def stream():
        rows, numbers = [], []
        estimated_bytes = 0
        for number, row in records(path, options, canceled=canceled):
            if len(row) != len(schema):
                # Preserve error order if an earlier record has invalid values.
                if rows:
                    batch(numbers, rows)
                raise ValueError(
                    f"Line {number}: expected {len(schema)} fields, got {len(row)}."
                )
            rows.append(row)
            numbers.append(number)
            estimated_bytes += sum(map(len, row)) * 4 + 64 * len(schema)
            if len(rows) == batch_size or estimated_bytes >= 8 * 1024 * 1024:
                yield batch(numbers, rows)
                rows, numbers = [], []
                estimated_bytes = 0
        if rows:
            yield batch(numbers, rows)

    return schema, stream()


def _header_key(name):
    bare = re.sub(r"\[.*?\]|\(.*?\)", "", name)
    normalized = "".join(
        c for c in unicodedata.normalize("NFKD", bare) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]", "", normalized.casefold())


def _role(name):
    key = _header_key(name)
    aliases = {
        "x": {
            "x",
            "e",
            "east",
            "easting",
            "este",
            "longitude",
            "lon",
            "long",
            "longitud",
            "utmxe",
            "itmx",
            "xitm",
        },
        "y": {
            "y",
            "n",
            "north",
            "northing",
            "norte",
            "latitude",
            "lat",
            "latitud",
            "itmy",
            "yitm",
        },
        "time": {
            "time",
            "times",
            "timeseconds",
            "timegpsseconds",
            "timestamp",
            "timestampms",
            "datetime",
            "date",
            "fecha",
            "hora",
            "tempo",
            "utc",
        },
        "line": {
            "line",
            "lineid",
            "linenumber",
            "lineandsegment",
            "flightline",
            "flightlineid",
            "track",
            "trackid",
            "profile",
            "profileid",
            "linha",
            "linea",
            "transect",
        },
        "sensor": {"sensor", "sensorid", "sensornumber", "device", "deviceid"},
        "flight": {"flight", "flightid", "flightnumber"},
        "date": {"surveydate", "acquisitiondate", "flightdate"},
        "line_type": {"linetype", "flightlinetype", "tracktype"},
    }
    for role, names in aliases.items():
        if key in names or (
            role in ("x", "y")
            and (key.startswith(role + "utm") or key.startswith("utm" + role))
        ):
            return role
    return ""


def _suggest_unit(name, kind):
    declared = re.search(r"[\[(]([^\])]+)[\])]\s*$", name)
    if declared:
        return declared.group(1).strip()
    if kind == "text":
        return ""
    name = name.strip().casefold()
    if name.startswith("mag_") or name in {"igrf", "diurnal", "diurnal_cor"}:
        return "nT"
    if name in {"altitude", "altitud", "altitude_m", "height", "height_m",
                "elevation", "elevacion", "gpsz", "dem", "altrad_heli", "altlas_heli",
                "agl", "h_ell", "h_ort", "height_agl", "height_ellipsoidal",
                "height_orthometric", "clearance", "radar_altitude"}:
        return "m"
    if name in {"time", "time_s", "time_seconds", "time_gps_seconds", "fiducial_s", "fiducial_seconds"}:
        return "s"
    return ""


def _canonical_line_integer(token):
    return (
        re.fullmatch(r"[+-]?(?:0|[1-9][0-9]{0,18})", token) is not None
        and -(2**63) <= int(token) < 2**63
    )


def suggest_columns(path, options):
    """Sample ordinary fields and check all records for integer line identifiers."""
    return _suggest_columns(path, options)


def _suggest_columns(path, options, canceled=None):
    names = _header_names(path, options)
    if not names or any(not n for n in names) or len(set(names)) != len(names):
        # Still allow user-supplied replacement names in the wizard.
        seen = set()
        for i, name in enumerate(names):
            if not name or name in seen:
                names[i] = f"channel_{i + 1}"
            while names[i] in seen:
                names[i] += "_"
            seen.add(names[i])
    samples = [[] for _ in names]
    iterator = records(path, options, canceled=canceled)
    try:
        from itertools import islice

        for number, row in islice(iterator, 100):
            if len(row) != len(names):
                raise ValueError(
                    f"Line {number}: {len(row)} fields do not match {len(names)} channel names."
                )
            for sample, value in zip(samples, row):
                if value not in options.null_values:
                    sample.append(value)
    finally:
        iterator.close()
    roles = [_role(name) for name in names]
    keys = [_header_key(name) for name in names]
    # A standalone Date was historically accepted as a time channel. When a
    # separate clock is present, suggest calendar date and clock independently.
    date_keys = {"date", "fecha", "data"}
    if any(role == "time" and key not in date_keys for role, key in zip(roles, keys)):
        for i, key in enumerate(keys):
            if key in date_keys:
                roles[i] = "date"
    # An explicit Cartesian/UTM/ITM pair wins over supplementary geographic coordinates.
    # This assigns channel roles only: it does not infer the datum or CRS.
    if (
        sum(
            k in {"x", "e", "east", "easting", "este", "itmx", "xitm"}
            or k.startswith(("utmx", "xutm"))
            for k in keys
        )
        == 1
        and sum(
            k in {"y", "n", "north", "northing", "norte", "itmy", "yitm"}
            or k.startswith(("utmy", "yutm"))
            for k in keys
        )
        == 1
    ):
        for i, key in enumerate(keys):
            if key in {"long", "lon", "longitude", "lat", "latitude"}:
                roles[i] = ""
    # A name such as x_nad83_9n declares its own axis and frame. It replaces a
    # geographic pair, never a plain Cartesian pair that is already assigned.
    from .survey_header_advice import declared_coordinates, declared_date

    pair = declared_coordinates(names)
    assigned = [key for key, role in zip(keys, roles) if role in ("x", "y")]
    if pair and all(key.startswith(("lon", "lat")) for key in assigned):
        for i, name in enumerate(names):
            if roles[i] in ("x", "y") or name in pair[:2]:
                roles[i] = {pair[0]: "x", pair[1]: "y"}.get(name, "")
    if "date" not in roles:
        day = declared_date([n if not r else "" for n, r in zip(names, roles)], samples)
        if day:
            roles[names.index(day)] = "date"
    integer_lines = set()
    if options.mode != "geosoft":
        candidates = {
            i: bool(samples[i]) for i, role in enumerate(roles)
            if role == "line" and all(map(_canonical_line_integer, samples[i]))
        }
        if candidates:
            iterator = records(path, options, canceled=canceled)
            try:
                for _, row in iterator:
                    if len(row) != len(names):
                        candidates.clear()
                        break
                    for i in tuple(candidates):
                        token = row[i]
                        if token in options.null_values:
                            continue
                        if _canonical_line_integer(token):
                            candidates[i] = True
                        else:
                            del candidates[i]
                    if not candidates:
                        break
            finally:
                iterator.close()
            integer_lines = {i for i, seen in candidates.items() if seen}
    result = []
    for i, (name, key, values, role) in enumerate(zip(names, keys, samples, roles)):
        kind = "integer" if i in integer_lines else "text"
        if (
            values
            and role not in ("line", "sensor", "flight", "date", "line_type")
            and not (role == "time" and key in date_keys)
            and (role == "time" or not any(re.fullmatch(r"[+-]?0\d+", v) for v in values))
        ):
            try:
                for value in values:
                    _number(value, options.decimal)
                kind = (
                    "integer"
                    if all(
                        re.fullmatch(r"[+-]?\d+", v) and -(2**63) <= int(v) < 2**63
                        for v in values
                    )
                    else "float"
                )
                # Do not convert huge integer identifiers to approximate floats.
                if (
                    any(re.fullmatch(r"[+-]?\d{16,}", v) for v in values)
                    and kind == "float"
                ):
                    kind = "text"
            except ValueError:
                pass
        result.append(
            ColumnSpec(
                name,
                kind,
                role if roles.count(role) == 1 else "",
                _suggest_unit(name, kind),
            )
        )
    if options.mode == "geosoft":
        for column in result:
            if column.role in ("line", "line_type"):
                column.role = ""
        result[-2].role, result[-2].data_type = "line", "text"
        result[-1].role, result[-1].data_type = "line_type", "text"
    return result


def inspect_text(path):
    """Return suggestions, warnings and numbered sample lines, never import."""
    return _inspect_text(path)


def _inspect_text(path, canceled=None):
    _cancel(canceled)
    with Path(path).open("rb") as handle:
        raw = handle.read(SAMPLE_BYTES)
    warnings = [
        "Detection uses a limited sample. Review the physical line numbers, names and types before importing."
    ]
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encoding = "utf-32"
    elif raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    else:
        encoding = "utf-8-sig"
        try:
            codecs.getincrementaldecoder(encoding)(errors="strict").decode(
                raw, final=False
            )
        except UnicodeDecodeError:
            encoding = "cp1252"
            warnings.append(
                "Encoding is ambiguous: Windows-1252 suggested; verify accented characters or choose Latin-1."
            )
    decoded = codecs.getincrementaldecoder(encoding)(errors="strict").decode(
        raw, final=False
    )
    if "\x00" in decoded:
        raise ValueError(
            "NUL bytes detected. Choose UTF-16/UTF-32 explicitly or verify this is a text file."
        )
    lines = decoded.splitlines()
    if len(raw) == SAMPLE_BYTES and lines and not decoded.endswith(("\n", "\r")):
        lines = lines[:-1]
    lines = lines[:500]
    xyz_sections = any(
        line.lstrip().startswith("/")
        and not line.lstrip().startswith("//")
        and len(line.split()) > 2
        and any(_role(name.lstrip("/")) == "line" for name in line.split())
        for line in lines
    ) and any(
        re.fullmatch(r"\s*(?:Line|Tie(?:_?line)?)\s+\S+\s*", line, re.IGNORECASE)
        for line in lines
    )
    # Sectioned Geosoft XYZ is explicit and distinct from generic XYZ columns.
    marker = re.compile(r"\s*(?:Line|Tie(?:_?line)?)\s+\S+\s*", re.I)
    headers = [(i + 1, line) for i, line in enumerate(lines)
               if line.lstrip().startswith("/") and not line.lstrip().startswith("//")
               and len(line.lstrip()[1:].split()) >= 2]
    # Keep the established schema when the export already carries a LINE
    # column. Users may explicitly choose geosoft mode to expose section IDs
    # and types as additional channels; automatic detection must not add them.
    if Path(path).suffix.lower() == ".xyz" and not xyz_sections and headers and any(marker.fullmatch(line) for line in lines):
        # Last slash header before the first section, after any descriptive comments.
        first_marker = next(i + 1 for i, line in enumerate(lines) if marker.fullmatch(line))
        before = [(n, text) for n, text in headers if n < first_marker]
        if before:
            header = before[-1][0]
            options = TextImportOptions(encoding=encoding, mode="geosoft", header_row=header,
                data_row=header+1, comments=("/",), null_values=("", "*"))
            options.columns = _suggest_columns(path, options, canceled)
            warnings.append("Geosoft XYZ: Line/Tie sections become XYZ line and XYZ line type channels; '*' is null. Review header and CRS.")
            return options, warnings, lines
    candidates = []
    for mode, delimiter in [("delimited", d) for d in (",", ";", "\t", "|")] + [
        ("whitespace", " ")
    ]:
        options = TextImportOptions(encoding=encoding, mode=mode, delimiter=delimiter)
        if xyz_sections and mode == "whitespace":
            options.comments += tuple(
                marker + space
                for marker in (
                    "Line",
                    "Tie",
                    "Tie_line",
                    "TieLine",
                    "line",
                    "tie",
                    "tie_line",
                    "tieline",
                    "LINE",
                    "TIE",
                    "TIE_LINE",
                    "TIELINE",
                )
                for space in (" ", "\t")
            )
            options.null_values += ("*",)
        parsed = []
        for i, line in enumerate(lines):
            if not line.strip() or any(
                line.lstrip().startswith(p) for p in options.comments
            ):
                continue
            try:
                row = [v.strip() for v in _tokens(line, options)]
                if (
                    xyz_sections
                    and mode == "whitespace"
                    and line.lstrip().startswith("/")
                ):
                    row = _xyz_header_fields(row)
            except (ValueError, csv.Error):
                continue
            if len(row) >= 2:
                parsed.append((i + 1, row))
        for index, (number, row) in enumerate(parsed[:100]):

            def ratio(values):
                count = 0
                for value in values:
                    try:
                        _number(value, "," if "," in value else ".")
                        count += 1
                    except ValueError:
                        pass
                return count / max(1, len(values))

            if ratio(row) < 0.4:
                continue
            run = []
            for _, following in parsed[index : index + 30]:
                if len(following) != len(row) or ratio(following) < 0.2:
                    break
                run.append(following)
            score = len(run) * 10 + min(len(row), 20) + ratio(row) - number * 0.01
            options.data_row, options.header_row = number, 0
            possible = [
                (n, r)
                for n, r in parsed[:index]
                if len(r) == len(row) and ratio(r) < 0.4 and len(set(r)) == len(r)
            ]
            if possible:
                options.header_row = max(
                    possible,
                    key=lambda item: (sum(bool(_role(v)) for v in item[1]), item[0]),
                )[0]
                # A sparse base occupation can precede the densest numeric run.
                # Retain it when an explicit navigation header and a continuous
                # block of compatible records establish the start unambiguously.
                header_index = next(i for i, item in enumerate(parsed) if item[0] == options.header_row)
                header_fields = parsed[header_index][1]
                earlier = parsed[header_index + 1:index]
                if (sum(bool(_role(v)) for v in header_fields) >= 2 and earlier
                        and all(len(r) == len(row) and ratio(r) >= .2 for _, r in earlier)):
                    options.data_row = earlier[0][0]
            comma_numbers = sum(
                bool(re.fullmatch(r"[+-]?\d+,\d+(?:[eE][+-]?\d+)?", v))
                for r in run
                for v in r
            )
            options.decimal = "," if comma_numbers else "."
            candidates.append((score, replace(options)))
    if candidates:
        options = max(candidates, key=lambda item: item[0])[1]
    else:
        options = TextImportOptions(encoding=encoding)
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:30]), delimiters=",;\t|")
            options.delimiter = dialect.delimiter
        except csv.Error:
            pass
        warnings.append(
            "No reliable numeric data block found; select header/data rows manually."
        )
    if xyz_sections and options.mode == "whitespace":
        warnings.append(
            "Sectioned XYZ suggested: slash-prefixed channel header, Line/Tie marker comments and '*' nulls. Review these settings; section markers do not create a missing line channel or assign a CRS."
        )
    try:
        options.columns = _suggest_columns(path, options, canceled)
    except (ValueError, UnicodeError, csv.Error) as error:
        warnings.append(str(error))
    return options, warnings, lines


def geosoft_records(path, options, canceled=None):
    """Read Line/Tie sections, slash comments and an explicit column header.

    Section IDs stay text, including leading zeroes. A given ID cannot change
    type: that would silently merge traverse and tie observations downstream.
    Rows before the first section are rejected. Repeated slash comments skip;
    malformed sections/column counts fail at their physical line number.
    """
    pattern = re.compile(r"(Line|Tie(?:_?line)?)\s+(\S+)\s*", re.I)
    identity, kind, kinds = None, None, {}
    with Path(path).open(encoding=options.encoding, errors="strict") as handle:
        for number, text in enumerate(handle, 1):
            _cancel(canceled)
            if len(text) > MAX_LINE:
                raise ValueError(f"Line {number} exceeds the 4 MiB character limit")
            if number <= options.header_row or not text.strip() or text.lstrip().startswith("/"):
                continue
            text = text.strip()
            match = pattern.fullmatch(text)
            if match:
                identity = match[2]
                kind = "traverse" if match[1].lower() == "line" else "tie"
                if identity in kinds and kinds[identity] != kind:
                    raise ValueError(f"Line {number}: section ID has conflicting Line/Tie types")
                kinds[identity] = kind
                continue
            if re.match(r"^(Line|Tie(?:_?line)?)(?:\s|$)", text, re.I):
                raise ValueError(f"Line {number}: malformed XYZ section")
            if number < options.data_row:
                continue
            if identity is None:
                raise ValueError(f"Line {number}: observations precede the first Line/Tie section")
            yield number, _tokens(text, options) + [identity, kind]
