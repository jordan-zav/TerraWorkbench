import numpy as np

from _common import main, operation


def run(output):
    """Check the constant apparent resistivity and phase of an MT half-space."""
    frequencies = [1., 10., 100.]
    response = operation("mt.layered_forward", frequency_hz=frequencies,
                         resistivity_ohm_m=[100.], thicknesses_m=[])
    result = operation("mt.apparent_resistivity_phase", frequency_hz=frequencies,
                       impedance_ohm=response["impedance_ohm"])
    np.testing.assert_allclose(result["rho_a_ohm_m"], 100., rtol=1e-12)
    np.testing.assert_allclose(result["phase_deg"], 45., atol=1e-12)
    return {key: result[key].tolist() for key in ("rho_a_ohm_m", "phase_deg")}


if __name__ == "__main__":
    main(run)
