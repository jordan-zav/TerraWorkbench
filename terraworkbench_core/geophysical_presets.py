"""Display defaults for scalar geophysical products."""

from dataclasses import dataclass, replace
from math import pi
import re

import numpy as np

from .field_units import potential_field_unit


@dataclass(frozen=True)
class GeophysicalPreset:
    ramp: str = "classic_geophysics"
    stretch: str = "equal_area"
    vmin: float | None = None
    vmax: float | None = None
    percentiles: tuple[float, float] | None = (2.0, 98.0)
    symmetric_zero: bool = False
    units: str = ""


_MAGNETIC = GeophysicalPreset(units="nT")
_POSITIVE = GeophysicalPreset(vmin=0.0, percentiles=(0.0, 98.0))
_PRESETS = {
    "tmi": _MAGNETIC,
    "rmi": replace(_MAGNETIC, symmetric_zero=True),
    "rtp": _MAGNETIC,
    "1vd": GeophysicalPreset(symmetric_zero=True, units="nT/m"),
    "tilt": GeophysicalPreset(stretch="linear", vmin=-pi / 2, vmax=pi / 2,
                              percentiles=None, units="rad"),
    "tilt_deg": GeophysicalPreset(stretch="linear", vmin=-90.0, vmax=90.0,
                                  percentiles=None, units="deg"),
    "thdr": replace(_POSITIVE, units="nT/m"),
    "analytic_signal": replace(_POSITIVE, units="nT/m"),
    "bouguer": GeophysicalPreset(ramp="blue_white_red", units="mGal"),
    "free_air": GeophysicalPreset(ramp="blue_white_red", units="mGal"),
    "isostasy": GeophysicalPreset(ramp="blue_white_red", symmetric_zero=True, units="mGal"),
    "radiometric": _POSITIVE,
    "k": replace(_POSITIVE, units="% K"),
    "th": replace(_POSITIVE, units="ppm"),
    "u": replace(_POSITIVE, units="ppm"),
    "dem": GeophysicalPreset(ramp="viridis", stretch="linear", units="m"),
}
_ALIASES = {
    "residual_mag": "rmi",
    "vertical_derivative": "1vd",
    "tilt_rad": "tilt",
    "tdr": "tilt",
    "tdr_deg": "tilt_deg",
    "horizontal_gradient": "thdr",
    "as": "analytic_signal",
    "gravity": "bouguer",
    "gravity_residual": "isostasy",
    "isobouguer": "isostasy",
    "iso_bouguer": "isostasy",
    "isostatic": "isostasy",
    "isostatic_bouguer": "isostasy",
    "cba": "bouguer",
    "sba": "bouguer",
    "faa": "free_air",
    "tga": "analytic_signal",
    "total_gradient_amplitude": "analytic_signal",
    "terrain": "dem",
    "relief": "dem",
}


# Parse compounds before single tokens so MAG_RES stays a base field.
_PRODUCT_TOKENS = re.compile(
    r"\b(?:TOTAL GRADIENT AMPLITUDE|ANALYTIC SIGNAL|HORIZONTAL GRADIENT|VERTICAL DERIVATIVE|MAG RES|"
    r"RESIDUAL MAG|ISO BOUGUER|ISOSTATIC BOUGUER|SIMPLE BOUGUER|"
    r"COMPLETE BOUGUER|FREE AIR|AR LIVRE|AIRE LIBRE|RESIDUAL GRAVITY|GRAVITY RESIDUAL|"
    r"ISO B|HIGH PASS|BAND PASS)\b|\w+"
)
_ISOSTATIC = {
    "ISO B",
    "ISO BOUGUER",
    "ISOSTATIC BOUGUER",
    "ISOBOUGUER",
    "ISOB",
    "ISO",
    "ISOSTASY",
    "ISOSTATIC",
    "RESIDUAL GRAVITY",
    "GRAVITY RESIDUAL",
    "AIRY",
}
_FREE_AIR = {"FAA", "FREE AIR", "AR LIVRE", "AIRE LIBRE"}
_GRAVITY_CONTEXT = _ISOSTATIC | _FREE_AIR | {
    "BOUGUER",
    "SIMPLE BOUGUER",
    "COMPLETE BOUGUER",
    "CBA",
    "SBA",
    "BA",
    "BG",
    "GRAV",
    "GRAVITY",
    "GRAVIDADE",
    "GRAVEDAD",
}
_DERIVATIVES = (
    ({"AS", "ASA", "ANALYTIC SIGNAL", "TGA", "TOTAL GRADIENT AMPLITUDE"}, "analytic_signal"),
    ({"HG", "THDR", "THD", "HORIZONTAL GRADIENT"}, "thdr"),
    ({"2VD", "1VD", "VD", "VERTICAL DERIVATIVE"}, "1vd"),
)
_BASE_FIELDS = (
    ({"RTP", "RTE"}, "rtp"),
    ({"RMI", "MAG RES", "RESIDUAL MAG"}, "rmi"),
    ({"TMI", "MAG"}, "tmi"),
    (_ISOSTATIC, "isostasy"),
    ({"BOUGUER", "SIMPLE BOUGUER", "COMPLETE BOUGUER", "CBA", "SBA", "BA", "BG", "PG"}, "bouguer"),
    (_FREE_AIR, "free_air"),
    (_GRAVITY_CONTEXT, "bouguer"),
    ({"K"}, "k"),
    ({"ETH", "TH"}, "th"),
    ({"EU", "U"}, "u"),
    ({"TC", "RADIOMETRIC"}, "radiometric"),
    ({"DEM", "DTM", "DSM", "RELIEF"}, "dem"),
)


def _product_tokens(name_or_path):
    # Both Windows and POSIX paths are accepted, independent of the host OS.
    name = re.split(r"[/\\]", str(name_or_path or ""))[-1]
    name = re.sub(r"[^\w]+|_+", " ", name.upper().replace("°", " DEG "))
    return set(_PRODUCT_TOKENS.findall(name))


def _tilt_preset(tokens, data):
    if tokens & {"DEG", "DEGS", "DEGREE", "DEGREES", "GRADO", "GRADOS", "GRAU", "GRAUS"}:
        return "tilt_deg"
    if data is not None and not tokens & {"RAD", "RADS", "RADIAN", "RADIANS", "RADIANES"}:
        values = np.ma.asarray(data, dtype=float)
        finite = values.compressed() if np.ma.is_masked(values) else np.asarray(values)
        finite = finite[np.isfinite(finite)]
        if finite.size and 1.65 < max(-finite.min(), finite.max()) <= 90.5:
            return "tilt_deg"
    return "tilt_rad"


def infer_geophysical_preset(name_or_path, *, data=None, default=None):
    """Return the highest-priority product in a filename or label.

    Supply finite values or a masked array for tilt unit inference. Use NaN
    or a mask for NoData. Continuation tokens leave the underlying field intact.
    """
    tokens = _product_tokens(name_or_path)
    if tokens & {"TDR", "TILT"}:
        return _tilt_preset(tokens, data)
    for aliases, preset in _DERIVATIVES:
        if aliases & tokens:
            return preset
    if tokens & {"HP", "HIGHPASS", "HIGH PASS", "BP", "BANDPASS", "BAND PASS"} or any(
        re.fullmatch(r"RES[0-9]*", token) for token in tokens
    ):
        return _residual_preset(tokens)
    return next((preset for aliases, preset in _BASE_FIELDS if aliases & tokens), default)


def _residual_preset(tokens):
    return "isostasy" if tokens & _GRAVITY_CONTEXT else "rmi"


def residual_geophysical_preset(name_or_path):
    """Choose the signed residual style using the input field's gravity context."""
    return _residual_preset(_product_tokens(name_or_path))


def inferred_product_units(name_or_path, preset):
    """Return context-dependent display units when the name identifies a gravity derivative."""
    if preset not in {"1vd", "thdr", "analytic_signal"}:
        return None
    tokens = _product_tokens(name_or_path)
    order = 2 if preset == "1vd" and "2VD" in tokens else 1
    if tokens & _GRAVITY_CONTEXT and not tokens & {
        "RTP", "RTE", "RMI", "MAG RES", "RESIDUAL MAG", "TMI", "MAG",
    }:
        return potential_field_unit("mGal", order)
    return potential_field_unit("nT", order) if order == 2 else None


def normalize_product_id(name: str) -> str:
    return name.strip().casefold().replace("-", "_")


def get_geophysical_preset(name: str) -> GeophysicalPreset:
    """Resolve a product name or alias and return its immutable defaults."""
    key = normalize_product_id(name)
    try:
        return _PRESETS[_ALIASES.get(key, key)]
    except KeyError:
        raise ValueError(f"Unknown geophysical preset: {name!r}") from None


def geophysical_preset_title(name: str, *, language: str = "en") -> str | None:
    """Return the localized default cartographic title for a product name or alias."""
    key = normalize_product_id(name)
    titles = {
        "tmi": ("Total magnetic intensity", "Intensidad magnética total", "Intensidade magnética total"),
        "bouguer": ("Bouguer anomaly", "Anomalía de Bouguer", "Anomalia de Bouguer"),
        "free_air": ("Free-air anomaly", "Anomalía de aire libre", "Anomalia de ar livre"),
        "isostasy": ("Residual isostatic anomaly", "Anomalía isostática residual",
                     "Anomalia isostática residual"),
        "rmi": ("Residual magnetic intensity", "Intensidad magnética residual",
                "Intensidade magnética residual"),
        "tilt": ("Tilt angle", "Ángulo Tilt", "Ângulo Tilt"),
        "tilt_deg": ("Tilt angle", "Ángulo Tilt", "Ângulo Tilt"),
        "analytic_signal": ("Total gradient amplitude", "Amplitud del gradiente total",
                            "Amplitude do gradiente total"),
    }.get(_ALIASES.get(key, key))
    return titles[("en", "es", "pt").index(language)] if titles else None
