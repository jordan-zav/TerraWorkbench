import numpy as np

from terraworkbench_core.line_processing import leveling_neighbors

from compat.line_processing import (
    evaluate_polynomial_correction,
    polynomial_residual_statistics,
    residual_statistics,
    robust_line_corrections,
    robust_polynomial_line_corrections,
)


def test_line_level_solution_reduces_crossover_rms_and_rejects_outlier():
    rows = [
        ("L1", "T1", 10.0),
        ("L2", "T1", -4.0),
        ("L1", "T2", 8.0),
        ("L2", "T2", -6.0),
        ("L1", "T1", 1000.0),
    ]
    corrections, keep = robust_line_corrections(rows, 4.5)
    stats = residual_statistics(rows, corrections, keep)
    assert keep.tolist() == [True, True, True, True, False]
    assert set(corrections) == {"L1", "L2", "T1", "T2"}
    assert stats["rms_after"] < 1e-8
    assert stats["rms_before"] > 5.0


def test_zero_mean_anchor():
    corrections, _ = robust_line_corrections([("L1", "T1", 5.0)])
    assert np.isclose(sum(corrections.values()), 0.0)


def test_roundoff_sized_mad_does_not_drop_crossover_lines():
    rows = [
        (f"L{index}", "T1", residual)
        for index, residual in enumerate((8.0, -8.0, 8.0 + 3e-11, -8.0, 8.0 + 3e-11))
    ]
    corrections, keep = robust_line_corrections(rows)

    assert keep.all()
    assert set(corrections) == {row[0] for row in rows} | {"T1"}
    assert residual_statistics(rows, corrections, keep)["rms_after"] < 1e-9


def test_neighbor_weight_only_smooths_adjacent_overlapping_supported_lines():
    tracks = {
        "L1": np.array([[0, 0], [0, 100]]),
        "L2": np.array([[25, 100], [25, 0]]),
        "L3": np.array([[50, 0], [50, 100]]),
        "gap": np.array([[200, 0], [200, 100]]),
        "separate": np.array([[225, 200], [225, 300]]),
    }
    links = leveling_neighbors(tracks)
    assert {frozenset(link) for link in links} == {
        frozenset(("L1", "L2")), frozenset(("L2", "L3"))
    }
    crossovers = [("L1", "T1", 5.), ("L2", "T1", -5.)]
    baseline, keep = robust_line_corrections(crossovers)
    zero, same_keep = robust_line_corrections(crossovers, neighbors=links, neighbor_weight=0)
    smoothed, smoothed_keep = robust_line_corrections(crossovers, neighbors=links, neighbor_weight=1)
    assert zero == baseline
    np.testing.assert_array_equal(keep, same_keep)
    np.testing.assert_array_equal(keep, smoothed_keep)
    assert set(smoothed) == {"L1", "L2", "T1"}
    assert abs(smoothed["L1"] - smoothed["L2"]) < abs(baseline["L1"] - baseline["L2"])
    assert abs(sum(smoothed.values())) < 1e-12


def test_polynomial_crossover_leveling_recovers_along_line_drift():
    positions = np.linspace(-1.0, 1.0, 7)
    rows = [
        ("flight", "tie", 5.0 + 3.0 * position, position, position)
        for position in positions
    ]
    corrections, keep = robust_polynomial_line_corrections(
        rows, order=1, damping=1e-12
    )
    stats = polynomial_residual_statistics(rows, corrections, keep)
    assert keep.all()
    assert stats["rms_after"] < 1e-8
    assert stats["rms_before"] > 5.0
    assert evaluate_polynomial_correction(corrections["flight"], 1.0) < 0.0
