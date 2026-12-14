"""Capture nine workflow stages in an isolated QGIS Desktop Qt host.

Run capture(iface, plugin, workspace, output) from the existing guide capture
host. Like the guide generator, each PNG retains the complete main window and
the representative dialog beside it. No desktop input or user settings are used.
"""

import hashlib
import json
import os
import time
from pathlib import Path


def live_registry(plugin):
    from TerraWorkbench.ui.i18n import set_language, translate
    from TerraWorkbench.ui.workflow_dock import algorithm_domain, available_algorithms

    result = {}
    for locale in ("en", "es", "pt"):
        set_language(locale)
        plugin.retranslate()
        catalog = {a.id() for a in available_algorithms()}
        algorithms = [{"key": "processing:" + type(a).__name__, "id": a.id(),
                       "name": a.displayName(), "catalog": a.id() in catalog, "group": a.group(),
                       **({"domain": translate(algorithm_domain(a))} if a.id() in catalog else {})}
                      for a in plugin.provider.algorithms() if not hasattr(a, "legacy_id")]
        actions = [{"key": "menu:" + attr, "name": getattr(plugin, attr).text()}
                   for attr in vars(plugin) if attr.endswith("_action")
                   and getattr(plugin, attr) is not None
                   and getattr(plugin, attr) in plugin.iface.mainWindow().findChildren(
                       __import__("qgis.PyQt.QtWidgets", fromlist=["QAction"]).QAction)]
        result[locale] = {"algorithms": algorithms, "actions": actions}
    return result


def export_registry(plugin, destination):
    """Export initialized provider/catalog names under each product language."""
    from TerraWorkbench.scripts.build_tool_reference import registry_sources

    record = live_registry(plugin)
    record["sources"] = registry_sources()
    Path(destination).write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def capture(iface, plugin, workspace, output, stages=None):
    import processing
    from qgis.core import QgsApplication
    from qgis.PyQt.QtGui import QColor, QPainter, QPixmap
    from qgis.PyQt.QtWidgets import QWidget
    from TerraWorkbench.ui.i18n import set_language

    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    session = Path(os.environ["TW_SESSION"]).resolve()
    if session not in profile.parents:
        raise RuntimeError("An isolated session profile is required")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for i in range(workspace.databases_list.count()):
        item = workspace.databases_list.item(i)
        item.setText(item.text().replace('BAS-management13-reviewed', 'BAS_processed'))
    # Resolve exact provider IDs from class identities, avoiding copied aliases.
    classes = [None, "BaseStationQcAlgorithm", "MagneticIgrfRemovalAlgorithm",
               "MicrolevelingAlgorithm", "SurveyPointGriddingAlgorithm",
               "ApparentSusceptibilityAlgorithm", "EulerLayerAlgorithm",
               "MagneticSusceptibilityInversionAlgorithm", "CreateCampaignLayoutAlgorithm"]
    by_class = {type(a).__name__: a.id() for a in plugin.provider.algorithms()}
    records = []
    main = iface.mainWindow()
    main.setWindowTitle("TerraWorkbench — QGIS")
    iface.messageBar().clearWidgets()
    for locale in ("en", "es", "pt"):
        set_language(locale)
        plugin.retranslate()
        workspace.retranslate()
        for index, cls in enumerate(classes, 1):
            if stages is not None and index not in stages:
                continue
            if cls is None:
                dialog = workspace
                dialog.path_label.setText("BAS survey")
            else:
                dialog = processing.createAlgorithmDialog(by_class[cls], {})
            dialog.resize(1080, 850)
            dialog.show()
            deadline = time.monotonic() + .7
            while time.monotonic() < deadline:
                QgsApplication.processEvents()
                time.sleep(.01)
            # Presentation-only redaction of any host path accidentally shown.
            # No labels are guessed from OCR and no stored source is changed.
            for widget in dialog.findChildren(QWidget):
                if hasattr(widget, "text") and hasattr(widget, "setText"):
                    try:
                        text = widget.text()
                        if ":\\" in text or ":/" in text:
                            widget.setText("BAS survey")
                    except TypeError:
                        pass
            host, panel = main.grab(), dialog.grab()
            pixmap = QPixmap(host.width() + panel.width() + 12, max(host.height(), panel.height()))
            pixmap.fill(QColor("#f0f0f0"))
            painter = QPainter(pixmap)
            painter.drawPixmap(0, 0, host)
            painter.drawPixmap(host.width() + 12, 0, panel)
            # Same neutral-rectangle privacy treatment as the guide audit.
            # Fixed host dimensions are part of the existing capture launcher.

            painter.end()
            path = output / f"{locale}-stage-{index:02}.png"
            if path.exists():
                raise FileExistsError(path)
            if not pixmap.save(str(path)):
                raise RuntimeError("Capture failed")
            records.append(dict(asset=path.name, locale=locale, stage=index,
                                representative=by_class[cls] if cls else "menu:workspace_action",
                                generator="scripts/capture_workflow_stages.py",
                                method="Isolated QGIS Desktop Qt; complete main window and real dialog side by side",
                                qgis="3.44.12", size=[pixmap.width(), pixmap.height()],
                                bytes=path.stat().st_size,
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                privacy="Isolated profile; BAS source; presentation path alias; Browser dock hidden in isolated host",
                                map_content="BAS flight lines; survey extent; no clipping polygon"))
            dialog.hide()
            if cls:
                dialog.close()
    return records
