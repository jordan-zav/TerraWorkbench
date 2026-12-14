"""Export scene samples, flight stations and active model cells."""

from pathlib import Path

from qgis.core import QgsApplication, QgsProject, QgsTask
from qgis.PyQt import sip
from qgis.PyQt.QtWidgets import QFileDialog

from ..qgis_plugin.scene_point_export import export_scene_points, pdal_executable, point_sources
from .host_errors import host_error
from .i18n import text


def point_export_title():
    return text("Export points (LAS/LAZ)…", "Exportar puntos (LAS/LAZ)…", "Exportar pontos (LAS/LAZ)…")


def start_point_export(scene):
    if getattr(scene, "_point_export_task", None) is not None:
        return
    pdal = pdal_executable()
    if not pdal:
        scene.status.setText(text("PDAL is required to export a point cloud.",
                                  "Se requiere PDAL para exportar una nube de puntos.",
                                  "O PDAL é necessário para exportar uma nuvem de pontos."))
        return
    sources, models = point_sources(scene)
    if not (sources or models):
        scene.status.setText(text("Show samples, flight stations or a model to export points.",
                                  "Muestre muestras, estaciones de vuelo o un modelo para exportar puntos.",
                                  "Mostre amostras, estações de voo ou um modelo para exportar pontos."))
        return
    las = text("LAS point cloud (*.las)", "Nube de puntos LAS (*.las)", "Nuvem de pontos LAS (*.las)")
    laz = text("Compressed point cloud (*.laz)", "Nube de puntos comprimida (*.laz)",
               "Nuvem de pontos compactada (*.laz)")
    filename, selected = QFileDialog.getSaveFileName(scene, point_export_title(), "scene.las", f"{las};;{laz}")
    if not filename:
        return
    path = Path(filename)
    if path.suffix.lower() not in {".las", ".laz"}:
        path = path.with_suffix(".laz" if selected == laz else ".las")
        if path.exists():
            scene.status.setText(text("Select the full file name to replace the existing file.",
                                      "Seleccione el nombre completo para sustituir el archivo existente.",
                                      "Selecione o nome completo para substituir o arquivo existente."))
            return
    crs = scene.canvas.mapSettings().crs().toWkt()

    def run(task):
        return export_scene_points(path, crs, sources, models, pdal, cancel=task.isCanceled)

    def finished(error, result=None):
        project.aboutToBeCleared.disconnect(task.cancel)
        if sip.isdeleted(scene):
            return
        scene._point_export_task = None
        if result:
            target, count = result
            scene.status.setText(text("{0} points exported · {1}", "{0} puntos exportados · {1}",
                                      "{0} pontos exportados · {1}").format(count, target.name))
        elif task.isCanceled():
            scene.status.setText(text("Export cancelled.", "Exportación cancelada.", "Exportação cancelada."))
        elif error:
            scene.status.setText(host_error(error))

    task = QgsTask.fromFunction(point_export_title(), run, on_finished=finished)
    project = QgsProject.instance()
    project.aboutToBeCleared.connect(task.cancel)
    scene._point_export_task = task
    QgsApplication.taskManager().addTask(task)
