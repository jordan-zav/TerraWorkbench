"""Compatibility values shared by supported QGIS releases."""

from qgis.PyQt.QtCore import QMetaType, QVariant
from qgis.PyQt import QtGui, QtWidgets

from qgis.core import (
    Qgis,
    QgsMapLayer,
    QgsProcessingParameterDefinition,
    QgsProcessingParameterNumber,
)


QAction = getattr(QtGui, "QAction", None) or QtWidgets.QAction


def qt_enum(container, scoped_name, member_name):
    """Return a Qt5 unscoped or Qt6 scoped enum member."""
    scoped_enum = getattr(container, scoped_name, None)
    if scoped_enum is not None:
        return getattr(scoped_enum, member_name)
    return getattr(container, member_name)


def event_point(event):
    """Read integer widget coordinates from either Qt mouse event API."""
    return event.position().toPoint() if hasattr(event, "position") else event.pos()


def flags_without(flags, flag):
    """SIP can return an int for QFlags operations in PyQt6."""
    updated = flags & ~flag
    return updated if isinstance(updated, type(flags)) else type(flags)(updated)


def make_layer_nonremovable(layer):
    layer.setFlags(flags_without(layer.flags(), QgsMapLayer.LayerFlag.Removable))


def dispose_with_workers(widget):
    """Cancel owned jobs and defer deletion; never kill threads or other apps."""
    from qgis.PyQt.QtCore import QThread
    from qgis.PyQt.QtWidgets import QDialog

    if getattr(widget, "_tw_disposing", False):
        return
    widget._tw_disposing = True
    widget.hide()
    for dialog in reversed(widget.findChildren(QDialog)):
        dialog.close()
    workers = [worker for worker in widget.findChildren(QThread) if worker.isRunning()]
    widget._tw_dispose_pending = len(workers)

    def finished():
        widget._tw_dispose_pending -= 1
        if not widget._tw_dispose_pending:
            widget.close()
            widget.deleteLater()

    for worker in workers:
        worker.finished.connect(finished)
        worker.requestInterruption()
    if not workers:
        widget.close()
        widget.deleteLater()


def processing_parameter_is_optional(parameter):
    """Return whether a Processing parameter has the optional flag."""
    scoped_enum = getattr(Qgis, "ProcessingParameterFlag", None)
    if scoped_enum is not None:
        optional_flag = scoped_enum.Optional
    else:
        optional_flag = QgsProcessingParameterDefinition.Flag.FlagOptional
    return bool(parameter.flags() & optional_flag)


def _processing_number_type(name):
    scoped_enum = getattr(Qgis, "ProcessingNumberParameterType", None)
    if scoped_enum is not None:
        return getattr(scoped_enum, name)
    return getattr(QgsProcessingParameterNumber, name)


PROCESSING_NUMBER_DOUBLE = _processing_number_type("Double")
PROCESSING_NUMBER_INTEGER = _processing_number_type("Integer")


def _field_type(name):
    """Return the non-deprecated field type supported by this QGIS version."""
    if Qgis.QGIS_VERSION_INT >= 33800:
        scoped_enum = getattr(QMetaType, "Type", QMetaType)
        return getattr(scoped_enum, name)
    legacy_names = {
        "QString": "String",
        "Double": "Double",
        "Int": "Int",
        "Bool": "Bool",
    }
    return getattr(QVariant, legacy_names[name])


FIELD_TYPE_STRING = _field_type("QString")
FIELD_TYPE_DOUBLE = _field_type("Double")
FIELD_TYPE_INTEGER = _field_type("Int")
FIELD_TYPE_BOOL = _field_type("Bool")


def processing_dialog_class():
    """Select the Processing runner exposed by the QGIS host."""
    from qgis import gui

    if hasattr(gui, "QgsProcessingAlgorithmWidget"):
        from processing.gui.algorithm_widget import AlgorithmWidget
        from qgis.PyQt.QtWidgets import QMainWindow

        class ProcessingDialog(AlgorithmWidget):
            def __init__(self, algorithm, parent=None):
                window = parent.window() if parent is not None else None
                super().__init__(algorithm, parent=window if isinstance(window, QMainWindow) else None)

        return ProcessingDialog

    from processing.gui.AlgorithmDialog import AlgorithmDialog

    return AlgorithmDialog
