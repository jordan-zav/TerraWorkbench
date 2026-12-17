"""Replay the numeric Kemess CSV route with explicit control IDs and field angles."""

import os
from pathlib import Path

import numpy as np
from terraworkbench_core import api

from _common import main, stats, workspace

CONTROLS = (19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180, 19183,
            19190, 19200, 19210, 19220, 19231, 19242, 19252)
CRS = "EPSG:26909"
XY = {"x": "x_nad83_9n", "y": "y_nad83_9n"}


def comparison(actual, reference):
    actual, reference = np.asarray(actual), np.asarray(reference)
    common = np.isfinite(actual) & np.isfinite(reference)
    difference = actual[common] - reference[common]
    assert difference.size
    return {"samples": int(difference.size), "mean_nt": float(difference.mean()),
            "std_nt": float(difference.std()), "rms_nt": float(np.sqrt(np.mean(difference**2))),
            "max_abs_nt": float(np.max(np.abs(difference)))}


def connected_plan():
    # gpsz approximates geodetic height for the IGRF teaching comparison.
    return [
        {"id": "qc", "operation": "qc",
         "channels": {**XY, "value": "mag_ave_diu", "time": "fiducial",
                      "line": "nav_group", "clearance": "altrad_heli"},
         "parameters": {"maximum_time_gap": 1., "minimum_speed": 10., "maximum_clearance": 250.}},
        {"id": "igrf_sample", "operation": "igrf",
         "channels": {**XY, "value": "igrf_input", "date": "date_iso", "height": "gpsz"},
         "parameters": {"crs": CRS}},
        {"id": "level", "operation": "level",
         "channels": {**XY, "line": "line", "control": "reviewed_control",
                      "value": "rmi_raw", "height": "gpsz"},
         "parameters": {"method": "variable", "crs": CRS}},
        {"id": "support", "operation": "grid",
         "channels": {**XY, "value": "@level.value", "line": "line", "control": "reviewed_control"},
         "parameters": {"crs": CRS, "cell_size": 50., "method": "traverse_cubic",
                        "grid_line_azimuth": 55., "working_factor": 4, "blanking_distance": 500.,
                        "max_line_gap": 500., "max_sample_gap": 100.}},
        {"id": "microlevel", "operation": "microlevel",
         "channels": {**XY, "value": "@level.value", "line": "line"},
         "parameters": {"crs": CRS, "grid_step": "support", "line_azimuth": 55.,
                        "across_wavelength": 950., "along_wavelength": 3100.,
                        "maximum_correction": 6., "along_smoothing": 500.}},
    ]


def final_products(output, xy, lines, microlevelled, baseline, traverse):
    cell = 50.
    usable = traverse & np.isfinite(baseline) & np.isfinite(microlevelled)
    x, y = (np.arange(np.floor(axis.min()/cell)*cell, np.ceil(axis.max()/cell)*cell + cell, cell)
            for axis in xy[usable].T)
    fields = {}
    for name, values in (("rmi", microlevelled), ("contractor_input", baseline)):
        gridder = api.BidirectionalGridder(xy[usable], values[usable], lines[usable],
                                           cross_method="cubic", line_azimuth=55., working_factor=4,
                                           blanking_distance=500.,
                                           max_line_gap=500., max_sample_gap=100.)
        fields[name] = gridder.grid(x, y)
    filters = {"rtp": "RTP", "tilt": "TDR", "tga": "AS"}
    proposals = [
        {"name": name, "steps": [{"filter": "RTP"}, {"filter": kind}]
         if name != "rtp" else [{"filter": "RTP"}]}
        for name, kind in filters.items()
    ]
    products, _ = api.apply_proposals(fields["rmi"], cell, proposals,
                                      inclination=75.15, declination=17.15, vertical_positive="down",
                                      composite_preparation="reflect")
    for result in products.values():
        np.testing.assert_array_equal(np.isfinite(result), np.isfinite(fields["rmi"]))
    np.savez_compressed(output / "kemess_grids.npz", x=x, y=y, **fields, **products)
    return {"shape": [len(y), len(x)], "cell_m": cell,
            "common_grid": comparison(fields["rmi"], fields["contractor_input"]),
            "products": {name: stats(values) for name, values in products.items()}}


def invert_window(output, xy, survey, corrected, traverse):
    center = np.array([636772.638, 6322926.723])
    indices = np.flatnonzero(traverse & np.isfinite(corrected) & (abs(xy-center) <= 2000).all(axis=1))
    _, first = np.unique(np.floor((xy[indices]-center)/250), axis=0, return_index=True)
    indices = indices[first[np.linspace(0, len(first)-1, min(96, len(first)), dtype=int)]]
    heights = survey["gpsz"].to_numpy()
    xyz = np.column_stack((xy[indices], heights[indices]))
    values = corrected[indices]
    result = api.run_inversion_workflow(
        "mvi", xyz, values, np.full(len(indices), 10.), output_directory=output / "mvi",
        crs=CRS, cell_xy=500., cell_z=400., depth=1600., padding=2, iterations=2,
        max_cells=8000, field_amplitude=56562., field_inclination=75.15, field_declination=17.15,
    )
    assert (output / "mvi/run.json").is_file()
    return {"observations": len(indices), "surface": "flat", "rms_nt": comparison(
        result.predicted, values)["rms_nt"], "target_reached": bool(result.diagnostics["target_reached"])}


def run(output):
    """Reproduce the documented CSV route when TW_KEMESS_CSV points to the reference crop."""
    source = os.environ.get("TW_KEMESS_CSV")
    if not source or not Path(source).is_file():
        return {"status": "skipped", "reason": "TW_KEMESS_CSV does not point to a file"}

    import pandas as pd

    fields = ("line flight date_iso fiducial x_nad83_9n y_nad83_9n gpsz altrad_heli "
              "diurnal_cor magport_lag magstar_lag magport_diu magstar_diu mag_ave_diu "
              "igrf mag_tie mag_rmi").split()
    survey = pd.read_csv(source, usecols=fields, dtype={"date_iso": str})
    survey = survey.sort_values(["line", "flight", "fiducial"], kind="stable").reset_index(drop=True)
    controls = survey.line.isin(CONTROLS).to_numpy()
    counts = [len(survey), survey.line[~controls].nunique(), survey.line[controls].nunique()]
    assert counts == [562355, 162, 17], counts
    survey["reviewed_control"] = controls.astype(float)
    survey["nav_group"] = survey.line.astype(str) + "-" + survey.flight.astype(str)
    # Evaluate IGRF on the same one-per-100 subset as the documented notebook.
    survey["igrf_input"] = survey.mag_ave_diu.where(survey.index % 100 == 0)
    working = output / "reviewed.csv"
    survey.to_csv(working, index=False)
    store, database = workspace(output, working, x=XY["x"], y=XY["y"], crs=CRS, line="line",
                                types={"date_iso": "text", "nav_group": "text"},
                                units={"fiducial": "s", "gpsz": "m"})
    formulas = {
        "port_diu": "c('magport_lag') - c('diurnal_cor')",
        "star_diu": "c('magstar_lag') - c('diurnal_cor')",
        "ave_diu": "(c('port_diu') + c('star_diu')) / 2",
        "rmi_raw": "c('ave_diu') - c('igrf')",
    }
    for name, expression in formulas.items():
        store.derive(database, name, expression, "nT", new_channel_only=True)
    products = api.read_channels(store, database, list(formulas))
    reference = {"port_diu": "magport_diu", "star_diu": "magstar_diu", "ave_diu": "mag_ave_diu"}
    diurnal = {name: comparison(products[name], survey[column]) for name, column in reference.items()}
    assert all(result["max_abs_nt"] <= .003 for result in diurnal.values())
    result, manifest = api.run_survey_job(store, api.create_survey_job(store, database, connected_plan()))
    assert result["state"] == "complete" and manifest.is_file()

    qc, igrf, level, _, micro = result["steps"]
    selected = [qc["channels"]["speed"], igrf["channels"]["main_field"],
                level["channels"]["value"], micro["channels"]["value"]]
    values = api.read_channels(store, database, selected)
    speed, main_field, levelled, corrected = (values[name] for name in selected)
    clearance = int((survey.altrad_heli > 250.).sum())
    dt = survey.groupby("nav_group", sort=False).fiducial.diff().to_numpy()
    median_speed = float(np.nanmedian(speed[(dt > 0.) & (dt <= 1.)]))
    assert clearance == 37 and abs(median_speed-26.5) < .2
    regional = comparison(main_field, survey.igrf)
    assert abs(regional["mean_nt"] + 17.8) < .2
    xy = survey[list(XY.values())].to_numpy()
    return {
        "rows": counts[0], "traverses": counts[1], "controls": counts[2],
        "median_speed_m_s": median_speed, "clearance_over_250_m": clearance,
        "diurnal": diurnal, "igrf": regional, "crossovers": level["details"]["crossovers"],
        "level_statistics": level["details"]["statistics"],
        "level_validation": level["details"]["variable_leveling"],
        "microlevel_candidate_diagnostics": micro["details"]["microlevel"],
        "level_vs_contractor": comparison(levelled[~controls], survey.mag_tie[~controls]),
        "microlevel_vs_contractor": comparison(corrected[~controls], survey.mag_rmi[~controls]),
        "grids": final_products(output, xy, survey.line.to_numpy(), levelled,
                                survey.mag_rmi.to_numpy(), ~controls),
        "inversion": invert_window(output, xy, survey, levelled, ~controls),
    }


if __name__ == "__main__":
    main(run)
