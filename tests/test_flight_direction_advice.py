import numpy as np
import pytest

from terraworkbench_core.flight_direction_advice import flight_direction_advice


@pytest.mark.parametrize("difference", [-6., 0.])
def test_flight_direction_by_sector_and_stage(difference):
    xy = np.array([(x, y) for x in range(0, 2000, 250) for y in range(0, 2000, 25)])
    tracks = np.arange(len(xy)).reshape(8, -1)
    tracks[1::2] = tracks[1::2, ::-1]
    background = (xy[:, 0]+xy[:, 1]) * .001
    field = background + np.repeat([difference/2, -difference/2]*4, 80)
    report = flight_direction_advice(
        xy, tracks, {"raw": field, "processed": background},
        {"wide": (0, 2000, 0, 2000), "narrow": (0, 500, 0, 2000)},
        gradient_channel=background, maximum_gradient=.01, minimum_overlap=600,
        sample_step=25, azimuth=0)
    wide = report["sectors"]["wide"]
    assert wide["raw"]["difference_nT"] == pytest.approx(difference)
    assert wide["raw"]["review"] == (difference != 0.)
    assert wide["processed"]["difference_nT"] == pytest.approx(0)
    assert not wide["processed"]["review"]
    assert report["sectors"]["narrow"]["raw"]["status"] == "inconclusive"


def test_gradient_limit_is_optional_and_reports_the_lines_it_discards():
    xy = np.array([(x, y) for x in range(0, 2000, 250) for y in range(0, 2000, 25)])
    tracks = np.arange(len(xy)).reshape(8, -1)
    tracks[1::2] = tracks[1::2, ::-1]
    slope = np.where(xy[:, 0] < 1000, .05, .001) * xy[:, 1]
    field = slope + np.repeat([-3., 3.]*4, 80)
    options = dict(minimum_overlap=600, sample_step=25, azimuth=0)
    sectors = {"quiet": (0, 900, 0, 2000), "all": (0, 2000, 0, 2000)}
    free = flight_direction_advice(xy, tracks, {"f": field}, sectors, **options)["sectors"]["all"]["f"]
    strict = flight_direction_advice(xy, tracks, {"f": field}, sectors, gradient_channel=slope,
                                     maximum_gradient=.025, **options)["sectors"]["all"]["f"]
    assert free["lines"] == free["available_lines"] == strict["available_lines"] == 6
    assert strict["lines"] < free["lines"]
    with pytest.raises(ValueError, match="reference channel"):
        flight_direction_advice(xy, tracks, {"f": field}, sectors, maximum_gradient=.025, **options)
