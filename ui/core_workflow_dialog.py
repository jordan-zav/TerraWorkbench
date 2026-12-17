"""Build, review and execute a Core workflow without blocking QGIS."""

import json
from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QListWidget,
    QFileDialog,
    QMessageBox,
    QTabWidget,
)
from qgis.core import QgsProject, QgsRasterLayer

from ._paths import PLUGIN_ROOT
from .core_graph_exports import write_result_grid
from .core_graph_snapshot import _references, snapshot_inputs
from .core_presentation import operation_title
from ..qgis_plugin.dependencies import activate_dependency_path
from .survey_workspace_dialog import tr, StoreWorker
from ..terraworkbench_core.operation_workflows import (
    run_core_workflow,
)


class CoreWorkflowDialog(QDialog):
    def __init__(self, parent=None, *, survey_store=None):
        super().__init__(parent)
        activate_dependency_path()
        from .core_workflow_graph_dialog import CoreWorkflowGraphWidget

        self.worker = None
        self.close_requested = False
        self.recipe_text = None
        self.result = None
        self._partial_folder = None
        self._input_notices = []
        self.setWindowTitle(tr("Process workflow", "Flujo de trabajo", "Fluxo de processos"))
        self.resize(1180, 700)
        layout = QVBoxLayout(self)
        note = QLabel(
            tr(
                "Build a graph or load a recipe, then choose an output folder.",
                "Construye un grafo o carga una receta y elige una carpeta de salida.",
                "Monte um grafo ou carregue uma receita e escolha uma pasta de saída.",
            )
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.controls = []
        self.recipe_path = self._path(layout, tr("Recipe", "Receta", "Receita"), self.choose_recipe)
        self.recipe_path.setReadOnly(True)
        self.input_path = self._path(
            layout,
            tr(
                "Input NPZ (optional)",
                "NPZ de entrada (opcional)",
                "NPZ de entrada (opcional)",
            ),
            self.choose_input,
        )
        self.output_path = self._path(
            layout,
            tr("Output folder", "Carpeta de salida", "Pasta de saída"),
            self.choose_output,
        )
        self.steps = QListWidget()
        self.workflow_tabs = QTabWidget()
        self.graph = CoreWorkflowGraphWidget(survey_store=survey_store)
        self.workflow_tabs.addTab(
            self.graph, tr("Graph builder", "Editor de grafos", "Editor de grafos")
        )
        self.workflow_tabs.addTab(
            self.steps, tr("Ordered steps", "Pasos en orden", "Etapas em ordem")
        )
        layout.addWidget(self.workflow_tabs, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.run_button = QPushButton(tr("Run workflow", "Ejecutar flujo", "Executar fluxo"))
        self.run_button.clicked.connect(self.start)
        actions.addWidget(self.run_button)
        self.cancel_button = QPushButton(tr("Cancel", "Cancelar", "Cancelar"))
        self.cancel_button.clicked.connect(self.cancel)
        self.cancel_button.setEnabled(False)
        actions.addWidget(self.cancel_button)
        self.save_recipe_button = QPushButton(
            tr("Save recipe…", "Guardar receta…", "Salvar receita…")
        )
        self.save_recipe_button.clicked.connect(self.graph.save_recipe)
        self.save_recipe_button.setEnabled(False)
        actions.addWidget(self.save_recipe_button)
        layout.addLayout(actions)
        self.graph.recipe_changed.connect(self._sync_recipe)
        self.graph.recipe_path_changed.connect(self.recipe_path.setText)
        self.graph.grid_requested.connect(self.load_grid)
        self.input_path.textChanged.connect(self.graph.set_manual_npz)

    def _path(self, layout, label, action):
        row = QHBoxLayout()
        caption = QLabel(label)
        field = QLineEdit()
        field.setAccessibleName(label)
        caption.setBuddy(field)
        button = QPushButton(tr("Choose…", "Elegir…", "Escolher…"))
        button.clicked.connect(action)
        row.addWidget(caption)
        row.addWidget(field, 1)
        row.addWidget(button)
        layout.addLayout(row)
        self.controls.extend((field, button))
        return field

    def choose_recipe(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.windowTitle(),
            str(PLUGIN_ROOT / "sample_data" / "workflows"),
            "JSON (*.json)",
        )
        if path:
            try:
                self.load_recipe(path)
            except Exception as error:
                QMessageBox.warning(self, self.windowTitle(), str(error))

    def load_recipe(self, path):
        if self.worker is not None:
            raise ValueError("Workflow is already running")
        self.graph.load_recipe(path)

    def _sync_recipe(self, plan):
        labels = (
            []
            if plan is None
            else [
                f"{index + 1}. {operation_title(step['operation'])} · {step['id']}"
                for index, step in enumerate(plan["steps"])
            ]
        )
        self.steps.clear()
        self.steps.addItems(labels)
        self.recipe_text = None if plan is None else json.dumps(plan, indent=2, ensure_ascii=False)
        self.save_recipe_button.setEnabled(plan is not None and self.worker is None)
        if self.worker is None:
            if not self.graph.run_summary:
                self.result = None
            self.status.setText(
                tr("Recipe ready", "Receta lista", "Receita pronta")
                if plan
                else self.graph.validation.text()
            )

    def choose_input(self):
        path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), "", "NPZ (*.npz)")
        if path:
            self.input_path.setText(path)

    def choose_output(self):
        path = QFileDialog.getExistingDirectory(self, self.windowTitle(), self.output_path.text())
        if path:
            self.output_path.setText(path)

    def start(self):
        if self.worker is not None:
            return
        if (
            self.recipe_text is None
            or not self.output_path.text().strip()
            or not Path(self.output_path.text()).is_dir()
        ):
            self.status.setText(
                tr(
                    "Choose a recipe and existing output folder",
                    "Elige una receta y una carpeta de salida existente",
                    "Escolha uma receita e uma pasta de saída existente",
                )
            )
            return
        text, source, output = (
            self.recipe_text,
            self.input_path.text().strip() or None,
            self.output_path.text(),
        )
        self.result = None
        self._partial_folder = None
        self._input_notices = []
        self.graph.reset_execution()
        plan = json.loads(text)
        try:
            needed = set(_references(plan, "$array"))
            bindings = {
                name: (binding.prepare(), role)
                for name, (binding, role) in self.graph.bindings.items() if name in needed
            }
        except (ValueError, OSError, RuntimeError) as error:
            self.failed(str(error))
            return

        def execute(cancel, progress):
            try:
                archive, rasters = snapshot_inputs(
                    plan, bindings, source, output, cancel, progress, self._input_notices.append
                )
                result = run_core_workflow(text, output, input_npz=archive, cancel=cancel, progress=progress)
                return result, rasters
            except (RuntimeError, InterruptedError) as error:
                _, marker, retained = str(error).rpartition("unpublished workflow retained at ")
                if marker:
                    self._partial_folder = retained
                raise

        self._start_worker(execute, self.completed, self.failed, self.cancelled)

    def load_grid(self, request):
        if self.worker is not None:
            return
        self._start_worker(
            lambda cancel, progress: write_result_grid(*request, cancel),
            self.grid_completed, self.status.setText, self.grid_cancelled,
        )

    def grid_completed(self, result):
        layer = QgsRasterLayer(*result)
        if not layer.isValid():
            self.status.setText(tr("QGIS could not open the GeoTIFF.", "QGIS no pudo abrir el GeoTIFF.",
                                   "O QGIS não pôde abrir o GeoTIFF."))
            return
        QgsProject.instance().addMapLayer(layer)
        self.status.setText(tr("Layer added: ", "Capa añadida: ", "Camada adicionada: ") + layer.name())

    def grid_cancelled(self):
        self.status.setText(tr("Layer export cancelled.", "Exportación de capa cancelada.",
                               "Exportação da camada cancelada."))

    def _start_worker(self, execute, completed, failed, cancelled):
        self.worker = StoreWorker(execute, self)
        self.worker.completed.connect(completed)
        self.worker.failed.connect(failed)
        self.worker.cancelled.connect(cancelled)
        self.worker.progress.connect(self.progress)
        self.worker.finished.connect(self.finished)
        for widget in self.controls + [self.run_button, self.save_recipe_button]:
            widget.setEnabled(False)
        self.graph.set_editable(False)
        self.cancel_button.setEnabled(True)
        self.status.setText(tr("Running…", "Ejecutando…", "Executando…"))
        self.worker.start()

    def progress(self, message):
        # The engine sends stable step identifiers; display localized process names.
        try:
            plan = json.loads(self.recipe_text)
            current = next(
                step
                for step in plan["steps"]
                if message == "Executing " + step["id"] + " (" + step["operation"] + ")"
            )
            self.graph.running(current["id"])
            self.status.setText(
                tr("Executing: ", "Ejecutando: ", "Executando: ")
                + operation_title(current["operation"])
            )
        except (StopIteration, TypeError, ValueError):
            self.status.setText(message)

    def completed(self, result):
        self.result, self.graph.raster_references = result
        folder = Path(self.result["folder"])
        self.status.setText(
            tr("Workflow saved: ", "Flujo guardado: ", "Fluxo salvo: ") + folder.name
        )
        self._inspect_run(folder)

    def failed(self, error):
        self.status.setText(
            tr("Workflow incomplete: ", "Flujo incompleto: ", "Fluxo incompleto: ") + error
        )
        self._inspect_run(self._partial_folder, failed=True)

    def cancelled(self):
        self.status.setText(
            tr(
                "Workflow cancelled; no completed workflow published",
                "Flujo cancelado. La ejecución quedó incompleta.",
                "Fluxo cancelado; não publicado como completo",
            )
        )
        self._inspect_run(self._partial_folder, failed=True)

    def _inspect_run(self, folder, *, failed=False):
        self.graph.run_notices = list(self._input_notices)
        try:
            self.graph.finish_execution(folder, failed=failed)
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.status.setText(
                self.status.text()
                + "\n"
                + tr(
                    "Could not inspect outputs",
                    "No se pudieron inspeccionar las salidas",
                    "Não foi possível inspecionar as saídas",
                )
                + f" · {error}"
            )
        self.graph.tabs.setCurrentWidget(self.graph.outputs)

    def cancel(self):
        if self.worker is not None:
            self.worker.requestInterruption()

    def finished(self):
        self.worker.deleteLater()
        self.worker = None
        for widget in self.controls + [self.run_button]:
            widget.setEnabled(True)
        self.graph.set_editable(True)
        self.save_recipe_button.setEnabled(self.graph.plan is not None)
        self.cancel_button.setEnabled(False)
        if self.close_requested:
            self.close()

    def reject(self):
        if self.worker is not None:
            self.close_requested = True
            self.cancel()
        else:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            self.close_requested = True
            self.cancel()
            event.ignore()
        else:
            event.accept()
