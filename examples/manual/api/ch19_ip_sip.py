import numpy as np

from _common import main, operation


def run(output):
    """Check the low/high frequency limits and the imaginary sign of Pelton resistivity."""
    rho = operation("sip.cole_cole_resistivity", frequency_hz=[1e-12, 1., 1e12],
                    rho_zero=100., chargeability=.2, tau_s=1., exponent=.7)
    np.testing.assert_allclose(rho.real[[0, -1]], [100., 80.], atol=1e-6, rtol=0)
    assert (rho.imag < 0).all()
    return {"real_ohm_m": rho.real.tolist(), "imaginary_ohm_m": rho.imag.tolist()}


if __name__ == "__main__":
    main(run)
