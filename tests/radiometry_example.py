"""Deterministic CC0 airborne example shared by the connected workflow tests."""

import csv
import math

CRS = "EPSG:32631"
ELEMENTS = ("k", "u", "th")
WINDOWS = (*ELEMENTS, "total")
AIRCRAFT = dict(zip(WINDOWS, (9, 6, 4, 85)))
COSMIC = dict(zip(WINDOWS, (0.05, 0.04, 0.03, 0.8)))
RADON = dict(zip(WINDOWS, (0.8, 1, 0.09, 12)))
STRIPPING = dict(alpha=0.22, beta=0.38, gamma=0.70, a=0.05, b=-0.001, g=0.002)
MU = dict(zip(WINDOWS, (0.009, 0.008, 0.007, 0.006)))
SENSITIVITY = dict(zip(WINDOWS, (60, 8, 4, 20)))
REFERENCE = 120
COLUMNS = ("x", "y", "line", "control_mask", "time_s", "live_ms", "cosmic", "radon",
           "clearance_m", "temperature_c", "pressure_kpa", "raw_k", "raw_u", "raw_th", "raw_total",
           "true_k", "true_u", "true_th", "true_total")
UNITS = {"x": "m", "y": "m", "time_s": "s", "live_ms": "ms", "cosmic": "cps",
         "radon": "cps", "control_mask": "1", "clearance_m": "m", "temperature_c": "°C",
         "pressure_kpa": "kPa", **dict.fromkeys(("raw_k", "raw_u", "raw_th", "raw_total", "true_total"), "cps"),
         "true_k": "%", "true_u": "ppm", "true_th": "ppm"}

PARAMETERS = {
    "qc": {"interval_ms": 1000},
    "live": {"mode": "live", "interval_ms": 1000},
    "background": {"hann_cosmic": 5, **{"aircraft_" + k: v for k, v in AIRCRAFT.items()},
                   **{"cosmic_" + k: v for k, v in COSMIC.items()}},
    "radon": {"mode": "channel", **{"response_" + k: RADON[k] for k in ("k", "th", "total")}},
    "stripping": STRIPPING,
    "height": {"mode": "stp", "reference_m": REFERENCE, **{"mu_" + k: v for k, v in MU.items()}},
    "concentration": {**{"sensitivity_" + k: SENSITIVITY[k] for k in ELEMENTS},
                      "total_sensitivity": SENSITIVITY["total"]},
    "ratios": {"mode": "point", "minimum_k": 0.15},
    "level": {"crs": CRS},
    "grid": {"crs": CRS, "method": "idw", "cell_size": 50, "search_radius": 120, "neighbours": 8},
}


def generate_csv(path):
    """Forward model/window mixing; deliberately independent of runtime correction."""
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        index = 0
        for control, fixed_values in ((0, (100, 200, 300, 400)), (1, (150, 300, 450))):
            for fixed in fixed_values:
                for sample, pos in enumerate(range(0, 551, 50)):
                    x, y = (fixed, pos) if control else (pos, fixed)
                    height = 100 + sample * 4
                    pressure = 98.0 - sample * 0.13
                    temperature = 12.5 + sample * 0.2
                    effective = height * pressure / 101.325 * 273.15 / (273.15 + temperature)
                    live_fraction = 0.90 + 0.005 * sample
                    cosmic = 60 + fixed / 50
                    radon = 3.5 + sample * 0.2
                    truth = (1.4 + x / 2000 + y / 3000, 2.6 + x / 400 - y / 2000,
                             5.4 - x / 1000 + y / 300, 1150 + x / 3 + y / 5)
                    k, u, th, total = (truth[i] * (SENSITIVITY[key] if key != "total" else 1)
                                       * math.exp(-MU[key] * (effective - REFERENCE))
                                       for i, key in enumerate(WINDOWS))
                    alpha = STRIPPING["alpha"] + height * 0.00049
                    beta = STRIPPING["beta"] + height * 0.00065
                    gamma = STRIPPING["gamma"] + height * 0.00069
                    mixed = (k + gamma*u + beta*th, u + alpha*th + STRIPPING["g"]*k,
                             th + STRIPPING["a"]*u + STRIPPING["b"]*k, total)
                    raw = [(v + AIRCRAFT[key] + COSMIC[key]*cosmic + RADON[key]*radon) * live_fraction
                           for key, v in zip(WINDOWS, mixed)]
                    writer.writerow([500000 + x, 100000 + y, f"{'T' if control else 'L'}{fixed}",
                                     control, index, live_fraction * 1000, cosmic * live_fraction,
                                     radon, height, temperature, pressure,
                                     *(f"{v:.12f}" for v in (*raw, *truth))])
                    index += 1


def steps():
    def source(keys, prefix):
        return {key: prefix + key for key in keys}

    return [
        {"id": key, "operation": key if key in ("level", "grid") else "rad_" + key,
         "parameters": PARAMETERS[key], "channels": bindings}
        for key, bindings in (
            ("qc", {**source(WINDOWS, "raw_"), "live": "live_ms", "cosmic": "cosmic", "radon": "radon"}),
            ("live", source((*WINDOWS, "live", "cosmic", "radon"), "@qc.")),
            ("background", {**source((*WINDOWS, "cosmic"), "@live."), "line": "line", "time": "time_s"}),
            ("radon", {**source(WINDOWS, "@background."), "radon": "@live.radon"}),
            ("stripping", {**source(WINDOWS, "@radon."), "clearance": "clearance_m"}),
            ("height", {**source(WINDOWS, "@stripping."), "clearance": "clearance_m",
                        "temperature": "temperature_c", "pressure": "pressure_kpa"}),
            ("concentration", source(WINDOWS, "@height.")),
            ("ratios", source(ELEMENTS, "@concentration.")),
            ("level", {"value": "@concentration.k", "x": "x", "y": "y", "line": "line", "control": "control_mask"}),
            ("grid", {"value": "@level.value", "x": "x", "y": "y"}),
        )
    ]


def import_example(store, source, importer):
    """Import the pinned CC0 fixture with the same explicit units as the guide."""
    spec, options = importer.ColumnSpec, importer.TextImportOptions
    columns = [spec(key, "text" if key == "line" else "float",
                    role=key if key in ("x", "y", "line") else "time" if key == "time_s" else "",
                    unit=UNITS.get(key, "")) for key in COLUMNS]
    return store.import_file(source, metadata={"crs": CRS}, text_options=options(columns=columns))
