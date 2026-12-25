"""Request, cache and publish an orthometric DEM for the area of a scene."""

from math import ceil
from pathlib import Path

from qgis.core import (
    Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsRasterLayer,
    QgsRectangle, QgsTask,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QProgressDialog

from ..qgis_plugin.data_import import import_working_directory
from ..qgis_plugin.scene_dem import ATTRIBUTION, DemUnavailable, fetch_dem
from ..qgis_plugin.scene_drop_import import build_asset
from ..terraworkbench_core.scene_drop_detect import Detection
from .host_errors import host_error
from .i18n import text
from .terrain_quality import terrain_quality_note


def dem_title():
    return text("Get DEM for the area…", "Obtener DEM del área…", "Obter MDE da área…")


class DemAreaDialog(QDialog):
    def __init__(self, parent, crs, extent, vertical, margin=0.):
        super().__init__(parent)
        self.setWindowTitle(dem_title())
        form = QFormLayout(self)
        self.crs, self.extent = crs, QgsRectangle(extent)
        self.extent.grow(max(margin, 60., .05 * max(extent.width(), extent.height())))
        form.addRow(text("Source", "Fuente", "Fonte"), QLabel("Copernicus GLO-30 · AWS Open Data"))
        area = self.extent.width() * self.extent.height() / 1e6
        form.addRow(text("Area with margin", "Área con margen", "Área com margem"),
                    QLabel(f"{area:,.2f} km² · {crs.authid() or crs.description()}"))
        self.add_note(form, ", ".join(f"{bound:.1f}" for bound in _bounds(self.extent)))
        pixels = max(2, ceil(self.extent.width()/30.)) * max(2, ceil(self.extent.height()/30.))
        self.add_note(form, text(
            "The crop contains about {cells:,} cells. Transfer size depends on the compressed tile windows.",
            "El recorte contiene unas {cells:,} celdas. El tamaño de descarga depende de las ventanas comprimidas de las teselas.",
            "O recorte contém cerca de {cells:,} células. O tamanho da transferência depende das janelas comprimidas das células.",
        ).format(cells=pixels))
        self.add_note(form, text(
            "Only the area bounds are sent. Lines, survey values and names stay local.",
            "Solo se envía la extensión del área. Las líneas, los valores y los nombres permanecen en el equipo.",
            "Apenas os limites da área são enviados. Linhas, valores e nomes permanecem no computador.",
        ))
        self.add_note(form, terrain_quality_note())
        self.add_note(form, text(
            "Orthometric heights refer to the EGM2008 geoid, close to mean sea level. GPS ellipsoidal heights use a different reference.",
            "Las alturas ortométricas se refieren al geoide EGM2008, cercano al nivel medio del mar. Las alturas elipsoidales de GPS usan otra referencia.",
            "As alturas ortométricas referem-se ao geoide EGM2008, próximo do nível médio do mar. As alturas elipsoidais de GPS usam outra referência.",
        ))
        if "ellipsoidal" in vertical:
            self.add_note(form, text("The scene uses ellipsoidal heights. Align the vertical datums before comparing elevations.",
                                     "La escena usa alturas elipsoidales. Unifica los datums verticales antes de comparar cotas.",
                                     "A cena usa alturas elipsoidais. Alinhe os referenciais verticais antes de comparar cotas."))
        self.add_note(form, ATTRIBUTION)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Download DEM", "Descargar DEM", "Baixar MDE"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        form.addRow(self.buttons)
        self.resize(520, self.sizeHint().height())

    @staticmethod
    def add_note(form, value):
        label = QLabel(value)
        label.setWordWrap(True)
        form.addRow(label)


def obtain_dem(parent, scene, crs=None, extent=None, *, finished=None, margin=0.):
    from .integrated_scene import IntegratedScene

    iface = scene.iface if scene is not None else parent.iface
    owner = scene.frame_owner if scene is not None and scene.entries else None
    project = QgsProject.instance()
    if crs is None:
        crs = scene.canvas.mapSettings().crs() if owner else iface.mapCanvas().mapSettings().destinationCrs()
    if extent is None:
        if owner:
            low, high = scene.bounds()
            extent = QgsRectangle(*low[:2], *high[:2])
        else:
            extent = iface.mapCanvas().extent()
    crs = crs.horizontalCrs() if hasattr(crs, "horizontalCrs") else crs
    if not crs.isValid() or crs.isGeographic() or crs.mapUnits() != Qgis.DistanceUnit.Meters:
        iface.messageBar().pushWarning("TerraWorkbench", text("Choose a projected scene CRS in metres.",
                                       "Elige un CRS proyectado en metros.", "Escolha um SRC projetado em metros."))
        return
    if scene is not None and scene.import_task is not None:
        scene.render_error(text("An import is already running.", "Ya hay una importación en curso.",
                                "Já existe uma importação em andamento."))
        return
    vertical = getattr(owner, "asset", {}).get("vertical") or getattr(getattr(owner, "model", None), "metadata", {}).get(
        "vertical_reference", "unknown") or "unknown"
    dialog = DemAreaDialog(parent, crs, extent, vertical, margin)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    area = dialog.extent
    dialog.deleteLater()
    if not accepted:
        return
    try:
        transform = QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem("EPSG:4326"), project)
        geo = transform.transformBoundingBox(area, handle180Crossover=True)
    except (ValueError, RuntimeError) as error:
        iface.messageBar().pushWarning("TerraWorkbench", host_error(error))
        return
    bounds = _bounds(area)
    geographic = _bounds(geo)
    work = import_working_directory(project) or Path(QgsApplication.qgisSettingsDirPath()) / "cache"
    cache = work / "terraworkbench-scene" / "dem"
    options = dict(kind="raster", crs=crs.toWkt(), scene_crs=crs.toWkt(), vertical="orthometric",
                   pivot=owner.record["pivot"] if owner else 0., ve=owner.record["exaggeration"] if owner else 1.)
    caption = text("Getting Copernicus GLO-30 DEM…", "Obteniendo DEM Copernicus GLO-30…",
                   "Obtendo MDE Copernicus GLO-30…")
    progress = QProgressDialog(caption, text("Cancel", "Cancelar", "Cancelar"), 0, 100, parent)
    progress.setWindowModality(Qt.WindowModality.WindowModal)
    progress.setAutoClose(False)
    progress.setAutoReset(False)

    def run(task):
        path = fetch_dem(bounds, options["crs"], geographic, cache, cancel=task.isCanceled,
                         progress=lambda value: task.setProgress(value * .85))
        metadata = {"vertical_datum": "EGM2008", "attribution": ATTRIBUTION, "title": "Copernicus GLO-30 · EGM2008"}
        detection = Detection("raster", (path,), metadata=metadata)
        packed = build_asset(detection, options, cache, cancel=task.isCanceled)
        task.setProgress(100)
        return packed

    def publish(error, packed=None):
        project.aboutToBeCleared.disconnect(task.cancel)
        progress.close()
        progress.deleteLater()
        if scene is not None and scene.alive:
            scene.import_task = None
        if task.isCanceled() or scene is not None and (not scene.alive or scene.closing):
            return
        if error is not None:
            message = text("The public DEM tiles are unavailable. Check the internet connection and GLO-30 coverage.",
                           "No se pudo acceder a las teselas públicas. Comprueba la conexión y la cobertura GLO-30.",
                           "As células públicas estão indisponíveis. Verifique a conexão e a cobertura GLO-30.")
            iface.messageBar().pushWarning("TerraWorkbench", message if isinstance(error, DemUnavailable) else host_error(error))
            return
        try:
            dem = QgsRasterLayer(packed["source"], "Copernicus GLO-30 · EGM2008")
            dem.setCustomProperty("TerraWorkbench/verticalReference", "orthometric")
            dem.setCustomProperty("TerraWorkbench/verticalDatum", "EGM2008")
            dem.setCustomProperty("TerraWorkbench/elevationModelType", "DSM")
            metadata = dem.metadata()
            metadata.setRights([ATTRIBUTION])
            dem.setMetadata(metadata)
            project.addMapLayer(dem)
            project.layerTreeRoot().findLayer(dem.id()).setItemVisibilityChecked(False)
            updated = IntegratedScene.add_asset(iface, packed)
            if finished is not None:
                finished(updated)
        except (OSError, ValueError, RuntimeError) as failure:
            iface.messageBar().pushWarning("TerraWorkbench", host_error(failure))

    task = QgsTask.fromFunction(caption, run, on_finished=publish)
    task.progressChanged.connect(lambda value: progress.setValue(round(value)))
    progress.canceled.connect(task.cancel)
    project.aboutToBeCleared.connect(task.cancel)
    if scene is not None:
        scene.import_task = task
    progress.show()
    QgsApplication.taskManager().addTask(task)


def _bounds(extent):
    return extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum()
