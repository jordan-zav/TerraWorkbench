"""Background functions with cooperative cancellation and queued Qt delivery."""

from collections.abc import Callable
from inspect import Parameter, signature
from threading import Event
from typing import Any
from uuid import uuid4

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot


class CancelToken:
    def __init__(self) -> None:
        self._event = Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def is_cancelled(self) -> bool:
        return self.cancelled

    def __call__(self) -> bool:
        """Match the cancellation callback accepted by Core jobs."""
        return self.cancelled

    def check(self) -> None:
        if self.cancelled:
            raise InterruptedError("Task canceled")


class WorkerSignals(QObject):
    progress = Signal(int)
    result = Signal(object)
    error = Signal(str)
    cancelled = Signal()
    finished = Signal()


class FunctionWorker(QRunnable):
    """Inject cancellation and progress callbacks into declared parameters."""

    def __init__(
        self, fn: Callable[..., Any], *args: Any,
        token: CancelToken | None = None, **kwargs: Any,
    ) -> None:
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.token = token if token is not None else CancelToken()
        self.signals = WorkerSignals()

    def _report(self, value: int) -> None:
        self.token.check()
        self.signals.progress.emit(max(0, min(100, int(value))))

    @Slot()
    def run(self) -> None:
        try:
            self.token.check()
            kwargs = self.kwargs.copy()
            try:
                sig = signature(self.fn)
            except (TypeError, ValueError):
                pass
            else:
                bound = sig.bind_partial(*self.args, **kwargs)
                callbacks = {
                    "cancel_token": self.token,
                    "canceled": self.token,
                    "progress": self._report,
                }
                for name, value in callbacks.items():
                    param = sig.parameters.get(name)
                    if (param is not None and name not in bound.arguments
                            and param.kind in (Parameter.KEYWORD_ONLY, Parameter.POSITIONAL_OR_KEYWORD)):
                        kwargs[name] = value
            result = self.fn(*self.args, **kwargs)
            self.token.check()
        except InterruptedError as exc:
            if self.token.cancelled:
                self.signals.cancelled.emit()
            else:
                self.signals.error.emit(str(exc) or "InterruptedError")
        except Exception as exc:
            self.signals.error.emit(str(exc) or type(exc).__name__)
        else:
            self.signals.result.emit(result)
        finally:
            self.signals.finished.emit()


class _TaskRelay(QObject):
    def __init__(self, manager: "TaskManager", task_id: str, worker: FunctionWorker) -> None:
        super().__init__(manager)
        self.manager, self.task_id, self.worker = manager, task_id, worker
        queued = Qt.ConnectionType.QueuedConnection
        worker.signals.progress.connect(self.progress, queued)
        worker.signals.result.connect(self.result, queued)
        worker.signals.error.connect(self.error, queued)
        worker.signals.cancelled.connect(self.cancelled, queued)
        worker.signals.finished.connect(self.finished, queued)

    @Slot(int)
    def progress(self, value: int) -> None:
        if not self.worker.token.cancelled:
            self.manager.progress.emit(self.task_id, value)

    @Slot(object)
    def result(self, value: Any) -> None:
        if self.worker.token.cancelled:
            self.cancelled()
        else:
            self.manager.result.emit(self.task_id, value)

    @Slot(str)
    def error(self, message: str) -> None:
        self.manager.error.emit(self.task_id, message)

    @Slot()
    def cancelled(self) -> None:
        self.manager.cancelled.emit(self.task_id)

    @Slot()
    def finished(self) -> None:
        self.manager._tasks.pop(self.task_id, None)
        self.deleteLater()
        self.manager.finished.emit(self.task_id)


class TaskManager(QObject):
    """Manage tasks from the owning Qt event-loop thread."""

    progress = Signal(str, int)
    result = Signal(str, object)
    error = Signal(str, str)
    cancelled = Signal(str)
    finished = Signal(str)

    def __init__(self, parent: QObject | None = None, pool: QThreadPool | None = None) -> None:
        super().__init__(parent)
        self.pool = QThreadPool.globalInstance() if pool is None else pool
        self._tasks: dict[str, _TaskRelay] = {}

    @property
    def active_tasks(self) -> tuple[str, ...]:
        return tuple(self._tasks)

    def submit(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> str:
        return self.start(FunctionWorker(fn, *args, **kwargs))

    def start(self, worker: FunctionWorker) -> str:
        task_id = uuid4().hex
        self._tasks[task_id] = _TaskRelay(self, task_id, worker)
        self.pool.start(worker)
        return task_id

    def cancel(self, task_id: str) -> bool:
        relay = self._tasks.get(task_id)
        if relay is None:
            return False
        relay.worker.token.cancel()
        return True

    def cancel_all(self) -> None:
        for task_id in self.active_tasks:
            self.cancel(task_id)
