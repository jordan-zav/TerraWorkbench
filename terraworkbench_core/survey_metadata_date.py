"""Find complete acquisition dates in raster metadata and XML sidecars."""

from datetime import date, datetime
from pathlib import Path
import re


_YMD = re.compile(r"(\d{4})([-/])(\d{1,2})\2(\d{1,2})")
_DMY = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_COMPACT = re.compile(r"(\d{4})(\d{2})(\d{2})(?:\.0+)?")
_DATE_KEYS = {"surveydate", "flightdate", "acquisitiondate", "twsurveydate"}
_START_KEYS = {
    "surveystartdate", "flightstartdate", "acquisitionstartdate", "surveystart",
    "flightstart", "acquisitionstart",
}
_ACQUISITION_KEYS = _DATE_KEYS | _START_KEYS


def parse_survey_date(value):
    """Accept complete dates, including the compact dates used by XYZ channels."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value = str(value).strip()
    try:
        if match := _YMD.fullmatch(value):
            year, _, month, day = match.groups()
        elif match := _DMY.fullmatch(value):
            day, month, year = match.groups()
        elif match := _COMPACT.fullmatch(value):
            year, month, day = match.groups()
        else:
            iso = value[:-1] + "+00:00" if value.endswith("Z") else value
            return datetime.fromisoformat(iso).date()
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def _xml_metadata(path):
    try:
        from defusedxml import ElementTree
        from defusedxml.common import DefusedXmlException
    except ImportError:
        return
    try:
        root = ElementTree.parse(path).getroot()
    except (OSError, ElementTree.ParseError, DefusedXmlException):
        return
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        value = " ".join(part.strip() for part in element.itertext() if part.strip())
        yield tag, value
        if tag.casefold() == "mdi":
            yield element.get("key", ""), value
        yield from element.attrib.items()


def survey_metadata_date(source=None, *metadata):
    """Prefer an acquisition day, then a documented start day; reject conflicts."""
    exact, starts = set(), set()

    def collect(items):
        for key, value in items:
            key = re.sub(r"[^a-z0-9]", "", key.rsplit("}", 1)[-1].casefold())
            if key in _ACQUISITION_KEYS and (day := parse_survey_date(value)):
                (exact if key in _DATE_KEYS else starts).add(day)

    for values in metadata:
        collect(values.items())
    if source:
        path = Path(source)
        for sidecar in (Path(f"{path}.aux.xml"), Path(f"{path}.xml"), path.with_suffix(".xml")):
            if sidecar != path:
                collect(_xml_metadata(sidecar))
    candidates = exact or starts
    return next(iter(candidates)) if len(candidates) == 1 else None
