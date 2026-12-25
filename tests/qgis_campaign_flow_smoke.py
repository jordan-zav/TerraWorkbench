"""Run with QGIS Python offscreen and an isolated TW_FLOW_SESSION."""

from qgis_smoke_fixtures import qgis_smoke_application

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np
from osgeo import gdal
from qgis.PyQt.QtCore import QCoreApplication, QSettings, QUrl
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)


ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "docs/reference/catalogues"
NEW_IDS = {
    "terraworkbench:" + name
    for name in (
        "directional_dwt",
        "source_depth_euler",
        "source_depth_werner",
        "source_depth_spi",
        "create_campaign_layout",
        "export_campaign_layout",
    )
}


def write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def raster(path, name):
    layer = QgsRasterLayer(str(path), name)
    assert layer.isValid(), path
    return layer


def write_grid(path, array, transform, projection):
    height, width = array.shape
    ds = gdal.GetDriverByName("GTiff").Create(
        str(path), width, height, 1, gdal.GDT_Float64
    )
    ds.SetGeoTransform(transform)
    ds.SetProjection(projection)
    ds.GetRasterBand(1).WriteArray(array)
    ds = None


def point_grid(x, y, values):
    layer = QgsVectorLayer(
        "Point?crs=EPSG:32632&field=field:double", "Samples", "memory"
    )
    features = []
    for east, north, value in zip(x.flat, y.flat, values.flat):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(east, north)))
        feature.setAttributes([float(value)])
        features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    layer.updateExtents()
    return layer


def load_package():
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)


def verify_catalogues(app, provider_class, i18n, output):
    inventories = {}
    for locale in ("en", "es", "pt"):
        i18n.set_language(locale)
        provider = provider_class()
        registry = app.processingRegistry()
        assert registry.addProvider(provider)
        entries = [
            {
                "id": a.id(),
                "name": a.displayName(),
                "group": a.group(),
                "parameters": [p.name() for p in a.parameterDefinitions()],
            }
            for a in sorted(provider.algorithms(), key=lambda item: item.id())
            if not hasattr(a, 'legacy_id')
        ]
        baseline = json.loads(
            (CATALOGUE / locale / "qgis.json").read_text(encoding="utf-8")
        )
        live = {entry["id"]: entry for entry in entries}
        for expected in baseline["algorithms"]:
            if expected["id"] not in NEW_IDS:
                actual = live[expected["id"]]
                assert (actual["name"], actual["group"]) == (expected["name"], expected["group"]), (actual, expected)
                # Preserve the order of documented parameters when newer ones are inserted.
                old_parameters = expected["parameters"]
                assert [key for key in actual["parameters"] if key in old_parameters] == old_parameters, (actual, expected)
        assert NEW_IDS <= {a["id"] for a in entries}
        baseline["algorithms"] = entries
        write_json(output / f"qgis_{locale}.json", baseline)
        inventories[locale] = {
            a["id"]: a["name"] for a in entries if a["id"] in NEW_IDS
        }
        registry.removeProvider(provider)
    assert all(
        len({inventory[key] for inventory in inventories.values()}) == 3
        for key in NEW_IDS
    )
    return len(entries) - len(NEW_IDS)


def public_audit(run, project, audit, output):
    results = audit / "results"
    bas = raster(results / "bas_final_grid.tif", "BAS Thwaites, 2 km")
    original = gdal.Open(str(results / "uav_grid.tif"))
    # The archived NPZ identifies the exact audit crop; use original raster pixels.
    with np.load(results / "interpretation_input.npz") as fixture:
        gt = original.GetGeoTransform()
        dx, dy = gt[1], gt[5]
        left = round((fixture["x"][0] - gt[0]) / dx - 0.5)
        top = round((fixture["y"][-1] - gt[3]) / dy - 0.5)
        height, width = fixture["field"].shape
        array = original.ReadAsArray(left, top, width, height)
        np.testing.assert_array_equal(array[::-1], fixture["field"])
    clip = output / "uav_supported_crop.tif"
    write_grid(
        clip,
        array,
        (gt[0] + left * dx, dx, 0, gt[3] + top * dy, 0, dy),
        original.GetProjection(),
    )
    original = None
    uav = raster(clip, "UAV supported crop, 1 m")
    record = {}
    for grid, keys, maximum, residual, error in (
        (bas, ("C18_euler", "C19_werner", "C20_spi"), 50000, 0.3, 0.5),
        (uav, ("U21_euler", "U22_werner", "U23_spi"), 100, 0.5, 1.0),
    ):
        for key in keys:
            method = key.split("_")[1]
            before = json.loads(
                (results / key / "catalog.json").read_text(encoding="utf-8")
            )
            before_rows = before["solutions"]
            elevation = (
                before_rows[0]["z"] + before_rows[0]["depth"]
                if before_rows
                else (1429.1729 if grid == bas else 52.399764916132305)
            )
            options = (
                {"WINDOW": 9, "STRIDE": 3, "RESIDUAL": residual}
                if method != "spi"
                else {}
            )
            if method == "euler":
                options.update(INDEX=1, ERROR=error)
            path = output / f"{key}.gpkg"
            result = run(
                f"source_depth_{method}",
                dict(
                    RASTER=grid,
                    ELEVATION=elevation,
                    MAX_DEPTH=maximum,
                    OUTPUT=str(path),
                    **options,
                ),
            )
            features = list(QgsVectorLayer(result["OUTPUT"], key, "ogr").getFeatures())
            summary = json.loads(result["SUMMARY"])
            assert summary["rejected"] == before["rejected"], (
                key,
                before["rejected"],
                summary,
            )
            assert len(features) == len(before_rows), (
                key,
                len(features),
                len(before_rows),
            )
            actual = np.array(
                [
                    [f.geometry().asPoint().x(), f.geometry().asPoint().y(), f["depth"]]
                    for f in features
                ]
            )
            expected = np.array(
                [[row["x"], row["y"], row["depth"]] for row in before_rows]
            )
            np.testing.assert_allclose(actual, expected, atol=1e-3, rtol=0)
            record[key] = {
                "baseline_accepted": len(before_rows),
                "qgis_accepted": len(features),
                "rejected": summary["rejected"],
                "elevation_m": elevation,
                "max_abs_coordinate_or_depth_delta_m": float(
                    np.max(np.abs(actual - expected))
                )
                if actual.size
                else None,
            }
    map_bas = raster(results / "C11_rtp.tif", "BAS RTP · nT")
    map_uav = raster(results / "R14_rtp.tif", "UAV RTP · nT")
    qc = QgsVectorLayer(str(results / "bas_flight_qc.gpkg"), "BAS flight QC", "ogr")
    euler = QgsVectorLayer(str(output / "C18_euler.gpkg"), "Euler solutions", "ogr")
    scalar = results / "C23_scalar"
    uri = QUrl.fromLocalFile(str(scalar / "observed_predicted_residual.csv")).toString()
    residual = QgsVectorLayer(
        uri + "?xField=x&yField=y&crs=EPSG:3031", "BAS observations", "delimitedtext"
    )
    assert qc.isValid() and euler.isValid() and residual.isValid()
    project.addMapLayers([map_bas, map_uav, qc, euler, residual, bas])
    packages = {}
    for key, index, name, layers, chain, inversion in (
        (
            "bas-grid",
            0,
            "BAS Thwaites | RTP",
            [map_bas],
            "IGRF → nivelación → grilla 2 km → micronivelación → RTP",
            None,
        ),
        (
            "uav-grid",
            0,
            "UAV 2020 | RTP",
            [map_uav],
            "Correcciones de auditoría → IDW 1 m → RTP",
            None,
        ),
        (
            "bas-qc",
            1,
            "BAS Thwaites | QC",
            [qc, bas],
            "Controles de vuelo sobre grilla de referencia",
            None,
        ),
        (
            "bas-interpretation",
            2,
            "BAS Thwaites | Euler",
            [euler, bas],
            "Grilla 2 km → Euler, SI 1, ventana 9 × 9; cota plana supuesta",
            None,
        ),
        (
            "bas-inversion",
            3,
            "BAS Thwaites | inversión escalar",
            [residual, bas],
            "Observaciones niveladas → inversión de susceptibilidad; corte de auditoría",
            scalar / "inversion_summary.json",
        ),
    ):
        uav_case = key.startswith("uav")
        result = run(
            "create_campaign_layout",
            {
                "LAYERS": layers,
                "TEMPLATE": index,
                "TITLE": name,
                "CREDITS": (
                    "Kulüke (2022), doi:10.7910/DVN/ETDBI9"
                    if uav_case
                    else "Jordan y Robinson (2021), doi:10.5285/eb6bf8df-ea87-4c3c-8f27-33fa8d5ac663"
                ),
                "LICENCE": "CC0 1.0" if uav_case else "OGL v3.0",
                "CHAIN": chain,
                **({"INVERSION": str(inversion)} if inversion is not None else {}),
            },
        )
        result = run(
            "export_campaign_layout",
            {"LAYOUT": result["LAYOUT"], "OUTPUT": str(output / key), "FORMAT": 0},
        )
        manifest = json.loads(Path(result["MANIFEST"]).read_text(encoding="utf-8"))
        assert (
            manifest["sha256"]
            == hashlib.sha256(Path(result["DOCUMENT"]).read_bytes()).hexdigest()
        )
        packages[key] = manifest
    assert packages["bas-inversion"]["inversion"]["iteration_limit_reached"] is True
    return record, packages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    prefix = Path(os.environ["QGIS_PREFIX_PATH"])
    sys.path.insert(0, str(prefix / "python/plugins"))
    print("Starting isolated QGIS")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        str(Path(os.environ["QGIS_CUSTOM_CONFIG_PATH"]) / "settings"),
    )
    QCoreApplication.setOrganizationName("TerraWorkbenchCampaignSmoke")
    QCoreApplication.setApplicationName("IsolatedEvidence")
    app = QgsApplication([], False, os.environ["QGIS_CUSTOM_CONFIG_PATH"])
    with qgis_smoke_application(app):
        exercise(app, args)
    print("PASS: qgis_campaign_flow_smoke", flush=True)


def exercise(app, args):
    assert app.platformName() == "offscreen"
    assert (
        Path(os.environ["QGIS_CUSTOM_CONFIG_PATH"]).resolve()
        in Path(app.qgisSettingsDirPath()).resolve().parents
        or Path(app.qgisSettingsDirPath()).resolve()
        == Path(os.environ["QGIS_CUSTOM_CONFIG_PATH"]).resolve()
    )
    print("Loading Processing provider")
    load_package()
    import processing
    from processing.core.Processing import Processing
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
    from TerraWorkbench.ui import i18n
    from TerraWorkbench.ui.evidence_api import capture_widget
    from TerraWorkbench.qgis_plugin.qgis_compat import processing_dialog_class

    assert Qgis.QGIS_VERSION.split("-", 1)[0] == os.environ.get("TW_QGIS_EXPECTED", "3.44.12"), Qgis.QGIS_VERSION
    if os.name == "nt":
        for name in ("arial.ttf", "arialbd.ttf"):
            assert (
                QFontDatabase.addApplicationFont(
                    str(Path(os.environ["WINDIR"]) / "Fonts" / name)
                )
                >= 0
            )
    app.setFont(QFont("Arial", 10))
    Processing.initialize()
    preserved = verify_catalogues(app, TerraWorkbenchProvider, i18n, args.output)
    provider = TerraWorkbenchProvider()
    assert app.processingRegistry().addProvider(provider)
    project = QgsProject.instance()
    context = QgsProcessingContext()
    context.setProject(project)

    def run(name, parameters):
        return processing.run("terraworkbench:" + name, parameters, context=context)

    axis = np.arange(-1920.0, 1921.0, 30.0)
    xx, yy = np.meshgrid(axis + 500000.0, axis + 6000000.0)
    u, v = xx - 500030.0, yy - 5999970.0
    depth = 210.0
    values = 1e9 * (2 * depth**2 - u**2 - v**2) / (u**2 + v**2 + depth**2) ** 2.5
    path = args.output / "synthetic.tif"
    crs = QgsCoordinateReferenceSystem("EPSG:32632")
    write_grid(
        path,
        values[::-1],
        (xx[0, 0] - 15.0, 30.0, 0, yy[-1, 0] + 15.0, 0, -30.0),
        crs.toWkt(),
    )
    grid = raster(path, "Synthetic anomaly (nT)")
    project.addMapLayer(grid)
    layers = [
        {"RASTER": grid},
        {"POINTS": point_grid(xx, yy, values), "FIELD": "field"},
    ]
    for index, inputs in enumerate(layers):
        result = run(
            "source_depth_euler",
            {
                **inputs,
                "ELEVATION": 50.5,
                "INDEX": 3.0,
                "WINDOW": 15,
                "STRIDE": 8,
                "MIN_DEPTH": 100.0,
                "MAX_DEPTH": 500.0,
                "OUTPUT": str(args.output / f"euler{index}.gpkg"),
            },
        )
        solutions = QgsVectorLayer(result["OUTPUT"], "Euler", "ogr")
        central = [
            [f.geometry().asPoint().x(), f.geometry().asPoint().y(), f["depth"]]
            for f in solutions.getFeatures()
            if 48 <= f["window_row"] <= 64 and 48 <= f["window_column"] <= 64
        ]
        assert len(central) == 9
        np.testing.assert_allclose(
            np.median(central, axis=0), [500030, 5999970, 210], atol=4, rtol=0
        )
        provenance = json.loads(next(solutions.getFeatures())["provenance"])
        assert provenance["observation_elevation_m"] == 50.5 and provenance["rejected"]

    sheet = 20000 * 120.0 / ((xx - 500030.0) ** 2 + 120.0**2)
    mask = np.indices(xx.shape).sum(axis=0) % 11 != 5
    sparse = point_grid(xx[mask], yy[mask], sheet[mask])
    for method in ("werner", "spi"):
        result = run(
            f"source_depth_{method}",
            {
                "POINTS": sparse,
                "FIELD": "field",
                "CELL_SIZE": 30.0,
                "RADIUS": 42.5,
                "ELEVATION": 50.5,
                "MAX_DEPTH": 300.0,
                "OUTPUT": "memory:",
                **(
                    {"MODEL": 1, "PROMINENCE": 0.002}
                    if method == "spi"
                    else {"WINDOW": 21}
                ),
            },
        )
        provenance = json.loads(result["SUMMARY"])
        assert provenance["accepted"] > 0
        assert provenance["interpolation"]["unsupported_cells"] == 0

    ranked = QgsVectorLayer(str(args.output / "euler0.gpkg"), "Euler solutions", "ogr")
    project.addMapLayer(ranked)
    summary = args.output / "synthetic_inversion.json"
    write_json(
        summary,
        {
            "inversion": "susceptibility",
            "normalized_rms": 1.04,
            "observations": 149,
            "iterations_requested": 15,
            "iterations_completed": 15,
            "solver_diagnostics": {
                "target_reached": False,
                "iteration_limit_reached": True,
            },
            "convergence_history": [{"phi_d": 5402.38}, {"phi_d": 160.53}],
        },
    )
    for locale in ("en", "es", "pt"):
        i18n.set_language(locale)
        registry = app.processingRegistry()
        registry.removeProvider(provider)
        provider = TerraWorkbenchProvider()
        assert registry.addProvider(provider)
        folder = args.output / locale
        folder.mkdir()
        alg = registry.createAlgorithmById("terraworkbench:source_depth_euler")
        dialog = processing_dialog_class()(alg)
        assert (
            dialog.setParameters({"RASTER": grid.id(), "INDEX": 3.0, "ELEVATION": 50.5})
            is not False
        )
        capture_widget(
            dialog, str(folder / "source_depth.png"), width=1000, height=1080
        )
        dialog.close()
        for index, kind in enumerate(("grid", "qc", "interpretation", "inversion")):
            names = {
                "en": (
                    "Magnetic anomaly",
                    "Survey quality",
                    "Euler interpretation",
                    "Inversion diagnostics",
                ),
                "es": (
                    "Anomalía magnética",
                    "Calidad del levantamiento",
                    "Interpretación Euler",
                    "Diagnóstico de inversión",
                ),
                "pt": (
                    "Anomalia magnética",
                    "Qualidade do levantamento",
                    "Interpretação Euler",
                    "Diagnóstico de inversão",
                ),
            }
            name = names[locale][index]
            layout = run(
                "create_campaign_layout",
                {
                    "LAYERS": [ranked, grid] if kind == "interpretation" else [grid],
                    "TEMPLATE": index,
                    "TITLE": name,
                    "CREDITS": "TerraWorkbench synthetic data",
                    "LICENCE": "CC0",
                    "CHAIN": "Synthetic anomaly → regular grid",
                    **({"INVERSION": str(summary)} if kind == "inversion" else {}),
                },
            )
            assert layout["LAYOUT"] == name
            assert not (folder / kind).exists()
            package = run(
                "export_campaign_layout",
                {
                    "LAYOUT": name,
                    "OUTPUT": str(folder / kind),
                    "FORMAT": 0,
                },
            )
            manifest = json.loads(Path(package["MANIFEST"]).read_text(encoding="utf-8"))
            assert (
                manifest["sha256"]
                == hashlib.sha256(Path(package["DOCUMENT"]).read_bytes()).hexdigest()
            )
            assert manifest["template"] == kind
            if kind == "inversion":
                assert manifest["inversion"]["normalized_rms"] == 1.04
    project.setFileName(str(args.output / "campaign.qgz"))
    assert project.write()
    project.clear()
    assert project.read(str(args.output / "campaign.qgz"))
    assert project.layoutManager().layoutByName("Magnetic anomaly") is not None
    evidence = {
        "qgis": Qgis.QGIS_VERSION,
        "preserved_processing_ids": preserved,
        "synthetic_euler": "raster and point lattice: median x/y/depth within 4 m",
    }
    if args.audit:
        i18n.set_language("es")
        evidence["public_catalogues"], evidence["public_layouts"] = public_audit(
            run, project, args.audit, args.output
        )
    write_json(args.output / "checks.json", evidence)
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
