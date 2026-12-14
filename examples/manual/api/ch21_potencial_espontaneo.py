import numpy as np

from _common import main, operation


def run(output):
    """Check a referenced surface potential from neutral prescribed sources."""
    observations = [[0., 0., 0.], [-2., 0., 0.], [2., 0., 0.]]
    voltage = operation("sp.prescribed_source_forward", observation_m=observations,
                        reference_m=[0., 0., 0.], source_m=[[-2., 0., -1.], [2., 0., -1.]],
                        current_a=[1., -1.], conductivity_s_m=1.)["potential_difference_v"]
    expected = (1-1/np.sqrt(17))/(2*np.pi)
    np.testing.assert_allclose(voltage, [0., expected, -expected], atol=1e-12)
    return {"voltage_v": np.asarray(voltage).tolist()}


if __name__ == "__main__":
    main(run)
