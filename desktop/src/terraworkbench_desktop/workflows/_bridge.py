"""Qt task, workspace and raster adapters for the isolated desktop workflows."""

import json
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox, QDialog, QTableWidgetItem,
)

from terraworkbench_core import provenance
from ..resources import repository_file as repository_file
from ._locale import register, text

try:
    from .. import contracts
except ImportError:
    contracts = None

try:
    from ..engine import core_bridge
except ImportError:
    core_bridge = None

try:
    from ..engine import raster_io
except ImportError:
    raster_io = None

try:
    from ..engine import workers
except ImportError:
    workers = None

try:
    from ..engine import i18n, theme
except ImportError:
    i18n = theme = None

try:
    from ..views import import_dialogs, layer_panel, map_canvas, profile_dock, workspace_panel
except ImportError:
    import_dialogs = layer_panel = map_canvas = profile_dock = workspace_panel = None

LANGUAGES = ("en", "es", "pt")


def survey_bridge(store):
    return core_bridge.CoreBridge(store) if core_bridge else None


def translated(language, *labels):
    register(labels)
    return labels[LANGUAGES.index(language)]


def choices(form, label, entries, selected=None, *, captions=True):
    combo = QComboBox()
    combo.setProperty('workflowCaptions', captions)
    for key, caption in entries:
        combo.addItem(caption, key)
    index = combo.findData(selected)
    if index >= 0:
        combo.setCurrentIndex(index)
    form.addRow(label, combo)
    return combo


def fill_table(table, columns, rows):
    table.setColumnCount(len(columns))
    table.setHorizontalHeaderLabels([text(column) for column in columns])
    table.setRowCount(len(rows))
    for index, row in enumerate(rows):
        for col, value in enumerate(row):
            label = f"{value:.6g}" if isinstance(value, float) else str(value)
            table.setItem(index, col, QTableWidgetItem(label))


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                          encoding="utf-8")


def raster_history(path):
    import rasterio

    with rasterio.open(path) as dataset:
        tags = dataset.tags(ns=provenance.DOMAIN)
    if tags.get("TW_PROVENANCE"):
        return provenance.decode(tags["TW_PROVENANCE"], tags.get("TW_PROVENANCE_ENCODING"))
    return provenance.read_raster_history(path) or provenance.external(path)


class _Job(QObject):
    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(str)
    done = Signal()

    def __init__(self, fn, cancel):
        super().__init__()
        self.fn = fn
        self.cancel = cancel

    @Slot()
    def run(self):
        try:
            result = self.fn(self.cancel.is_set, self.progress.emit)
        except Exception as error:
            self.failed.emit(f"{type(error).__name__}: {error}")
        else:
            self.completed.emit(result)
        finally:
            self.done.emit()


class WorkTask(QObject):
    """Run one operation with queued progress and completion on the GUI thread."""

    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, parent, *, use_pool=False):
        super().__init__(parent)
        window = parent.window() if hasattr(parent, "window") else parent
        # PROJ has thread-local native state. Give numerical tasks a fresh thread.
        self.manager = (getattr(window, "tasks", None) or workers.TaskManager(self)) if workers and use_pool else None
        self.task_id = None
        if self.manager:
            self.manager.result.connect(self._managed_result)
            self.manager.error.connect(self._managed_error)
            self.manager.cancelled.connect(self._managed_cancelled)
            self.manager.finished.connect(self._managed_finished)
        self.thread = None
        self.worker = None
        self.cancel_event = Event()

    @property
    def busy(self):
        return self.thread is not None or self.task_id is not None

    def start(self, fn):
        if self.busy:
            raise RuntimeError("A task is already running.")
        if self.manager:
            def work(canceled):
                return fn(canceled, self.progress.emit)

            self.task_id = self.manager.submit(work)
            self.busy_changed.emit(True)
            return
        self.cancel_event.clear()
        self.thread = QThread(self)
        self.worker = _Job(fn, self.cancel_event)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.completed.connect(self.completed)
        self.worker.failed.connect(self.failed)
        self.worker.progress.connect(self.progress)
        self.worker.done.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._finished)
        self.busy_changed.emit(True)
        self.thread.start()

    def cancel(self):
        if self.manager and self.task_id is not None:
            self.manager.cancel(self.task_id)
        else:
            self.cancel_event.set()

    @Slot(str, object)
    def _managed_result(self, task_id, value):
        if task_id == self.task_id:
            self.completed.emit(value)

    @Slot(str, str)
    def _managed_error(self, task_id, message):
        if task_id == self.task_id:
            self.failed.emit(message)

    @Slot(str)
    def _managed_cancelled(self, task_id):
        if task_id == self.task_id:
            self.failed.emit("Canceled")

    @Slot(str)
    def _managed_finished(self, task_id):
        if task_id == self.task_id:
            self.task_id = None
            self.busy_changed.emit(False)

    @Slot()
    def _finished(self):
        self.thread.wait()
        self.thread.deleteLater()
        self.thread = self.worker = None
        self.busy_changed.emit(False)


class TaskDialog(QDialog):
    def reject(self):
        if self.task.busy:
            self.task.cancel()
        else:
            super().reject()

    def closeEvent(self, event):
        if self.task.busy:
            self.task.cancel()
            event.ignore()
        else:
            super().closeEvent(event)
