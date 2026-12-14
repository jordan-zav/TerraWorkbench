"""Physical section sampling and the shared display geometry."""

import numpy as np
import pytest

from terraworkbench_core.inversion_sections import (
    clip_face, display_elevation, interpolate_volume, volume_section,
)
from terraworkbench_core.inversion_viewer import InversionModel


def model(*, hole=False):
    centers = np.array(list(np.ndindex(4, 4, 4)), dtype=float) + .5
    active = ~np.all(centers == 1.5, axis=1) if hole else np.ones(len(centers), bool)
    return InversionModel(centers, np.ones_like(centers), active,
                          {"density": centers @ [1., 2., 3.]}, {"density": "g/cm³"})


@pytest.mark.parametrize("plane,axis", [("yz", 0), ("xz", 1), ("xy", 2)])
def test_orthogonal_planes_interpolate_on_physical_axes(plane, axis):
    section = volume_section(model(), "density", plane, 1.25, resolution=.5)
    _, x, y, z, value = section.table().T
    xyz = np.column_stack([x, y, z])
    interior = np.all((xyz >= .5) & (xyz <= 3.5), axis=1)
    np.testing.assert_allclose(xyz[:, axis], 1.25)
    np.testing.assert_allclose(value[interior], (x + 2*y + 3*z)[interior])
    assert np.isnan(volume_section(model(), "density", plane, -1.).values).all()


def test_trilinear_stencil_uses_no_values_across_inactive_cells_or_boundaries():
    m = model(hole=True)
    points = [[1.5, 1.5, 1.5], [2.1, 1.6, 1.6], [-.1, .5, .5], [4., .5, .5]]
    np.testing.assert_equal(interpolate_volume(m, "density", points), [np.nan, 10., np.nan, np.nan])
    m = InversionModel([[.5, .5, .5], [2., 1., 1.]], [[1, 1, 1], [2, 2, 2]],
                       [True, True], {"density": [3., 8.]}, {})
    assert interpolate_volume(m, "density", [[.9, .5, .5], [1.1, .5, .5]]).tolist() == [3., 8.]


def test_curtain_bends_distance_azimuth_and_no_data():
    section = volume_section(model(), "density", "line",
                             trace=[[-1, 1.5], [1.5, 1.5], [1.5, 1.5], [1.5, 3.5]],
                             resolution=.5)
    np.testing.assert_allclose(section.vertices, [0., 2.5, 4.5])
    np.testing.assert_allclose(section.azimuths, [90., 0.])
    assert 2.5 in section.u
    distance, x, y, z, value = section.table().T
    assert np.isnan(value[x < 0]).all()
    assert np.all(x[distance > 2.5] == 1.5)
    assert np.all(y[distance < 2.5] == 1.5)
    interior = (x >= .5) & (z >= .5) & (z <= 3.5)
    np.testing.assert_allclose(value[interior], (x + 2*y + 3*z)[interior])
    quads, _ = section.tiles()
    varying = np.ptp(quads[:, :, :2], axis=1) > 1e-10
    assert np.all(varying.sum(axis=1) == 1)


def test_exaggeration_and_half_spaces_use_a_common_pivot():
    face = np.array([[0., 0., 10.], [2., 0., 11.], [2., 2., 12.]])
    display = face.copy()
    display[:, 2] = display_elevation(face[:, 2], 11., 3.)
    np.testing.assert_equal(display[:, 2], [8., 11., 14.])
    clipped = clip_face(display, 2, display_elevation(11., 11., 3.), 1, closed=True)
    np.testing.assert_equal(clipped, [[1., 1., 11.], [2., 0., 11.], [2., 2., 14.]])
    np.testing.assert_equal(clip_face(face[:2], 0, 1., -1), [[0., 0., 10.], [1., 0., 10.5]])
    assert not len(clip_face(face[:1], 0, 1., 1))
