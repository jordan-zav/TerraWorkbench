import importlib.util
from pathlib import Path

import numpy as np
import pytest

SPEC = importlib.util.spec_from_file_location(
    "scene_tubes", Path(__file__).resolve().parents[1] / "terraworkbench_core/scene_tubes.py")
tubes = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tubes)


def distance_to_line(points, start, end):
    unit = (end - start) / np.linalg.norm(end - start)
    offset = points - start
    return np.linalg.norm(offset - (offset @ unit)[:, None] * unit, axis=1)


@pytest.mark.parametrize("end", [[0, 0, -100], [0, 80, 0], [60, -30, -90], [50, 0, 0]])
def test_straight_tube_keeps_radius_and_length(end):
    start, end = np.array([4e5, 7e6, 100.]), np.array([4e5, 7e6, 100.]) + end
    faces = tubes.tube_faces([start, end], 5., 12)
    assert len(faces) == 14
    corners = np.concatenate(faces)
    np.testing.assert_allclose(distance_to_line(corners, start, end), 5., atol=1e-6)
    along = (corners - start) @ (end - start) / np.linalg.norm(end - start)
    np.testing.assert_allclose([along.min(), along.max()], [0, np.linalg.norm(end - start)], atol=1e-6)


def test_bent_tube_shares_rings_and_keeps_radius():
    path = np.array([[0, 0, 0], [0, 0, -50], [30, 0, -90], [30, 0, -90], [70, 20, -95]], float)
    faces = tubes.tube_faces(path, 2., 8)
    assert len(faces) == 2 + 3 * 8
    path = tubes.clean_line(path)
    for segment in range(3):
        ring = np.concatenate(faces[2 + 8 * segment:10 + 8 * segment])
        np.testing.assert_allclose(distance_to_line(ring, path[segment], path[segment + 1]), 2., atol=1e-9)
    np.testing.assert_allclose(faces[2][3], faces[10][0])


def test_reversed_line_and_invalid_input():
    assert np.isfinite(np.concatenate(tubes.tube_faces([[0, 0, 0], [0, 0, -9], [0, 0, 0]], 1.))).all()
    assert tubes.tube_faces([[1, 1, 1], [1, 1, 1]], 1.) == []
    with pytest.raises(ValueError):
        tubes.tube_faces([[0, 0, 0], [0, 0, 1]], 0.)


def test_section_becomes_simpler_to_respect_the_limit():
    assert tubes.tube_sides(100, 10, 60000) == 16
    assert tubes.tube_sides(1000, 10, 9000) == 8
    assert tubes.tube_sides(1000, 10, 100) is None
