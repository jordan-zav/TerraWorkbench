import numpy as np

from terraworkbench_core.survey_datum_advice import datum_advice


def test_datum_shift_with_opposite_lag_and_flat_terrain():
    xy = np.array([(x, y) for x in np.arange(0, 1600, 200) for y in np.arange(0, 2000, 40)])
    tracks = np.arange(len(xy)).reshape(8, -1)
    tracks[1::2] = tracks[1::2, ::-1]

    def surface(points):
        x, y = points.T
        return 20*np.cos(x/170) + 30*np.sin(y/300) + 8*np.sin((x+y)/100)

    true_shift = [-200, -420]
    radar = np.full(len(xy), 120.)
    heights = surface(xy + true_shift)
    for sign, rows in zip(np.tile([1, -1], 4), tracks):
        heights[rows] = surface(xy[rows] + true_shift + [0, 20*sign])
    result = datum_advice(xy, tracks, heights+radar, radar, surface)
    assert result["status"] == "measured"
    np.testing.assert_allclose(result["shift_m"], true_shift, atol=40.)
    assert result["dispersion_after_m"] < result["dispersion_before_m"]
    assert result["directions"][0]["shift_m"][1] > result["directions"][1]["shift_m"][1]
    flat = datum_advice(xy, tracks, radar, radar, lambda p: np.zeros(len(p)))
    assert flat["status"] == "inconclusive"
    assert flat["missing"] == ["relief"]
