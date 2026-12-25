"""Small deterministic inputs for the QGIS smokes that also accept real data."""

import csv
import json
import os
import shutil
import sys
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import numpy as np


def wait_in_boundary_worker(paths, request_path, error_log_path):
    import ctypes
    import time

    started = Path(request_path).with_suffix(".started")
    temporary = started.with_suffix(".tmp")
    temporary.write_text(json.dumps({
        "executable": sys.executable,
        "console": bool(ctypes.windll.kernel32.GetConsoleWindow()) if os.name == "nt" else False,
    }), encoding="utf8")
    temporary.replace(started)
    time.sleep(30)


@contextmanager
def qgis_smoke_application(app):
    """Own the lifetime of a standalone smoke's initialized QGIS host."""
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QCoreApplication, QEvent
    from qgis.core import QgsProject

    app.initQgis()
    registry = app.processingRegistry()
    original_providers = {provider.id() for provider in registry.providers()}
    original_widgets = set(app.topLevelWidgets())
    try:
        yield
    except Exception:
        import traceback

        traceback.print_exc()
        raise
    finally:
        import time

        # Drain any background tasks before destroying widgets or exiting QGIS.
        task_manager = app.taskManager()
        deadline = time.monotonic() + 5.0
        while task_manager.countActiveTasks() > 0 and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        # Some closed dialogs still have a C++ owner or a Python callback.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        while True:
            pending = [
                widget for widget in app.topLevelWidgets()
                if widget not in original_widgets and not sip.isdeleted(widget)
            ]
            if not pending:
                break
            target = next((w for w in pending if w.parent() is None), pending[0])
            sip.delete(target)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QgsProject.instance().clear()
        processing_module = sys.modules.get("processing.core.Processing")
        basic = processing_module.Processing.BASIC_PROVIDERS if processing_module else ()
        for provider in registry.providers():
            if provider.id() not in original_providers and provider not in basic:
                assert registry.removeProvider(provider)
        if basic:
            processing_module.Processing.deinitialize()
        app.exitQgis()


def bas_workspace(destination, source=None):
    """Return the store, database, numerical line and clock channels, and row count."""
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions

    if source:
        source = Path(source).resolve()
        if os.name == "nt":
            # The preserved workspace contains viewer files deeper than MAX_PATH.
            # Keep the extended syntax local to the copy, away from QGIS and GDAL.
            def extended(path):
                absolute = str(path.resolve())
                if absolute.startswith("\\\\"):
                    return "\\\\?\\UNC\\" + absolute[2:]
                return "\\\\?\\" + absolute

            shutil.copytree(extended(source), extended(destination))
        else:
            shutil.copytree(source, destination)
        return (
            SurveyStore(destination), "39a3d37747264adcaddd8bd770d9c725",
            "job_f2a4d1646f_step2_line", "job_f2a4d1646f_step1_seconds", 33961,
        )
    table = destination.with_suffix(".csv")
    fields = [
        ColumnSpec("x", "float", "x", "m"),
        ColumnSpec("y", "float", "y", "m"),
        ColumnSpec("MagR", "float", "magnetic", "nT"),
        ColumnSpec("line", "float", "line"),
        ColumnSpec("seconds", "float", "time", "s"),
        ColumnSpec("fid", "integer"),
    ]
    with table.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([col.name for col in fields])
        stations = 192
        for line in range(4):
            for station in range(stations):
                row = stations * line + station
                writer.writerow((
                    -1400000 + 12 * station + (13000 if station >= stations // 2 else 0),
                    -450000 + 600 * line + station,
                    50000 + 40 * np.sin(row / 7) if station != 12 else "",
                    line + 1, 2 * row, row,
                ))
    store = SurveyStore(destination, create=True)
    database = store.import_file(table, text_options=TextImportOptions(columns=fields))
    store.configure_geometry(database, "x", "y", "EPSG:3031", line="line")
    return store, database, "line", "seconds", 4 * stations


def bas_properties_csv(destination):
    """Generate intersecting flight and control lines with the BAS role schema."""
    import pandas as pd

    records = []
    for line in range(8):
        for station in range(25):
            row = 25 * line + station
            along = station * 1000
            across = 3000 + (line % 4) * 6000
            easting, northing = (along, across) if line < 4 else (across, along)
            records.append(dict(
                FlightID=f"F{line // 2}", x=-1400000 + easting, y=-450000 + northing,
                Lon=-107 + easting / 1e5, Lat=-76 + northing / 1e5,
                Height_WGS1984=1200 + station, Date="2019/12/25",
                Time=str(timedelta(seconds=76500 + 10 * row)),
                MagR=52000 + station, RefField=52975.5,
                Bcorr=None if station == 12 else float(station) / 5,
                t=1577308765 + row * 10, line=f"F{line // 2}_{line}",
                line_type="traverse" if line < 4 else "tie", sigma=5.0,
            ))
    pd.DataFrame(records).to_csv(destination, index=False)
    return destination


def qc_input(destination, dataset):
    """Two flight lines or two simultaneous UAV sensors with deliberate QC flags."""
    import pandas as pd

    station = np.arange(128)
    x = station.astype(float)
    x[30] += 80
    y = np.sin(station / 16) * 20
    value = np.cos(station / 10) * 15
    value[55] += 60
    seconds = station / 100
    seconds[91:] += 2
    if dataset == "BAS":
        frame = pd.DataFrame(dict(x=-1400000 + x, y=-450000 + y,
                                  MagR=50000 + value, FlightID=np.where(station < 64, "T1", "T2"),
                                  Time=pd.to_timedelta(seconds, unit="s")))
        # Pandas emits a day prefix for Timedelta values, while BAS uses HH:MM:SS.
        frame["Time"] = frame["Time"].astype(str).str.split().str[-1]
    else:
        frame = pd.DataFrame(dict(E1=482000 + x, E2=482001 + x, N1=5928000 + y,
                                  N2=5928000 + y, BT1=50000 + value, BT2=50001 + value,
                                  MAG_POSIXtime=1596117400 + seconds))
    frame.to_csv(destination, index=False, sep="," if dataset == "BAS" else "\t")
    return destination


def inversion_inputs(destination, *, projected=False):
    """Write prepared meshes, model arrays and solver reports in the replay format."""
    widths = np.full(11, 10.0)
    origin = np.array([-55.0, -55.0, -95.0])
    axes = [offset + np.cumsum(widths) - widths / 2 for offset in origin]
    centers = np.column_stack([grid.ravel(order="F") for grid in np.meshgrid(*axes, indexing="ij")])
    local = centers - [0.0, 0.0, -40.0]
    radius_squared = np.sum(local ** 2, axis=1)
    active = centers[:, 2] < 5 + centers[:, 0] / 10
    anomaly = np.exp(-radius_squared[active] / 1000)
    density = anomaly - .55 * np.exp(-np.sum((local[active] - [25, 0, 0]) ** 2, axis=1) / 500)
    vector = np.column_stack((.04 * density, .025 * anomaly, -.015 * anomaly))
    topo_x, topo_y = np.meshgrid(axes[0], axes[1])
    topo = np.column_stack((topo_x.ravel(), topo_y.ravel(), 5 + topo_x.ravel() / 10))
    prepared = destination / "prepared-02"
    prepared.mkdir(parents=True)
    cases = [("G", density), ("M", .03 * anomaly), ("V", vector)]
    if projected:
        cases.append(("Projected-V", vector))
    for name, model in cases:
        shift = [480000., 4500000., 130.] if name == "Projected-V" else [0., 0., 0.]
        np.savez_compressed(prepared / f"{name}.npz", hx=widths, hy=widths, hz=widths,
                            origin=origin + shift, active=active,
                            centers=centers[active] + shift, topo=topo + shift)
        result = destination / "runs" / name
        result.mkdir(parents=True)
        np.savez_compressed(result / "result.npz", model=model)
        (result / "report.json").write_text(json.dumps({
            "metrics": {"wrms": .95},
            "diagnostics": {"weighted_rms": .95, "target_reached": True, "iteration_limit_reached": False},
            "history": [{"iteration": 1, "weighted_rms": .95}],
        }), encoding="utf-8")
    return destination
