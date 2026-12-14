"""Shared grid geometry and sidecar metadata for Geosoft GRD readers."""

from pathlib import Path
import re

import numpy as np

# Desktop reuses this reader from the checkout and from its bundled resources.
if __package__ == "qgis_plugin" or __package__.endswith("._resources.qgis_plugin"):
    from terraworkbench_core.survey_metadata_date import survey_metadata_date
else:
    from ..terraworkbench_core.survey_metadata_date import survey_metadata_date


def read_sidecar_metadata(source):
    """Read useful Geosoft XML metadata while tolerating namespaces and variants."""
    source = Path(source)
    candidates = (Path(str(source) + ".xml"), source.with_suffix(".xml"))
    xml_path = next((path for path in candidates if path.is_file()), None)
    if xml_path is None:
        day = survey_metadata_date(source)
        return {"TW_SURVEY_DATE": day.isoformat()} if day else {}
    # Keep first-run setup available on hosts which do not yet have this
    # managed dependency. Never fall back to an unsafe XML parser.
    try:
        from defusedxml import ElementTree as ET
    except ImportError as error:
        raise ImportError(
            "defusedxml is required to read XML survey metadata."
        ) from error
    try:
        root = ET.parse(xml_path).getroot()
    except (OSError, ET.ParseError):
        return {}
    values = {}
    for element in root.iter():
        key = element.tag.rsplit("}", 1)[-1].strip().lower()
        text = " ".join(part.strip() for part in element.itertext() if part.strip())
        if text and key not in values:
            values[key] = text
        for attribute, attribute_value in element.attrib.items():
            attribute_key = attribute.rsplit("}", 1)[-1].strip().lower()
            if attribute_value and attribute_key not in values:
                values[attribute_key] = attribute_value.strip()
    aliases = {
        "TITLE": ("title", "dataset_title", "name"),
        "EPSG": ("wellknown_epsg", "epsg", "epsg_code"),
        "SURVEY_START": (
            "surveystartdate",
            "survey_start_date",
            "survey_start",
        ),
        "SURVEY_END": ("surveyenddate", "survey_end_date", "end_date", "survey_end"),
        "LINE_DIRECTION": ("linedirection", "line_direction", "flight_line_direction"),
        "LINE_SPACING": ("linespacing", "line_spacing", "flight_line_spacing"),
        "DATUM": ("datum", "horizontal_datum"),
        "PROJECTION": ("projection", "map_projection"),
        "UPDATED": ("update_date", "date_updated", "modified"),
    }
    metadata = {"METADATA_SIDECAR": str(xml_path)}
    for output_key, possible_keys in aliases.items():
        value = next((values[key] for key in possible_keys if key in values), None)
        if value:
            metadata[output_key] = value
    if "EPSG" not in metadata:
        match = re.search(r"\bEPSG\D{0,8}(\d{4,6})\b", " ".join(values.values()), re.I)
        if match:
            metadata["EPSG"] = match.group(1)
    if day := survey_metadata_date(source):
        metadata["TW_SURVEY_DATE"] = day.isoformat()
    else:
        metadata.pop("SURVEY_START", None)
    return metadata


def regular_grid(data):
    """Normalize Harmonica grid coordinates to eastward columns and southward rows."""
    if "easting" not in data.coords or "northing" not in data.coords:
        raise ValueError(
            "The GRD does not expose regular easting/northing coordinates."
        )
    east = np.asarray(data.coords["easting"], dtype=float)
    north = np.asarray(data.coords["northing"], dtype=float)
    values = np.asarray(data.values, dtype=np.float64)
    if values.ndim != 2 or east.size < 2 or north.size < 2:
        raise ValueError("The GRD is not a two-dimensional regular grid.")
    if east[1] < east[0]:
        east, values = east[::-1], np.fliplr(values)
    if north[1] > north[0]:
        north, values = north[::-1], np.flipud(values)
    dx, dy = abs(float(east[1] - east[0])), abs(float(north[1] - north[0]))
    if not np.allclose(np.diff(east), dx) or not np.allclose(
        np.abs(np.diff(north)), dy
    ):
        raise ValueError("The GRD coordinates are not evenly spaced.")
    return east, north, values, dx, dy
