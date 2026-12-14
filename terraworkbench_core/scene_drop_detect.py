"""Bounded, QGIS-independent inspection of files offered to the 3D scene."""

from dataclasses import dataclass, field
import csv
import json
from math import isfinite
from pathlib import Path
import re
import shlex
import struct
import zipfile


TEXT_LIMIT = 65536
TABLES = {".csv", ".txt", ".tsv"}
UBC_MODELS = {".mod", ".den", ".sus"}
INTENTS = {
    "x": ("x", "east", "easting", "este", "utmx", "longitude", "lon"),
    "y": ("y", "north", "northing", "norte", "utmy", "latitude", "lat"),
    "z": ("z", "elevation", "elev", "elevationm", "rl", "altitude", "height", "cota", "msnm"),
    "dx": ("dx", "xsize", "sizex", "xlength"),
    "dy": ("dy", "ysize", "sizey", "ylength"),
    "dz": ("dz", "zsize", "sizez", "zlength"),
    "value": ("value", "valor", "density", "densitycontrast", "densitycontrastgcm3",
              "susceptibility", "susceptibilitysi", "susceptibilitycgs", "resistivity", "grade"),
    "hole": ("holeid", "bhid", "dhid", "hole", "boreholeid", "drillholeid"),
    "depth": ("depth", "at", "md", "measureddepth", "profundidad"),
    "azimuth": ("azimuth", "azim", "azm", "azi"),
    "dip": ("dip", "inclination", "incl", "inc"),
    "from": ("from", "fromm", "depthfrom", "fromdepth", "desde"),
    "to": ("to", "tom", "depthto", "todepth", "hasta"),
}
REQUIRED = {"points": ("x", "y", "z"), "blocks": ("x", "y", "z", "dx", "dy", "dz", "value")}
DRILL_TABLES = {
    "intervals": ("hole", "from", "to"),
    "survey": ("hole", "depth", "azimuth", "dip"),
    "collar": ("hole", "x", "y", "z"),
}


@dataclass(frozen=True)
class Table:
    """Sampled table schema, proposed column roles and case-folded hole identifiers."""

    columns: tuple
    delimiter: str | None
    mapping: dict
    role: str
    holes: frozenset = frozenset()


@dataclass(frozen=True)
class Detection:
    """A detected dataset, its companion paths and provisional import metadata."""

    kind: str
    paths: tuple
    confidence: str = "high"
    tables: tuple = ()
    metadata: dict = field(default_factory=dict)
    cells: int | None = None
    issue: str = ""

    @property
    def path(self):
        """Return the primary path that identifies the dataset."""
        return self.paths[0]


def normalize(value):
    """Case-fold a field or unit name and discard non-ASCII alphanumerics."""
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def metadata_for(path):
    """Read the interchange or inversion JSON sidecar, within a fixed budget."""
    candidates = [path.with_suffix(path.suffix + ".json"), path.with_suffix(".json")]
    if path.suffix.lower() == ".npz":
        candidates.extend(path.parent / name for name in ("viewer_manifest.json", "run.json"))
    for candidate in candidates:
        try:
            with candidate.open("rb") as stream:
                data = json.loads(stream.read(TEXT_LIMIT).decode("utf-8-sig"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            continue
    return {}


def table_rows(lines, delimiter):
    """Yield quoted delimited rows or whitespace-separated rows."""
    if delimiter is not None:
        yield from csv.reader(lines, delimiter=delimiter)
    else:
        for line in lines:
            yield line.split()


def _numeric(rows, index):
    try:
        return bool(rows) and all(isfinite(float(row[index])) for row in rows)
    except (ValueError, IndexError):
        return False


def inspect_table(path):
    """Infer a schema and import role from a bounded sample of a text table."""
    with Path(path).open("rb") as stream:
        sample = stream.read(TEXT_LIMIT)
    encoding = "utf-8-sig" if sample.startswith(b"\xef\xbb\xbf") else "utf-8"
    lines = [line for line in sample.decode(encoding, errors="replace").splitlines() if line.strip()]
    if len(sample) == TEXT_LIMIT:
        lines = lines[:-1]
    if not lines:
        return Table((), None, {}, "mapping")
    delimiter = next((sep for sep in (",", ";", "\t") if sep in lines[0]), None)
    header, *rows = table_rows(lines[:17], delimiter)
    columns = tuple(name.strip() for name in header)
    normalized = [normalize(name) for name in columns]
    mapping = {}
    for key, aliases in INTENTS.items():
        indices = [index for index, name in enumerate(normalized) if name in aliases]
        if len(indices) == 1 and (key == "hole" or _numeric(rows, indices[0])):
            mapping[key] = columns[indices[0]]
    holes = frozenset()
    if "hole" in mapping:
        index = columns.index(mapping["hole"])
        holes = frozenset(row[index].strip().casefold() for row in rows if len(row) > index and row[index].strip())
    for kind, keys in (*DRILL_TABLES.items(), *reversed(tuple(REQUIRED.items()))):
        if all(key in mapping for key in keys):
            if kind == "points" and "value" not in mapping:
                attributes = [name for i, name in enumerate(columns)
                              if name not in mapping.values() and _numeric(rows, i)]
                if attributes:
                    mapping["value"] = attributes[0]
            return Table(columns, delimiter, mapping, kind, holes)
    return Table(columns, delimiter, mapping, "mapping")


def _siblings(path):
    return sorted((item.resolve() for item in path.parent.iterdir() if item.is_file() and item != path),
                  key=lambda item: (item.name.casefold(), item.name))


def _drill_set(path, table):
    candidates = [(path, table)]
    prefix = _drill_prefix(path)
    anchors = [table.role]
    for item in _siblings(path):
        if item.suffix.lower() not in TABLES:
            continue
        other = inspect_table(item)
        if other.role not in DRILL_TABLES:
            continue
        other_prefix = _drill_prefix(item)
        if prefix and other_prefix and other_prefix != prefix:
            continue
        if not (prefix and other_prefix == prefix) and table.holes and other.holes and not table.holes & other.holes:
            continue
        candidates.append((item, other))
        anchors.append(other.role)
    if not prefix and any(anchors.count(role) > 1 for role in ("collar", "survey")):
        # Multiple projects in the folder require an explicit multi-selection.
        return candidates[:1]
    return sorted(candidates, key=lambda pair: ("collar", "survey", "intervals").index(pair[1].role))


def _drill_prefix(path):
    return re.sub(r"(?i)(?:^|[ ._-])(?:collars?|surveys?|intervals?|assays?|lithology|litho)(?=$|[ ._-])",
                  "", path.stem).strip(" ._-").casefold()


def _ubc(path, metadata):
    siblings = _siblings(path)
    extensions = UBC_MODELS if path.suffix.lower() == ".msh" else {".msh"}
    peers = [item for item in siblings if item.suffix.lower() in extensions]
    matches = [item for item in peers if item.stem.casefold() == path.stem.casefold()] or peers
    if len(matches) != 1:
        return Detection("ubc", (path, *matches), "low", metadata=metadata, issue="ambiguous_pair")
    mesh, model = (path, matches[0]) if path.suffix.lower() == ".msh" else (matches[0], path)
    with mesh.open("rb") as stream:
        first = next((line.split(b"!")[0].split() for line in stream.read(4096).splitlines()
                      if line.split(b"!")[0].strip()), ())
    try:
        sizes = tuple(map(int, first))
        cells = sizes[0] * sizes[1] * sizes[2] if len(sizes) == 3 and min(sizes) > 0 else None
    except ValueError:
        cells = None
    return Detection("ubc", (model, mesh), "high" if cells else "medium",
                     metadata=dict(metadata_for(mesh), **metadata_for(model)), cells=cells)


def _detect(path):
    metadata = metadata_for(path)
    suffix = path.suffix.lower()
    with path.open("rb") as stream:
        sample = stream.read(TEXT_LIMIT)
    header = sample.decode("utf-8-sig", errors="replace")
    if suffix in TABLES:
        table = inspect_table(path)
        if table.role in DRILL_TABLES:
            candidates = _drill_set(path, table)
            return Detection("drillholes", tuple(p for p, _ in candidates), "high" if len(candidates) > 1 else "medium",
                             tuple(t for _, t in candidates), metadata)
        return Detection(table.role, (path,), "medium" if table.role == "mapping" else "high", (table,), metadata)
    if suffix in UBC_MODELS | {".msh"}:
        return _ubc(path, metadata)
    if suffix == ".vo" and re.search(r"(?im)^\s*GOCAD\s+Voxet\b", header):
        dependencies = []
        cells = None
        for line in header.splitlines():
            fields = line.strip().split(None, 1)
            if len(fields) != 2:
                continue
            if fields[0] == "PROP_FILE":
                tokens = shlex.split(fields[1], posix=False)
                if len(tokens) >= 2:
                    dependencies.append((path.parent / tokens[1].strip('"')).resolve())
            if fields[0] == "AXIS_N":
                dimensions = tuple(map(int, fields[1].split()[:3]))
                if len(dimensions) == 3 and min(dimensions) > 0:
                    cells = dimensions[0] * dimensions[1] * dimensions[2]
        missing = not dependencies or not all(item.is_file() for item in dependencies)
        return Detection("voxet", (path, *dependencies), "low" if missing else "high", metadata=metadata,
                         cells=cells, issue="missing_binary" if missing else "")
    if suffix == ".npz":
        with zipfile.ZipFile(path) as archive:
            if {"cell_centers.npy", "cell_widths.npy", "active.npy"} <= set(archive.namelist()):
                size = archive.getinfo("active.npy").file_size
                return Detection("inversion", (path,), metadata=metadata, cells=max(0, size - 128))
    if suffix == ".obj" and re.search(r"(?m)^\s*v\s+[-+.\d]", header):
        return Detection("obj", (path,), metadata=metadata)
    if suffix == ".ts" and re.search(r"(?im)^\s*GOCAD\s+TSurf\b", header):
        return Detection("tsurf", (path,), metadata=metadata)
    if suffix in {".las", ".laz"} and len(sample) >= 227 and sample[:4] == b"LASF":
        # ASPRS LAS public header (also retained by LAZ): Max Z and Min Z.
        maximum, minimum = struct.unpack_from("<dd", sample, 211)
        return Detection("cloud", (path,), metadata={**metadata, "las_z_bounds": [minimum, maximum]})
    if suffix == ".shp" and sample[:4] == b"\x00\x00\x27\x0a":
        return Detection("vector", (path,), metadata=metadata)
    if suffix == ".gpkg" and sample.startswith(b"SQLite format 3\x00"):
        return Detection("vector", (path,), metadata=metadata)
    if suffix in {".vtk", ".vtr", ".vts"} and ("vtk DataFile" in header[:100] or "<VTKFile" in header):
        return Detection("vtk", (path,), metadata=metadata)
    if suffix in {".nc", ".nc4"} and sample.startswith((b"CDF", b"\x89HDF")):
        return Detection("netcdf", (path,), "medium", metadata=metadata)
    kinds = {".geosoft_voxel": "gx_voxel", ".grd": "grid", ".gxf": "grid", ".tif": "raster", ".tiff": "raster",
             ".asc": "raster", ".dem": "raster", ".img": "raster", ".png": "raster", ".jpg": "raster",
             ".jpeg": "raster", ".jp2": "raster", ".ply": "mesh", ".stl": "mesh"}
    kind = kinds.get(suffix, "unknown")
    return Detection(kind, (path,), "medium" if kind != "unknown" else "low", metadata=metadata)


def detect_files(paths):
    """Return one proposal per dataset, coalescing explicitly dropped companions."""
    result, used = [], set()
    for path in dict.fromkeys(Path(item).resolve() for item in paths):
        if path in used:
            continue
        try:
            detection = _detect(path)
        except (OSError, ValueError, zipfile.BadZipFile):
            detection = Detection("unknown", (path,), "low", issue="unreadable")
        result.append(detection)
        used.update(detection.paths if not detection.issue else (path,))
    binary = {item for detection in result if detection.kind == "voxet" for item in detection.paths[1:]}
    return [d for d in result if d.path not in binary or d.kind != "unknown"]
