"""Connected survey products using the existing numerical engines."""

import numpy as np

from .gdb_archive import file_sha256
from . import provenance

MINIMUM_CURVATURE_DEFAULTS = {
    "tension": 0.0, "max_iterations": 100, "blanking_distance": 0.0,
    "convex_hull": False, "max_nodes": 250_000,
}


def _save_grid(folder, x, y, values, crs, valid_rows, workspace, *, unit="", include_step=True):
    path = folder / "grid.npz"
    np.savez_compressed(path, x=x, y=y, values=values, valid_rows=valid_rows)
    dx, dy = float(x[1] - x[0]), float(y[1] - y[0])
    raster = folder / "grid.tif"
    stored = values[::-1]
    history = provenance.job_raster_history(raster, [stored], crs, abs(dx), unit, include_step=include_step)
    transform = (x[0] - dx / 2, dx, 0, y[-1] + dy / 2, 0, -dy)
    try:
        from osgeo import gdal, osr
    except ImportError:
        import rasterio
        from affine import Affine

        with rasterio.open(
            raster,
            "w",
            driver="GTiff",
            width=len(x),
            height=len(y),
            count=1,
            dtype="float64",
            nodata=np.nan,
            crs=crs,
            transform=Affine.from_gdal(*transform),
        ) as ds:
            ds.write(stored, 1)
            ds.update_tags(ns=provenance.DOMAIN, **provenance.metadata(history))
            if unit:
                ds.set_band_unit(1, unit)
        backend = "rasterio"
    else:
        ds = gdal.GetDriverByName("GTiff").Create(
            str(raster), len(x), len(y), 1, gdal.GDT_Float64
        )
        if ds is None:
            raise OSError("Could not create the workspace grid raster.")
        reference = osr.SpatialReference()
        reference.SetFromUserInput(crs)
        ds.SetProjection(reference.ExportToWkt())
        ds.SetGeoTransform(transform)
        band = ds.GetRasterBand(1)
        band.SetNoDataValue(float("nan"))
        if unit:
            band.SetUnitType(unit)
        band.WriteArray(stored)
        ds.SetMetadata(provenance.metadata(history), provenance.DOMAIN)
        band.FlushCache()
        band = None
        ds = None
        backend = "gdal"
    provenance.write_sidecar(raster, history)
    return {
        "grid": path.relative_to(workspace).as_posix(),
        "raster": raster.relative_to(workspace).as_posix(),
        "grid_sha256": file_sha256(path),
        "crs": crs,
        "raster_backend": backend,
    }


def _sample(x, y, values, east, north):
    from scipy.interpolate import RegularGridInterpolator

    output = np.full(len(east), np.nan)
    valid = np.isfinite(east) & np.isfinite(north)
    output[valid] = RegularGridInterpolator(
        (y, x), values, bounds_error=False, fill_value=np.nan
    )(np.column_stack((north[valid], east[valid])))
    return output


def _grid_input(completed, parameters, workspace, points):
    published = parameters.get("published_grid")
    if published:
        details = published
    else:
        upstream = completed[parameters["grid_step"]]["details"]
        details = dict(path=upstream["grid"], sha256=upstream["grid_sha256"],
                       crs=upstream["crs"], format="npz")
    path = (workspace / details["path"]).resolve()
    if not path.is_relative_to(workspace.resolve()):
        raise ValueError("Grid artifact escapes the survey workspace.")
    if file_sha256(path) != details["sha256"]:
        raise ValueError("An upstream grid changed after publication.")
    if details["format"] == "raster":
        return _read_support_raster(path, points)
    with np.load(path, allow_pickle=False) as data:
        return data["x"], data["y"], data["values"], details["crs"], data["valid_rows"]


def _read_support_raster(path, points, *, max_cells=None):
    """Read cell centres and nodata from a registered north-up survey raster."""
    try:
        from osgeo import gdal
    except ImportError:
        import rasterio

        with rasterio.open(path) as ds:
            if max_cells is not None and ds.width * ds.height > max_cells:
                raise ValueError("Terrain cell or interaction budget exceeded")
            grid = ds.read(1, masked=True).astype(float).filled(np.nan)
            transform, crs = ds.transform.to_gdal(), ds.crs.to_wkt() if ds.crs else ""
    else:
        ds = gdal.Open(str(path))
        if ds is None:
            raise ValueError("The published support raster could not be opened.")
        if max_cells is not None and ds.RasterXSize * ds.RasterYSize > max_cells:
            raise ValueError("Terrain cell or interaction budget exceeded")
        transform, crs = ds.GetGeoTransform(), ds.GetProjection()
        band = ds.GetRasterBand(1)
        grid = band.ReadAsArray().astype(float)
        grid[band.GetMaskBand().ReadAsArray() == 0] = np.nan
    west, dx, skew_x, north, skew_y, dy = transform
    ny, nx = grid.shape
    if min(nx, ny) < 2 or skew_x or skew_y or dx <= 0 or dy >= 0:
        raise ValueError("The published support raster must be a north-up grid of at least 2 × 2 cells.")
    x = west + (np.arange(nx) + 0.5) * dx
    y = north + (np.arange(ny)[::-1] + 0.5) * dy
    return x, y, grid[::-1], crs, np.isfinite(points["x"]) & np.isfinite(points["y"])


def _level(a, p):
    from shapely.geometry import LineString, Point
    from shapely.strtree import STRtree
    from .line_processing import leveling_neighbors, robust_line_corrections, residual_statistics

    groups = {}
    labels = {}
    for i, line in enumerate(a["line"]):
        if line is not None and str(line) not in ("", "nan"):
            labels.setdefault(str(line), []).append(i)
    for line, ids in labels.items():
        ids = np.asarray(ids, dtype=int)
        ids = ids[
            np.isfinite(a["x"][ids])
            & np.isfinite(a["y"][ids])
            & np.isfinite(a["value"][ids])
        ]
        if (
            len(ids) >= 2
            and len(np.unique(np.column_stack((a["x"][ids], a["y"][ids])), axis=0)) >= 2
        ):
            groups[str(line)] = ids
    controls = {
        str(line) for line in np.unique(a["line"][np.asarray(a["control"], float) == 1])
    }
    if not controls:
        raise ValueError(
            "Select and accept control lines on the map; transit/orientation inference is not a control."
        )
    keys = list(groups)
    geometry = [
        LineString(np.column_stack((a["x"][groups[k]], a["y"][groups[k]])))
        for k in keys
    ]
    tree = STRtree(geometry)
    crossovers = []
    locations = []
    for i, line in enumerate(geometry):
        for j in tree.query(line):
            j = int(j)
            if j <= i or ((keys[i] in controls) == (keys[j] in controls)):
                continue
            intersection = line.intersection(geometry[j])
            points = (
                [intersection]
                if isinstance(intersection, Point)
                else list(getattr(intersection, "geoms", []))
            )
            for point in points:
                if not isinstance(point, Point):
                    continue
                values = []
                for n in (i, j):
                    ids = groups[keys[n]]
                    distance = np.r_[
                        0,
                        np.cumsum(np.hypot(np.diff(a["x"][ids]), np.diff(a["y"][ids]))),
                    ]
                    values.append(
                        float(
                            np.interp(
                                geometry[n].project(point), distance, a["value"][ids]
                            )
                        )
                    )
                crossovers.append((keys[i], keys[j], values[0] - values[1]))
                locations.append((float(point.x), float(point.y)))
    if not crossovers:
        raise ValueError(
            "No measured crossovers between accepted controls and survey lines."
        )
    weight = float(p.get("neighbor_weight", 0.0))
    neighbors = leveling_neighbors({
        key: np.column_stack((a["x"][groups[key]], a["y"][groups[key]]))
        for key in keys if key not in controls
    }) if weight > 0 else ()
    constants, keep = robust_line_corrections(
        crossovers, p.get("outlier_sigma", 4.5), neighbors=neighbors, neighbor_weight=weight
    )
    correction = np.array([constants.get(str(line), np.nan) for line in a["line"]])
    details = {
        "statistics": residual_statistics(crossovers, constants, keep),
        "crossovers": len(crossovers),
        "controls": sorted(controls),
        "misties": [
            {"line_a": first, "line_b": second, "x": xy[0], "y": xy[1],
             "before": float(residual),
             "after": float(residual + constants.get(first, 0.0)
                            - constants.get(second, 0.0)),
             "accepted": bool(accepted)}
            for (first, second, residual), xy, accepted
            in zip(crossovers, locations, keep)
        ],
        "unconstrained_rows": int(np.count_nonzero(~np.isfinite(correction))),
        "unconstrained_policy": "null, never implicit zero",
    }
    if weight > 0:
        details["neighbor_weight"] = weight
        details["neighbor_pairs_used"] = sum(first in constants and second in constants
                                             for first, second in neighbors)
    return {"value": a["value"] + correction, "correction": correction}, details


def execute_product(operation, a, p, *, folder, completed, canceled, workspace, grid_filter_runner=None):
    """Execute a supported workspace product and return aligned outputs/artifacts."""
    from pyproj import CRS

    if operation == "level":
        outputs, details = _level(a, p)
        return outputs, dict.fromkeys(outputs, p.get("unit", "nT")), details
    crs = CRS.from_user_input(p["crs"])
    if not crs.is_projected or any(
        not np.isclose(axis.unit_conversion_factor, 1) for axis in crs.axis_info[:2]
    ):
        raise ValueError(
            "Survey products require an explicitly configured projected metre CRS."
        )
    if operation == "inversion":
        from .inversion import run_inversion_workflow

        if p.get("kind", "susceptibility") not in ("susceptibility", "mvi"):
            raise ValueError(
                "This magnetic survey job supports susceptibility or MVI; use the existing gravity workflow for gravity units."
            )
        xyz = np.column_stack([a[k] for k in ("x", "y", "height")]).astype(float)
        value = np.asarray(a["value"], float)
        valid = np.isfinite(xyz).all(axis=1) & np.isfinite(value)
        if valid.sum() < 4:
            raise ValueError(
                "Inversion needs four finite observations with absolute elevations."
            )
        sigma = np.full(int(valid.sum()), float(p["sigma"]))
        regional = (
            float(np.median(value[valid])) if p.get("remove_median", False) else 0.0
        )
        options = dict(p["options"])
        if "sensitivity_path" in options or "output_directory" in options:
            raise ValueError(
                "Job output and sensitivity paths are managed inside the new workspace run."
            )
        if options.get("sensitivity_mode") == "disk":
            options["sensitivity_path"] = str(folder / "inversion" / "sensitivities")
        result = run_inversion_workflow(
            p.get("kind", "susceptibility"),
            xyz[valid],
            value[valid],
            sigma,
            output_directory=folder / "inversion",
            regional_prediction=np.full(valid.sum(), regional),
            crs=crs.to_wkt(),
            cancel_callback=canceled,
            **options,
        )
        prediction = np.full(len(value), np.nan)
        prediction[valid] = result.predicted + regional
        details = {
            "model": (folder / "inversion" / "model.npz")
            .relative_to(workspace)
            .as_posix(),
            "rows": len(value),
            "observations": int(valid.sum()),
            "omitted_nonfinite_rows": int((~valid).sum()),
            "spatial_selection": "none; every finite original observation",
            "regional_removed": regional,
            "diagnostics": result.diagnostics,
        }
        return (
            {"predicted": prediction, "residual": value - prediction},
            {"predicted": "nT", "residual": "nT"},
            details,
        )
    if operation == "grid":
        from .gridding_methods import BidirectionalGridder, DistanceGridder, MinimumCurvatureGridder

        x, y, value = (np.asarray(a[k], float) for k in ("x", "y", "value"))
        valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(value)
        channels = {"value": value}
        if p.get("ternary_stretch"):
            if not {"u", "th"} <= a.keys():
                raise ValueError("Bind K (%), eTh (ppm) and eU (ppm) for the ternary.")
            if p.get("unit") and p["unit"].strip() != "%":
                raise ValueError("The ternary K grid requires potassium concentration in %.")
            for key in ("u", "th"):
                channels[key] = np.asarray(a[key], float)
                valid &= np.isfinite(channels[key])
        method = p.get("method", "idw")
        if method not in ("idw", "traverse_pchip", "minimum_curvature"):
            raise ValueError("Choose IDW, minimum curvature or traverse-only bidirectional PCHIP.")
        if p.get("sensor_filter"):
            if "sensor" not in a:
                raise ValueError("Select a sensor channel before filtering the grid by sensor.")
            valid &= np.asarray([str(v) == str(p["sensor_filter"]) for v in a["sensor"]])
        if method == "traverse_pchip":
            if "line" not in a or "control" not in a:
                raise ValueError("Traverse PCHIP needs a line channel and reviewed control mask.")
            lines = np.asarray(a["line"])
            control = np.asarray(a["control"], float)
            has_line = np.asarray([line is not None and str(line) not in ("", "nan")
                                   for line in lines])
            valid &= (control == 0) & has_line & ~np.isin(lines, lines[control == 1])
            if len(set(lines[valid])) < 2:
                raise ValueError("Traverse PCHIP needs at least two flight lines with finite observations.")
        from .survey_job_radiometry import pre_grid_smooth

        if valid.sum() < 3:
            raise ValueError("Gridding needs at least three finite observations.")
        cell = float(p["cell_size"])
        if not np.isfinite(cell) or cell <= 0:
            raise ValueError("Grid cell size must be positive metres.")
        low = np.floor([x[valid].min() / cell, y[valid].min() / cell]) * cell
        high = np.ceil([x[valid].max() / cell, y[valid].max() / cell]) * cell
        shape = np.rint((high - low) / cell).astype(int) + 1
        if min(shape) < 2 or np.prod(shape) > p.get("max_nodes", 500000 if method == "traverse_pchip" else 250000):
            raise ValueError(
                "The full survey grid exceeds its node budget; increase cell size. No clipping was applied."
            )
        gx, gy = (low[i] + np.arange(shape[i]) * cell for i in (0, 1))
        points = np.column_stack((x[valid], y[valid]))
        solver_diagnostics = []
        if method == "traverse_pchip":
            limits = {"blanking_distance": float(p.get("blanking_distance", 500)),
                      "max_line_gap": float(p.get("max_line_gap", 500)),
                      "max_sample_gap": float(p.get("max_sample_gap", 100))}
            def interpolate(values):
                return BidirectionalGridder(
                    points, values, lines[valid], cross_method="pchip", **limits,
                ).grid(gx, gy, canceled=canceled)

            interpolation = "bidirectional PCHIP on traverses; reviewed controls excluded"
        elif method == "minimum_curvature":
            options = {**MINIMUM_CURVATURE_DEFAULTS, **p}
            if p.get("ternary_stretch"):
                radius = float(p.get("blanking_distance", 500))
                if not np.isfinite(radius) or radius <= 0:
                    raise ValueError("The ternary needs a finite positive blanking distance in metres.")
                options["blanking_distance"] = radius
            solver_options = {key: options[key] for key in ("tension", "max_iterations", "blanking_distance")}
            if type(solver_options["max_iterations"]) is not int:
                raise ValueError("Minimum curvature requires a positive integer iteration limit.")
            boundary = None
            if options["convex_hull"]:
                from shapely.geometry import MultiPoint

                boundary = MultiPoint(points).convex_hull

            def interpolate(values):
                solver = MinimumCurvatureGridder(points, values, cell, **solver_options)
                surface = solver.grid(gx, gy, canceled=canceled, boundary=boundary)
                solver_diagnostics.append(solver.metadata)
                return surface

            limits = {"convex_hull": boundary is not None}
            if p.get("ternary_stretch"):
                limits["blanking_distance"] = options["blanking_distance"]
            interpolation = "Core multilevel minimum curvature"
        else:
            xx, yy = np.meshgrid(gx, gy)
            radius = float(p["search_radius"])
            if not np.isfinite(radius) or radius <= 0:
                raise ValueError("Declare a finite positive search radius in metres.")
            neighbours = p.get("neighbours", 8)
            power = float(p.get("power", 2))
            if (
                type(neighbours) is not int
                or not 1 <= neighbours <= 64
                or not np.isfinite(power)
                or power <= 0
            ):
                raise ValueError(
                    "IDW needs 1-64 integer neighbours and a positive finite power."
                )
            targets = np.column_stack((xx.ravel(), yy.ravel()))

            def interpolate(values):
                return DistanceGridder(points, values).evaluate(
                    targets, k=min(neighbours, len(points)), query_radius=radius,
                    power=power, nodata=np.nan,
                ).reshape(xx.shape)

            limits = {"search_radius": radius}
            interpolation = "existing Core IDW; full finite survey; no spatial clipping"
        grids = {}
        for key, observations in channels.items():
            if canceled and canceled():
                raise InterruptedError("Survey gridding canceled.")
            filtered, smoothing = pre_grid_smooth(
                {**a, "x": x, "y": y, "value": observations}, p, valid, canceled,
            )
            grids[key] = interpolate(filtered[valid])
        grid = grids["value"]
        if solver_diagnostics:
            limits["minimum_curvature"] = solver_diagnostics[0]
        if not np.isfinite(grid).any():
            raise ValueError("No finite grid support; review radius and cell size.")
        details = _save_grid(folder, gx, gy, grid, crs.to_wkt(), valid, workspace, unit=p.get("unit", ""))
        details.update(
            rows=len(value),
            observations=int(valid.sum()),
            bounds=[*low.tolist(), *high.tolist()],
            interpolation=interpolation,
            sensor_filter=p.get("sensor_filter") or None,
            **limits,
        )
        if smoothing:
            details["pre_grid_smooth"] = smoothing
        if p.get("ternary_stretch"):
            from .survey_job_radiometry import grid_ternary

            rgb = folder / "ternary_rgb.tif"
            transform = (gx[0] - cell / 2, cell, 0, gy[-1] + cell / 2, 0, -cell)
            diagnostics = dict(zip(grids, solver_diagnostics))
            details["ternary_valid_cells"] = grid_ternary(
                rgb, grids, transform, crs.to_wkt(), p, diagnostics,
            )
            details["ternary_raster"] = rgb.relative_to(workspace).as_posix()
            details["ternary_sha256"] = file_sha256(rgb)
            if diagnostics:
                details["ternary_solvers"] = diagnostics
        output = _sample(gx, gy, grid, x, y)
        output[~valid] = np.nan
        return {"value": output}, {"value": p.get("unit", "nT")}, details
    gx, gy, grid, source_crs, valid_rows = _grid_input(
        completed, p, workspace, a
    )
    if valid_rows.shape != np.asarray(a["x"]).shape:
        raise ValueError("Grid row support belongs to another survey.")
    if not crs.equals(CRS.from_user_input(source_crs)):
        raise ValueError("Grid and survey CRS differ; reproject explicitly first.")
    if operation == "microlevel":
        from .microlevel import microlevel_grid
        from .spectral import prepare_fft_grid, finish_fft_grid

        work, state = prepare_fft_grid(
            grid, -1, 0, 0, padding_cells=(16, 16), nodata_policy="nearest"
        )
        filtered, noise = microlevel_grid(
            work,
            gx[1] - gx[0],
            gy[1] - gy[0],
            p["line_azimuth"],
            p["across_wavelength"],
            p["along_wavelength"],
        )
        filtered = finish_fft_grid(filtered, state, restore_trend=False)
        noise = finish_fft_grid(noise, state, restore_trend=False)
        details = _save_grid(
            folder, gx, gy, filtered, source_crs, valid_rows, workspace, unit=p.get("unit", "")
        )
        removed = _sample(gx, gy, noise, a["x"], a["y"])
        output = {"value": np.asarray(a["value"], float) - removed, "removed": removed}
        details["application"] = (
            "subtract the sampled corrugation from original point values, not replace observations by a grid"
        )
        if p.get("published_grid"):
            details["support_grid"] = p["published_grid"]
    elif p.get("algorithm_id"):
        if grid_filter_runner is None:
            raise ValueError("Catalog recipes require a host grid_filter_runner; run with QGIS Processing.")
        filtered, recipe = grid_filter_runner(
            grid, gx, gy, source_crs, p["algorithm_id"], p.get("filter_parameters", {}), folder, canceled
        )
        filtered = np.asarray(filtered, float)
        if filtered.shape != grid.shape:
            raise ValueError("Catalog filter changed the grid shape")
        details = _save_grid(folder, gx, gy, filtered, source_crs, valid_rows, workspace, unit=p.get("unit", ""))
        details["filter_recipe"] = recipe
        output = {"value": _sample(gx, gy, filtered, a["x"], a["y"])}
    else:
        from .magnetic_pipeline import MagneticPipelineOptions, magnetic_grid_products

        products, recipe = magnetic_grid_products(
            grid,
            (gy[1] - gy[0], gx[1] - gx[0]),
            MagneticPipelineOptions(**p["options"]),
            canceled,
        )
        product = (
            "UC500" if p["product"] == "UC" and "UC500" in products else p["product"]
        )
        if product not in products:
            raise ValueError("Unknown magnetic grid product.")
        filtered = products[product]
        details = _save_grid(
            folder, gx, gy, filtered, source_crs, valid_rows, workspace, unit=p.get("unit", "")
        )
        details["filter_recipe"] = recipe
        output = {"value": _sample(gx, gy, filtered, a["x"], a["y"])}
    for value in output.values():
        value[~valid_rows] = np.nan
    return output, {k: p.get("unit", "nT") for k in output}, details
