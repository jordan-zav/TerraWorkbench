import numpy as np
import pytest

from terraworkbench_core.inversion_scene import SceneCancelled
from terraworkbench_core.inversion_sections import clip_face, clip_half_space
from terraworkbench_core.scene_interpretation import (
    curtain_faces, distances, flight_posts, plane_cut, profile_segments, ray_triangles, scale_distance,
    terrain_elevations,
)


def test_ray_intersects_in_order_and_handles_parallel_backwards_and_large_coordinates():
    shift = np.array([480000., 4500000., 0.])
    triangle = np.array([[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]]) + shift
    faces = np.array([triangle, triangle + [0, 0, 2], triangle[:, [2, 1, 0]], triangle[::-1]])
    origin = shift + [1, .5, 5]
    result = ray_triangles(origin, [0, 0, -1], faces)
    assert result[0] == 5
    assert result[1] == 3
    assert result[3] == 5
    assert np.isinf(ray_triangles(origin, [1, 0, 0], faces)).all()
    assert np.isinf(ray_triangles(origin, [0, 0, 1], faces)).all()
    assert np.isinf(ray_triangles(shift + [2, 2, 5], [0, 0, -1], faces[:2])).all()


def test_ground_depth_distances_and_posts_preserve_signed_height_and_gaps():
    faces = [[[0, 0, 10], [2, 0, 12], [0, 2, 14]], [[0, 0, 5], [2, 0, 5], [0, 2, 5]]]
    heights = terrain_elevations([[.5, .5], [5, 5]], faces)
    assert heights[0] == 11.5 and np.isnan(heights[1])
    assert distances([0, 0, 12], [3, 4, 0]) == (13., 5., -12.)
    post, = flight_posts([[.5, .5, 18], [5, 5, 22]], heights)
    np.testing.assert_array_equal(post, [[.5, .5, 18], [.5, .5, 11.5]])


def test_profile_stride_limit_gap_and_signed_curtain():
    points = np.column_stack((np.arange(9.), np.zeros(9), np.full(9, 10.)))
    values = np.array([2., 4., -2., np.nan, 6., 8., 4., 2., 0.])
    rows = list(profile_segments([(points, values)] * 2, 0., 2., stride=3, max_lines=1))
    assert [list(row[0][:, 0]) for row in rows] == [[0, 2], [4, 7], [7, 8]]
    base, curve, value = rows[0]
    np.testing.assert_array_equal(curve[:, 2], [11, 9])
    assert value == 2.
    faces = list(curtain_faces(base, curve))
    assert len(faces) == 2
    assert all([1., 0., 10.] in face.tolist() for face in faces)
    assert list(curtain_faces(base, base)) == []
    with pytest.raises(SceneCancelled):
        list(profile_segments([(points, values)], 0., 2., cancel=lambda: True))


def test_oriented_clip_preserves_interpolated_terrain_elevation():
    face = np.array([[0., 0., 10.], [2., 0., 20.], [2., 2., 30.], [0., 2., 40.]])
    left = plane_cut([1, 0], [1, 2])
    cut = clip_half_space(face, (face - [1, 0, 0]) @ left, closed=True)
    reverse = clip_half_space(face, (face - [1, 0, 0]) @ -left, closed=True)
    np.testing.assert_allclose(cut, clip_face(face, 0, 1, -1, closed=True))
    assert cut[:, 0].max() == reverse[:, 0].min() == 1
    np.testing.assert_array_equal(np.sort(cut[cut[:, 0] == 1, 2]), [15, 35])
    with pytest.raises(ValueError):
        plane_cut([1, 2], [1, 2])


@pytest.mark.parametrize(("available", "expected"), [(137, 100), (0.48, .2), (2130, 2000), (50, 50)])
def test_scale_distance(available, expected):
    assert scale_distance(available) == pytest.approx(expected)
