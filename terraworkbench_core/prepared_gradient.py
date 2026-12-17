"""Tilt and TGA with explicit FFT preparation and an unchanged output lattice."""

import numpy as np
from scipy.ndimage import distance_transform_edt

from .grid_lattice import explicit_axes
from .harmonica_filters import harmonica_tilt
from .spectral import finish_fft_grid, frequency_grid, prepare_fft_grid, tilt_from_prepared_grid


def prepared_gradient(values, x_axis, y_axis, *, product, detrend_order=1, padding_percent=25.,
                      taper_percent=100., transition_distance=0., edge_distance=0.,
                      horizontal_method=0, cutoff=0., positive_down=False, backend=None):
    """Compute a gradient product on increasing northing and easting axes.

    A positive transition distance extends by nearest valid neighbour with
    cosine-squared decay in coordinate units. It preserves the established
    derivative backend after extending the residual. Zero uses reflected
    padding with the usual FFT taper. Crop the workspace and restore NoData.
    """
    gx, gy = explicit_axes(x_axis, y_axis)
    z = np.asarray(values, dtype=float)
    if z.shape != (len(gy), len(gx)):
        raise ValueError("Gradient input must match its axes.")
    if product not in {"tilt", "amplitude"} or horizontal_method not in (0, 1, 2):
        raise ValueError("Select Tilt or TGA and a supported horizontal derivative.")
    if (not np.isfinite([edge_distance, transition_distance, padding_percent, taper_percent, cutoff]).all()
            or min(edge_distance, transition_distance, cutoff) < 0
            or not 0 <= padding_percent <= 100 or not 0 <= taper_percent <= 100):
        raise ValueError("FFT margins and cutoff must be finite and nonnegative, with percentages in [0, 100].")
    dx, dy = gx[1] - gx[0], gy[1] - gy[0]
    rows, columns = (int(round(n * padding_percent / 100)) for n in z.shape)
    scale = 1.5 if transition_distance and (horizontal_method != 0 or cutoff) else 1
    if (len(gy) + 2*rows) * (len(gx) + 2*columns) * scale**2 > 16_000_000:
        raise ValueError("The gradient FFT workspace exceeds sixteen million cells.")
    if transition_distance:
        # Raster row order reproduces nearest-neighbour tie ordering in the reference workflow.
        residual, state = prepare_fft_grid(z[::-1], detrend_order, 0, 0)
        mask = np.pad(~state["missing"], ((rows, rows), (columns, columns)))
        distance, indices = distance_transform_edt(~mask, sampling=(dy, dx), return_indices=True)
        extension = np.pad(residual, ((rows, rows), (columns, columns)))[tuple(indices)]
        taper = np.cos(np.minimum(distance / transition_distance, 1) * np.pi / 2)**2
        prepared = (extension * taper)[::-1]
        # The reference raster workflow publishes the extended field as float32.
        prepared = prepared.astype(np.float32).astype(float)
        from xarray import DataArray

        x = gx[0] + np.arange(-columns, len(gx)+columns) * dx
        y = gy[0] + np.arange(-rows, len(gy)+rows) * dy
        data = DataArray(prepared, coords={"northing": y, "easting": x}, dims=("northing", "easting"))
        filtered = harmonica_tilt(data, backend=backend, horizontal_method=horizontal_method,
                                  cutoff=cutoff, positive_down=positive_down, product=product).values
        state = dict(row_slice=slice(rows, rows + len(gy)), column_slice=slice(columns, columns + len(gx)),
                     missing=~np.isfinite(z))
    else:
        # Reflect and taper in source raster order so nearest-fill ties are stable.
        prepared, state = prepare_fft_grid(z[::-1], detrend_order, padding_percent, taper_percent)
        prepared = prepared[::-1]
        state["missing"] = state["missing"][::-1]
        frequencies = frequency_grid(prepared.shape, dy, dx)
        if horizontal_method == 0 and cutoff == 0:
            from xarray import DataArray

            data = DataArray(prepared, coords={
                "northing": gy[0] + np.arange(-rows, len(gy)+rows) * dy,
                "easting": gx[0] + np.arange(-columns, len(gx)+columns) * dx,
            }, dims=("northing", "easting"))
            filtered = harmonica_tilt(data, backend=backend, positive_down=positive_down, product=product).values
        else:
            filtered = tilt_from_prepared_grid(
                prepared, *frequencies, dy, dx, central_xy=horizontal_method != 1,
                cutoff=cutoff, positive_down=positive_down, product=product,
            )
    output = finish_fft_grid(filtered, state, False)
    if edge_distance:
        distance = distance_transform_edt(np.pad(np.isfinite(z), 1), sampling=(dy, dx))[1:-1, 1:-1]
        output[distance <= edge_distance] = np.nan
    return output
