"""Read canonical plugin metadata shared by runtime components."""

from __future__ import annotations

import configparser
from functools import lru_cache
from pathlib import Path

if __package__ == "qgis_plugin":
    from terraworkbench_core.survey_metadata_date import parse_survey_date as _parse_survey_date
else:
    from ..terraworkbench_core.survey_metadata_date import parse_survey_date as _parse_survey_date


METADATA_PATH = Path(__file__).resolve().parents[1] / "metadata.txt"


def survey_date_channel(names):
    """Choose the most explicit acquisition-date channel, when present."""
    fields = {name.casefold(): name for name in names}
    for key in ("acquisition_date", "survey_date", "flight_date", "date_iso", "date"):
        if key in fields:
            return fields[key]
    return None


def parse_survey_date(value):
    """Read complete calendar dates from survey metadata and acquisition channels."""
    if callable(getattr(value, "toPyDate", None)):
        value = value.toPyDate()
    return _parse_survey_date(value)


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
