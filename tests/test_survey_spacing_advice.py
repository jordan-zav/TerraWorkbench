import numpy as np
import pytest

from terraworkbench_core.survey_spacing_advice import spacing_advice


def test_spacing_zones_and_ground_clearance():
    xy = np.array([(x, y) for x in (0, 500, 1000, 2000, 3000) for y in range(20)])
    tracks = np.arange(len(xy)).reshape(5, 20)
    height = np.repeat([500/.43, 500/.43, 1000, 1000, 1000], 20)
    result = spacing_advice(xy, tracks, clearance=height, gradient=True, zone_breaks=[700])
    assert [zone["median"] for zone in result["zones"]] == pytest.approx([.43, 1.])
    assert not result["review"]
    assert not result["missing"]
    assert not result["unmeasured"]


def test_spacing_estimate_and_missing_coverage():
    xy = np.array([(x, y) for x in (0, 250) for y in range(20)])
    tracks = [np.arange(20), np.arange(25, 40)]
    model = np.full(len(xy), 400.)
    result = spacing_advice(xy, tracks, altitude=model + 250/2.7, elevation=model, model_type="DSM")
    assert result["source"] == "estimated_DSM"
    assert result["review"]
    assert result["zones"][0]["median"] == pytest.approx(2.7)
    assert result["unmeasured"] == 10
    assert spacing_advice(xy, tracks)["missing"] == ["ground_clearance_or_altitude_and_elevation"]
