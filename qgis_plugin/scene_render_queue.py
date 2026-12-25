"""Serialize changes to the integrated Qt3D scene on the QGIS GUI thread."""

from collections import OrderedDict
from functools import wraps

from qgis.core import Qgis, QgsMessageLog
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QObject, QTimer


MAX_TRIANGLES = 60_000
MAX_LAYERS = 32
SAFE_TRIANGLES = 12_000
SAFE_LAYERS = 12


def scene_edit(method):
    """Queue a control edit when it has an active integrated render queue."""
    @wraps(method)
    def dispatch(owner, *args, **kwargs):
        scene = getattr(owner, "scene", None)
        if scene is None and hasattr(owner, "controls"):
            scene = owner.controls.scene
        queue = getattr(scene, "render_queue", None)
        if queue is not None and scene.defer((method.__name__, id(owner)), lambda: method(owner, *args, **kwargs)):
            return None
        return method(owner, *args, **kwargs)
    return dispatch


class SceneRenderQueue(QObject):
    def __init__(self, canvas, report, before, parent):
        super().__init__(parent)
        self.canvas, self.report, self.before = canvas, report, before
        self.pending = OrderedDict()
        self.applying = False
        self.closed = False
        self.idle_checks = 0
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.advance)
        canvas.destroyed.connect(self.stop)

    def submit(self, key, operation):
        if self.closed:
            return
        self.pending[key] = operation
        self.idle_checks = 0
        if not self.timer.isActive():
            self.timer.start()

    def pending_jobs(self):
        if self.canvas is None or sip.isdeleted(self.canvas):
            return 0
        scene = self.canvas.scene()
        return scene.totalPendingJobsCount() if scene is not None else 0

    def advance(self):
        if self.applying:
            return
        if not self.pending:
            self.timer.stop()
            return
        self.idle_checks = 0 if self.pending_jobs() else self.idle_checks + 1
        if self.idle_checks < 2:
            return
        self.idle_checks = 0
        key, operation = self.pending.popitem(last=False)
        self.applying = True
        try:
            self.before(key)
            operation()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as error:
            QgsMessageLog.logMessage(f"{key}: {error}", "TerraWorkbench 3D", Qgis.MessageLevel.Warning)
            self.report(str(error))
        finally:
            self.applying = False

    def stop(self):
        self.closed = True
        self.timer.stop()
        self.pending.clear()
        self.canvas = self.report = self.before = None
