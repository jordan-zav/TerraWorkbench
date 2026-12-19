"""Export workflow diagrams and load verified grids as QGIS layers."""

from pathlib import Path
from uuid import uuid4

import numpy as np
from qgis.PyQt.QtCore import QByteArray, QIODevice, QSaveFile
from qgis.PyQt.QtGui import QImage, QPainter
from qgis.PyQt.QtSvg import QSvgRenderer
from qgis.PyQt.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton

from ..qgis_plugin.qgis_compat import qt_enum
from ..qgis_plugin.raster_io import RasterGrid, write_geotiff
from ..terraworkbench_core.operation_jobs import _cancel, load_core_job
from .i18n import text
from .survey_workspace_dialog import tr


def _render_png(svg):
    renderer = QSvgRenderer(QByteArray(svg))
    if not renderer.isValid():
        raise ValueError(text("Invalid SVG.", "SVG no válido.", "SVG inválido."))
    image = QImage(renderer.defaultSize(), qt_enum(QImage, "Format", "Format_ARGB32"))
    if image.isNull():
        raise ValueError(text("Image too large.", "Imagen demasiado grande.", "Imagem muito grande."))
    image.fill(0)
    painter = QPainter(image)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    return image


def save_diagram(parent, stem, render):
    """Choose a diagram format and save the shared SVG or its Qt-rendered PNG."""
    caption = text("Export diagram…", "Exportar diagrama…", "Exportar diagrama…")
    svg_filter, png_filter = "SVG (*.svg)", "PNG (*.png)"
    filename, selected = QFileDialog.getSaveFileName(
        parent, caption, stem, f"{svg_filter};;{png_filter}")
    if not filename:
        return
    suffix = ".png" if selected == png_filter else ".svg"
    path = Path(filename)
    if path.suffix.lower() in {".svg", ".png"}:
        suffix = path.suffix.lower()
    else:
        path = path.with_name(path.name + suffix)
        if path.exists():
            question = text("Replace the existing file?", "¿Reemplazar el archivo existente?",
                            "Substituir o arquivo existente?")
            yes, no = (qt_enum(QMessageBox, "StandardButton", item) for item in ("Yes", "No"))
            if QMessageBox.question(parent, caption, question, yes | no, no) != yes:
                return
    try:
        svg = render().encode("utf-8")
        output = QSaveFile(str(path))
        if not output.open(qt_enum(QIODevice, "OpenModeFlag", "WriteOnly")):
            raise OSError(output.errorString())
        try:
            if suffix == ".svg":
                if output.write(svg) != len(svg):
                    raise OSError(output.errorString())
            elif not _render_png(svg).save(output, "PNG"):
                raise OSError(path.name)
        except (OSError, ValueError):
            output.cancelWriting()
            raise
        if not output.commit():
            raise OSError(output.errorString())
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as error:
        message = text("Could not save the diagram.", "No se pudo guardar el diagrama.",
                       "Não foi possível salvar o diagrama.")
        QMessageBox.warning(parent, caption, f"{message}\n{error}")
def _array_at_path(value, path):
    for key in path:
        value = value[key]
    return value


def write_result_grid(folder, step_id, path, reference, name, cancel):
    _cancel(cancel)
    result = load_core_job(Path(folder) / step_id)["result"]
    array = _array_at_path(result, path)
    if not isinstance(array, np.ndarray) or array.shape != reference.shape or array.dtype.kind not in "biuf":
        raise ValueError(tr("The selected output no longer matches the raster grid.",
                            "La salida seleccionada ya no coincide con la grilla del ráster.",
                            "A saída selecionada já não corresponde à grade do raster."))
    _cancel(cancel)
    values = reference.storage_order(array)
    target = Path(folder) / f"{step_id}_{uuid4().hex[:8]}.tif"
    grid = RasterGrid(values, reference.transform, reference.projection, np.nan, {}, "")
    write_geotiff(str(target), values, grid, name, output_nodata=np.nan)
    _cancel(cancel)
    return str(target), name


class GridExport:
    def __init__(self, layout, load):
        row = QHBoxLayout()
        self.choices = QComboBox()
        self.choices.setAccessibleName(tr("Output grid", "Grilla de salida", "Grade de saída"))
        self.button = QPushButton(tr("Load as layer", "Cargar como capa", "Carregar como camada"))
        self.button.setAutoDefault(False)
        self.button.clicked.connect(load)
        row.addWidget(self.choices, 1)
        row.addWidget(self.button)
        layout.addLayout(row)
        self.reason = QLabel()
        self.reason.setWordWrap(True)
        layout.addWidget(self.reason)

    def refresh(self, step, labels, rasters, editable, operation):
        previous = self.choices.currentData()
        self.choices.clear()
        if step and step["status"] == "completed" and operation not in {"spectra.grid_psd"}:
            for item in step["arrays"]:
                label, path = labels.get(item["name"], (item["name"], None))
                if path is None or np.dtype(item["dtype"]).kind not in "biuf":
                    continue
                for ref in rasters:
                    if tuple(item["shape"]) == ref.shape and ref.projection:
                        name = f"{step['id']} · {label}"
                        caption = f"{label} · {ref.name} [{ref.band}]" if len(rasters) > 1 else label
                        self.choices.addItem(caption, (path, ref, name))
        index = self.choices.findData(previous) if previous else -1
        if index >= 0:
            self.choices.setCurrentIndex(index)
        enabled = self.choices.count() > 0 and editable
        self.choices.setEnabled(enabled)
        self.button.setEnabled(enabled)
        reason = ""
        if not editable:
            reason = tr("Wait for the current task to finish.", "Espera a que termine la tarea actual.",
                        "Aguarde a conclusão da tarefa atual.")
        elif not step or step["status"] != "completed":
            reason = tr("Select a completed step.", "Selecciona un paso completado.", "Selecione uma etapa concluída.")
        elif not rasters:
            reason = tr("This step has no linked raster input.", "Este paso no tiene una entrada ráster vinculada.",
                        "Esta etapa não tem entrada raster vinculada.")
        elif not enabled:
            reason = tr(
                "No spatial output matches a linked raster's shape and valid CRS.",
                "Ninguna salida espacial coincide con la forma de un ráster vinculado con CRS válido.",
                "Nenhuma saída espacial corresponde à forma de um raster vinculado com SRC válido.",
            )
        self.reason.setText(reason)
        self.reason.setVisible(bool(reason))
        self.button.setToolTip(reason)
