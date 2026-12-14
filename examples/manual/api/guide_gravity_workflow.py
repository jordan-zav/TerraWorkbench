"""Run a headless gravity reduction and write a verifiable summary."""

import json
from shutil import copyfile

import numpy as np
import rasterio
from terraworkbench_core import api, provenance
from terraworkbench_core.gravity_corrections import airy_moho_depth
from terraworkbench_core.isostasy import airy_prisms, airy_residual, airy_root_effect
from terraworkbench_core.spectral import (
    apply_transfer,
    finish_fft_grid,
    frequency_grid,
    prepare_fft_grid,
)

from _common import SYNTHETIC, main, sha256, stats, workspace


CRS = "EPSG:32631"
XY = {"x": "x", "y": "y"}


def step(key, operation, channels, **parameters):
    return dict(id=key, operation=operation, channels=channels, parameters=parameters)


def reduction_steps(observed, height, ground, dem, *, crs, density, tolerance,
                    grid_xy=XY, cell_size=50, blanking_distance=100):
    """Use a shared orthometric reference for the station elevations and DEM."""
    return [
        step("normal", "gravity_normal", XY, crs=crs),
        step("faa", "gravity_free_air",
             dict(value=observed, normal="@normal.value", height=height), height_reference="MSL"),
        step("simple", "gravity_bouguer", dict(value="@faa.value", terrain_height=ground),
             density=density, height_reference="MSL"),
        step("complete", "gravity_complete",
             dict(XY, value="@faa.value", height=height, terrain_height=ground),
             crs=crs, density=density, height_reference="MSL", dem=str(dem),
             terrain_mode="station_relative", dem_height_tolerance=tolerance),
        step("grid", "grid", dict(grid_xy, value="@complete.value"), crs=crs,
             method="minimum_curvature", cell_size=cell_size,
             blanking_distance=blanking_distance, convex_hull=True, max_iterations=120),
        step("vertical", "filter", grid_xy, crs=crs,
             grid_step="grid", algorithm_id="terraworkbench:grav_dz"),
    ]


def vertical_derivative(grid, east, north, crs, algorithm, parameters, folder, canceled):
    """Implement the connected gravity filter callback using Core's FFT primitives."""
    if algorithm != "terraworkbench:grav_dz":
        raise ValueError(f"Unsupported filter: {algorithm}")
    if canceled and canceled():
        raise InterruptedError("Vertical derivative canceled")
    prepared, state = prepare_fft_grid(
        grid, detrend_order=-1, padding_percent=50, taper_percent=0, nodata_policy="nearest",
    )
    _, _, radial = frequency_grid(prepared.shape, north[1] - north[0], east[1] - east[0])
    result = finish_fft_grid(apply_transfer(prepared, radial), state, restore_trend=False)
    return result, dict(vertical_positive="down", transfer="angular radial wavenumber",
                        padding="50% reflection", nodata="nearest for FFT; original mask restored")


def read_step(store, database, record):
    channels = record["channels"]
    arrays = api.read_channels(store, database, channels.values())
    return {key: arrays[name] for key, name in channels.items()}


def check_reduction(store, database, results, dem, crs, output, *, require_record=True):
    simple = read_step(store, database, results["simple"])["value"]
    complete = read_step(store, database, results["complete"])
    np.testing.assert_allclose(complete["value"], simple + complete["terrain"] - complete["curvature"],
                               rtol=0, atol=1e-9)
    terrain = results["complete"]["details"]["terrain_model"]
    assert terrain["terrain_mode"] == "station_relative"
    assert terrain["dem_sha256"] == sha256(dem)
    products = {}
    for key, unit in (("grid", "mGal"), ("vertical", "mGal/m")):
        path = store.root / results[key]["details"]["raster"]
        with rasterio.open(path) as raster:
            assert raster.units == (unit,) and raster.crs.to_string() == crs
            tags = raster.tags(ns=provenance.DOMAIN)
            history = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
            titles = [item["title"] for item in history["steps"]]
            assert {"gravity normal", "gravity free air", "gravity complete"} <= set(titles)
            if require_record:
                assert "gravity record" in titles
            products[key] = dict(path=path.relative_to(output).as_posix(), unit=unit,
                                 sha256=sha256(path), history=titles, **stats(raster.read(1)))
    return complete, products


def airy_products(cba_path, output):
    """Apply a finite Airy model using a prescribed regional load."""
    with rasterio.open(cba_path) as src:
        cba = src.read(1)
        profile = src.profile
        tags = src.tags(ns=provenance.DOMAIN)
        parent = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
        east, north = src.transform * np.meshgrid(np.arange(src.width) + .5, np.arange(src.height) + .5)
    # A smooth 160 km regional load is supplied independently of the local CBA.
    e0, n0 = east.mean(), north.mean()
    offsets = np.arange(-80_000, 80_001, 4000)
    load_e, load_n = np.meshgrid(offsets, offsets)
    load = 280 + 350 * np.exp(-((load_e - 8000)**2 + load_n**2) / (2 * 27_000**2))
    model = dict(reference_depth=30_000, density_crust=2670, density_mantle=3270)
    prisms, contrast = airy_prisms(e0 + offsets, n0 + offsets, load, **model)
    local_load = 280 + 350 * np.exp(-((east - e0 - 8000)**2 + (north - n0)**2) / (2 * 27_000**2))
    # Continue neither the measured CBA nor its local terrain to crustal scales.
    # This illustrative root attraction is calculated on a sea-level plane (a teaching approximation).
    root = airy_root_effect((east, north, np.zeros_like(east)), prisms, contrast)
    moho = airy_moho_depth(local_load, **model)
    residual = airy_residual(cba, root)
    assert (root < 0).all() and (moho > model["reference_depth"]).all()
    np.testing.assert_allclose(residual + root, cba, rtol=0, atol=1e-10)
    products = {}
    for key, values, unit in (("airy_moho", moho, "m"), ("airy_residual", residual, "mGal")):
        path = output / f"{key}.tif"
        history = provenance.document(
            provenance.raster_product(path, arrays=[values], unit=unit, crs=str(profile["crs"]),
                                      cell_size=profile["transform"].a),
            [provenance.step(
                "job", key, "finite Airy prisms",
                parameters=dict(model, load="prescribed synthetic regional load", load_spacing_m=4000,
                                load_span_m=160_000, effect_height_m=0),
            )],
            parents=[parent],
        )
        with rasterio.open(path, "w", **profile) as raster:
            raster.write(values, 1)
            raster.set_band_unit(1, unit)
            raster.update_tags(ns=provenance.DOMAIN, **provenance.metadata(history))
        with rasterio.open(path) as raster:
            assert raster.units == (unit,)
        products[key] = dict(path=path.name, unit=unit, sha256=sha256(path), **stats(values))
    return products


def run(output):
    """Reduce the bundled gravity observations and export CBA and 1VD GeoTIFFs."""
    dem = output / "gravity_dem.tif"
    copyfile(SYNTHETIC / dem.name, dem)
    store, database = workspace(
        output, SYNTHETIC / "gravity_workflow.csv", x="x", y="y", line="line", crs=CRS,
        units=dict(x="m", y="m", time="s", gravity_mgal="mGal", tide_mgal="mGal",
                   observation_height="m", ground_height="m", base_repeat="1", control_mask="1"),
    )
    correction = step("record", "gravity_record",
                      dict(XY, value="gravity_mgal", tide="tide_mgal", time="time", line="line",
                           base_repeat="base_repeat"),
                      crs=CRS, drift_mode="repeat", base_gravity=978020, eotvos_sign=1)
    steps = [correction, *reduction_steps(
        "@record.value", "observation_height", "ground_height", dem,
        crs=CRS, density=2450, tolerance=10, cell_size=25,
    )]
    plan = api.create_survey_job(store, database, steps)
    recipe = output / "recipe.json"
    recipe.write_text(json.dumps(provenance.sanitize(plan), indent=2) + "\n", encoding="utf-8")
    result, manifest = api.run_survey_job(store, plan, grid_filter_runner=vertical_derivative)
    assert result["state"] == "complete"
    results = {item["id"]: item for item in result["steps"]}
    complete, products = check_reduction(store, database, results, dem, CRS, output)
    path = store.root / results["grid"]["details"]["raster"]
    products.update(airy_products(path, output))
    return dict(recipe=recipe.name, job=manifest.relative_to(output).as_posix(), crs=CRS,
                dem=dem.name, height_reference=results["complete"]["details"]["height_reference"],
                interpolation=results["grid"]["details"]["interpolation"],
                terrain_model=results["complete"]["details"]["terrain_model"],
                cba_mgal=stats(complete["value"]), terrain_mgal=stats(complete["terrain"]), products=products)


if __name__ == "__main__":
    main(run)
