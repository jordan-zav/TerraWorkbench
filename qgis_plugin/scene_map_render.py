"""Render a project layer in the scene CRS using its current QGIS style."""

from uuid import uuid4

from qgis.core import QgsMapRendererParallelJob, QgsMapSettings, QgsProject
from qgis.PyQt.QtCore import QEventLoop, QSize, Qt
from qgis.PyQt.QtGui import QColor


def render_map_layer(layer, extent, crs, resolution, destination, *, progress=None):
    width, height = extent.width(), extent.height()
    settings = QgsMapSettings()
    settings.setLayers([layer])
    settings.setDestinationCrs(crs)
    settings.setTransformContext(QgsProject.instance().transformContext())
    settings.setBackgroundColor(QColor(0, 0, 0, 0))
    render_side = max(512, resolution)
    settings.setOutputSize(QSize(max(2, round(render_side * width / max(width, height))),
                                 max(2, round(render_side * height / max(width, height)))))
    settings.setExtent(extent)
    job = QgsMapRendererParallelJob(settings)
    loop = QEventLoop()
    job.finished.connect(loop.quit)
    if progress is not None:
        progress.canceled.connect(job.cancelWithoutBlocking)
    job.start()
    if job.isActive():
        loop.exec()
    if progress is not None and progress.wasCanceled():
        return None
    if errors := job.errors():
        raise ValueError("; ".join(error.message for error in errors))
    image = job.renderedImage()
    if render_side != resolution:
        image = image.scaled(resolution, resolution, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    path = destination / f"project-map-{uuid4().hex}.png"
    if not image.save(str(path)):
        raise OSError(str(path))
    return path
