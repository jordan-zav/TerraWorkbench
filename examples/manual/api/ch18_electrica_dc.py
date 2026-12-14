import numpy as np

from _common import main, operation, raster


def run(output):
    """Check Wenner ABMN apparent resistivity for a uniform half-space."""
    _, x, _ = raster("gravity_anomaly")
    electrodes = np.column_stack((x[:4]-x[0], np.zeros((4, 2))))
    result = operation("electrical.layered_forward", electrodes=electrodes, abmn=[[0, 3, 1, 2]],
                       resistivity_ohm_m=[100.], thicknesses_m=[])
    np.testing.assert_allclose(result["rho_a_ohm_m"], 100., rtol=0.02)
    return {"apparent_resistivity_ohm_m": result["rho_a_ohm_m"].tolist()}


if __name__ == "__main__":
    main(run)
