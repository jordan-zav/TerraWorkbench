"""Magnetic equivalent-layer and directional Fourier filters, in SI and metres."""

import numpy as np
from scipy.optimize import nnls

from .spectral import butterworth_highpass, magnetic_field_transform
from .spectral_analysis import grid_power_spectrum, binned_power_spectrum, fit_spectral_depth


def susceptibility_transfer(east, north, radial, field_nt=50000., depth=0.,
                            thickness=1., inclination=90., declination=0., max_gain=100.):
    """Invert a horizontal induced magnetic layer of finite thickness t (default 1 m).

    With k in rad/m, B_RTP(k) = (F/2) exp(-k h) (1-exp(-k t)) chi_SI(k).
    Thus chi = 2 exp(k h) B_RTP / [F (1-exp(-k t))]. The familiar 2*pi*F
    Gaussian-unit response becomes F/2 in SI (chi_SI=4*pi*chi_cgs).
    TMI is reduced internally using the supplied grid-north field direction;
    for RTP use I=90, D=0. DC susceptibility is unobservable and set to zero.
    Continuation and directional amplification are each capped by max_gain;
    this regularization biases recovery at unstable wavelengths. Assumes no
    remanence, flat layer top and known thickness/depth; this is an apparent
    contrast, not an absolute or unique geological inversion.

    References: Blakely (1995), Potential Theory in Gravity and Magnetic
    Applications, Fourier magnetic layer response; Seequent MAGMAP apparent
    susceptibility documentation (vertical-prism alternative, not this layer).
    """
    if not np.isfinite([field_nt, depth, thickness, inclination, declination, max_gain]).all():
        raise ValueError("Susceptibility parameters must be finite")
    if field_nt <= 0 or depth < 0 or thickness <= 0 or max_gain <= 1 or abs(inclination) > 90:
        raise ValueError("Require positive field/thickness, nonnegative depth and gain > 1")
    inverse = np.zeros_like(radial)
    use = radial > 0
    inverse[use] = (2 / field_nt * np.exp(np.minimum(radial[use] * depth, np.log(max_gain)))
                    / -np.expm1(-radial[use] * thickness))
    return inverse * magnetic_field_transform(east, north, radial, inclination,
                                              declination, 90., 0., max_gain=max_gain)


def decorrugation_transfer(east, north, radial, azimuth=0., wavelength=1000.,
                          order=4, angular_width=15.):
    """Remove high-frequency energy normal to flight lines (azimuth from north).

    H=1-B_HP(k)*C(delta); C=cos(pi*delta/(2*w))**2 inside |delta|<w,
    zero outside. delta is the axial angle to the line normal, w a half-width
    in degrees. DC and low-frequency geology are retained. Geological energy
    aligned with the acquisition stripes can also be removed: inspect input
    minus output, never infer leveling accuracy from smoother appearance.
    """
    if not np.isfinite([azimuth, wavelength, order, angular_width]).all():
        raise ValueError("Decorrugation parameters must be finite")
    if not 0 < angular_width <= 90 or int(order) != order or order < 1 or wavelength <= 0:
        raise ValueError("Require positive cutoff, integer order and angular half-width in (0, 90]")
    delta = (np.rad2deg(np.arctan2(east, north)) - azimuth) % 180 - 90
    directional = np.where(np.abs(delta) < angular_width,
                           np.cos(np.pi * np.clip(delta / angular_width, -1, 1) / 2)**2, 0.)
    return 1 - butterworth_highpass(radial, wavelength, int(order)) * directional


def matched_layer_model(values, spacing, shallow=0., deep=0.):
    """Fit two independent equivalent strata P_j=A_j exp(-2 k h_j).

    Spector & Grant (1970), doi:10.1190/1.1440092; Syberg (1972),
    doi:10.1111/j.1365-2478.1972.tb00619.x. Zero depths request separate
    linear log-power fits to the low/high thirds of the existing radial PSD.
    Nonnegative layer powers are fitted to radial bins in relative-power
    least squares. Automatic depths are statistical distances below the
    observation plane, not unique source tops. Reject unresolvable spectra.
    """
    if not np.isfinite([shallow, deep]).all() or min(shallow, deep) < 0:
        raise ValueError("Layer depths must be finite and nonnegative")
    if np.ptp(values) <= np.finfo(float).eps * max(1., np.max(np.abs(values))) * 16:
        raise ValueError("A constant grid cannot resolve matched layers")
    spectrum = grid_power_spectrum(values, spacing)
    edges = np.linspace(0, np.pi / max(spacing), max(16, min(values.shape) // 2) + 1)
    bins = binned_power_spectrum(spectrum, edges)
    use = np.isfinite(bins['power']) & (bins['power'] > 0) & (bins['count'] > 0)
    k, power = bins['wavenumber'][use], bins['power'][use]
    if len(k) < 12:
        raise ValueError("Matched filter needs at least twelve positive radial bins")
    third = max(4, len(k) // 3)
    if shallow == 0:
        shallow = fit_spectral_depth(k, power, fit_range=(k[-third], k[-1]))['depth_m']
    if deep == 0:
        deep = fit_spectral_depth(k, power, fit_range=(k[0], k[third-1]))['depth_m']
    if not 0 <= shallow < deep:
        raise ValueError("Matched layers need resolved depths: 0 <= shallow < deep; inspect the radial spectrum")
    # Reference the first bin to avoid underflow in deep-layer columns.
    design = np.exp(-2 * (k[:, None] - k[0]) * np.array([shallow, deep]))
    scale = np.maximum(power / power.max(), 1e-12)
    amplitudes, _ = nnls(design / scale[:, None], (power / power.max()) / scale)
    if np.any(amplitudes <= 0):
        raise ValueError("Spectrum does not resolve two positive layer powers")
    return dict(depths=[float(shallow), float(deep)],
                log_amplitudes=(np.log(amplitudes) + 2*k[0]*np.array([shallow, deep])).tolist())


def matched_transfer(radial, model, output=0):
    """Wiener component estimate H_j=P_j/(P_shallow+P_deep); outputs sum to input.

    Correlated sources and overlapping spectra prevent exact separation.
    """
    if output not in (0, 1):
        raise ValueError("Matched output must be 0 (shallow) or 1 (deep)")
    logs = np.asarray(model['log_amplitudes'])[:, None, None] - 2*np.asarray(model['depths'])[:, None, None]*radial
    logs -= logs.max(axis=0)
    powers = np.exp(logs)
    return powers[output] / powers.sum(axis=0)
