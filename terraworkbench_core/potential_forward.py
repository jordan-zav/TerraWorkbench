"""Reproducible infinite-strike GRAV/MAG sections; no Qt or host dependencies.

x follows profile azimuth clockwise from true north, z is upward, all in m.
Gravity is positive down (mGal). Magnetic output is the linear total-field
anomaly (nT), positive along the inducing field. Induced magnetization only,
no demagnetization, remanence, finite strike, regional or terrain correction.
"""

import copy
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from .gravity_profiles import _polygon, polygon_gravity_2d


def _body_polygon(vertices):
    polygon = _polygon(vertices)
    edges = np.roll(polygon, -1, axis=0) - polygon
    following = np.roll(edges, -1, axis=0)
    cross = edges[:, 0]*following[:, 1] - edges[:, 1]*following[:, 0]
    scale = np.ptp(polygon, axis=0).max()
    if np.any((abs(cross) <= 1e-12*scale**2) & (np.sum(edges*following, axis=1) < 0)):
        raise ValueError("Adjacent polygon edges overlap")
    return polygon


def _external(obs, polygon):
    """Reject interior/boundary receivers; winding test also handles concavity."""
    p = polygon - polygon[0]
    r = obs - polygon[0]
    inside = np.zeros(len(obs), dtype=bool)
    tolerance = 1e-10 * max(1., np.ptp(p, axis=0).max())
    for a, b in zip(p, np.roll(p, -1, axis=0)):
        edge = b - a
        delta = r - a
        t = np.clip(delta @ edge / (edge @ edge), 0, 1)
        if np.any(np.linalg.norm(delta - t[:, None] * edge, axis=1) <= tolerance):
            raise ValueError("Receiver touches a polygon boundary")
        if b[1] != a[1]:
            crossing = (a[1] > r[:, 1]) != (b[1] > r[:, 1])
            inside ^= crossing & (r[:, 0] < a[0] + (r[:, 1] - a[1]) * edge[0] / edge[1])
    if inside.any():
        raise ValueError("Receivers must be outside every body")


def polygon_magnetic_2d(observation_xz_m, polygons_xz_m, susceptibility_si,
                        *, field_nt, declination_deg, inclination_deg,
                        profile_azimuth_deg, max_interactions=2_000_000):
    """Exact log/angle edge integrals of the infinite-line dipole kernel.

    D is east-positive, I down-positive, azimuth clockwise from true north.
    SI susceptibility contrasts may be signed. Along-strike magnetization
    produces no external field for the assumed infinite uniform extrusion.
    """
    obs = np.asarray(observation_xz_m, dtype=float)
    if obs.ndim != 2 or obs.shape[1] != 2 or not len(obs) or not np.isfinite(obs).all():
        raise ValueError("Finite nonempty receiver x/upward-z matrix required")
    angles = np.asarray([field_nt, declination_deg, inclination_deg, profile_azimuth_deg], float)
    if not np.isfinite(angles).all() or field_nt <= 0 or not -90 <= inclination_deg <= 90:
        raise ValueError("Positive field nT and finite D/I/azimuth required; I in [-90,90]")
    if not 1 <= len(polygons_xz_m) <= 128:
        raise ValueError("Supply 1 to 128 bodies")
    polygons = [_body_polygon(p) for p in polygons_xz_m]
    chi = np.asarray(susceptibility_si, dtype=float)
    if chi.shape != (len(polygons),) or not np.isfinite(chi).all():
        raise ValueError("Finite SI susceptibility contrast per body required")
    if type(max_interactions) is not int or max_interactions <= 0:
        raise ValueError("Positive integer interaction budget required")
    if len(obs) * sum(map(len, polygons)) > max_interactions:
        raise ValueError("Polygon interaction budget exceeded")
    inc = np.deg2rad(inclination_deg)
    direction = np.array([np.cos(inc) * np.cos(np.deg2rad(declination_deg - profile_azimuth_deg)),
                          -np.sin(inc)])
    field = np.zeros_like(obs)
    for polygon, contrast in zip(polygons, chi):
        _external(obs, polygon)
        # CCW outward normals in the x/up-z plane.
        local = polygon - polygon[0]
        receivers = obs - polygon[0]
        for a, b in zip(local, np.roll(local, -1, axis=0)):
            edge = b - a
            length = np.linalg.norm(edge)
            u = edge / length
            normal = np.array([u[1], -u[0]])
            r = receivers - a
            along, height = r @ u, r @ normal
            tangent = .5 * np.log((along**2 + height**2) / ((along - length)**2 + height**2))
            # atan2 avoids division by zero on edge extensions. Unwrap to the
            # signed angle subtended by a segment, strictly within (-pi, pi).
            angle = np.arctan2(along, height) - np.arctan2(along - length, height)
            angle = (angle + np.pi) % (2 * np.pi) - np.pi
            integral = tangent[:, None] * u + angle[:, None] * normal
            field += (contrast * field_nt / (2 * np.pi) * (integral @ direction))[:, None] * normal
    if not np.isfinite(field).all():
        raise ValueError("Magnetic arithmetic overflow")
    return {"magnetic_nt": field @ direction, "bx_nt": field[:, 0], "bz_up_nt": field[:, 1]}


def forward_profile(recipe):
    """Evaluate schema tw-potential-profile/1 with optional observed channels.

    Optional topography_xz_m is display context, never a terrain correction.
    Receiver elevations are explicit and are used by both physical operators.
    """
    recipe = copy.deepcopy(recipe)
    if recipe.get("schema") != "tw-potential-profile/1":
        raise ValueError("Unsupported potential profile schema")
    allowed = {"schema", "receivers_xz_m", "bodies", "field", "observed_gravity_mgal",
               "observed_magnetic_nt", "topography_xz_m", "coordinate_reference", "source"}
    if set(recipe) - allowed:
        raise ValueError("Unknown profile parameters")
    bodies = recipe["bodies"]
    if not isinstance(bodies, list) or not 1 <= len(bodies) <= 128:
        raise ValueError("Supply 1 to 128 bodies")
    for body in bodies:
        if set(body) - {"name", "vertices_xz_m", "density_kg_m3", "susceptibility_si"}:
            raise ValueError("Unknown body parameters; remanence is unsupported")
    polygons = [_body_polygon(b["vertices_xz_m"]) for b in bodies]
    obs = np.asarray(recipe["receivers_xz_m"], float)
    # The magnetic contract validates receivers and budgets before gravity runs.
    result = polygon_magnetic_2d(obs, polygons, [b["susceptibility_si"] for b in bodies], **recipe["field"])
    result.update(polygon_gravity_2d(obs, polygons, [b["density_kg_m3"] for b in bodies]))
    for method, unit in (("gravity", "mgal"), ("magnetic", "nt")):
        key = f"observed_{method}_{unit}"
        if key in recipe:
            values = np.asarray(recipe[key], float)
            if values.shape != (len(obs),) or not np.isfinite(values).all():
                raise ValueError("Observed channels must be finite and aligned with receivers")
            result[key] = values
            result[f"residual_{method}_{unit}"] = values - result[f"{method}_{unit}"]
    if "topography_xz_m" in recipe:
        topo = np.asarray(recipe["topography_xz_m"], float)
        if topo.ndim != 2 or topo.shape[1] != 2 or len(topo) < 2 or not np.isfinite(topo).all():
            raise ValueError("Topography needs finite x/upward-z pairs")
    canonical = json.dumps(recipe, sort_keys=True, allow_nan=False, separators=(",", ":"))
    result["profile_recipe"] = recipe
    result["provenance"] = {
        "recipe_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "core_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "gravity_core_sha256": hashlib.sha256(Path(__file__).with_name("gravity_profiles.py").read_bytes()).hexdigest(),
        "magnetic_method": "analytic infinite-strike induced polygon edge integral",
        "axes": "x profile azimuth; z up; I down; D east; angles degrees; positions m",
        "units": "gravity mGal down; magnetic linear total-field nT; density kg/m3; susceptibility SI",
        "limits": "No remanence, self-demagnetization, finite strike or terrain correction",
    }
    return result


def export_forward_profile(recipe, directory):
    """Exclusive new directory: recipe, bodies, aligned curves and provenance."""
    result = forward_profile(recipe)
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=False)
    for name, value in (("recipe.json", recipe), ("bodies.json", recipe["bodies"]),
                        ("provenance.json", result["provenance"])):
        (target / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    columns = {"x_m": np.asarray(recipe["receivers_xz_m"])[:, 0],
               "z_up_m": np.asarray(recipe["receivers_xz_m"])[:, 1]}
    columns.update({k: v for k, v in result.items() if isinstance(v, np.ndarray) and v.ndim == 1})
    with (target / "curves.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))
    return result


def example_profile():
    """Synthetic example, never presented as a measured campaign."""
    return {"schema": "tw-potential-profile/1",
            "receivers_xz_m": [[float(x), 0.] for x in np.linspace(-500, 500, 101)],
            "coordinate_reference": "Local Cartesian metres; synthetic; z upward",
            "bodies": [{"name": "Body 1", "vertices_xz_m": [[-100., -300.], [100., -300.],
                        [100., -100.], [-100., -100.]], "density_kg_m3": 500., "susceptibility_si": .02}],
            "field": {"field_nt": 50000., "declination_deg": 0., "inclination_deg": 60.,
                      "profile_azimuth_deg": 0.}}
