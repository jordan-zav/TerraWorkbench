"""Independent area quadrature, analytic cylinder, geometry and replay contracts."""

import copy
import json

import numpy as np
import pytest
from scipy.integrate import dblquad
from scipy.constants import G

from terraworkbench_core.potential_forward import (
    example_profile, export_forward_profile, forward_profile, polygon_magnetic_2d,
)


@pytest.mark.parametrize("inc,dec,az", [(60, 10, 30), (-45, -20, 90), (0, 90, 0), (90, 0, 0)])
def test_independent_area_quadrature(inc, dec, az):
    model = example_profile()
    obs = np.array([[0., 20.], [170., 50.], [-250., -30.], [100., 0.]])
    model["receivers_xz_m"] = obs.tolist()
    model["field"].update(inclination_deg=inc, declination_deg=dec, profile_azimuth_deg=az)
    output = forward_profile(model)
    angle = np.deg2rad(inc)
    fx = np.cos(angle)*np.cos(np.deg2rad(dec-az))
    fz = -np.sin(angle)
    expected_mag, expected_g = [], []
    for x, z in obs:
        # Independently integrate the infinite-line dipole area kernel.
        def mag(zs, xs):
            rx, rz = x-xs, z-zs
            r2 = rx*rx+rz*rz
            return .02*50000/(2*np.pi)*(2*(rx*fx+rz*fz)**2/r2**2-(fx*fx+fz*fz)/r2)
        expected_mag.append(dblquad(mag, -100, 100, lambda _: -300, lambda _: -100, epsabs=1e-9)[0])
        expected_g.append(dblquad(lambda zs, xs: 2*G*500*1e5*(z-zs)/((x-xs)**2+(z-zs)**2),
                                  -100, 100, lambda _: -300, lambda _: -100, epsabs=1e-10)[0])
    np.testing.assert_allclose(output["magnetic_nt"], expected_mag, atol=1e-10)
    np.testing.assert_allclose(output["gravity_mgal"], expected_g, atol=1e-10)


def test_magnetic_cylinder_and_symmetries():
    angles = np.linspace(0, 2*np.pi, 512, endpoint=False)
    polygon = np.c_[50*np.cos(angles), -200+50*np.sin(angles)]
    obs = np.array([[0., 0.], [100., 50.], [-100., 50.]])
    args = dict(field_nt=50000, inclination_deg=90, declination_deg=0, profile_azimuth_deg=0)
    output = polygon_magnetic_2d(obs, [polygon], [.02], **args)["magnetic_nt"]
    r2 = obs[:, 0]**2+(obs[:, 1]+200)**2
    expected = .02*50000*50**2/2*(2*(obs[:, 1]+200)**2/r2**2-1/r2)
    np.testing.assert_allclose(output, expected, rtol=3e-5)
    shifted = polygon_magnetic_2d(obs+[600000, 4000], [polygon[::-1]+[600000, 4000]], [-.02], **args)
    np.testing.assert_allclose(shifted["magnetic_nt"], -output, atol=1e-10)


@pytest.mark.parametrize("vertices", [
    [[0, 0], [1, 1], [0, 1], [1, 0]], [[0, 0], [1, 0], [1, 0], [0, 1]],
    [[0, 0], [1, 0], [2, 0]], [[0, 0], [2, 0], [0, 2], [1, 0], [2, 2]],
])
def test_invalid_geometry(vertices):
    model = example_profile()
    model["bodies"][0]["vertices_xz_m"] = vertices
    with pytest.raises(ValueError):
        forward_profile(model)


@pytest.mark.parametrize("point", [[0, -200], [100, -200], [100, -100]])
def test_interior_boundary_receivers_rejected(point):
    model = example_profile()
    model["receivers_xz_m"] = [point]
    with pytest.raises(ValueError):
        forward_profile(model)


def test_concave_additivity_and_edge_extension():
    a = [[0, -200], [200, -200], [200, -100], [0, -100]]
    b = [[0, -100], [100, -100], [100, 0], [0, 0]]
    p = [[0, -200], [200, -200], [200, -100], [100, -100], [100, 0], [0, 0]]
    obs = [[200, 0], [300, -100], [-200, 20]]
    args = dict(field_nt=50000, inclination_deg=30, declination_deg=10, profile_azimuth_deg=45)
    expected = polygon_magnetic_2d(obs, [a, b], [.02, .02], **args)
    actual = polygon_magnetic_2d(obs, [p], [.02], **args)
    np.testing.assert_allclose(actual["magnetic_nt"], expected["magnetic_nt"], atol=1e-11)


def test_roundtrip_residual_and_exclusive_export(tmp_path):
    model = example_profile()
    result = forward_profile(model)
    model["observed_gravity_mgal"] = (result["gravity_mgal"] + .25).tolist()
    model["observed_magnetic_nt"] = (result["magnetic_nt"] - 2.).tolist()
    original = copy.deepcopy(model)
    result = export_forward_profile(model, tmp_path / "run")
    replay = forward_profile(json.loads((tmp_path / "run/recipe.json").read_text()))
    assert model == original
    assert result["provenance"] == replay["provenance"]
    np.testing.assert_allclose(result["residual_gravity_mgal"], .25)
    np.testing.assert_allclose(result["residual_magnetic_nt"], -2.)
    assert (tmp_path / "run/curves.csv").read_text().startswith("x_m,z_up_m,")
    with pytest.raises(FileExistsError):
        export_forward_profile(model, tmp_path / "run")


@pytest.mark.parametrize("mutation", [
    lambda m: m["field"].update(inclination_deg=91),
    lambda m: m["field"].update(field_nt=0),
    lambda m: m.update(observed_magnetic_nt=[0]),
    lambda m: m.update(topography_xz_m=[[0, float("nan")], [1, 0]]),
    lambda m: m["bodies"][0].update(susceptibility_si=float("nan")),
    lambda m: m.update(remanence=[1, 2, 3]),
    lambda m: m["bodies"][0].update(remanence=[1, 2, 3]),
    lambda m: m["bodies"][0].update(vertices_xz_m=[[0, -100], [100, -100], [50, -100], [50, -200], [0, -200]]),
])
def test_negative_contracts(mutation):
    model = example_profile()
    mutation(model)
    with pytest.raises(ValueError):
        forward_profile(model)


def test_interaction_budget_and_topography_context():
    model = example_profile()
    with pytest.raises(ValueError, match="budget"):
        polygon_magnetic_2d(model["receivers_xz_m"], [model["bodies"][0]["vertices_xz_m"]], [.02],
                            **model["field"], max_interactions=3)
    before = forward_profile(model)
    model["topography_xz_m"] = [[-500, 15], [500, 20]]
    after = forward_profile(model)
    np.testing.assert_array_equal(before["gravity_mgal"], after["gravity_mgal"])
