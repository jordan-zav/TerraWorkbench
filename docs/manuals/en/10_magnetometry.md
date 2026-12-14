# 10. Magnetometry, the main field and compact sources

[English](../en/10_magnetometry.md) · [Español](../es/10_magnetometria.md) · [Português](../pt/10_magnetometria.md)

## Identify the input quantity

Total field, IGRF-residual anomaly and sensor differences are not interchangeable. Subtracting the main field again from an anomaly introduces a magnitude error. Record base station, date and previous corrections. A commercial or historical channel name does not necessarily describe its present content.

igrf_field computes East, North and Up components, total field and angular elements through ppigrf. Inputs are geodetic longitude/latitude, height in kilometres and a date valid for the installed coefficients. The Core records coefficient file, hash and epoch range. It does not automatically reproject coordinates or convert a vertical datum. [IGRF models the main field](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field), not local anomalies.

## RTP, RTE and components

By default, RTP preserves the input mean over valid cells. A zero-mean output is optional. In the magnetic pipeline, the setting applies to the published RTP grid; derivatives and other products use the same computational surface.

Reduction to the pole or equator transforms an anomaly under assumptions about field and magnetisation directions. An induced direction may be inadequate in the presence of remanence. Conditions producing small denominators need stabilisation; a symmetric map does not certify physical correctness.

magnetic_components provides component conversion and TMI reconstruction from gradients with explicit directions. Weak-mode and mean-level recovery depend on the method's constraints; gradient integration does not necessarily recover a measured absolute datum. Document gradient units and any unobservable component.

## Enhancement products

| Product | Emphasis | Limitation |
| --- | --- | --- |
| Horizontal derivatives and THDR | Lateral variation | Noise and orientation sensitivity |
| Vertical derivative | Short wavelengths | Amplifies high-frequency errors |
| Total gradient amplitude (analytic signal), TGA / AS | Combined gradients | Not susceptibility |
| Tilt, theta and TDX | Contrasts and gradient ratios | Instability with small denominators |
| Pseudogravity | Transformation under a source model | Requires assumptions; not measured gravity |

Units and trend restoration depend on the product. Preserve a corrected, unenhanced grid as the quantitative modelling reference.

## Dipoles and compact objects

magnetic_dipole_field and fit_magnetic_dipoles provide forward and local position/moment fitting. They require geometry, initial ranges, bounds and enough observations. A fitted dipole does not classify UXO or establish hazard, material or age. Check the dipole approximation against object size and sensor distance.

See [magnetic components](../../reference/methods/magnetic_component_api.md), [compact sources](../../reference/methods/compact_magnetics.md), [acquisition contracts](../../guides/technical/standalone_acquisition.md) and [method sources](../../research/PAPER_BACKED_MAGNETIC_METHODS.md).

RTP and RTE are magnetic field transformations. Magnetic pseudogravity applies scaled vertical integration to a vertically reduced anomaly such as an RTP result. RTE leaves horizontal directions. Report pseudogravity as an interpretive scaled quantity unless independently calibrated to gravity units.

DX, DY, 1VD, 2VD, THDR and TGA / AS are available for any potential field. TDR — Tilt defaults to historical Harmonica X/Y derivatives, FFT for Z, upward-positive sign and Butterworth off. Its X/Y method also accepts FFT or central differences. Saved grav_tilt steps run with the original upward-positive parameters. Generate TGA / AS, THDR and Tilt in parallel from the same source or RTP result. Applying a second TGA differentiates the amplitude and amplifies noise.

## Related implementation

[geomagnetism](../../../terraworkbench_core/geomagnetism.py), [magnetic_components](../../../terraworkbench_core/magnetic_components.py), [magnetic_pipeline](../../../terraworkbench_core/magnetic_pipeline.py), [magnetic_products](../../../terraworkbench_core/magnetic_products.py), [compact_magnetics](../../../terraworkbench_core/compact_magnetics.py)

## RTP + Tilt with survey context

In the filter stack, select a projected residual magnetic grid and open **RTP + Tilt**. Set the final extent inside the grid. Up to 10 km of available survey data around the extent are used before cropping both GeoTIFFs. An empty extent processes the entire input. In automatic IGRF mode, use a valid survey date from metadata or enter it explicitly.

Tilt is in degrees, positive downward. FFT is the default. **Central differences** changes the X/Y derivatives only. The vertical derivative still uses FFT. The optional second-order Butterworth filter affects Tilt only and is off at a cutoff of zero.

![RTP + Tilt form with a final extent inside the Kemess RMI, central differences selected and Butterworth off.](../assets/en/release120-rtp-tilt.png)

For the standalone **TDR — Tilt** filter, select the vertical sign convention of the reference grid. The historical convention is positive upward. The positive-downward option follows the CGG Tilt convention.

![Standalone Tilt form with the positive-downward sign selected.](../assets/en/release120-tilt.png)

![Positive-downward Tilt of Kemess with central X/Y differences, displayed in QGIS.](../assets/shared/release120-tilt-map.png)

---

[Contents](README.md) · [Previous](09_fft_spectra.md) · [Next](11_gravimetry.md)

## Apparent magnetic susceptibility (SI)

Induced finite-layer model: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k in rad/m, F in nT, t=1 m by default. Input RTP: inclination 90, declination 0; TMI: supply grid-north field angles for internal RTP. Output is SI contrast with zero mean. Use for a known flat source layer; remanence, unknown thickness and low inclinations bias results. Downward and RTP gains are capped separately. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugation (flight-line stripes)

H=1-B_HP(k) C(delta), where C=cos(pi delta/(2 w))^2 inside angular half-width w about the flight-line normal and zero outside. Azimuth is clockwise from grid north. Use to suppress short-wavelength acquisition stripes parallel to flight lines. Inspect the removed component: parallel geological features may also be lost.

## Matched filter (shallow / deep layer)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_shallow+P_deep). Positive layer powers are fitted to the radial spectrum. Zero depths request linear log-power fits to its high/low thirds; inspect those statistical depths before interpretation. Use for regional/residual separation of independent source ensembles. Overlapping spectra and correlated geology prevent exact separation. Spector and Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.

TGA / AS is the preferred name for total gradient amplitude (analytic signal), sqrt(DX² + DY² + DZ²). For magnetic data this is the conventional 3D analytic-signal amplitude; the naming follows Nabighian (1972), Roest et al. (1992) and Li (2006). Derivative noise and 3D magnetisation effects remain. New catalogue steps use total_gradient_amplitude. Saved mag_as Processing IDs, AS product keys and explicit historical output names still work.
