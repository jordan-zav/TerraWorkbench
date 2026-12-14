"""Finite DEM rectangular-prism terrain term; optional Harmonica engine."""

import numpy as np
from importlib.metadata import version

from ._array_contract import as_array
from ._calibration import integer_budget


def terrain_correction_prisms(
    easting,
    northing,
    elevation_m,
    *,
    density_crust,
    density_water,
    clearance_m,
    max_cells=10_000,
    max_interactions=100_000_000,
    block_size=256,
    canceled=None,
):
    """Return the finite DEM terrain correction in mGal at its cell centres."""
    return _terrain_correction(
        easting, northing, elevation_m, density_crust=density_crust,
        density_water=density_water, clearance_m=clearance_m, max_cells=max_cells,
        max_interactions=max_interactions, block_size=block_size, canceled=canceled,
    )


def terrain_correction_at_stations(easting, northing, elevation_m, stations, **options):
    """Return the finite DEM terrain term (mGal) at explicit gravity stations."""
    return _terrain_correction(easting, northing, elevation_m, stations=stations, **options)


def _terrain_correction(
    easting,
    northing,
    elevation_m,
    *,
    density_crust,
    density_water,
    clearance_m,
    max_cells=10_000,
    max_interactions=100_000_000,
    block_size=256,
    canceled=None,
    stations=None,
    terrain_mode="finite_mass",
):
    """Return plate minus finite DEM attraction in mGal, on the DEM grid.

    ENU projected metre coordinates, uniformly spaced increasing 1-D axes and
    a complete (northing,easting) elevation array relative to the reference
    plane z=0. Densities kg/m3; g_z is downward. Stations lie at DEM+clearance.
    Bathymetry uses water-minus-crust density. No outer terrain is invented.
    Optional stations are (east, north, observation height, slab height) in
    metres. With stations, return a one-dimensional correction at those points.
    Observation blocks reduce temporary work and allow cancellation; total
    computation remains O(cells squared), not an adaptive far-field solver.
    For land stations, station_relative returns attraction of a flat prism
    reaching the station's slab height minus attraction of the actual DEM,
    both over the same footprint and evaluated at the same observation height.
    For a ground station this is the classical relief correction within the DEM.
    """
    if terrain_mode not in ("finite_mass", "station_relative"):
        raise ValueError("Unknown terrain prism mode.")
    if terrain_mode == "station_relative" and stations is None:
        raise ValueError("Station-relative terrain requires explicit stations.")
    for value, name in (
        (max_cells, "Maximum cells"),
        (max_interactions, "Maximum interactions"),
        (block_size, "Block size"),
    ):
        integer_budget(value, name)
    x, y, z = (as_array(value, float) for value in (easting, northing, elevation_m))
    if (
        x.ndim != 1
        or y.ndim != 1
        or min(x.size, y.size) < 2
        or z.shape != (y.size, x.size)
    ):
        raise ValueError(
            "Terrain requires 1-D easting/northing axes and a matching 2-D DEM"
        )
    if z.size > max_cells:
        raise ValueError("Terrain cell or interaction budget exceeded")
    if not all(np.isfinite(a).all() for a in (x, y, z)):
        raise ValueError("Terrain coordinates and DEM must be complete and finite")
    for axis in (x, y):
        spacing = np.diff(axis)
        if np.any(spacing <= 0) or not np.allclose(
            spacing, spacing[0], rtol=1e-8, atol=1e-10
        ):
            raise ValueError("Terrain axes must be uniformly spaced and increasing")
    crust, water, clearance = (
        float(density_crust),
        float(density_water),
        float(clearance_m),
    )
    if (
        not np.isfinite([crust, water, clearance]).all()
        or not crust > water >= 0
        or clearance <= 0
    ):
        raise ValueError(
            "Require crust > water >= 0 kg/m3 and positive clearance in metres"
        )
    if stations is None:
        east, north = np.meshgrid(x, y)
        upward, slab_height = z + clearance, z
    else:
        east, north, upward, slab_height = (as_array(item, float) for item in stations)
        if east.ndim != 1 or not east.size or any(
            item.shape != east.shape or not np.isfinite(item).all()
            for item in (east, north, upward, slab_height)
        ):
            raise ValueError("Terrain stations must be matching finite one-dimensional arrays.")
    interactions = int(z.size * east.size)
    if interactions > max_interactions:
        raise ValueError("Terrain cell or interaction budget exceeded")
    cancellation_error = RuntimeError if stations is None else InterruptedError
    if canceled is not None and canceled():
        raise cancellation_error("Terrain correction canceled")
    import harmonica

    density = np.where(z >= 0, crust, water - crust)
    layer = harmonica.prism_layer(
        (x, y), z, reference=0.0, properties={"density": density}
    )
    effect = np.empty(east.size)
    for first in range(0, east.size, block_size):
        if canceled is not None and canceled():
            raise cancellation_error("Terrain correction canceled")
        last = min(first + block_size, east.size)
        effect[first:last] = layer.prism_layer.gravity(
            (
                east.ravel()[first:last],
                north.ravel()[first:last],
                upward.ravel()[first:last],
            ),
            field="g_z",
            thickness_threshold=0.001,
        )
    if canceled is not None and canceled():
        raise cancellation_error("Terrain correction canceled")
    effect = effect.reshape(east.shape)
    plate = np.asarray(
        harmonica.bouguer_correction(slab_height, density_crust=crust, density_water=water)
    )
    reference = plate
    if terrain_mode == "station_relative":
        if np.any(slab_height < 0):
            raise ValueError("Station-relative terrain requires nonnegative land slab heights.")
        dx, dy = x[1] - x[0], y[1] - y[0]
        bounds = (x[0] - dx / 2, x[-1] + dx / 2, y[0] - dy / 2, y[-1] + dy / 2)
        reference = np.empty_like(plate)
        for i, height in enumerate(slab_height):
            if i % block_size == 0 and canceled is not None and canceled():
                raise cancellation_error("Terrain correction canceled")
            reference[i] = harmonica.prism_gravity(
                (east[i:i + 1], north[i:i + 1], upward[i:i + 1]),
                [(*bounds, 0, height)], [crust], field="g_z", parallel=False,
            )[0]
    terrain = reference - effect
    if terrain_mode == "station_relative" and np.all(z == z.flat[0]):
        terrain[slab_height == z.flat[0]] = 0
    if not np.isfinite(effect).all() or not np.isfinite(plate).all():
        raise ValueError("Terrain engine returned nonfinite attraction")
    return dict(
        engine="harmonica",
        engine_version=version("harmonica"),
        terrain_mgal=terrain,
        plate_mgal=plate,
        prism_effect_mgal=effect,
        reference_effect_mgal=reference,
        recipe=dict(
            method="finite-dem-prisms",
            terrain_mode=terrain_mode,
            equation=("finite flat reference minus finite DEM attraction"
                      if terrain_mode == "station_relative" else "infinite plate minus finite DEM attraction"),
            axes="east,north,up",
            gravity_positive="down",
            units="mGal",
            reference_plane_m=0.0,
            density_crust=crust,
            density_water=water,
            clearance_m=clearance,
            block_size=block_size,
            interactions=interactions,
            extent_scope="Supplied DEM only; inspect outer truncation and edge effects",
        ),
    )
