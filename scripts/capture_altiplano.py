"""Capture the Altiplano tutorial in a new QGIS 3.44.12 offscreen profile."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp


def require(condition):
    """Stop when a capture or product check does not hold."""
    if not condition:
        raise RuntimeError("Altiplano check failed; see the calling line.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--run", type=Path)
    modes.add_argument("--prepare-grid", type=Path, help="Original MAG_TOTCOR grid")
    modes.add_argument("--clip-filter", type=Path, help="Derivative on the extended grid")
    parser.add_argument("--rte-grid", type=Path)
    parser.add_argument("--reference-grid", type=Path)
    parser.add_argument("--survey-csv", type=Path, help="Prepared 0530-004 observations")
    parser.add_argument("--tga-grid", type=Path, help="Cropped TGA for the Tilt angle mask")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--language", choices=("es", "en", "pt"))
    parser.add_argument("--grid-only", action="store_true")
    parser.add_argument("--import-only", action="store_true")
    args = parser.parse_args()
    if args.run and not args.language:
        parser.error("--run requires --language")
    if args.prepare_grid and not args.rte_grid:
        parser.error("--prepare-grid requires --rte-grid")
    if args.clip_filter and not args.reference_grid:
        parser.error("--clip-filter requires --reference-grid")
    if args.tga_grid and (not args.clip_filter or not args.survey_csv):
        parser.error("--tga-grid requires --clip-filter and --survey-csv")
    profile = mkdtemp(prefix="altiplano-qgis-", dir=args.work)
    os.environ.update(QT_QPA_PLATFORM="offscreen", QGIS_CUSTOM_CONFIG_PATH=profile,
                      QGIS_AUTH_DB_DIR_PATH=profile)
    prefix = os.environ["QGIS_PREFIX_PATH"]
    sys.path.insert(0, str(Path(prefix) / "python/plugins"))
    if "ALT_QGIS_DEPS" in os.environ:
        sys.path.extend(os.environ["ALT_QGIS_DEPS"].split(os.pathsep))
    from qgis.PyQt.QtCore import QRect, QSettings, QTranslator
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import QTableWidgetItem
    from qgis.gui import QgsCoordinateOperationWidget
    from qgis.core import (
        QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
        QgsDatumTransform, QgsPointXY, QgsProject, Qgis,
    )

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, profile)
    QgsApplication.setPrefixPath(prefix, True)
    app = QgsApplication([], True, profile)
    app.initQgis()
    require(Qgis.QGIS_VERSION.startswith("3.44.12") and app.platformName() == "offscreen")
    if os.name == "nt":
        for font in ("arial.ttf", "arialbd.ttf"):
            require(QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font)) >= 0)
    app.setFont(QFont("Arial", 11))
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)
    from altiplano_geodesy import GRID_CRS, SOURCE_CRS, geographic, utm
    from altiplano_qgis_products import crop_derivative, prepare_derivatives, run_products
    from TerraWorkbench.ui.evidence_api import capture_widget
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore

    project = QgsProject.instance()
    crs = QgsCoordinateReferenceSystem(GRID_CRS)
    project.setCrs(crs)
    if args.prepare_grid or args.clip_filter:
        args.output.mkdir()
        if args.prepare_grid:
            prepare_derivatives(args.prepare_grid, args.rte_grid, args.output, args.survey_csv)
        else:
            crop_derivative(args.reference_grid, args.clip_filter, args.output,
                            args.survey_csv, args.tga_grid)
        app.exitQgis()
        return
    source = QgsCoordinateReferenceSystem(SOURCE_CRS)
    operation, = (
        info for info in QgsDatumTransform.operations(source, crs)
        if info.isAvailable and info.name == "PSAD56 to WGS 84 (2) + UTM zone 19S"
    )
    context = project.transformContext()
    require(context.addCoordinateOperation(source, crs, operation.proj, False))
    project.setTransformContext(context)
    transform = QgsCoordinateTransform(source, crs, project)
    require(transform.coordinateOperation() == operation.proj)
    require(not transform.allowFallbackTransforms())
    point = transform.transform(QgsPointXY(-69.34, -17.27))
    east, north = utm(*geographic(-69.34, -17.27))
    offset = max(abs(point.x() - east), abs(point.y() - north))
    require(offset < .001 and not transform.fallbackOperationOccurred())
    print(f"QGIS operation: {operation.name}; check: {offset:.9f} m", flush=True)
    metrics = json.loads((args.run / "metrics.json").read_text(encoding="utf-8"))
    assets = {}
    args.output.mkdir(exist_ok=True)
    translators = []

    def translate(language):
        for translator in translators:
            app.removeTranslator(translator)
        translators.clear()
        translator = QTranslator()
        locale = "pt_BR" if language == "pt" else language
        if translator.load(str(Path(prefix) / f"i18n/qgis_{locale}.qm")):
            app.installTranslator(translator)
            translators.append(translator)


    def record(path, language):
        assets[path.name] = {"asset": path.name, "language": language,
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    language = args.language
    set_language(language)
    translate(language)
    chooser = QgsCoordinateOperationWidget()
    chooser.setSourceCrs(source)
    chooser.setDestinationCrs(crs)
    chooser.setSelectedOperationUsingContext(project.transformContext())
    selected = chooser.selectedOperation()
    require(selected.isAvailable and selected.proj == operation.proj and not selected.allowFallback)
    operation_capture = args.output / f"altiplano-{language}-operation.png"
    capture_widget(chooser, operation_capture, width=1100, height=650)
    record(operation_capture, language)
    chooser.close()

    dialog = TextImportDialog(args.run / "0530-004.csv")
    dialog.crs.setCrs(source)
    dialog.create_map.setChecked(False)
    roles = {"LON": "longitude", "LAT": "latitude", "LINEID": "line",
             "DATE": "date", "MAG_TOTCOR": "magnetic"}
    for index in range(dialog.channels.rowCount()):
        name = dialog.channels.item(index, 0).text()
        role = dialog.channels.cellWidget(index, 2)
        role.setCurrentIndex(role.findData(roles.get(name, "")))
        unit = {"LON": "°", "LAT": "°", "ALT_BAROM": "m", "ALT_RADAR": "m",
                "MAG_TOTOBS": "nT", "MAG_TOTCOR": "nT"}.get(name, "")
        dialog.channels.setItem(index, 3, QTableWidgetItem(unit))
    dialog.refresh_preview()
    dialog.tabs.setCurrentIndex(1)
    path = args.output / f"altiplano-{language}-import.png"
    dialog.resize(1130, 960)
    dialog.show()
    app.processEvents()
    # Capture the import settings without including rows from the source.
    if path.exists() or not dialog.grab(QRect(0, 0, 1130, 805)).save(str(path), "PNG"):
        raise OSError(f"Cannot write the import capture: {path}")
    record(path, language)
    dialog.accept()
    require(dialog.options)
    store = SurveyStore(Path(profile) / "survey", create=True)
    database = store.import_file(args.run / "0530-004.csv", "0530-004", text_options=dialog.options,
                                 metadata=dialog.survey_metadata)
    dialog.close()
    if not isinstance(database, str):
        database = database["id"]
    if not args.import_only:
        run_products(args, store, database, record, translate, metrics)
    manifest = {
        "host": f"QGIS {Qgis.QGIS_VERSION}, Windows, offscreen isolated profile",
        "script": "scripts/capture_altiplano.py", "inputs": metrics["hashes"],
        "operation": {"name": operation.name, "pipeline": operation.proj,
                      "fallback_allowed": False, "test_max_error_m": offset},
        "captures": list(assets.values()),
    }
    (args.output / "altiplano-provenance.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    project.clear()
    del dialog, project
    app.processEvents()
    app.exitQgis()
    print(f"QGIS {Qgis.QGIS_VERSION}: {len(assets)} captures", flush=True)
    if os.name == "nt":
        # After explicit QGIS shutdown, Windows can fault in a native finalizer
        # in the offscreen session. All outputs are closed and hashed.
        os._exit(0)


if __name__ == "__main__":
    main()
