"""Persist evaluated 2D vector heights for QGIS 3D renderers that need geometry Z."""

from math import isfinite
from uuid import uuid4

from qgis.core import (
    QgsExpression, QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureSink, QgsProject,
    QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes,
)

SOURCE_ID = "TerraWorkbench/elevationSource"


def export_vector_z(layer, formula, offset, destination):
    project = QgsProject.instance()
    path = destination / f"layer-z-{uuid4().hex}.gpkg"
    context = QgsExpressionContext()
    context.appendScopes(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    expression = QgsExpression(formula)
    if not expression.prepare(context):
        raise ValueError(expression.evalErrorString())
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    writer = QgsVectorFileWriter.create(str(path), layer.fields(), QgsWkbTypes.addZ(layer.wkbType()),
                                        layer.crs(), project.transformContext(), options)
    if writer.hasError() != QgsVectorFileWriter.WriterError.NoError:
        raise ValueError(writer.errorMessage())
    for feature in layer.getFeatures():
        if not feature.hasGeometry():
            continue
        context.setFeature(feature)
        value = expression.evaluate(context)
        if expression.hasEvalError():
            raise ValueError(expression.evalErrorString())
        try:
            z = float(value)
        except (TypeError, ValueError):
            z = offset
        geometry = feature.geometry()
        geometry.get().addZValue(z if isfinite(z) else offset)
        feature.setGeometry(geometry)
        if not writer.addFeature(feature, QgsFeatureSink.Flag.FastInsert):
            raise ValueError(writer.lastError())
    del writer
    return path


def publish_vector_z(layer, path, title):
    project = QgsProject.instance()
    derived = next((item for item in project.mapLayers().values()
                    if item.customProperty(SOURCE_ID) == layer.id()), None)
    if derived is None:
        derived = QgsVectorLayer(str(path), title, "ogr")
        if not derived.isValid():
            raise ValueError(str(path))
        derived.setCustomProperty(SOURCE_ID, layer.id())
        project.addMapLayer(derived)
        project.layerTreeRoot().findLayer(derived.id()).setItemVisibilityChecked(False)
    else:
        derived.setDataSource(str(path), title, "ogr")
    if layer.renderer() is not None:
        derived.setRenderer(layer.renderer().clone())
    if layer.labeling() is not None:
        derived.setLabeling(layer.labeling().clone())
        derived.setLabelsEnabled(layer.labelsEnabled())
    return derived
