"""Array readers and display budgets for interchange datasets."""

from dataclasses import dataclass
from itertools import islice
import math
import shlex

import numpy as np

from .inversion_scene import checkpoint
from .inversion_viewer import InversionModel, load_inversion_result
from .scene_drop_detect import normalize, table_rows


CELL_BUDGET = 500_000
FACE_BUDGET = 60_000


@dataclass(frozen=True)
class Attribute:
    """Canonical attribute name, physical units and input conversion factor."""

    name: str
    units: str
    factor: float = 1.


def attribute_for(name, units="", density=""):
    """Canonicalize scalar values and keep the density interpretation explicit."""
    code = normalize(name)
    unit = normalize(units.replace("³", "3"))
    if "suscept" in code or unit in {"cgs", "si"}:
        if unit == "cgs" or not unit and code.endswith("cgs"):
            return Attribute("susceptibility", "SI", 4 * math.pi)
        if unit == "si" or not unit and code.endswith("si"):
            return Attribute("susceptibility", "SI")
        raise ValueError("Choose susceptibility SI or cgs")
    if "density" in code or density:
        density = density or ("contrast" if "contrast" in code else "absolute" if "absolute" in code else "")
        if density not in {"contrast", "absolute"} or unit not in {"gcm3", "kgm3"}:
            raise ValueError("Choose density contrast or absolute density and its units")
        return Attribute("density" if density == "contrast" else "absolute_density", "g/cm³",
                         .001 if unit == "kgm3" else 1.)
    return Attribute(name or "value", units or "1")


def table_values(path, table, columns, *, cancel=None, attributes=None):
    """Read chosen numeric columns while preserving quoted CSV and row identity."""
    indices = [table.columns.index(name) for name in columns]
    values = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = table_rows((line for line in stream if line.strip()), table.delimiter)
        next(rows, None)
        for i, row in enumerate(rows, 2):
            if i % 8192 == 0:
                checkpoint(cancel)
            try:
                values.append(tuple(float(row[j]) for j in indices))
                if attributes is not None:
                    attributes.append(dict(zip(table.columns, row)))
            except (IndexError, ValueError) as error:
                raise ValueError(f"{path.name}, row {i}: invalid numeric field") from error
    checkpoint(cancel)
    if not values:
        raise ValueError("No numeric rows")
    return np.asarray(values)


def lattice(axes, sizes, values, *, budget=CELL_BUDGET):
    """Subsample a tensor grid before creating its cell boxes and spatial index."""
    values = np.asarray(values)
    shape = tuple(len(axis) for axis in axes)
    if values.shape != shape:
        raise ValueError("Volume dimensions do not match its coordinates")
    stride = max(1, math.ceil((values.size / budget) ** (1 / 3)))
    while math.prod(math.ceil(n / stride) for n in shape) > budget:
        stride += 1
    selected = tuple(np.arange(0, size, stride) for size in shape)
    # Keep original cell edges as the support of each sampled interval.
    coordinates, widths = [], []
    for axis, size, indices in zip(axes, sizes, selected):
        axis, size = np.asarray(axis), np.broadcast_to(size, len(axis))
        lo, hi = axis - size / 2, axis + size / 2
        ends = np.r_[indices[1:] - 1, len(axis) - 1]
        lower = np.minimum(lo[indices], lo[ends])
        upper = np.maximum(hi[indices], hi[ends])
        coordinates.append((lower + upper) / 2)
        widths.append(upper - lower)
    def grid(vectors):
        return np.column_stack([array.ravel() for array in np.meshgrid(*vectors, indexing="ij")])

    return grid(coordinates), grid(widths), values[np.ix_(*selected)].ravel()


def read_ubc(model, mesh):
    """Reuse the discretize UBC readers used by the inversion pipeline."""
    from discretize import TensorMesh, TreeMesh

    with mesh.open(encoding="ascii") as stream:
        rows = (line.split("!")[0].split() for line in stream)
        header = list(islice((row for row in rows if row), 6))
    if len(header) < 5 or len(header[0]) != 3:
        raise ValueError("Expected a three-dimensional UBC mesh")
    octree = (len(header[2]) == 3 and len(header[3]) == 1 and header[3][0].isdigit()
              and len(header[4]) == 4 and all(value.isdigit() for value in header[4])
              and (len(header) > 5 or int(header[3][0]) == 1))
    grid = (TreeMesh if octree else TensorMesh).read_UBC(str(mesh))
    values = np.asarray(grid.read_model_UBC(str(model))).reshape(-1)
    if isinstance(grid, TensorMesh):
        return lattice((grid.cell_centers_x, grid.cell_centers_y, grid.cell_centers_z), grid.h,
                       values.reshape(grid.shape_cells, order="F"))
    return grid.cell_centers, grid.h_gridded, values


def read_voxet(detection, property_id=""):
    """Read a bounded axis-aligned Voxet lattice and its selected float32 property."""
    geometry, properties = {}, {}
    with detection.path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip().startswith(("AXIS_", "PROP_", "PROPERTY ")):
                continue
            fields = shlex.split(line, posix=False)
            if fields[0].startswith("AXIS_"):
                geometry[fields[0]] = fields[1:]
            else:
                properties.setdefault(fields[1], {})[fields[0]] = fields[2].strip('"')
    prop = properties[property_id or next(iter(properties))]
    if (prop.get("PROP_FORMAT", "RAW") != "RAW" or prop.get("PROP_ETYPE", "IEEE") != "IEEE"
            or prop.get("PROP_ESIZE", "4") != "4"):
        raise ValueError("Voxet requires an external RAW IEEE float32 property")
    matrix = np.array([geometry[f"AXIS_{axis}"] for axis in "UVW"], dtype=float)
    if not np.array_equal(matrix, np.diag(matrix.diagonal())):
        raise ValueError("Rotated or skewed Voxet needs resampling before import")
    origin = np.array(geometry["AXIS_O"], dtype=float)
    shape = tuple(map(int, geometry["AXIS_N"]))
    if len(shape) != 3 or min(shape) < 2:
        raise ValueError("Voxet must have at least two samples per axis")
    lower = np.asarray(geometry.get("AXIS_MIN", [0, 0, 0]), dtype=float)
    upper = np.asarray(geometry.get("AXIS_MAX", [1, 1, 1]), dtype=float)
    axes = [center + scale * np.linspace(lo, hi, n)
            for center, scale, lo, hi, n in zip(origin, matrix.diagonal(), lower, upper, shape)]
    widths = [abs(axis[1] - axis[0]) for axis in axes]
    binary = (detection.path.parent / prop["PROP_FILE"]).resolve()
    if binary not in detection.paths[1:]:
        raise ValueError("Undetected Voxet companion file")
    offset = int(prop.get("PROP_OFFSET", "0"))
    if offset < 0 or binary.stat().st_size < offset + math.prod(shape) * 4:
        raise ValueError("Incomplete Voxet binary")
    values = np.memmap(binary, dtype=">f4", mode="r", offset=offset, shape=shape, order="F")
    centers, widths, values = lattice(axes, widths, values)
    values = values.astype(float)
    if "PROP_NO_DATA_VALUE" in prop:
        values[values == np.float32(prop["PROP_NO_DATA_VALUE"])] = np.nan
    return centers, widths, values


def read_volume(detection, options, cancel=None):
    """Read a supported volume into the canonical inversion model representation."""
    kind = detection.kind
    attr = (None if kind == "inversion" else
            attribute_for(options["attribute"], options["units"], options["density"]))
    if kind == "inversion":
        model = load_inversion_result(detection.path)
        name = options["attribute"] or next(iter(model.properties))
        if name not in model.properties:
            raise ValueError(f"Unknown model property: {name}")
        centers, widths, values = model.centers, model.widths, model.properties[name]
        attr = Attribute(name, model.units[name])
    elif kind == "ubc":
        centers, widths, values = read_ubc(*detection.paths)
    elif kind == "voxet":
        centers, widths, values = read_voxet(detection, options.get("variable", ""))
    elif kind == "blocks":
        table = detection.tables[0]
        keys = ("x", "y", "z", "dx", "dy", "dz", "value")
        data = table_values(detection.path, table, [options["mapping"][key] for key in keys], cancel=cancel)
        centers, widths, values = data[:, :3], data[:, 3:6], data[:, 6]
    else:
        raise ValueError(f"Unknown volume: {kind}")
    return volume_model(centers, widths, values, attr, options, cancel=cancel)


def volume_model(centers, widths, values, attribute, options, *, cancel=None):
    """Build a bounded, metre-based volume with a mask for finite active cells."""
    checkpoint(cancel)
    selection = slice(None, None, max(1, math.ceil(len(values) / CELL_BUDGET)))
    values = np.asarray(values[selection], float) * attribute.factor
    centers = canonical_xyz(centers[selection], options)
    widths = np.asarray(widths[selection], float).copy()
    widths[:, 2] *= options.get("z_factor", 1.)
    active = np.isfinite(values) & (np.abs(values) < 1e30)
    return InversionModel(centers, widths, active, {attribute.name: values},
                          {attribute.name: attribute.units}, options["crs"])


def canonical_xyz(points, options):
    """Convert the vertical column to metres with positive Z upward."""
    result = np.array(points, dtype=float, copy=True)
    sign = -1 if options["vertical"] in {"surface_depth", "collar_depth"} else 1
    result[..., 2] *= options.get("z_factor", 1.) * sign
    return result


def read_surface(path, kind, *, cancel=None):
    """Read triangular GOCAD TSurf or polygonal Wavefront OBJ geometry."""
    vertices, faces = {}, []
    obj_count = 0
    with path.open(encoding="utf-8-sig") as stream:
        for i, line in enumerate(stream):
            if i % 4096 == 0:
                checkpoint(cancel)
            fields = line.split("#", 1)[0].split()
            if not fields:
                continue
            tag, *data = fields
            if kind == "obj" and tag == "v":
                obj_count += 1
                vertices[obj_count] = tuple(map(float, data[:3]))
            elif kind == "obj" and tag == "f":
                indices = [int(token.split("/")[0]) for token in data]
                faces.append([value if value > 0 else obj_count + value + 1 for value in indices])
            elif kind == "tsurf" and tag in {"VRTX", "PVRTX"}:
                vertices[int(data[0])] = tuple(map(float, data[1:4]))
            elif kind == "tsurf" and tag in {"ATOM", "PATOM"}:
                vertices[int(data[0])] = int(data[1])
            elif kind == "tsurf" and tag == "TRGL":
                faces.append(list(map(int, data[:3])))
    ids = {id_: index for index, id_ in enumerate(vertices)}
    for id_, value in vertices.items():
        visited = {id_}
        while isinstance(value, int):
            if value in visited:
                raise ValueError("Cyclic TSurf vertex alias")
            visited.add(value)
            value = vertices[value]
        vertices[id_] = value
    points = np.asarray(list(vertices.values()), dtype=float)
    triangles = np.asarray([(ids[face[0]], ids[a], ids[b]) for face in faces
                            for a, b in zip(face[1:], face[2:])], dtype=int)
    if points.ndim != 2 or points.shape[1] != 3 or not len(triangles) or not np.isfinite(points).all():
        raise ValueError("No valid mesh triangles")
    return mesh_lod(points, triangles, cancel=cancel)


def mesh_lod(points, triangles, *, budget=FACE_BUDGET, cancel=None):
    """Coalesce nearby vertices and remove collapsed and duplicate faces."""
    if len(triangles) <= budget:
        return points, triangles
    minimum = points.min(axis=0)
    span = float(np.ptp(points, axis=0).max())
    if span <= 0:
        raise ValueError("The surface has no spatial extent")
    divisions = max(2, round(budget ** .5))
    while divisions >= 2:
        checkpoint(cancel)
        grid = np.floor((points - minimum) * (divisions / span)).astype(np.int64)
        keys = (grid[:, 0] * (divisions + 1) + grid[:, 1]) * (divisions + 1) + grid[:, 2]
        _, representatives, inverse = np.unique(keys, return_index=True, return_inverse=True)
        faces = inverse[triangles]
        keep = (faces[:, 0] != faces[:, 1]) & (faces[:, 0] != faces[:, 2]) & (faces[:, 1] != faces[:, 2])
        faces = faces[keep]
        _, unique = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
        if 0 < len(unique) <= budget:
            return points[representatives], faces[np.sort(unique)]
        if not len(unique):
            break
        divisions = int(divisions * .75)
    raise ValueError("The surface cannot be reduced to the selected triangle budget")
