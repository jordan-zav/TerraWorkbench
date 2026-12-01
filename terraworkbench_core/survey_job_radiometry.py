"""Connected, row-aligned airborne gamma spectrometry stages."""

from pathlib import Path

import numpy as np

from . import radiometry as rad
from .gdb_archive import file_sha256

ELEMENTS = ("k", "u", "th")
WINDOWS = (*ELEMENTS, "total", "upward", "cosmic", "radon")
TERRESTRIAL = (*ELEMENTS, "total")

# Required inputs, optional inputs, potential outputs in display order.
RADIOMETRY_STEPS = {
    "rad_qc": (ELEMENTS, ("live", *WINDOWS[3:]), (*WINDOWS, "live", "flags")),
    "rad_live": (ELEMENTS, ("live", *WINDOWS[3:]), WINDOWS),
    "rad_background": ((*ELEMENTS, "cosmic"), ("line", "time", "total", "upward"), (*TERRESTRIAL, "upward")),
    "rad_radon": (ELEMENTS, ("total", "radon", "upward", "line", "time"), (*TERRESTRIAL, "radon")),
    "rad_stripping": (ELEMENTS, ("clearance", "total"), TERRESTRIAL),
    "rad_height": ((*ELEMENTS, "clearance"), ("temperature", "pressure", "total"), (*TERRESTRIAL, "clearance")),
    "rad_concentration": (ELEMENTS, ("total",), (*TERRESTRIAL, "dose", "total_dose")),
    "rad_ratios": (ELEMENTS, ("line", "time"), ("u_th", "u_k", "th_k", "sample_count")),
}
STAGE_SUFFIXES = {
    "rad_qc": "qc", "rad_live": "lt", "rad_background": "bg", "rad_radon": "rn",
    "rad_stripping": "strip", "rad_height": "h", "rad_concentration": "conc",
    "rad_ratios": "ratio",
}
CPS = "cps"
CONCENTRATION_UNITS = {"k": "%", "u": "ppm", "th": "ppm"}
RATIO_UNITS = {"u_th": "1", "u_k": "ppm/%", "th_k": "ppm/%", "sample_count": "samples"}
SOURCE_NAMES = {
    "k": ("raw_k", "r_pot", "potassium", "k"), "u": ("raw_u", "r_ura", "uranium", "u"),
    "th": ("raw_th", "r_tho", "thorium", "th"), "total": ("raw_total", "r_tot", "total"),
    "cosmic": ("cosmic", "r_cos"), "upward": ("upward", "r_upu"), "radon": ("radon", "r_rdn"),
    "live": ("live_ms", "r_live", "livetime"), "clearance": ("clearance_m", "ralt", "clearance"),
    "temperature": ("temperature_c", "temperature", "temp"), "pressure": ("pressure_kpa", "pressure"),
}
PRODUCT_NAMES = {"k": "K", "u": "eU", "th": "eTh", "dose": "dose", "total_dose": "total_dose",
                 "u_th": "eU_eTh", "u_k": "eU_K", "th_k": "eTh_K"}


def radiometry_outputs(operation, bindings, parameters):
    """List conditional outputs for recipe references and the step selector."""
    result = set(RADIOMETRY_STEPS[operation][2])
    if operation == "rad_qc":
        result &= bindings.keys() | {"flags"}
    elif operation in ("rad_live", "rad_background", "rad_stripping"):
        result &= bindings.keys()
    elif operation in ("rad_radon", "rad_height", "rad_concentration"):
        if "total" not in bindings:
            result -= {"total", "total_dose"}
        if not parameters.get("total_sensitivity"):
            result.discard("total_dose")
    elif parameters.get("mode", "point") == "point":
        result.discard("sample_count")
    return result


def required_radiometry_bindings(operation, parameters):
    """Return the input roles required by the selected radiometry mode."""
    required = set(RADIOMETRY_STEPS[operation][0])
    mode = parameters.get("mode")
    if operation == "rad_live":
        required.update({"live"} if mode in (None, "live") else {"total"})
    elif operation == "rad_radon":
        required.update({"upward"} if mode == "upward" else {"radon"})
    elif operation == "rad_height" and mode == "stp":
        required.update(("temperature", "pressure"))
    elif operation == "rad_ratios" and mode == "accumulated":
        required.add("line")
    if (
        operation == "rad_background" and parameters.get("hann_cosmic", 1) != 1
        or operation == "rad_radon" and mode == "upward"
        and any(parameters.get("hann_" + k, 1) != 1 for k in ("u", "th", "upward"))
    ):
        required.add("line")
    return required


def check_radiometry_units(operation, units):
    """Check declared channel units against the selected radiometry stage."""
    expected = {role: (CPS, "counts/s", "count/s", "c/s", "s-1") for role in WINDOWS}
    if operation == "rad_ratios":
        expected.update({k: (unit,) for k, unit in CONCENTRATION_UNITS.items()})
    expected.update(clearance=("m",), live=("ms",), time=("s",),
                    temperature=("c", "°c", "degc"), pressure=("kpa",))
    for role, unit in units.items():
        if unit and role in expected and unit.strip().casefold() not in expected[role]:
            raise ValueError(f"Radiometry input {role} requires {expected[role][0]}; channel declares {unit}.")


def _segments(arrays, parameters, valid):
    line = arrays.get("line", np.zeros(valid.size, dtype=int))
    valid = valid & np.array([v is not None and str(v) not in ("", "nan") for v in line])
    breaks = (line[1:] != line[:-1]) | ~valid[1:] | ~valid[:-1]
    if "time" in arrays:
        time = arrays["time"]
        dt = np.diff(time)
        gap = float(parameters.get("gap_seconds", 2))
        if gap <= 0:
            raise ValueError("Radiometry maximum acquisition gap must be positive in seconds.")
        valid &= np.isfinite(time)
        breaks |= ~valid[1:] | ~valid[:-1] | (dt <= 0) | (dt > gap)
    return np.cumsum(np.r_[False, breaks])[:valid.size], valid


def _qc(a, p):
    raw = {k: a[k] for k in (*WINDOWS, "live") if k in a}
    flags = np.zeros(a["k"].shape, np.uint8)
    for key, values in raw.items():
        invalid = ~np.isfinite(values)
        if key == "live":
            interval = p.get("interval_ms", 1000)
            if interval <= 0:
                raise ValueError("Sample interval must be positive in milliseconds.")
            invalid |= (values <= 0) | (values > interval)
            bit = 2
        elif key == "radon":
            bit = 4
        else:
            invalid |= values < 0
            bit = 1 if key in ELEMENTS else 8
        flags[invalid] |= bit
    result = {k: np.where(flags == 0, values, np.nan) for k, values in raw.items()}
    result["flags"] = flags
    return result, {"qc": {k: rad.channel_qc(v) for k, v in raw.items()},
                    "rejected_rows": int(np.count_nonzero(flags)),
                    "flag_bits": {"window": 1, "live": 2, "radon": 4, "auxiliary_window": 8}}


def _live(a, p, mode):
    out = {k: a[k] for k in WINDOWS if k in a}
    if mode == "live":
        return {k: rad.live_time_correction(value, a["live"], p.get("interval_ms", 1000))
                if k != "radon" else value for k, value in out.items()}
    if mode != "dead":
        raise ValueError("Choose measured live time or a non-paralyzable dead-time model.")
    factor = rad.dead_time_factor(a["total"], p.get("dead_time_s", 0))
    return {k: value * factor if k != "radon" else value for k, value in out.items()}


def _background(a, p):
    cosmic = a["cosmic"]
    groups, valid = _segments(a, p, np.isfinite(cosmic))
    cosmic = rad.profile_hann(np.where(valid, cosmic, np.nan), groups, p.get("hann_cosmic", 1))
    return {k: rad.background_correction(a[k], p.get("aircraft_" + k, 0),
                                       p.get("cosmic_" + k, 0) * cosmic)
            for k in (*TERRESTRIAL, "upward") if k in a}


def _radon(a, p, mode):
    if mode == "channel":
        proxy = a["radon"]
    elif mode == "upward":
        roles = ("upward", "u", "th")
        groups, valid = _segments(a, p, np.isfinite([a[k] for k in roles]).all(axis=0))
        filtered = [rad.profile_hann(np.where(valid, a[k], np.nan), groups, p.get("hann_" + k, 1))
                    for k in roles]
        proxy = rad.upward_radon_proxy(*filtered, **{key: p.get(key, 0)
                                                   for key in ("a1", "a2", "au", "ath", "bu", "bth")})
    else:
        raise ValueError("Choose a supplied radon channel or calibrated upward detector.")
    out = {k: rad.background_correction(a[k], radon=p.get("response_" + k, float(k == "u")) * proxy
                                        + p.get("offset_" + k, 0))
           for k in TERRESTRIAL if k in a}
    out["radon"] = proxy
    return out


def _strip(a, p):
    corrected = rad.strip_airborne_windows(
        *(a[k] for k in ELEMENTS), height_m=a.get("clearance", 0),
        gradients=tuple(p.get("slope_" + k, default)
                        for k, default in zip(("alpha", "beta", "gamma"), rad.IAEA_STRIPPING_GRADIENTS)),
        **{k: p.get(k, 0) for k in ("alpha", "beta", "gamma", "a", "b", "g")},
    )
    out = dict(zip(ELEMENTS, corrected))
    if "total" in a:
        out["total"] = a["total"]
    return out


def _height(a, p, mode):
    height = a["clearance"]
    if mode == "stp":
        height = rad.stp_clearance(height, a["temperature"], a["pressure"])
    elif mode != "effective":
        raise ValueError("Choose measured or precomputed STP clearance.")
    reference = p.get("reference_m", 0)
    if reference < 0 or np.any(height < 0):
        raise ValueError("Reference and measured terrain clearance must be nonnegative in metres.")
    out = {}
    for k in TERRESTRIAL:
        if k in a:
            attenuation = p.get("mu_" + k, 0)
            if attenuation < 0:
                raise ValueError("Enter positive attenuation magnitudes in m^-1.")
            out[k] = rad.height_attenuation_correction(a[k], height, reference, attenuation)
    out["clearance"] = height
    return out


def _concentration(a, p):
    out = {k: rad.sensitivity_calibration(a[k], p.get("sensitivity_" + k, 0), p.get("offset_" + k, 0))
           for k in ELEMENTS}
    out["dose"] = rad.terrestrial_dose_rate(
        *(out[k] for k in ELEMENTS),
        coefficients=tuple(p.get("dose_" + k, default)
                           for k, default in zip(ELEMENTS, rad.DEFAULT_DOSE_COEFFICIENTS)),
    )
    if "total" in a:
        out["total"] = a["total"]
        if p.get("total_sensitivity"):
            out["total_dose"] = rad.sensitivity_calibration(a["total"], p["total_sensitivity"])
    return out


def _ratios(a, p, mode, canceled):
    k, u, th = (a[key] for key in ELEMENTS)
    minimum_k, minimum_th = p.get("minimum_k", 0.15), p.get("minimum_th", 0)
    if min(minimum_k, minimum_th) < 0:
        raise ValueError("Radiometry ratio thresholds must be nonnegative.")
    if mode == "point":
        k = np.where(k > minimum_k, k, np.nan)
        th_denom = np.where(th > minimum_th, th, np.nan)
        return {"u_th": rad.safe_ratio(u, th_denom), "u_k": rad.safe_ratio(u, k),
                "th_k": rad.safe_ratio(th, k)}, {"mode": mode}
    if mode != "accumulated":
        raise ValueError("Choose point ratios or accumulated profile ratios.")
    groups, valid = _segments(a, p, np.isfinite([k, u, th]).all(axis=0))
    radius = p.get("radius", 20)
    if int(radius) != radius:
        raise ValueError("Radiometry ratio radius must be an integer.")
    return rad.accumulated_profile_ratios(
        np.where(valid, k, np.nan), u, th, groups,
        thresholds=tuple(p.get("sum_" + key, default) for key, default in zip(ELEMENTS, (1, 5, 5))),
        minimum_potassium=minimum_k, max_radius=int(radius), canceled=canceled,
    )


def execute_radiometry(operation, arrays, parameters, canceled=None):
    """Apply one airborne stage with explicit calibration and immutable provenance."""
    a = {k: np.asarray(v, float) if k != "line" else np.asarray(v) for k, v in arrays.items()}
    p = parameters
    missing = required_radiometry_bindings(operation, p) - a.keys()
    if missing:
        raise ValueError("Missing radiometry channels: " + ", ".join(sorted(missing)))
    if any(np.isinf(v).any() for k, v in a.items() if k != "line"):
        raise ValueError("Radiometry inputs require finite numbers or blanks.")
    details, units = {}, dict.fromkeys(WINDOWS, CPS)
    if operation == "rad_qc":
        out, details = _qc(a, p)
        units.update(live="ms", flags="1")
    elif operation == "rad_live":
        out = _live(a, p, p.get("mode", "live"))
    elif operation == "rad_background":
        out = _background(a, p)
    elif operation == "rad_radon":
        out = _radon(a, p, p.get("mode", "channel"))
    elif operation == "rad_stripping":
        out = _strip(a, p)
    elif operation == "rad_height":
        out = _height(a, p, p.get("mode", "effective"))
        units["clearance"] = "m"
    elif operation == "rad_concentration":
        out = _concentration(a, p)
        units.update(CONCENTRATION_UNITS, dose="nGy/h", total_dose="nGy/h")
    else:
        out, details = _ratios(a, p, p.get("mode", "point"), canceled)
        units.update(RATIO_UNITS)
    if any(np.isinf(v).any() for v in out.values()):
        raise ValueError("Radiometry correction overflowed; review calibration and units.")
    details["finite_rows"] = {k: int(np.isfinite(v).sum()) for k, v in out.items()}
    details["core_sha256"] = {name: file_sha256(Path(__file__).with_name(name + ".py"))
                             for name in ("survey_job_radiometry", "radiometry")}
    return out, {key: units[key] for key in out}, details
