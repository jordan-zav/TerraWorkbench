"""Convert scene drop proposals to durable QGIS data using worker-safe readers."""

from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace
import uuid

import numpy as np
from osgeo import gdal, ogr, osr

from ..terraworkbench_core.inversion_cartography import DrapedSurface, DrapeGrid, cage_graduations, grid_north
from ..terraworkbench_core.inversion_scene import SceneCancelled, Surface, checkpoint, mesh_box
from ..terraworkbench_core.inversion_viewer import ColorState, default_thresholds
from ..terraworkbench_core.scene_drop_read import (
    attribute_for, canonical_xyz, lattice, mesh_lod, read_surface, read_volume, table_values, volume_model,
)
from ..terraworkbench_core.scene_raster_style import raster_product
from .inversion_cartography import cage_label_lines
from .inversion_scene import build_display_record, write_scene
from .scene_raster_kind import is_image


VOLUMES = frozenset(("blocks", "ubc", "voxet", "vtk", "netcdf", "gx_voxel", "inversion"))
BLOCK_DISPLAY_LIMIT = 4000
MESHES = frozenset(("obj", "tsurf", "mesh"))
SURFACES = MESHES | {"grid", "raster"}
MESH_COLORS = ("#bf793e", "#247eac", "#7753a0", "#32865c", "#ba4e63",
               "#387f7d", "#9c812b", "#6b7698")


def name_asset_legend(record, source):
    if record["property"] == "value":
        source = Path(source)
        if record.get("import_kind") in MESHES:
            record["legend_name"] = source.name
            record.pop("legend_constant", None)
            record["legend_categorical"] = True
        else:
            record.setdefault("legend_name", source.stem)


def assign_mesh_color(record, scene_records):
    """Set a stable, unused swatch for a propertyless surface in this scene."""
    if not record.get("legend_categorical") or record.get("mesh_color"):
        return False
    assigned = [item["mesh_color"] for item in scene_records if item.get("mesh_color")]
    color = next((color for color in MESH_COLORS if color not in assigned),
                 MESH_COLORS[len(assigned) % len(MESH_COLORS)])
    state = record["color_state"]
    low, high = state.limits
    record["color_state"] = replace(state, ramp="custom", stops=((low, color), (high, color)))
    record["mesh_color"] = color
    return True


def spatial_ref(definition):
    srs = osr.SpatialReference()
    if not definition or srs.SetFromUserInput(definition) != 0:
        raise ValueError("Invalid CRS")
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return srs


def native_metadata(detection):
    """Inspect providers without loading data or guessing a horizontal datum."""
    data = dict(detection.metadata)
    if detection.kind not in {"raster", "grid", "vector", "netcdf"}:
        return data
    flags = gdal.OF_VECTOR if detection.kind == "vector" else gdal.OF_RASTER
    if detection.kind == "netcdf":
        flags = gdal.OF_MULTIDIM_RASTER
    ds = gdal.OpenEx(str(detection.path), flags | gdal.OF_READONLY)
    if ds is None:
        if detection.kind == "grid":
            from .data_import import read_sidecar_metadata

            epsg = read_sidecar_metadata(detection.path).get("EPSG", "")
            if str(epsg).isdigit():
                data.setdefault("crs", f"EPSG:{epsg}")
            data["raster_product"] = raster_product(detection.path.stem, data.get("value_units", ""))
        return data
    if detection.kind == "vector":
        layer = next((layer for layer in ds if ogr.GT_HasZ(layer.GetGeomType())), None)
        srs = layer.GetSpatialRef() if layer else None
    elif detection.kind == "netcdf":
        array = netcdf_array(ds)
        srs = array.GetSpatialRef()
        data["cells"] = math.prod(dim.GetSize() for dim in array.GetDimensions())
        if array.GetUnit():
            data.setdefault("value_units", array.GetUnit())
    else:
        srs = ds.GetSpatialRef()
        data["image"] = is_image(ds)
        band = ds.GetRasterBand(1)
        if units := (band.GetUnitType() if band else "") or ds.GetMetadataItem("TW_UNIT"):
            data.setdefault("value_units", units)
        if not data["image"]:
            names = " ".join(filter(None, (detection.path.stem, band.GetDescription() if band else None)))
            data["raster_product"] = raster_product(names, data.get("value_units", ""))
        data.setdefault("vertical_datum", ds.GetMetadataItem("VERTICAL_DATUM"))
        if ds.GetMetadataItem("VERTICAL_REFERENCE"):
            data.setdefault("vertical_reference", ds.GetMetadataItem("VERTICAL_REFERENCE"))
    if srs is not None:
        data.setdefault("crs", srs.ExportToWkt())
        if srs.IsCompound():
            data.setdefault("vertical_reference", "orthometric")
        elif srs.GetAxesCount() == 3 and srs.IsGeographic():
            data.setdefault("vertical_reference", "ellipsoidal")
    return data


def cache_key(detection, options):
    """Invalidate baked geometry if sources, sidecars or import settings change."""
    files = []
    for path in detection.paths:
        for candidate in (path, path.with_suffix(".json"), path.with_suffix(path.suffix + ".json"),
                          path.with_suffix(".prj"), path.with_suffix(".xml"), path.with_suffix(".dbf"),
                          path.with_suffix(".shx"), path.with_suffix(path.suffix + ".xml")):
            if candidate.is_file():
                stat = candidate.stat()
                files.append((str(candidate), stat.st_size, stat.st_mtime_ns))
    version = 2 if detection.kind in {"grid", "raster"} | VOLUMES else 1
    value = json.dumps([version, detection.kind, detection.metadata, files, options], sort_keys=True)
    return hashlib.sha256(value.encode()).hexdigest()


def _model(points, crs, attribute, values):
    bounds = np.stack((points.min(axis=0), points.max(axis=0)))
    # Planar surfaces and collinear points still need a usable camera extent.
    pad = np.maximum(1. - np.ptp(bounds, axis=0), 0.) / 2
    bounds += np.stack((-pad, pad))
    return SimpleNamespace(bounds=bounds, crs=crs, properties={attribute.name: np.asarray(values)},
                           units={attribute.name: attribute.units}, metadata={})


def _context(title, attr, kind, records, attrs):
    state = ColorState.from_values("context", [record[1] for record in records])
    return SimpleNamespace(title=title, field=attr.name, geometry=kind, records=records,
                           attributes=attrs, state=state, category="import")


def _transform(points, options):
    """Apply an explicitly selected PROJ operation, followed by XY reprojection."""
    if options.get("vertical_pipeline"):
        from pyproj import Transformer

        operation = Transformer.from_pipeline(options["vertical_pipeline"])
        xyz = operation.transform(*points.T, errcheck=True)
        points = np.asarray(xyz).T
    source = spatial_ref(options.get("pipeline_crs") or options["crs"])
    target = spatial_ref(options["scene_crs"])
    source.StripVertical()
    target.StripVertical()
    if source.IsSame(target):
        return points
    transform = osr.CoordinateTransformation(source, target)
    points = points.copy()
    points[:, :2] = np.asarray(transform.TransformPoints(points[:, :2]))[:, :2]
    return points


def _table_points(detection, options, cancel):
    table = detection.tables[0]
    mapping = options["mapping"]
    fields = [mapping[key] for key in ("x", "y", "z")]
    value = mapping.get("value", "")
    attributes = []
    data = table_values(detection.path, table, fields + ([value] if value else []), cancel=cancel,
                        attributes=attributes)
    attr = attribute_for(value, options["units"], options["density"])
    stride = max(1, math.ceil(len(data) / 20_000))
    data = data[::stride]
    points = _transform(canonical_xyz(data[:, :3], options), options)
    values = data[:, 3] * attr.factor if value else np.zeros(len(data))
    valid = np.isfinite(points).all(axis=1) & np.isfinite(values)
    return points[valid], values[valid], attr, [row for row, keep in zip(attributes[::stride], valid) if keep]


def _raster_surface(path, options, cancel):
    from .scene_context import dem_surface

    ds = gdal.OpenEx(str(path), gdal.OF_RASTER)
    if is_image(ds):
        raise ValueError("A colour raster must be placed as a map.")
    if ds is None or ds.GetGeoTransform(can_return_null=True) is None:
        raise ValueError("Raster has no usable affine transform")
    west, dx, rx, north, ry, dy = ds.GetGeoTransform()
    if rx or ry:
        raise ValueError("Warp the rotated DEM to a north-up grid")
    sample_limit = options.get("raster_limit", 160)
    nx, ny = min(ds.RasterXSize, sample_limit), min(ds.RasterYSize, sample_limit)
    band = ds.GetRasterBand(1)
    values = band.ReadAsArray(buf_xsize=nx, buf_ysize=ny).astype(float)
    nodata = band.GetNoDataValue()
    if nodata is not None:
        values[values == nodata] = np.nan
    values = values * (band.GetScale() or 1.) + (band.GetOffset() or 0.)
    x = west + (np.arange(nx) + .5) * dx * ds.RasterXSize / nx
    y = north + (np.arange(ny) + .5) * dy * ds.RasterYSize / ny
    ix, iy = np.argsort(x), np.argsort(y)
    checkpoint(cancel)
    surface = dem_surface(DrapeGrid(x[ix], y[iy], values[np.ix_(iy, ix)], path.stem, "m"))
    return _transform(canonical_xyz(surface.vertices, options), options), surface.faces


def _vectors(path, options, cancel):
    ds = gdal.OpenEx(str(path), gdal.OF_VECTOR)
    if ds is None:
        raise ValueError("Cannot read vector dataset")
    for layer in ds:
        if not ogr.GT_HasZ(layer.GetGeomType()):
            continue
        kind = ogr.GT_Flatten(layer.GetGeomType())
        if kind in {ogr.wkbPoint, ogr.wkbMultiPoint, ogr.wkbLineString, ogr.wkbMultiLineString}:
            yield from _vector_parts(layer, options, cancel)
        else:
            raise ValueError("Use PointZ or LineStringZ, or export polygon faces as OBJ/TSurf")


def _vector_parts(layer, options, cancel):
    stride = max(1, math.ceil(layer.GetFeatureCount() / 20_000))
    for index, feature in enumerate(layer):
        if index % 1024 == 0:
            checkpoint(cancel)
        if index % stride or feature.GetGeometryRef() is None:
            continue
        geometry = feature.GetGeometryRef().GetLinearGeometry()
        parts = list(geometry) if geometry.GetGeometryCount() else (geometry,)
        for part in parts:
            points = np.asarray(part.GetPoints())
            if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
                continue
            yield _transform(canonical_xyz(points, options), options), feature.items()


def netcdf_array(dataset, name=""):
    group = dataset.GetRootGroup()
    arrays = [group.OpenMDArray(item) for item in group.GetMDArrayNames()]
    candidates = [array for array in arrays if len(array.GetDimensions()) == 3
                  and (not name or array.GetName() == name)]
    if len(candidates) != 1:
        raise ValueError("Select one three-dimensional NetCDF variable")
    return candidates[0]


def _netcdf(path, variable):
    ds = gdal.OpenEx(str(path), gdal.OF_MULTIDIM_RASTER)
    if ds is None:
        raise ValueError("Multidimensional NetCDF reader unavailable")
    array = netcdf_array(ds, variable)
    dims = array.GetDimensions()
    aliases = ({"x", "easting", "lon", "longitude"}, {"y", "northing", "lat", "latitude"},
               {"z", "height", "depth", "elevation", "altitude", "level"})
    order = [next((i for i, dim in enumerate(dims) if dim.GetName().lower() in names), -1) for names in aliases]
    if sorted(order) != [0, 1, 2] or any(dims[i].GetIndexingVariable() is None for i in order):
        raise ValueError("NetCDF requires explicit X, Y and Z indexing variables")
    axes = [np.asarray(dims[i].GetIndexingVariable().ReadAsArray(), dtype=float) for i in order]
    if any(len(axis) < 2 or not np.allclose(np.diff(axis), axis[1] - axis[0]) for axis in axes):
        raise ValueError("NetCDF requires uniformly spaced XYZ coordinates")
    values = array.ReadAsArray().astype(float).transpose(order)
    nodata = array.GetNoDataValueAsDouble()
    if nodata is not None:
        values[values == nodata] = np.nan
    values = values * (array.GetScale() or 1.) + (array.GetOffset() or 0.)
    return lattice(axes, [abs(axis[1] - axis[0]) for axis in axes], values)


def _vtk(path, variable, cancel):
    try:
        from vtkmodules.util.numpy_support import vtk_to_numpy
        from vtkmodules.vtkIOLegacy import vtkDataSetReader
        from vtkmodules.vtkIOXML import vtkXMLRectilinearGridReader, vtkXMLStructuredGridReader
    except ImportError as error:
        raise ValueError("VTK Python reader unavailable; export to UBC or GOCAD Voxet") from error
    reader = {".vtk": vtkDataSetReader, ".vtr": vtkXMLRectilinearGridReader,
              ".vts": vtkXMLStructuredGridReader}[path.suffix.lower()]()
    reader.SetFileName(str(path))
    reader.Update()
    grid = reader.GetOutput()
    scalars = grid.GetCellData().GetArray(variable) if variable else grid.GetCellData().GetScalars()
    if scalars is None or scalars.GetNumberOfComponents() != 1:
        raise ValueError("Select a scalar cell variable in the VTK dataset")
    values = vtk_to_numpy(scalars)
    bounds = np.empty((len(values), 6))
    for index in range(len(values)):
        if index % 4096 == 0:
            checkpoint(cancel)
        cell = grid.GetCell(index)
        bbox = np.reshape(cell.GetBounds(), (3, 2))
        samples = np.array([cell.GetPoints().GetPoint(k) for k in range(cell.GetNumberOfPoints())])
        if len(samples) != 8 or not np.all(np.isclose(samples, bbox[:, 0]) | np.isclose(samples, bbox[:, 1])):
            raise ValueError("VTK requires axis-aligned volumetric cells")
        bounds[index] = bbox.ravel()
    return (bounds[:, ::2] + bounds[:, 1::2]) / 2, bounds[:, 1::2] - bounds[:, ::2], values


def _promote_volume(detection, options, path, cancel):
    kind = detection.kind
    if kind in {"netcdf", "vtk", "gx_voxel"}:
        if kind == "netcdf":
            arrays = _netcdf(detection.path, options["variable"])
        elif kind == "vtk":
            arrays = _vtk(detection.path, options["variable"], cancel)
        else:
            from .scene_drop_gx import read_voxel

            arrays = read_voxel(detection.path, path.parent, options["gx"], cancel,
                                depth=options["vertical"].endswith("_depth"))
        model = volume_model(*arrays, attribute_for(options["attribute"], options["units"], options["density"]),
                             options, cancel=cancel)
    else:
        model = read_volume(replace(detection, kind=options["kind"]), options, cancel=cancel)
    source_crs = spatial_ref(model.crs)
    source_crs.StripVertical()
    if not source_crs.IsSame(spatial_ref(options["scene_crs"])):
        raise ValueError("Reproject volumetric cells to the scene CRS before import")
    model.crs = options["scene_crs"]
    if options.get("vertical_pipeline"):
        raise ValueError("Vertical grid conversion can deform cell boxes. Export and resample first.")
    key = next(iter(model.properties))
    values = model.properties[key]
    controls = {"stride": 1, "limit": 12_000, "voxel_size": float(np.median(model.widths.min(axis=1)))}
    kind = options["representation"]
    if options["kind"] == "blocks" and kind != "voxels" and np.count_nonzero(model.active) <= BLOCK_DISPLAY_LIMIT:
        finite = values[model.active & np.isfinite(values)]
        if not finite.size:
            raise ValueError("No finite block values")
        record = build_display_record(model, key, "blocks", [float(finite.min())], path,
                                      controls={**controls, "limit": BLOCK_DISPLAY_LIMIT},
                                      exaggeration=options["ve"], pivot=options["pivot"], cancel=cancel)
        record["block_range"] = [float(finite.min()), float(finite.max())]
        return model, record
    if kind == "blocks":
        kind = "voxels"
    if kind == "surfaces":
        levels = default_thresholds(values, key)
        span = np.ptp(model.bounds, axis=0)
        controls["resolution"] = np.maximum(model.widths.min(axis=0), span / 80).tolist()
        try:
            record = build_display_record(model, key, kind, levels, path, controls=controls,
                                          exaggeration=options["ve"], pivot=options["pivot"], cancel=cancel)
        except ValueError as error:
            if "triangle limit" not in str(error):
                raise
            controls["resolution"] = (np.asarray(controls["resolution"]) * 2).tolist()
            record = build_display_record(model, key, kind, levels, path, controls=controls,
                                          exaggeration=options["ve"], pivot=options["pivot"], cancel=cancel)
        if any(name == "isosurfaces" for name, _ in record["layers"]):
            return model, record
        path = path.with_name(path.stem + "-cells.gpkg")
    levels = default_thresholds(values, key, surfaces=False)
    record = build_display_record(model, key, "voxels", levels, path, controls=controls,
                                  exaggeration=options["ve"], pivot=options["pivot"], cancel=cancel)
    return model, record


def _surface_data(detection, options, path, cancel):
    kind = detection.kind
    if kind in {"obj", "tsurf"}:
        points, faces = read_surface(detection.path, kind, cancel=cancel)
        return _transform(canonical_xyz(points, options), options), faces
    if kind == "mesh":
        try:
            import meshio
        except ImportError as error:
            raise ValueError("PLY/STL requires meshio; export to OBJ") from error
        mesh = meshio.read(detection.path)
        faces = mesh.get_cells_type("triangle")
        points, faces = mesh_lod(mesh.points, faces, cancel=cancel)
        return _transform(canonical_xyz(points, options), options), faces
    raster_path = detection.path
    if kind == "grid":
        from .data_import import import_survey_grid

        raster_path, _ = import_survey_grid(raster_path, path.with_suffix(".tif"))
    return _raster_surface(Path(raster_path), options, cancel)


def build_asset(detection, options, cache, *, cancel=None):
    """One durable, cached result. Publish only after successful completion."""
    checkpoint(cancel)
    if options["kind"] == "planar_map":
        from .scene_planar import planar_asset

        scene = dict(crs=options["scene_crs"], pivot=options["pivot"], ve=options["ve"],
                     vertical=options.get("target_vertical") or options["vertical"])
        return planar_asset(detection.path, cache, options["placement"], scene, cancel=cancel)
    key = cache_key(detection, options)
    descriptor = cache / f"{key}.json"
    if descriptor.is_file():
        packed = json.loads(descriptor.read_text(encoding="utf-8"))
        if Path(packed["record"]["path"]).is_file():
            return packed
    path = cache / f"{key[:16]}-{uuid.uuid4().hex[:8]}.gpkg"
    source = detection.path
    kind = options["kind"]
    if kind in VOLUMES:
        model, record = _promote_volume(detection, options, path, cancel)
        checkpoint(cancel)
        # Display geometry can be sampled or replaced by isosurfaces. Retain the
        # canonical active XYZ and scalar values alongside its GeoPackage.
        active = model.active
        points_path = Path(record["path"]).with_suffix(".points.npz")
        np.savez_compressed(points_path, xyz=model.centers[active], values=model.properties[record["property"]][active])
        record["active_points"] = True
        category = "volumes"
    else:
        contexts, surfaces, drape = [], [], None
        if kind in SURFACES:
            points, faces = _surface_data(detection, options, path, cancel)
            if not len(faces):
                raise ValueError("No triangles in selected surface")
            attr = attribute_for("elevation", "m") if kind in {"grid", "raster"} else attribute_for("")
            values = points[:, 2] if kind in {"grid", "raster"} else np.ones(len(points))
            if kind in {"grid", "raster"}:
                drape = DrapedSurface(points, faces, values, (), detection.metadata.get("title") or source.stem, "m")
            else:
                surfaces = [Surface(points, faces, 1.)]
            category = "surfaces"
        elif kind == "points":
            points, values, attr, attributes = _table_points(detection, options, cancel)
            if not len(points):
                raise ValueError("No finite XYZ points")
            contexts.append(_context(source.stem, attr, "point",
                                     [([p], v, i) for i, (p, v) in enumerate(zip(points, values))],
                                     dict(enumerate(attributes))))
            category = "points"
        elif kind == "vector":
            items = list(_vectors(source, options, cancel))
            if not items:
                raise ValueError("No PointZ or LineStringZ features found")
            points = np.vstack([points for points, _ in items])
            values, attr = [0.], attribute_for("")
            for kind, matches in (("point", lambda p: len(p) == 1), ("line", lambda p: len(p) > 1)):
                rows = [(p, a) for p, a in items if matches(p)]
                if rows:
                    contexts.append(_context(source.stem, attr, kind,
                                             [(p, 0., i) for i, (p, _) in enumerate(rows)],
                                             {i: {key: value if isinstance(value, (int, float, str, bool))
                                                  or value is None else str(value) for key, value in attrs.items()}
                                              for i, (_, attrs) in enumerate(rows)}))
            category = "context"
        else:
            raise ValueError(f"Unsupported input: {kind}")
        model = _model(points, options["scene_crs"], attr, values)
        scene = {"box": mesh_box(model), "north": grid_north(model.bounds),
                 "graduations": tuple(cage_graduations(model.bounds)),
                 "context": contexts, "surfaces": surfaces, "voxels": None, "vectors": None,
                 "terrain": None, "drape": drape, "property": attr.name, "units": attr.units}
        record = write_scene(scene, model, path, exaggeration=options["ve"], pivot=options["pivot"],
                             label_lines=cage_label_lines(model.bounds, "elevation"), cancel=cancel)
    from dataclasses import asdict

    state = record.get("color_state") or ColorState.from_values(
        record["property"], model.properties[record["property"]])
    record["imported"] = True
    record["import_kind"] = kind
    if kind in {"grid", "raster"}:
        record["terrain_raster"] = True
        attribution = detection.metadata.get("attribution")
        if attribution:
            record["terrain_attribution"] = attribution
            record["terrain_vertical_datum"] = detection.metadata.get("vertical_datum")
    if record["property"] != "value":
        record["legend_name"] = record["property"]
    finite = np.asarray(model.properties[record["property"]])
    finite = finite[np.isfinite(finite)]
    if finite.size and finite.min() == finite.max():
        record["legend_constant"] = float(finite[0])
    name_asset_legend(record, source)
    record["color_state"] = state
    record.pop("export_surfaces", None)
    for name in ("color_state", "drape_state"):
        if record.get(name) is not None:
            record[name] = asdict(record[name])
    record["context"] = {name: [*value[:3], asdict(value[3])] for name, value in record["context"].items()}
    packed = {"record": record, "bounds": model.bounds.tolist(), "crs": model.crs, "category": category,
              "vertical": options.get("target_vertical") or options["vertical"], "source": str(source),
              "vertical_datum": options.get("pipeline_crs") or detection.metadata.get("vertical_crs")
              or detection.metadata.get("vertical_datum"), "source_crs": options["crs"]}
    checkpoint(cancel)
    staged = descriptor.with_name(f"{key}-{uuid.uuid4().hex[:8]}.tmp")
    content = json.dumps(packed, ensure_ascii=False, allow_nan=False)
    staged.write_text(content, encoding="utf-8")
    staged.replace(descriptor)
    return json.loads(content)


def prepare_assets(task, plans, cache):
    """Keep valid items from a batch with a bad input. Cancellation publishes none."""
    results, errors = [], []
    for index, (detection, options) in enumerate(plans):
        checkpoint(task.isCanceled)
        try:
            results.append(build_asset(detection, options, cache, cancel=task.isCanceled))
        except SceneCancelled:
            raise
        except (ImportError, OSError, ValueError, TypeError, RuntimeError, KeyError, IndexError) as error:
            errors.append((detection.path.name, str(error)))
        task.setProgress((index + 1) * 100 / len(plans))
    return results, errors
