"""Run interchange exports from the native scene controls."""

from pathlib import Path

from qgis.core import QgsApplication, QgsTask
from qgis.PyQt import sip
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QFileDialog, QLabel, QPushButton

from ..terraworkbench_core.scene_export import export_blocks, export_isosurfaces
from .host_errors import host_error
from .i18n import text, translate


def add_exports(form, controls):
    status = QLabel()
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    labels = {
        "csv": text("Export blocks (CSV)", "Exportar bloques (CSV)", "Exportar blocos (CSV)"),
        "obj": text("Export isosurfaces (OBJ)", "Exportar isosuperficies (OBJ)", "Exportar isosuperfícies (OBJ)"),
    }

    def start(extension):
        record = controls.record
        surfaces = record.get("export_surfaces", ())
        if extension == "obj" and not surfaces:
            status.setText(text("Build isosurfaces before exporting OBJ.",
                                "La exportación OBJ requiere generar las isosuperficies.",
                                "Gere isosuperfícies antes de exportar OBJ."))
            return
        filename, _ = QFileDialog.getSaveFileName(controls, labels[extension], "", f"{extension.upper()} (*.{extension})")
        if not filename:
            return
        path = Path(filename)
        if path.suffix.casefold() != f".{extension}":
            path = path.with_name(path.name + f".{extension}")
        model, key, ve = controls.model, record["property"], record["exaggeration"]

        def work(task):
            options = dict(scene_exaggeration=ve, cancel=task.isCanceled)
            if extension == "obj":
                return export_isosurfaces(path, model, key, surfaces, **options)
            return export_blocks(path, model, key, **options)

        def finished(error, result=None):
            if sip.isdeleted(status):
                return
            if task.isCanceled():
                status.setText(translate("Cancelled"))
            elif isinstance(error, FileExistsError):
                status.setText(text("The export or its JSON sidecar already exists.",
                                    "Ya existe el archivo de exportación o su JSON adjunto.",
                                    "A exportação ou o arquivo JSON associado já existe."))
            elif error:
                status.setText(host_error(error))
            else:
                status.setText(str(result))

        task = QgsTask.fromFunction(labels[extension], work, on_finished=finished)
        QgsApplication.taskManager().addTask(task)

    for extension, label in labels.items():
        button = QPushButton(label)
        button.clicked.connect(lambda checked=False, kind=extension: start(kind))
        form.addRow(button)
    form.addRow(status)
