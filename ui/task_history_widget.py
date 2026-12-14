"""Workspace task states and durable local run logs."""

from datetime import datetime, timezone
from pathlib import Path
import time

from qgis.PyQt.QtCore import QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QTextEdit,
)


class TaskHistoryWidget(QWidget):
    cancelRequested = pyqtSignal()

    def __init__(self, translate, parent=None):
        super().__init__(parent)
        self.tr = translate
        self.records = []
        self.workspace = None
        self.run = None
        self.active = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.toggle = QPushButton()
        self.toggle.setCheckable(True)
        self.cancel = QPushButton()
        self.cancel.setEnabled(False)
        self.cancel.clicked.connect(self.request_cancel)
        bar.addWidget(self.toggle, 1)
        bar.addWidget(self.cancel)
        layout.addLayout(bar)
        self.details = QWidget()
        detail_layout = QVBoxLayout(self.details)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setMaximumHeight(145)
        self.tree.setColumnWidth(0, 300)
        self.message = QTextEdit()
        self.message.setReadOnly(True)
        self.message.setMaximumHeight(75)
        detail_layout.addWidget(self.tree)
        detail_layout.addWidget(self.message)
        layout.addWidget(self.details)
        self.details.hide()
        self.toggle.toggled.connect(self.details.setVisible)
        self.tree.currentItemChanged.connect(self.selected)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.tick)
        self.retranslate()

    def use_workspace(self, folder):
        self.workspace = Path(folder) if folder else None
        if self.active is not None:
            return
        self.records.clear()
        self.tree.clear()
        if self.workspace:
            logs = sorted((self.workspace / "logs").glob("*_*.log"))[-100:]
            for path in logs:
                if path.name.endswith(".1.log"):
                    continue
                try:
                    with path.open("rb") as stream:
                        first = stream.readline().decode("utf-8", errors="replace").rstrip()
                        rotated = path.with_suffix(".1.log")
                        if " [START] " not in first and rotated.is_file():
                            with rotated.open(encoding="utf-8", errors="replace") as previous:
                                first = previous.readline().rstrip()
                        stream.seek(max(0, path.stat().st_size - 4096))
                        tail = stream.read().decode("utf-8", errors="replace").splitlines()
                    title = first.split(" [START] ", 1)[1]
                except (OSError, IndexError):
                    continue
                last = tail[-1] if tail else first
                state = next((state for tag, state in (("END", "completed"), ("FAILED", "failed"),
                                                      ("CANCELLED", "cancelled")) if f" [{tag}] " in last), "running")
                item = QTreeWidgetItem([title, self._state_label(state), "—", "—"])
                self.tree.addTopLevelItem(item)
                self.records.append(dict(item=item, state=state, started=first.split()[0], message="", path=path))
        if self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(self.tree.topLevelItemCount() - 1))
        self._update_summary()

    def retranslate(self):
        self.cancel.setText(
            self.tr(
                "Cancel active task", "Cancelar tarea activa", "Cancelar tarefa ativa"
            )
        )
        self.tree.setHeaderLabels(
            [
                self.tr("Task", "Tarea", "Tarefa"),
                self.tr("State", "Estado", "Estado"),
                self.tr(
                    "Reported progress", "Progreso reportado", "Progresso informado"
                ),
                self.tr("Elapsed (s)", "Tiempo (s)", "Tempo (s)"),
            ]
        )
        for record in self.records:
            record["item"].setText(1, self._state_label(record["state"]))
        self._update_summary()

    def _state_label(self, state):
        return {
            "running": self.tr("Running", "En ejecución", "Em execução"),
            "cancel_requested": self.tr(
                "Cancel requested", "Cancelación solicitada", "Cancelamento solicitado"
            ),
            "not_converged": self.tr("Not converged", "Sin converger", "Sem convergir"),
            "completed": self.tr("Completed", "Completada", "Concluída"),
            "failed": self.tr("Failed", "Fallida", "Falhou"),
            "cancelled": self.tr("Cancelled", "Cancelada", "Cancelada"),
        }[state]

    def _update_summary(self):
        if self.active is not None:
            self.tick()
        elif self.workspace is not None:
            self.toggle.setText(self.tr("Tasks · workspace history ({n})", "Tareas · historial de la base ({n})",
                                       "Tarefas · histórico do banco ({n})").format(n=len(self.records)))
        elif self.records:
            self.toggle.setText(
                self.tr(
                    "Tasks · {n} in this session",
                    "Tareas · {n} en esta sesión",
                    "Tarefas · {n} nesta sessão",
                ).format(n=len(self.records))
            )
        else:
            self.toggle.setText(
                self.tr(
                    "Tasks · session history",
                    "Tareas · historial de sesión",
                    "Tarefas · histórico da sessão",
                )
            )

    def begin(self, title):
        if self.active is not None:
            raise RuntimeError("A task is already running")
        item = QTreeWidgetItem([title, self._state_label("running"), "—", "0"])
        record = {
            "title": title,
            "started": datetime.now(timezone.utc).isoformat(),
            "clock": time.monotonic(),
            "state": "running",
            "message": "",
            "item": item,
            "rows": None,
        }
        if self.workspace:
            from ..terraworkbench_core.provenance import Run

            self.run = Run(title, self.workspace)
            record["path"] = self.run.path
        self.records.append(record)
        self.tree.addTopLevelItem(item)
        if len(self.records) > 100:
            self.records.pop(0)
            self.tree.takeTopLevelItem(0)
        self.active = record
        self.tree.setCurrentItem(item)
        self.cancel.setEnabled(True)
        self.timer.start()
        self.tick()

    def progress(self, rows):
        if self.active is not None:
            self.active["rows"] = str(rows)
            self.active["item"].setText(2, str(rows))

    def request_cancel(self):
        if self.active is not None and self.active['state'] == 'running':
            self.active["state"] = "cancel_requested"
            self.active["item"].setText(1, self._state_label("cancel_requested"))
            self.cancel.setEnabled(False)
            self.cancelRequested.emit()

    def finish(self, state, message=""):
        if self.active is None:
            return
        self.tick()
        self.timer.stop()
        record = self.active
        record["state"], record["message"] = state, str(message)
        record["finished"] = datetime.now(timezone.utc).isoformat()
        record["item"].setText(1, self._state_label(state))
        record["item"].setToolTip(0, record["message"])
        if self.run:
            self.run.write("INFO", record["message"])
            status = "END" if state == "completed" else "CANCELLED" if state == "cancelled" else "FAILED"
            self.run.write(status, state)
            self.run = None
        self.active = None
        self.cancel.setEnabled(False)
        self._update_summary()
        if state in ("failed", "not_converged"):
            self.toggle.setChecked(True)
        self.selected(self.tree.currentItem())

    def tick(self):
        if self.active is not None:
            elapsed = time.monotonic() - self.active["clock"]
            self.active["item"].setText(3, f"{elapsed:.1f}")
            self.toggle.setText(
                self.tr(
                    "Task active · {seconds:.0f} s",
                    "Tarea activa · {seconds:.0f} s",
                    "Tarefa ativa · {seconds:.0f} s",
                ).format(seconds=elapsed)
            )

    def selected(self, item, previous=None):
        record = next((r for r in self.records if r["item"] is item), None)
        message = (record["started"] + "\n" + record["message"]) if record else ""
        if record and record.get("path"):
            try:
                with record["path"].open(encoding="utf-8", errors="replace") as stream:
                    message = stream.read(5 * 1024 * 1024)
            except OSError:
                pass
        self.message.setPlainText(message)
