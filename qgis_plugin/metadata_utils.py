"""Read canonical plugin metadata shared by runtime components."""

from __future__ import annotations

import configparser
from datetime import date
import re
from functools import lru_cache
from pathlib import Path


METADATA_PATH = Path(__file__).resolve().parents[1] / "metadata.txt"
_SURVEY_DATE = re.compile(r"^(\d{4})(?:[-/](\d{1,2})[-/](\d{1,2})|(\d{2})(\d{2}))(?=$|[T ]|\.0+$)")


def survey_date_channel(names):
    """Choose the most explicit acquisition-date channel, when present."""
    fields = {name.casefold(): name for name in names}
    for key in ("acquisition_date", "survey_date", "date_iso", "date"):
        if key in fields:
            return fields[key]
    return None


def parse_survey_date(value):
    """Read complete calendar dates from survey metadata and acquisition channels."""
    if callable(getattr(value, "toPyDate", None)):
        value = value.toPyDate()
    match = _SURVEY_DATE.match(str(value).strip())
    if not match:
        return None
    year, month, day, compact_month, compact_day = match.groups()
    try:
        return date(int(year), int(month or compact_month), int(day or compact_day))
    except ValueError:
        return None


@lru_cache(maxsize=1)
def plugin_metadata() -> configparser.SectionProxy:
    """Return the validated ``[general]`` metadata section."""
    parser = configparser.ConfigParser(interpolation=None)
    with METADATA_PATH.open(encoding="utf-8") as metadata_file:
        parser.read_file(metadata_file)
    if "general" not in parser:
        raise RuntimeError("metadata.txt does not contain a [general] section")
    return parser["general"]


def plugin_version() -> str:
    """Return the single canonical TerraWorkbench version."""
    version = plugin_metadata().get("version", "").strip()
    if not version:
        raise RuntimeError("metadata.txt does not define a plugin version")
    return version
