import numpy as np

from _common import main, operation


def run(output):
    """Check a fixed linear resolution example with declared sensitivity and noise."""
    result = operation("inversion.linear_resolution", sensitivity=np.eye(2), data_std=[1., 2.],
                       regularization=np.eye(2), beta=1.)
    np.testing.assert_allclose(result["resolution"], np.diag([.5, .2]))
    return {"resolution": result["resolution"].tolist(), "target": "fixed linear model"}


if __name__ == "__main__":
    main(run)
