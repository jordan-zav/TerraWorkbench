"""Database tools: translated forms; all numerical work stays in Core."""

from qgis.PyQt.QtCore import Qt
from threading import Event

from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QAbstractItemView, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QPushButton, QFileDialog,
)
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.survey_store import Formula
from .survey_sheet import tr, channel_label, line_label


TITLES = {
    "calculator": ("Channel calculator…", "Calculadora de canales…", "Calculadora de canais…"),
    "split": ("Split lines…", "Partir líneas…", "Dividir linhas…"),
    "join": ("Join adjacent lines…", "Unir líneas contiguas…", "Unir linhas contíguas…"),
    "statistics": ("Statistics by line…", "Estadísticas por línea…", "Estatísticas por linha…"),
}


class DatabaseToolDialog(QDialog):
    def __init__(self, store, database, operation, selected="", line="", parent=None):
        super().__init__(parent)
        self.store, self.database = store, database
        self.discovery_cancel = Event()
        self.discovery_generation = 0
        self.operation = operation
        self.rows = store.channels(database)
        self.existing = {c["name"] for c in store.channels(database, include_archived=True)}
        self.request = None
        self.setWindowTitle(tr(*TITLES[operation]))
        self.resize(720, 300)
        layout = QVBoxLayout(self)
        layout.setAlignment(qt_enum(Qt, "AlignmentFlag", "AlignTop"))
        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        layout.addLayout(self.form)

        def combo(labels, selected=""):
            widget = QComboBox()
            for row in self.rows:
                widget.addItem(channel_label(row), row["name"])
            widget.setCurrentIndex(max(0, widget.findData(selected)))
            self.form.addRow(tr(*labels), widget)
            return widget

        if operation == "calculator":
            self.channel = combo(("Insert channel", "Insertar canal", "Inserir canal"), selected)
            self.expression = QLineEdit()
            self.expression.setText('c(' + repr(self.channel.currentData()) + ') * 2')
            self.form.addRow(tr("Expression", "Expresión", "Expressão"), self.expression)
            self.channel.activated.connect(lambda _index: self.expression.insert('c(' + repr(self.channel.currentData()) + ')'))
            self.unit = QLineEdit()
            self.form.addRow(tr("Output units", "Unidades de salida", "Unidades de saída"), self.unit)
            note = tr(
                "Use c('name'), + - * / **, abs, sqrt, log, log10, exp, sin, cos, minimum, maximum, where, isnull and null. Angles are radians. Example: where(isnull(c('mag')), null, c('mag') - 50000). Comparisons: < <= > >= == !=. Missing operands are false; invalid arithmetic becomes null. Full database; view filters do not apply.",
                "Usa c('nombre'), + - * / **, abs, sqrt, log, log10, exp, sin, cos, minimum, maximum, where, isnull y null. Ángulos en radianes. Ejemplo: where(isnull(c('mag')), null, c('mag') - 50000). Comparaciones: < <= > >= == !=. Los operandos nulos dan falso; la aritmética inválida da nulo. Base completa; no aplica filtros de vista.",
                "Use c('nome'), + - * / **, abs, sqrt, log, log10, exp, sin, cos, minimum, maximum, where, isnull e null. Ângulos em radianos. Exemplo: where(isnull(c('mag')), null, c('mag') - 50000). Comparações: < <= > >= == !=. Operandos nulos dão falso; aritmética inválida dá nulo. Banco completo; filtros de visualização não se aplicam.")
        else:
            self.line = combo(("Line channel", "Canal de línea", "Canal de linha"), line)
            if operation == "statistics":
                self.channel = combo(("Numeric channel", "Canal numérico", "Canal numérico"), selected)
                note = tr("All lines and all rows; null line IDs excluded. Population standard deviation. View filters do not apply.",
                          "Todas las líneas y filas; se excluyen identificadores nulos. Desviación poblacional. No aplica filtros de vista.",
                          "Todas as linhas e registros; identificadores nulos excluídos. Desvio populacional. Filtros de visualização não se aplicam.")
            elif operation == "split":
                self.x = combo(("X (projected metres)", "X (metros proyectados)", "X (metros projetados)"))
                self.y = combo(("Y (projected metres)", "Y (metros proyectados)", "Y (metros projetados)"))
                import json
                metadata = json.loads(next(d["metadata"] for d in store.databases() if d["id"] == database))
                geometry = metadata.get("geometry", {})
                by_id = {c["id"]: c["name"] for c in self.rows}
                for widget, role in ((self.x, "x_channel_id"), (self.y, "y_channel_id")):
                    index = widget.findData(by_id.get(geometry.get(role), ""))
                    if index >= 0:
                        widget.setCurrentIndex(index)
                self.distance, self.turn = QDoubleSpinBox(), QDoubleSpinBox()
                self.distance.setRange(.001, 1e12)
                self.distance.setValue(1000)
                self.turn.setRange(.01, 180)
                self.turn.setValue(180)
                self.form.addRow(tr("Maximum segment distance (m)", "Distancia máxima del tramo (m)", "Distância máxima do trecho (m)"), self.distance)
                self.form.addRow(tr("Maximum turn (degrees)", "Giro máximo (grados)", "Curva máxima (graus)"), self.turn)
                note = tr("Use projected X/Y in metres. Split at accumulated distance or turns above the threshold (180 disables turns). New sequential line IDs; null coordinates break continuity. Original rows stay unchanged. Review output, then choose Line > Line channel.",
                          "Usa X/Y proyectadas en metros. Parte por distancia acumulada o giros superiores al umbral (180 desactiva giros). Nuevos identificadores secuenciales; coordenadas nulas interrumpen la continuidad. Filas originales intactas. Revisa la salida y elige Línea > Canal de línea.",
                          "Use X/Y projetadas em metros. Divide por distância acumulada ou curvas acima do limite (180 desativa curvas). Novos identificadores sequenciais; coordenadas nulas interrompem a continuidade. Registros originais intactos. Revise a saída e escolha Linha > Canal de linha.")
            else:
                self.selected = QListWidget()
                self.selected.setSelectionMode(qt_enum(QAbstractItemView, "SelectionMode", "ExtendedSelection"))
                self.target = QLineEdit("Joined")
                self.form.addRow(tr("Select adjacent lines (Ctrl / Shift)", "Selecciona líneas contiguas (Ctrl / Mayús)", "Selecione linhas contíguas (Ctrl / Shift)"), self.selected)
                self.form.addRow(tr("Joined identifier", "Identificador unido", "Identificador unido"), self.target)
                note = tr('Select at least two line IDs from the list. Only adjacent lines occurring once each can join. Source row order is preserved. No sorting or coordinate changes. Review the new channel, then choose Line > Line channel.',
                          'Selecciona al menos dos identificadores de la lista. Solo se unen líneas contiguas que aparecen una vez. Se conserva el orden de filas, sin ordenar ni cambiar coordenadas. Revisa el nuevo canal y elige Línea > Canal de línea.',
                          'Selecione pelo menos dois identificadores da lista. Somente linhas contíguas que aparecem uma vez podem ser unidas. A ordem dos registros é preservada, sem ordenar ou alterar coordenadas. Revise o novo canal e escolha Linha > Canal de linha.')
        if operation != "statistics":
            source = self.channel if operation == "calculator" else self.line
            label = source.currentText() or "Line"
            stem = label + {"calculator": "_calc", "split": "_split", "join": "_joined"}[operation]
            name, n = stem[:180], 2
            while name in self.existing:
                name, n = f"{stem[:180]}_{n}", n + 1
            self.output = QLineEdit(name)
            self.form.addRow(tr("New output channel", "Canal nuevo de salida", "Novo canal de saída"), self.output)
        if operation == "join":
            self.line.currentIndexChanged.connect(self._load_lines)
            self._load_lines()
        label = QLabel(note)
        label.setWordWrap(True)
        label.setTextFormat(qt_enum(Qt, "TextFormat", "PlainText"))
        layout.addWidget(label)
        buttons = QDialogButtonBox(qt_enum(QDialogButtonBox, "StandardButton", "Ok") | qt_enum(QDialogButtonBox, "StandardButton", "Cancel"))
        buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).setText(tr("Run", "Ejecutar", "Executar"))
        buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Cancel")).setText(tr("Cancel", "Cancelar", "Cancelar"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_lines(self):
        from .survey_sheet import background
        from ..terraworkbench_core.survey_explorer import survey_group_values
        self.discovery_generation += 1
        self.selected.clear()
        self.selected.setEnabled(False)
        name = self.line.currentData()
        background(self.discovery_generation, lambda: survey_group_values(
            self.store, self.database, [name], max_values=10000,
            cancel=self.discovery_cancel.is_set), self._lines_ready)

    def _lines_ready(self, generation, result, error):
        if generation != self.discovery_generation or self.discovery_cancel.is_set():
            return
        name = self.line.currentData()
        if error or result["truncated"][name]:
            self.selected.addItem(tr("Cannot list lines; limit 10,000.", "No se pueden listar líneas; límite 10 000.", "Não é possível listar linhas; limite 10 000."))
            return
        values = result["values"][name]
        if next(c["data_type"] for c in self.rows if c["name"] == name) not in ("string", "large_string"):
            try:
                values = sorted(values, key=float)
            except ValueError:
                pass
        numeric = next(c["data_type"] for c in self.rows if c["name"] == name) not in ("string", "large_string")
        for value in values:
            item = QListWidgetItem(line_label(float(value)) if numeric else value)
            item.setData(qt_enum(Qt, "ItemDataRole", "UserRole"), value)
            self.selected.addItem(item)
        self.selected.setEnabled(True)

    def done(self, result):
        self.discovery_cancel.set()
        super().done(result)

    def accept(self):
        try:
            request = {}
            if self.operation != "statistics":
                request["output"] = self.output.text().strip()
                if not request["output"] or len(request["output"]) > 200 or request["output"] in self.existing:
                    raise ValueError(tr("Choose a unique new channel name.", "Elige un nombre nuevo único.", "Escolha um novo nome exclusivo."))
            if self.operation == "calculator":
                request.update(expression=self.expression.text(), unit=self.unit.text())
                formula = Formula(request["expression"])
                if not formula.channels <= {c["name"] for c in self.rows}:
                    raise ValueError(tr("Unknown input channel.", "Canal de entrada desconocido.", "Canal de entrada desconhecido."))
            else:
                request["line"] = self.line.currentData()
                if not request["line"]:
                    raise ValueError(tr("Choose a line channel.", "Elige un canal de línea.", "Escolha um canal de linha."))
                if self.operation == "statistics":
                    request["channel"] = self.channel.currentData()
                elif self.operation == "split":
                    request.update(x=self.x.currentData(), y=self.y.currentData(), distance=self.distance.value(), turn=self.turn.value())
                    units = {c["name"]: c["unit"].strip().lower() for c in self.rows}
                    metric = ("m", "metre", "meter", "metres", "meters")
                    if request["x"] == request["y"] or any(units[n] not in metric for n in (request["x"], request["y"])):
                        raise ValueError(tr("Choose distinct X/Y channels in metres.", "Elige canales X/Y distintos en metros.", "Escolha canais X/Y distintos em metros."))
                else:
                    selected = [item.data(qt_enum(Qt, "ItemDataRole", "UserRole")) for item in self.selected.selectedItems()] if self.selected.isEnabled() else []
                    if len(selected) < 2:
                        raise ValueError(tr("Select at least two adjacent lines.", "Selecciona al menos dos líneas contiguas.", "Selecione pelo menos duas linhas contíguas."))
                    request.update(selected=selected, target=self.target.text().strip())
                    if not request["target"]:
                        raise ValueError(tr("Enter a joined identifier.", "Introduce un identificador unido.", "Informe um identificador unido."))
        except (ValueError, TypeError) as error:
            QMessageBox.warning(self, tr("Check parameters", "Revisa los parámetros", "Revise os parâmetros"), str(error))
            return
        self.request = request
        super().accept()


class LineStatisticsDialog(QDialog):
    def __init__(self, result, parent=None, channel="", unit="", decimals=3):
        super().__init__(parent)
        self.setWindowTitle(tr(*TITLES["statistics"]) + " — " + channel + (" (" + unit + ")" if unit else ""))
        self.records = result
        self.channel, self.unit = channel, unit
        layout = QVBoxLayout(self)
        self.table = QTableWidget(len(result), 8)
        self.table.setEditTriggers(qt_enum(QAbstractItemView, "EditTrigger", "NoEditTriggers"))
        self.table.setHorizontalHeaderLabels([tr(*labels) for labels in (
            ("Line", "Línea", "Linha"), ("Rows", "Filas", "Registros"),
            ("Valid", "Válidas", "Válidos"), ("Nulls", "Nulos", "Nulos"),
            ("Minimum", "Mínimo", "Mínimo"), ("Maximum", "Máximo", "Máximo"),
            ("Mean", "Media", "Média"), ("Population SD", "DE poblacional", "DP populacional"))])
        for row, record in enumerate(result):
            for column, key in enumerate(("line", "rows", "valid", "nulls", "minimum", "maximum", "mean", "std")):
                value = record[key]
                text = "—" if value is None else (f"{value:.{decimals}f}" if column >= 4 else line_label(value))
                item = QTableWidgetItem(text)
                if column > 0:
                    item.setTextAlignment(qt_enum(Qt, "AlignmentFlag", "AlignRight") | qt_enum(Qt, "AlignmentFlag", "AlignVCenter"))
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()
        layout.addWidget(self.table)

        export = QPushButton(tr("Export CSV…", "Exportar CSV…", "Exportar CSV…"))
        export.clicked.connect(self.export_csv)
        layout.addWidget(export)
        # Keep short reports readable; cap the initial viewport at fifteen lines.
        self.table.verticalHeader().setDefaultSectionSize(28)
        rows = min(15, max(1, len(result)))
        table_height = self.table.horizontalHeader().sizeHint().height() + rows * 28 + 4
        margins = layout.contentsMargins()
        self.resize(1000, table_height + export.sizeHint().height()
                    + margins.top() + margins.bottom() + layout.spacing() + 24)

    def write_csv(self, path):
        """Machine-readable full precision values, including channel and units."""
        import csv
        with open(path, 'x', newline='', encoding='utf-8-sig') as handle:
            writer = csv.writer(handle)
            keys = ("line", "rows", "valid", "nulls", "minimum", "maximum", "mean", "std")
            writer.writerow(["channel", "unit", *keys])
            for record in self.records:
                writer.writerow([self.channel, self.unit, *(record[k] for k in keys)])

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Export CSV", "Exportar CSV", "Exportar CSV"), "line_statistics.csv", "CSV (*.csv)")
        if path:
            try:
                self.write_csv(path)
            except Exception as error:
                QMessageBox.warning(self, tr("Export CSV", "Exportar CSV", "Exportar CSV"), str(error))
