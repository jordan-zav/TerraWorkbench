"""Check that guided templates target existing operations in scientific order."""

import pytest

from terraworkbench_core.survey_jobs import OPERATIONS
from ui.survey_job_templates import guided_steps


@pytest.mark.parametrize(("method", "source"), [
    ("magnetic", ""), ("gravity", "relative"), ("gravity", "absolute"),
    ("radiometry", "raw"), ("radiometry", "published"),
])
def test_template_steps_are_distinct_supported_operations(method, source):
    steps = guided_steps(method, source)
    assert len({step.key for step in steps}) == len(steps)
    assert all(step.operation in OPERATIONS for step in steps)
    assert all(len(step.reason) == 3 and all(step.reason) for step in steps)


def test_magnetic_regrids_after_optional_microlevel_before_transform_and_enhancement():
    steps = guided_steps("magnetic", "")
    assert [step.key for step in steps] == [
        "qc", "magnetic", "igrf", "level", "grid", "microlevel", "regrid", "reduction", "enhancement",
    ]
    assert not steps[5].recommended


def test_gravity_absolute_starts_at_normal_gravity():
    relative = guided_steps("gravity", "relative")
    absolute = guided_steps("gravity", "absolute")
    assert relative[0].operation == "gravity_record"
    assert absolute == relative[1:]
    assert [step.key for step in absolute] == [
        "gravity_normal", "gravity_free_air", "gravity_density", "gravity_bouguer", "gravity_complete",
        "level", "grid", "microlevel", "regional", "residual",
    ]


def test_published_radiometry_starts_at_ratios_and_levels_all_bands_before_mapping():
    raw = guided_steps("radiometry", "raw")
    published = guided_steps("radiometry", "published")
    assert [step.operation for step in raw[:7]] == [
        "rad_qc", "rad_live", "rad_background", "rad_radon", "rad_stripping", "rad_height", "rad_concentration",
    ]
    assert raw[7:] == published
    assert [step.key for step in published] == [
        "rad_ratios", "level_k", "level_th", "level_u", "grid_k", "grid_th", "grid_u", "ternary",
    ]
