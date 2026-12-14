"""Standalone contracts for the second Processing extraction round."""
from pathlib import Path
import json
import subprocess
import sys

import numpy as np
import pytest


def test_inversion_defaults_and_summary_match_pre_extraction_golden():
    from terraworkbench_core.inversion import (
        default_observation_sigma, estimate_standard_deviations, normalized_rms,
    )
    golden = json.loads((Path(__file__).parent / 'fixtures/core_r2_inversion.json').read_text())
    sigma = estimate_standard_deviations(golden['observed'])
    np.testing.assert_array_equal(sigma, golden['sigmas'])
    assert normalized_rms(golden['observed'], golden['predicted'], sigma) == golden['normalized_rms']
    np.testing.assert_array_equal(estimate_standard_deviations([7., 7., 7.]), [golden['constant_sigma']] * 3)
    assert default_observation_sigma(-100.) == 5.
    with pytest.raises(ValueError):
        normalized_rms([1.], [1.], [0.])
    with pytest.raises(ValueError):
        estimate_standard_deviations([np.nan])


def test_r2_modules_do_not_require_qgis_or_qt():
    code = """
import sys, importlib, pkgutil
sys.path.insert(0, sys.argv[1])
class BlockHost:
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in {'qgis', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'qtpy'}:
            raise AssertionError('Host import: ' + name)
sys.meta_path.insert(0, BlockHost())
import terraworkbench_core as core
for item in pkgutil.iter_modules(core.__path__):
    importlib.import_module(core.__name__ + '.' + item.name)
from terraworkbench_core.inversion import estimate_standard_deviations, normalized_rms
from terraworkbench_core.spectral import nearest_fill_workspace
from terraworkbench_core.preprocessing import igrf_residual_records
from terraworkbench_core.gridding_methods import suggest_survey_cell_size
assert normalized_rms([1.,2.], [1.,2.], estimate_standard_deviations([1.,2.])) == 0.
assert nearest_fill_workspace([[1.,float('nan')]]).tolist() == [[1.,1.]]
assert igrf_residual_records([20.], [3.], [4.], [-12.])[0][-2:] == (7.,True)
assert suggest_survey_cell_size([[0.,0.],[4.,0.],[0.,4.],[4.,4.]]) == 2.
print('PASS: all core modules imported and r2 APIs executed with QGIS/Qt blocked')
"""
    subprocess.run([sys.executable, '-I', '-B', '-c', code, str(Path(__file__).resolve().parents[1])],
                   check=True, capture_output=True, text=True)


def test_fft_workspace_ties_masks_and_input_preservation():
    from terraworkbench_core.spectral import nearest_fill_workspace
    values = np.array([[1., -99999., 3.], [4., 5., 6.]])
    missing = values == -99999.
    original = values.copy()
    # Equidistant left/right/below: EDT chooses the left cell.
    np.testing.assert_array_equal(nearest_fill_workspace(values, missing), [[1., 1., 3.], [4., 5., 6.]])
    np.testing.assert_array_equal(values, original)
    with pytest.raises(ValueError, match='no finite observations'):
        nearest_fill_workspace(np.full((2, 2), np.nan))
    np.testing.assert_array_equal(nearest_fill_workspace([[1., np.nan]]), [[1., 1.]])


def test_bouguer_plate_land_sea_and_nan():
    pytest.importorskip('harmonica')
    from terraworkbench_core.gravity_corrections import bouguer_plate_correction
    elevation = np.array([-100., 0., 100., np.nan])
    actual = bouguer_plate_correction(elevation)
    # Independent infinite-plate formula; G as used by Harmonica (SI).
    expected = 2 * np.pi * 6.67430e-11 * np.array([1630., 2670., 2670., 2670.]) * elevation * 1e5
    np.testing.assert_allclose(actual, expected, rtol=2e-15, atol=0, equal_nan=True)


def test_igrf_direction_uses_shared_elements_and_scalar_rounding(monkeypatch):
    from terraworkbench_core import geomagnetism
    monkeypatch.setattr(geomagnetism, 'evaluate_igrf', lambda *a, **k: ([3.], [4.], [-12.]))
    total, horizontal, declination, inclination = geomagnetism.igrf_direction_elements(0., 0., 0., '2025-01-01')
    assert (total, horizontal) == (13., 5.)
    assert declination == 36.86989764584402
    assert inclination == 67.38013505195957


def test_igrf_residual_sign_and_missing_components():
    from terraworkbench_core.preprocessing import igrf_residual_records
    rows = igrf_residual_records([20., 20.], [3., np.nan], [4., 4.], [-12., -12.])
    assert rows[0][:4] == (3., 4., 12., 13.)
    assert rows[0][-2:] == (7., True)
    assert rows[1] == (None,) * 7 + (False,)


def test_flight_qc_summary_missing_and_singleton():
    from terraworkbench_core.preprocessing import (
        flight_line_metrics, flight_record_quality, flight_quality_summary, QC_INVALID,
    )
    metrics = flight_line_metrics([0., 3., 6.], [0., 0., 0.], [0., 1., 2.], clearance=[np.nan] * 3)
    flags = flight_record_quality(metrics, values=[1., np.nan, 3.])
    assert flags[1] & QC_INVALID
    summary = flight_quality_summary(metrics, flags)
    assert summary[0:2] == (3, int(np.count_nonzero(flags)))
    assert summary[3:6] == (3., 1., 3.)
    assert summary[-2:] == (None, None)
    single = flight_line_metrics([0.], [0.], [0.])
    assert flight_record_quality(single)[0] & QC_INVALID


def test_base_station_summary_units_and_coverage():
    from terraworkbench_core.preprocessing import base_station_quality, base_station_summary
    time = np.array([0., 1., 3.])
    metrics = base_station_quality(time, [10., 12., 16.])
    summary = base_station_summary(time, metrics)
    assert summary[:4] == [3, int(np.count_nonzero(metrics['flags'])), 3., 2.]
    assert summary[4] == pytest.approx(2.)


def test_magnetic_record_composition_and_lag_edges():
    from terraworkbench_core.survey_corrections import magnetic_line_corrections
    rows, count = magnetic_line_corrections(
        [0., 1., 2.], [0., 1., 2.], [0., 0., 0.], [10., 12., 14.],
        radius=0, sine=3., base_time=[0., 2.], base_values=[100., 102.],
    )
    assert count == 0
    assert [row[4] for row in rows] == [14., 15., 16.]
    assert all(row[-1] for row in rows)
    shifted, _ = magnetic_line_corrections([0., 1., 2.], [0., 1., 2.], [0., 0., 0.], [10., 12., 14.], lag=.5, radius=0)
    assert shifted[0][1] == 11.
    assert np.isnan(shifted[-1][4]) and not shifted[-1][-1]


def test_gravity_record_signs_shared_drift_and_invalid_term():
    from terraworkbench_core.survey_corrections import (
        gravity_record_correction, gravity_line_terms, survey_drift_reference,
    )
    assert gravity_record_correction(100., 2., 3., 4.) == (2., 3., 4., 91., True)
    assert gravity_record_correction(100., 2., 3., 4., 1.)[3] == 99.
    assert gravity_record_correction(100., 2., 3., 4., 0.)[3] == 95.
    assert gravity_record_correction(100., 2., 3., np.nan)[3:] == (None, False)
    # The pre-existing missing-tide error remains explicit in this extraction.
    with pytest.raises(TypeError):
        gravity_record_correction(100., 2., None, 4.)
    reference = survey_drift_reference([3600., 0., 7200.])
    _, drift = gravity_line_terms([3600., 7200.], [0., 0.], [0., 0.], [0., 0.], 2., reference)
    np.testing.assert_array_equal(drift, [2., 4.])


def test_automatic_survey_cell_size_policies():
    from terraworkbench_core.gridding_methods import suggest_survey_cell_size
    xy = np.array([[0., 0.], [4., 0.], [0., 4.], [4., 4.]])
    assert suggest_survey_cell_size(xy) == 2.
    assert suggest_survey_cell_size(xy, line_spacing=12., divisor=6) == 2.
    assert suggest_survey_cell_size(xy, ['a', 'a', 'b', 'b'], divisor=4) == 1.
    with pytest.raises(ValueError, match='two-dimensional area'):
        suggest_survey_cell_size([[0., 0.], [1., 0.]])
