import numpy as np

from terraworkbench_core.tilt_noise_advice import tilt_noise_advice


def test_noise_scale_and_support():
    tga = np.array([[0., .02], [.03, np.nan]])
    output, report = tilt_noise_advice(tga, 10., crossover_rms=.2)
    np.testing.assert_equal(output, [[1., 1.], [0., np.nan]])
    assert report["flagged"] == 2
    assert report["scale"] == .02
    assert tilt_noise_advice(tga, 10.)[0] is None
    assert tilt_noise_advice(tga, 10., noise_scale=.01, crossover_rms=.2)[1]["flagged"] == 1
