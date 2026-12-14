"""Units of potential-field raster products."""

import re


def potential_field_unit(unit, order=0, length_unit="m"):
    """Return degrees for angles or divide the input field unit by length."""
    if order is None:
        return "degrees"
    unit = (unit or "").strip() or "input unit"
    if not order or not length_unit:
        return unit

    match = re.fullmatch(r"(.+)/" + re.escape(length_unit) + r"(?:\^?(\d+))?", unit)
    if match:
        unit = match[1]
        order += int(match[2] or 1)
    suffix = f"^{order}" if order > 1 else ""
    return f"{unit}/{length_unit}{suffix}"
