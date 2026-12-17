"""Harmonica transformations on regular potential-field grids."""

def apply_harmonica_filter(data, operation, *, backend=None, **settings):
    """Apply a Harmonica transform to a complete easting/northing DataArray.

    Wavelength and height displacement use the same length unit as the grid
    axes (usually metres). Field and magnetization angles are in degrees.
    Derivative orders are positive integers. The grid orientation is preserved.
    """
    if backend is None:
        import harmonica as backend

    return getattr(backend, operation)(data, **settings)


def harmonica_grid_filter(values, easting, northing, operation, **settings):
    """Apply a Harmonica transform to a NumPy grid and return a NumPy grid.

    The values have shape (northing, easting). Axes are evenly spaced, ascending
    and expressed in projected length units. Angles use Harmonica conventions.
    """
    from xarray import DataArray

    grid = DataArray(
        values, coords={"northing": northing, "easting": easting},
        dims=("northing", "easting"),
    )
    return apply_harmonica_filter(grid, operation, **settings).values


def gradient_product(dx, dy, product, *, dz=None, azimuth=0.0):
    """Combine east, north and upward derivatives in field units per axis length.

    Tilt, TDX and theta return degrees. Directional azimuth is clockwise from
    grid north in degrees. The directional and amplitude products return
    derivative units.
    """
    import numpy as np

    if product == "directional":
        angle = np.deg2rad(azimuth)
        return np.sin(angle) * dx + np.cos(angle) * dy
    if product == "amplitude":
        return np.sqrt(dx**2 + dy**2 + dz**2)
    thdr = np.hypot(dx, dy)
    if product == "thdr":
        return thdr
    if product == "tilt":
        return np.degrees(np.arctan2(dz, thdr))
    if product == "tdx":
        return np.degrees(np.arctan2(thdr, np.abs(dz)))
    if product == "theta":
        amplitude = np.hypot(thdr, dz)
        ratio = np.zeros_like(amplitude)
        np.divide(thdr, amplitude, out=ratio, where=amplitude > 0.0)
        theta = np.degrees(np.arccos(np.clip(ratio, 0.0, 1.0)))
        theta[amplitude == 0.0] = 0.0
        return theta
    raise ValueError(f"Unknown gradient product: {product}")


def harmonica_product(data, product, *, backend=None, azimuth=0.0, height=None):
    """Compute a residual or gradient product of a complete projected grid.

    Residual height is in axis units and subtracted from the original field
    via upward continuation. Gradient conventions follow gradient_product.
    """
    import numpy as np

    if product == "residual":
        regional = apply_harmonica_filter(
            data, "upward_continuation", backend=backend, height_displacement=height
        )
        return data - regional
    dx = apply_harmonica_filter(data, "derivative_easting", backend=backend, order=1)
    dy = apply_harmonica_filter(data, "derivative_northing", backend=backend, order=1)
    dz = None
    if product not in ("thdr", "directional"):
        dz = apply_harmonica_filter(
            data, "derivative_upward", backend=backend, order=1
        ).values
    values = gradient_product(dx.values, dy.values, product, dz=dz, azimuth=azimuth)
    return data.copy(data=np.asarray(values, dtype=np.float64))


def harmonica_tilt(data, *, backend=None, horizontal_method=0, cutoff=0.0, positive_down=False, product="tilt"):
    """Tilt in degrees or its TGA, using the same selected derivatives."""
    if horizontal_method == 0 and cutoff <= 0.0:
        result = harmonica_product(data, product, backend=backend)
        return -result if positive_down and product == "tilt" else result

    from .spectral import finish_fft_grid, frequency_grid, prepare_fft_grid, tilt_from_prepared_grid

    dx = float(data.easting.values[1] - data.easting.values[0])
    dy = float(data.northing.values[1] - data.northing.values[0])
    prepared, state = prepare_fft_grid(data.values, 0, 25, 100)
    frequencies = frequency_grid(prepared.shape, dy, dx)
    tilt = tilt_from_prepared_grid(
        prepared, *frequencies, dy, dx, central_xy=horizontal_method != 1,
        cutoff=cutoff, positive_down=positive_down, product=product,
    )
    return data.copy(data=finish_fft_grid(tilt, state, False))
