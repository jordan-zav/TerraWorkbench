
"""Non-modal viewer for portable history and workspace evidence."""

from pathlib import Path

from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFileDialog, QHeaderView, QHBoxLayout, QLabel, QMessageBox,
    QPlainTextEdit, QPushButton, QSplitter, QStyle, QTabWidget, QTableWidget,
    QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..qgis_plugin.processing_history import (
    full_paths, layer_history, locate_log, parameter_rows, raster_source, step_title, summary_lines,
)
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core import provenance as p
from .i18n import text


def history_label():
    return text("View processing history", "Ver historial de procesamiento", "Ver histórico de processamento")


def _kind_labels():
    return {
        "source": text("Source", "Origen", "Origem"),
        "database": text("Database", "Base", "Banco"),
        "job": text("Job", "Trabajo", "Trabalho"),
        "grid": text("Grid", "Grilla", "Grade"),
        "filter": text("Filter", "Filtro", "Filtro"),
        "hillshade": text("Hillshade", "Sombreado", "Sombreamento"),
        "import_grid": text("Grid import", "Importación de grilla", "Importação de grade"),
        "inversion": text("Inversion", "Inversión", "Inversão"),
        "external": text("External input", "Entrada externa", "Entrada externa"),
    }


class ProcessingHistoryDialog(QDialog):
    def __init__(self, value, folder=None, parent=None, *, recipe_callback=None, inversion_callback=None):
        super().__init__(parent)
        self.setAttribute(qt_enum(Qt, "WidgetAttribute", "WA_DeleteOnClose"))
        self.value = value
        self.folder = Path(folder).resolve() if folder else None
        self.labels = _kind_labels()
        self.setWindowTitle(history_label())
        self.resize(1120, 560)
        layout = QVBoxLayout(self)
        self.product = QLabel(value["product"].get("name", "") if value else "")
        self.product.setTextFormat(qt_enum(Qt, "TextFormat", "PlainText"))
        self.product.setWordWrap(True)
        layout.addWidget(self.product)
        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([
            text("Step", "Paso", "Etapa"), text("UTC", "UTC", "UTC"),
            text("State", "Estado", "Estado"),
        ])
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        splitter.addWidget(self.tree)
        self.tabs = QTabWidget()
        splitter.addWidget(self.tabs)
        splitter.setSizes([520, 600])
        self.parameters = self._table([
            text("Name", "Nombre", "Nome"), text("Value", "Valor", "Valor"),
            text("Unit", "Unidad", "Unidade"),
        ])
        self.parameters.setWordWrap(True)
        self.parameters.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.parameters.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.show_internal = QCheckBox(text(
            "Show internal names", "Mostrar nombres internos", "Mostrar nomes internos",
        ))
        parameter_page = QWidget()
        parameter_layout = QVBoxLayout(parameter_page)
        parameter_layout.addWidget(self.show_internal)
        parameter_layout.addWidget(self.parameters)
        self.assets = self._table([
            text("Role", "Rol", "Papel"), text("Name", "Nombre", "Nome"), "SHA-256",
        ])
        self.assets.cellDoubleClicked.connect(self._open_asset)
        self.warnings = self._plain()
        self.log = self._plain()
        for widget, label in (
            (parameter_page, text("Parameters", "Parámetros", "Parâmetros")),
            (self.assets, text("Inputs and outputs", "Entradas y salidas", "Entradas e saídas")),
            (self.warnings, text("Warnings", "Avisos", "Avisos")),
            (self.log, text("Log", "Registro", "Registro")),
        ):
            self.tabs.addTab(widget, label)

        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        actions = (
            (text("Copy summary", "Copiar resumen", "Copiar resumo"), self._copy, bool(value)),
            (text("Export JSON", "Exportar JSON", "Exportar JSON"), self._export_json, bool(value)),
            (text("Export report", "Exportar informe", "Exportar relatório"), self._export_report, bool(value)),
            (text("Open folder", "Abrir carpeta", "Abrir pasta"), self._open_folder, bool(self.folder)),
        )
        for caption, callback, enabled in actions:
            button = QPushButton(caption)
            button.clicked.connect(callback)
            button.setEnabled(enabled)
            buttons.addWidget(button)
        if inversion_callback is not None:
            button = QPushButton(text("Open inversion…", "Abrir inversión…", "Abrir inversão…"))
            button.clicked.connect(inversion_callback)
            buttons.addWidget(button)
        self.recipe_button = QPushButton(text("Load as recipe", "Cargar como receta", "Carregar como receita"))
        has_filters = bool(value and any(item["kind"] == "filter" for item in value["steps"]))
        self.recipe_button.setEnabled(has_filters and recipe_callback is not None)
        if recipe_callback is not None:
            self.recipe_button.clicked.connect(lambda: recipe_callback(value))
        if not self.recipe_button.isEnabled():
            reason = (text(
                "Open the raster history from the layer or TerraWorkbench Workflow to load a recipe.",
                "Abre el historial del ráster desde la capa o el Flujo de trabajo TerraWorkbench para cargar una receta.",
                "Abra o histórico do raster pela camada ou pelo Fluxo de trabalho TerraWorkbench para carregar uma receita.",
            ) if has_filters else text(
                "This history has no filter steps.", "Este historial no contiene pasos de filtro.",
                "Este histórico não contém etapas de filtro.",
            ))
            self.recipe_button.setToolTip(reason)
            self.recipe_button.setAccessibleDescription(reason)
        buttons.addWidget(self.recipe_button)
        buttons.addStretch()
        close = QPushButton(text("Close", "Cerrar", "Fechar"))
        close.clicked.connect(self.close)
        buttons.addWidget(close)
        self.tree.currentItemChanged.connect(self._select)
        self.show_internal.toggled.connect(self._show_parameters)
        self._populate()

    def _table(self, columns):
        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels(columns)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide()
        table.setWordWrap(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        return table

    @staticmethod
    def _plain():
        widget = QPlainTextEdit()
        widget.setReadOnly(True)
        return widget

    def _populate(self):
        if not self.value or not self.value["steps"]:
            self.product.setText(text(
                "This item has no recorded processing history.",
                "Este elemento no tiene un historial de procesamiento registrado.",
                "Este item não tem histórico de processamento registrado.",
            ))
            return
        last = None
        groups = {}
        for item in self.value["steps"]:
            key = item["id"].split("/")[0] if "/" in item["id"] else ""
            if key and key not in groups:
                groups[key] = QTreeWidgetItem(self.tree, [
                    text("Parent branch", "Rama de origen", "Ramo de origem") + " " + key[1:]
                ])
            warnings = item.get("warnings", [])
            failed = item.get("state") == "failed"
            status = (text("Error", "Error", "Erro") if failed else
                      text("Warning", "Aviso", "Aviso") if warnings else
                      text("Completed", "Completado", "Concluído"))
            last = QTreeWidgetItem(groups.get(key, self.tree), [
                step_title(item), str(item.get("started", ""))[:19].replace("T", " "), status,
            ])
            last.setData(0, qt_enum(Qt, "ItemDataRole", "UserRole"), item)
            icon = {
                "source": "SP_DirOpenIcon", "database": "SP_DriveHDIcon", "job": "SP_FileDialogDetailedView",
                "grid": "SP_FileDialogContentsView", "filter": "SP_ArrowRight",
                "hillshade": "SP_DesktopIcon", "import_grid": "SP_DialogOpenButton",
                "inversion": "SP_ComputerIcon", "external": "SP_FileIcon",
            }[item["kind"]]
            last.setIcon(0, self.style().standardIcon(qt_enum(QStyle, "StandardPixmap", icon)))
            last.setToolTip(0, f'{self.labels[item["kind"]]} · {last.text(0)}')
        self.tree.expandAll()
        self.tree.setCurrentItem(last)

    @staticmethod
    def _fill(table, rows):
        table.setRowCount(len(rows))
        for row, values in enumerate(rows):
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                table.setItem(row, column, cell)

    def _show_parameters(self):
        node = self.tree.currentItem()
        item = node.data(0, qt_enum(Qt, "ItemDataRole", "UserRole")) if node else None
        rows = parameter_rows(item or {}, internal=self.show_internal.isChecked())
        self._fill(self.parameters, rows)
        self.parameters.resizeColumnToContents(0)
        self.parameters.setColumnWidth(0, min(self.parameters.columnWidth(0), 285))

    def _select(self, node, _previous):
        item = node.data(0, qt_enum(Qt, "ItemDataRole", "UserRole")) if node else None
        item = item or {}
        self._show_parameters()
        assets = [
            (label, entry.get("name", ""), entry.get("sha256") or "")
            for key, label in (("inputs", text("Input", "Entrada", "Entrada")),
                               ("outputs", text("Output", "Salida", "Saída")))
            for entry in item.get(key, []) if isinstance(entry, dict)
        ]
        self._fill(self.assets, [(role, name, digest[:12]) for role, name, digest in assets])
        for index, (_, _, digest) in enumerate(assets):
            self.assets.item(index, 2).setToolTip(digest)
        self.warnings.setPlainText("\n".join(map(str, item.get("warnings", []))))
        path = locate_log(item.get("log"), self.folder)
        if path:
            try:
                with path.open(encoding="utf-8", errors="replace") as stream:
                    self.log.setPlainText(stream.read(5 * 1024 * 1024))
                return
            except OSError:
                pass
        self.log.setPlainText(text("Local log unavailable.", "Registro local no disponible.", "Registro local indisponível."))

    def _open_folder(self):
        if self.folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder)))

    def _open_asset(self, row, _column):
        if not self.folder:
            return
        entry = Path(self.assets.item(row, 1).text())
        for folder in (self.folder, *self.folder.parents[:5]):
            candidate = (folder / entry).resolve()
            if candidate.is_file() and candidate.is_relative_to(folder):
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(candidate.parent)))
                break

    def summary(self, *, markdown=False):
        if not self.value:
            return ""
        name = self.value["product"].get("name", "")
        heading = f"# {name}" if markdown else name
        lines = summary_lines(self.value, internal=self.show_internal.isChecked())
        return "\n".join([heading, "", *lines]) + "\n"

    def _copy(self):
        QApplication.clipboard().setText(self.summary())

    def export(self, path, kind):
        if kind == "json":
            value = p.dumps(p.sanitize(self.value, full_paths=full_paths()), pretty=True) + "\n"
        else:
            value = self.summary(markdown=kind == "md")
        Path(path).write_text(value, encoding="utf-8")

    def _ask_export(self, kind):
        filters = "JSON (*.json)" if kind == "json" else "Markdown (*.md);;Text (*.txt)"
        path, selected = QFileDialog.getSaveFileName(self, self.windowTitle(), "history." + kind, filters)
        if path:
            suffix = "txt" if selected.startswith("Text") else kind
            try:
                self.export(Path(path) if Path(path).suffix else Path(path).with_suffix("." + suffix), suffix)
            except OSError as error:
                QMessageBox.warning(self, self.windowTitle(), str(error))

    def _export_json(self):
        self._ask_export("json")

    def _export_report(self):
        self._ask_export("md")


def show_layer_history(layer, parent=None, *, recipe_callback=None):
    source = raster_source(layer)
    dialog = ProcessingHistoryDialog(layer_history(layer), Path(source).parent if source else None,
                                     parent, recipe_callback=recipe_callback)
    dialog.show()
    return dialog
