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
