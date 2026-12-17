import numpy as np

from terraworkbench_core.microlevel import microlevel_grid, suggest_microlevel_wavelengths


def test_microlevel_removes_line_corrugation_without_changing_mean():
    rows, columns = 128, 96
    x = np.arange(columns)
    corrugation = np.tile(4.0 * np.sin(2.0 * np.pi * x / 8.0), (rows, 1))
    geology = np.tile(np.linspace(-10.0, 10.0, rows)[:, None], (1, columns))
    data = geology + corrugation
    corrected, correction = microlevel_grid(data, 25.0, 25.0, 0.0, 300.0, 2000.0)
    assert np.isclose(corrected.mean(), data.mean(), atol=1e-10)
    assert np.std(corrected - geology) < np.std(corrugation) * 0.2
    assert np.std(correction) > 1.0



def test_stripe_rms_keeps_grid_units_and_selects_azimuth_and_wavelength():
    from terraworkbench_core.microlevel import stripe_rms

    x = np.arange(240) * 50.
    y = np.arange(160) * 50.
    easting, northing = np.meshgrid(x, y)
    good = 6 * np.cos(2 * np.pi * easting / 500)
    other = 20 * np.cos(2 * np.pi * northing / 500)
    broad = 40 * np.cos(2 * np.pi * easting / 2000)
    field = good + other + broad
    assert np.isclose(stripe_rms(field, 50, 50, 0, taper_distance=50), 6 / np.sqrt(2))
    field[40:55, 90:110] = np.nan
    assert np.isclose(stripe_rms(field, 50, 50, 0), 6 / np.sqrt(2), atol=0.25)
    assert stripe_rms(field, 50, 50, 90) > 13


def test_suggested_wavelengths_scale_with_line_spacing():
    assert suggest_microlevel_wavelengths(200.0) == (750.0, 2500.0)
    assert suggest_microlevel_wavelengths(100.0) == (400.0, 1250.0)
    assert suggest_microlevel_wavelengths(40.0) == (150.0, 500.0)
    assert suggest_microlevel_wavelengths(5.0) == (50.0, 50.0)
    for unknown in (None, 0.0, -5.0, float("nan"), "x"):
        assert suggest_microlevel_wavelengths(unknown) == (750.0, 2500.0)


def test_profile_correction_cap_smoothing_diagnostics_and_gap():
    from terraworkbench_core.microlevel import limit_profile_correction

    x = np.r_[np.arange(20.), 200 + np.arange(20.)]
    raw = np.r_[np.full(20, 8.), np.full(20, -8.)]
    removed, details = limit_profile_correction(
        raw, x, np.zeros_like(x), np.ones(len(x)), maximum_correction=3.,
        along_smoothing=10., crossover_rms=2.,
    )
    np.testing.assert_allclose(removed, np.sign(raw)*3)
    assert details["capped_percent"] == 100.
    assert np.isclose(details["correction_mean_square"], 9.)
    assert details["exceeds_crossover_rms"]
    bounded, details = limit_profile_correction(
        raw, x, np.zeros_like(x), np.ones(len(x)), crossover_rms=2.,
    )
    assert np.max(abs(bounded)) <= 2.
    assert not details["exceeds_crossover_rms"]


def test_directional_ratio_separates_line_stripes_from_known_oblique_field():
    from terraworkbench_core.microlevel import directional_stripe_ratio

    axis = np.arange(256) * 25.
    x, y = np.meshgrid(axis, axis)
    oblique = 3 * np.cos(2*np.pi*(x*np.cos(np.deg2rad(20)) + y*np.sin(np.deg2rad(20)))/500)
    stripes = 2 * np.cos(2*np.pi*x/500)
    kwargs = {"wavelengths": (380., 620.), "taper_distance": 600.}
    background = directional_stripe_ratio(oblique, 25., 25., 0., **kwargs)
    with_stripes = directional_stripe_ratio(oblique + stripes, 25., 25., 0., **kwargs)
    assert background < .1
    assert with_stripes > 1.5


def test_capped_raster_smoothing_follows_north_up_and_south_up_axes():
    from terraworkbench_core.microlevel import limit_grid_correction

    data = np.zeros((43, 41))
    data[20, 16] = 10
    result, metrics = limit_grid_correction(data, 10, 10, 30, maximum_correction=2., along_smoothing=100.)
    north_up, _ = limit_grid_correction(data[::-1], 10, -10, 30,
                                        maximum_correction=2., along_smoothing=100.)
    assert np.max(abs(result)) < 2
    np.testing.assert_allclose(result, north_up[::-1], atol=1e-13)
    assert metrics["capped_percent"] > 0.


def test_profile_proposal_uses_line_medians_instead_of_local_peak_samples():
    from terraworkbench_core.microlevel import suggest_microlevel_controls

    line = np.repeat([12, 18], 5)
    raw = np.array([2., 2., 2., 50., 70., -4., -4., -4., -50., -70.])
    proposed, width = suggest_microlevel_controls(raw, 250, line_ids=line)
    assert proposed == 3.5
    assert width == 500.
