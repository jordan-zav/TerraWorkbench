import numpy as np

from _common import main, operation


def run(output):
    """Check that a centered dewow returns the processed trace and removed trend."""
    sample = np.arange(21)
    traces = np.stack((np.full(21, 2.), np.cos(sample) + 3.))
    result = operation("gpr.dewow", traces=traces, dt_s=1e-9, window_samples=5)
    np.testing.assert_allclose(result["traces"] + result["removed_trend"], traces)
    np.testing.assert_allclose(result["traces"][0], 0., atol=1e-12)
    return {"traces": len(traces), "samples_per_trace": len(sample), "dt_s": 1e-9}


if __name__ == "__main__":
    main(run)
