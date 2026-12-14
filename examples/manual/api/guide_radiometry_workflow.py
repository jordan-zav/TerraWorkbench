"""Run headless airborne gamma-ray reductions and export a replayable ternary map."""

import json

import numpy as np
import pandas as pd
import rasterio
from terraworkbench_core import api, provenance
from terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

from _common import SYNTHETIC, main, sha256, stats


CRS = "EPSG:32631"
ELEMENTS = ("k", "u", "th")
WINDOWS = (*ELEMENTS, "total")
RATIOS = ("u_th", "u_k", "th_k")
CALIBRATION = {
    "background": {"hann_cosmic": 5,
                   **dict(zip(("aircraft_" + k for k in WINDOWS), (9, 6, 4, 85))),
                   **dict(zip(("cosmic_" + k for k in WINDOWS), (.05, .04, .03, .8)))},
    "radon": dict(response_k=.8, response_th=.09, response_total=12),
    "stripping": dict(alpha=.22, beta=.38, gamma=.70, a=.05, b=-.001, g=.002),
    "height": dict(reference_m=120, mu_k=.009, mu_u=.008, mu_th=.007, mu_total=.006),
    "concentration": dict(sensitivity_k=60, sensitivity_u=8, sensitivity_th=4, total_sensitivity=20),
}
RATIO_LIMITS = dict(min_k_pct=.15, min_eu_ppm=.3, min_eth_ppm=1., sum_k=1., sum_u=5., sum_th=8., radius=4)
UNITS = {
    "x": "m", "y": "m", "time_s": "s", "live_ms": "ms",
    "cosmic": "cps", "radon": "cps", "clearance_m": "m", "E_HGT": "m", "baro_m": "m",
    "temperature_c": "°C", "pressure_kpa": "kPa", "pressure_hpa": "hPa",
    **dict.fromkeys(("raw_" + k for k in WINDOWS), "cps"),
    "true_k": "%", "true_u": "ppm", "true_th": "ppm", "true_total": "cps",
}


def write_import(frame, path):
    frame.to_csv(path, index=False)
    options = api.TextImportOptions(columns=[
        api.ColumnSpec(name, "text" if name == "line" else "float", unit=UNITS.get(name, ""))
        for name in frame.columns
    ])
    return options


def open_interleaved(output, gamma):
    """Append a second 10 Hz block and extract only actual detector acquisitions."""
    store = api.SurveyStore(output / "workspace", create=True)
    # The example's ISA altitude represents the same measured pressure.
    pressure = gamma.pressure_kpa
    gamma = gamma.assign(
        pressure_hpa=10 * pressure,
        E_HGT=gamma.clearance_m * (273.15 / (273.15 + gamma.temperature_c)) * (pressure / 101.325),
        baro_m=288.15 / .0065 * (1 - (pressure / 101.325) ** (1 / 5.25588)),
    )
    n = len(gamma)
    fast = gamma.iloc[np.repeat(np.arange(n), 10)].reset_index(drop=True)
    offset = np.tile(np.arange(10) / 10, n)
    detected = offset == 0
    # Simulate dense navigation within each line; the detector remains at 1 Hz.
    for coordinate in ("x", "y"):
        delta = gamma.groupby("line", sort=False)[coordinate].shift(-1) - gamma[coordinate]
        fast[coordinate] += np.repeat(delta.fillna(0).to_numpy(), 10) * offset
    fast["time_s"] += offset
    fast["gamma_sample"] = detected.astype(int)
    fast.loc[~detected, fast.columns.difference(["x", "y", "line", "time_s", "control_mask",
                                                 "gamma_sample"])] = np.nan
    first, second = (output / f"block_{side}.csv" for side in ("a", "b"))
    split = len(fast) // 20 * 10
    archive = store.import_file(first, text_options=write_import(fast.iloc[:split], first))
    store.configure_geometry(archive, "x", "y", CRS, line="line")
    appended = store.append_file(archive, second, text_options=write_import(fast.iloc[split:], second))
    assert appended["rows_before"] == split and appended["rows"] == len(fast)
    versions = {row["name"]: row["version_id"] for row in store.channels(archive)}
    assert appended["new_versions"] == versions
    assert all(versions[name] != previous for name, previous in appended["previous_versions"].items())
    current = api.read_channels(store, archive, list(fast.columns))
    archive_frame = pd.DataFrame(current)
    gamma_rows = archive_frame.gamma_sample == 1
    assert gamma_rows.sum() == n and len(archive_frame) == 10 * n
    assert archive_frame.loc[~gamma_rows, ["raw_k", "raw_u", "raw_th", "live_ms"]].isna().all().all()
    # Filter in detector acquisition order. A failed acquisition is retained as a null
    # after QC. Navigation-only rows cannot become processing gaps or invented counts.
    source = output / "gamma_acquisitions.csv"
    acquisitions = archive_frame.loc[gamma_rows].drop(columns="gamma_sample")
    database = store.import_file(source, text_options=write_import(acquisitions, source))
    store.configure_geometry(database, "x", "y", CRS, line="line")
    profiles = {}
    for label, block in (("A", archive_frame.iloc[:split]), ("B", archive_frame.iloc[split:])):
        profiles[label] = dict(navigation_rows=len(block), detector_rows=int(block.gamma_sample.sum()),
                               raw_k_cps=dict(stats(block.raw_k), mean=float(block.raw_k.mean())),
                               live_ms=dict(stats(block.live_ms), mean=float(block.live_ms.mean())))
    return store, database, dict(profiles=profiles, appended_rows=appended["rows_added"],
                                 gamma_rows=n, navigation_rows=10 * n)


def radiometry_steps(*, calibration=CALIBRATION, height_modes=None,
                     raw=None, line="line", time="time_s"):
    """Bind each calibrated stage to upstream outputs or explicit instrument inputs."""
    raw = raw or dict(**{k: "raw_" + k for k in WINDOWS}, live="live_ms", cosmic="cosmic", radon="radon")
    height_modes = height_modes or {
        "kpa": ("stp", dict(clearance="clearance_m", temperature="temperature_c", pressure="pressure_kpa")),
        "hpa": ("stp", dict(clearance="clearance_m", temperature="temperature_c", pressure_hpa="pressure_hpa")),
        "effective": ("effective", dict(clearance="E_HGT")),
        "isa": ("barometric", dict(clearance="clearance_m", temperature="temperature_c", barometric_altitude="baro_m")),
    }

    def refs(key, roles=WINDOWS):
        return {role: f"@{key}.{role}" for role in roles}

    stages = [("qc", raw, {"interval_ms": 1000}),
              ("live", refs("qc", raw), dict(mode="live", interval_ms=1000)),
              ("background", dict(refs("live", (*WINDOWS, "cosmic")), line=line, time=time),
               calibration["background"]),
              ("radon", dict(refs("background"), radon="@live.radon"), calibration["radon"]),
              ("stripping", dict(refs("radon"), clearance=calibration.get("strip_height", "clearance_m")),
               calibration["stripping"])]
    for key, (mode, heights) in height_modes.items():
        stages.extend([
            ("height_" + key, {**refs("stripping"), **heights}, dict(calibration["height"], mode=mode)),
            ("concentration_" + key, refs("height_" + key), calibration["concentration"]),
        ])
    primary = next(iter(height_modes))
    stages.extend([
        ("ratios_" + mode, dict(refs("concentration_" + primary, ELEMENTS), line=line, time=time),
         dict(RATIO_LIMITS, method=mode)) for mode in ("point", "accumulated")
    ])
    return [
        dict(id=key, operation="rad_" + key.split("_")[0], channels=channels, parameters=parameters)
        for key, channels, parameters in stages
    ]


def ternary_step(key, smoothing):
    # The synthetic STP routes are equivalent. Route a different element from
    # each of three explicitly calibrated branches to exercise embedded lineage.
    return dict(
        id=key, operation="grid",
        channels=dict(value="@concentration_kpa.k", th="@concentration_effective.th",
                      u="@concentration_isa.u", x="x", y="y", line="line", time="time_s"),
        parameters=dict(crs=CRS, method="idw", cell_size=25, search_radius=95,
                        neighbours=8, blanking_distance=75, pre_grid_smooth=smoothing,
                        smooth_samples=5, smooth_gap_seconds=2, smooth_gap_m=100,
                        ternary_stretch="physical", ternary_limits=[[0, 3], [0, 10], [0, 6]]),
    )


def results_by_step(result):
    assert result["state"] == "complete"
    return {entry["id"]: entry for entry in result["steps"]}


def read_step(store, database, result):
    channels = result["channels"]
    arrays = api.read_channels(store, database, channels.values())
    return {role: arrays[name] for role, name in channels.items()}


def read_rgba(path):
    with rasterio.open(path) as raster:
        assert raster.count == 4 and raster.dtypes == ("uint8",) * 4
        assert [band.name for band in raster.colorinterp] == ["red", "green", "blue", "alpha"]
        assert raster.nodatavals == (None,) * 4 and raster.crs.to_string() == CRS
        tags = raster.tags(ns=provenance.DOMAIN)
        history = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
        return raster.read(), history, raster.transform


def check_ternary(store, results):
    item = results["ternary"]["details"]
    path = store.root / item["ternary_raster"]
    rgba, history, transform = read_rgba(path)
    valid = rgba[3] == 255
    assert valid.any() and (rgba[3] == 0).any() and np.isin(rgba[3], [0, 255]).all()
    assert np.all(rgba[:3, ~valid] == 0) and int(valid.sum()) == item["ternary_valid_cells"]
    assert history["steps"][-1]["parameters"]["band_order"] == ["K", "eTh", "eU", "alpha"]
    replay = ternary_recipe_from_history(history)
    branches = {key: replay["steps"][-1]["channels"][key] for key in ("value", "th", "u")}
    assert len(set(branches.values())) == 3
    assert sum(entry["title"] == "rad concentration" for entry in history["steps"]) == 3
    assert {ref[1:].split(".")[0] for ref in branches.values()} <= {step["id"] for step in replay["steps"]}
    repeated, _ = api.run_survey_job(store, replay)
    repeated_path = store.root / results_by_step(repeated)["ternary"]["details"]["ternary_raster"]
    pixels, _, replay_transform = read_rgba(repeated_path)
    np.testing.assert_array_equal(pixels, rgba)
    assert replay_transform == transform
    return path, dict(band_order=["K", "eTh", "eU", "alpha"], branches=branches, shape=list(rgba.shape),
                      common_cells=int(valid.sum()), exact_pixel_replay=True,
                      smoothing=item["pre_grid_smooth"], sha256=sha256(path))


def ratio_comparison(store, database, results, selection=None):
    point, accumulated = [read_step(store, database, results["ratios_" + mode])
                          for mode in ("point", "accumulated")]
    if selection is None:
        selection = np.ones_like(point["u_th"], dtype=bool)
    report = {}
    for key in RATIOS:
        a, b = point[key][selection], accumulated[key][selection]
        common = np.isfinite(a) & np.isfinite(b)
        report[key] = dict(point=int(np.isfinite(a).sum()), accumulated=int(np.isfinite(b).sum()),
                           common=int(common.sum()),
                           difference_rms=float(np.sqrt(np.mean((a[common] - b[common]) ** 2))) if common.any() else None)
    return report


def run(output):
    """Append bundled observations, reduce calibrated windows, and replay the ternary GeoTIFF."""
    gamma = pd.read_csv(SYNTHETIC / "radiometry_workflow.csv")
    store, database, acquisition = open_interleaved(output, gamma)
    plan = api.create_survey_job(store, database, [*radiometry_steps(), ternary_step("ternary", "hann")])
    recipe = output / "recipe.json"
    recipe.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    result, manifest = api.run_survey_job(store, plan)
    results = results_by_step(result)
    expected = read_step(store, database, results["concentration_kpa"])
    for role in WINDOWS:
        np.testing.assert_allclose(expected[role], gamma["true_" + role], rtol=0, atol=2e-10)
    height = read_step(store, database, results["height_kpa"])
    differences = {}
    for mode in ("hpa", "effective", "isa"):
        other = read_step(store, database, results["height_" + mode])
        np.testing.assert_allclose(other["clearance"], height["clearance"], rtol=0, atol=1e-10)
        np.testing.assert_allclose(other["k"], height["k"], rtol=0, atol=2e-10)
        differences[mode] = float(np.max(np.abs(other["clearance"] - height["clearance"])))
    path, ternary = check_ternary(store, results)
    ternary["path"] = path.relative_to(output).as_posix()
    units = {c["name"]: c["unit"] for c in store.channels(database)}
    concentration_units = {k: units[results["concentration_kpa"]["channels"][k]] for k in (*ELEMENTS, "dose")}
    assert concentration_units == dict(k="%", u="ppm", th="ppm", dose="nGy/h")
    return dict(recipe=recipe.name, job=manifest.relative_to(output).as_posix(), crs=CRS,
                acquisition=acquisition, stp_max_difference_m=differences, units=concentration_units,
                concentration={k: stats(expected[k]) for k in concentration_units},
                ratios=ratio_comparison(store, database, results), ternary=ternary)


if __name__ == "__main__":
    main(run)
