"""Standalone, budgeted equivalent-source interpolation and continuation.

Harmonica's Cartesian 1/r equivalent sources, not a physical density model.
Caller supplies source locations, damping and target heights; no fixed-height
FFT assumption. No extrapolation uncertainty or geological uniqueness claim.
"""

import numpy as np

from ._array_contract import as_array


def equivalent_source_predict(
    observation_enu_m,
    values,
    source_enu_m,
    target_enu_m,
    *,
    damping,
    max_kernel_elements=5_000_000,
    prediction_block_size=1024,
    cancel=None,
):
    """Fit an explicit source layer and predict arbitrary observation surfaces.

    Damping is positive or None (unregularized). Reject coincident sources and
    observation/target points. Training is dense and budgeted, predictions are
    blocked. Caller must validate damping and geometry using independent held-
    out data; fitted residuals are not a continuation accuracy certificate.
    """
    obs, data, points, target = [
        as_array(a, float)
        for a in (observation_enu_m, values, source_enu_m, target_enu_m)
    ]
    for xyz in (obs, points, target):
        if (
            xyz.ndim != 2
            or xyz.shape[1] != 3
            or len(xyz) < 1
            or not np.isfinite(xyz).all()
        ):
            raise ValueError(
                "Finite nonempty (n,3) ENU metre coordinate arrays required"
            )
    if data.shape != (len(obs),) or not np.isfinite(data).all():
        raise ValueError("Finite data must match observation coordinates")
    if damping is not None and (not np.isfinite(damping) or damping <= 0):
        raise ValueError("damping must be positive or explicitly None")
    if len(obs) * len(points) > max_kernel_elements:
        raise ValueError("Dense equivalent-source training budget exceeded")
    if (
        not isinstance(prediction_block_size, int)
        or isinstance(prediction_block_size, bool)
        or prediction_block_size < 1
    ):
        raise ValueError("prediction_block_size must be a positive integer")
    source_locations = {tuple(row) for row in points}
    if any(tuple(row) in source_locations for row in obs) or any(
        tuple(row) in source_locations for row in target
    ):
        raise ValueError("Sources must not coincide with observations or targets")
    if len(source_locations) != len(points):
        raise ValueError("Duplicate equivalent source locations are not identifiable")
    if cancel is not None and cancel():
        raise InterruptedError("Equivalent-source prediction cancelled")
    try:
        import harmonica
    except ImportError as error:
        raise ImportError(
            "Equivalent sources require terraworkbench-core[prisms]"
        ) from error
    model = harmonica.EquivalentSources(
        points=tuple(points.T), damping=damping, parallel=False, dtype="float64"
    )
    model.fit(tuple(obs.T), data)
    predicted = np.empty(len(target))
    for start in range(0, len(target), prediction_block_size):
        if cancel is not None and cancel():
            raise InterruptedError("Equivalent-source prediction cancelled")
        stop = min(start + prediction_block_size, len(target))
        predicted[start:stop] = model.predict(tuple(target[start:stop].T))
    fitted = model.predict(tuple(obs.T))
    if not np.isfinite(predicted).all() or not np.isfinite(fitted).all():
        raise RuntimeError("Equivalent-source backend returned nonfinite predictions")
    return {
        "predicted": predicted,
        "training_residual": data - fitted,
        "source_coefficients": np.array(model.coefs_),
        "source_enu_m": points.copy(),
        "damping": damping,
        "engine": "Harmonica",
        "engine_version": harmonica.__version__,
        "kernel": "1/r, Cartesian equivalent sources; field units inherited",
    }


def _holdout_split(cells, holdout_percent):
    """Select held-out indices and the training mask with the recipe seed."""
    rng = np.random.default_rng(0)
    holdout_count = max(1, int(round(cells * holdout_percent / 100.0)))
    holdout = np.sort(rng.choice(cells, holdout_count, replace=False))
    training = np.ones(cells, dtype=bool)
    training[holdout] = False
    return holdout, training


def continue_regular_grid(
    values, easting_axis, northing_axis, *, depth, damping, block_size,
    target_height, holdout_percent, limit, matrix_limit, harmonica=None,
    notify=None, progress=None,
):
    """Predict on a plane relative to a complete projected grid at z=0.

    Grid axes, depth, target height and block size are in metres. Damping
    is the Harmonica ridge parameter; zero disables damping or blocking.
    Holdout percentage uses deterministic seed zero and reports RMS in
    field units and RMS normalized by the held-out standard deviation.
    """
    if harmonica is None:
        import harmonica

    cells = int(values.size)
    if cells > limit:
        raise ValueError(
            f"Grid has {cells:,} cells; resample or raise the explicit safety limit ({limit:,})."
        )
    easting, northing = np.meshgrid(
        np.asarray(easting_axis, dtype=float),
        np.asarray(northing_axis, dtype=float),
    )
    upward = np.zeros(easting.size, dtype=float)
    coordinates = (easting.ravel(), northing.ravel(), upward)
    if block_size == 0.0:
        estimated_sources = cells
    else:
        source_columns = max(
            1, int(np.ceil(np.ptp(easting) / block_size)) + 1
        )
        source_rows = max(
            1, int(np.ceil(np.ptp(northing) / block_size)) + 1
        )
        estimated_sources = min(cells, source_columns * source_rows)
    matrix_elements = cells * estimated_sources
    if matrix_elements > matrix_limit:
        gibibytes = matrix_elements * 8.0 / (1024.0**3)
        raise ValueError(
            f"Estimated Jacobian has {matrix_elements:,} elements "
            f"(~{gibibytes:.2f} GiB before working copies), exceeding the "
            f"{matrix_limit:,}-element guard. Increase source block size or "
            "resample the grid."
        )

    def new_model():
        return harmonica.EquivalentSources(
            damping=None if damping == 0.0 else damping,
            depth=depth,
            block_size=None if block_size == 0.0 else block_size,
            parallel=True,
        )

    observations = np.asarray(values, dtype=float).ravel()
    holdout_stats = None
    if holdout_percent > 0.0:
        holdout, training = _holdout_split(cells, holdout_percent)
        holdout_count = len(holdout)
        if int(training.sum()) < 4:
            raise ValueError(
                "Holdout validation leaves fewer than four training cells."
            )
        validation_model = new_model()
        validation_model.fit(
            tuple(component[training] for component in coordinates),
            observations[training],
        )
        validation_prediction = validation_model.predict(
            tuple(component[holdout] for component in coordinates)
        )
        residual = observations[holdout] - validation_prediction
        holdout_rmse = float(np.sqrt(np.mean(residual**2)))
        holdout_scale = float(np.std(observations[holdout]))
        holdout_nrmse = (
            holdout_rmse / holdout_scale if holdout_scale > 0.0 else None
        )
        holdout_stats = (holdout_count, holdout_rmse, holdout_nrmse)
    model = new_model()
    if notify is not None:
        notify(
            f"Fitting {cells:,} observations with approximately "
            f"{estimated_sources:,} equivalent sources."
        )
    model.fit(coordinates, observations)
    if progress is not None:
        progress(65)
    target_upward = np.full(
        upward.shape,
        target_height,
    )
    prediction = model.predict((coordinates[0], coordinates[1], target_upward))
    return prediction.reshape(values.shape), holdout_stats
