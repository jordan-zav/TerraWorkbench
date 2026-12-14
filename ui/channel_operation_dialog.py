"""Explicit line-local operation dialogs. All calculation stays in Core."""

from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QLabel, QLineEdit, QMessageBox, QVBoxLayout,
)
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.channel_operations import ChannelOperation
from .survey_sheet import tr, channel_label


TITLES = {
    "fill_gaps": ("Fill gaps…", "Rellenar huecos…", "Preencher lacunas…"),
    "decimate": ("Resample / decimate…", "Remuestrear / decimar…", "Reamostrar / decimar…"),
    "derivative": ("Along-line derivative…", "Derivada a lo largo de la línea…", "Derivada ao longo da linha…"),
}


class ChannelOperationDialog(QDialog):
    def __init__(self, store, database, selected, operation, parent=None, *, line=""):
        super().__init__(parent)
        self.operation = operation
        self.options = None
        self.rows = store.channels(database)
        self.existing = {c["name"] for c in self.rows}
        self.setWindowTitle(tr(*TITLES[operation]))
        self.resize(720, 460)
        layout = QVBoxLayout(self)
        heading = QLabel(tr(*TITLES[operation]))
        heading.setStyleSheet("font-size: 17px; font-weight: 600;")
        layout.addWidget(heading)
        form = QFormLayout()
        form.setHorizontalSpacing(18)
        layout.addLayout(form)
        self.channel = QComboBox()
        for c in self.rows:
            self.channel.addItem(channel_label(c), c["name"])
        self.channel.setCurrentIndex(max(0, self.channel.findData(selected)))
        form.addRow(tr("Input channel", "Canal de entrada", "Canal de entrada"), self.channel)
        self.line = QComboBox()
        self.line.addItem("—", "")
        for c in self.rows:
            self.line.addItem(channel_label(c), c["name"])
        self.line.setCurrentIndex(max(0, self.line.findData(line)))
        form.addRow(tr("Line channel (required)", "Canal de línea (obligatorio)", "Canal de linha (obrigatório)"), self.line)
        self.domain = QComboBox()
        for key, labels in (
            ("samples", ("Samples", "Muestras", "Amostras")),
            ("distance", ("Distance · axis in metres", "Distancia · eje en metros", "Distância · eixo em metros")),
            ("time", ("Time · axis in seconds", "Tiempo · eje en segundos", "Tempo · eixo em segundos")),
        ):
            if (operation != "derivative" or key != "samples") and (operation != "decimate" or key != "time"):
                self.domain.addItem(tr(*labels), key)
        form.addRow(tr("Axis domain", "Dominio del eje", "Domínio do eixo"), self.domain)
        self.axis = QComboBox()
        self.axis.addItem("—", "")
        for c in self.rows:
            self.axis.addItem(channel_label(c) + (f" [{c['unit']}]" if c["unit"] else ""), c["name"])
        form.addRow(tr("Distance / time channel", "Canal de distancia / tiempo", "Canal de distância / tempo"), self.axis)
        self.method = QComboBox()
        self.method.addItem(tr("Linear", "Lineal", "Linear"), "linear")
        self.method.addItem(tr("Natural cubic spline", "Spline cúbica natural", "Spline cúbica natural"), "cubic")
        self.limit = QDoubleSpinBox()
        self.limit.setRange(0.000001, 1e9)
        self.limit.setDecimals(6)
        self.limit.setValue(5 if operation == "fill_gaps" else 2)
        if operation == "fill_gaps":
            form.addRow(tr("Interpolation", "Interpolación", "Interpolação"), self.method)
            form.addRow(tr("Maximum gap (missing samples or bracket m/s)", "Hueco máximo (muestras nulas o tramo en m/s)", "Lacuna máxima (amostras nulas ou trecho em m/s)"), self.limit)
        elif operation == "decimate":
            form.addRow(tr("Interval (samples or metres)", "Intervalo (muestras o metros)", "Intervalo (amostras ou metros)"), self.limit)
        self.average = QCheckBox(tr("Average finite values in each bin", "Promediar valores válidos en cada intervalo", "Calcular média dos valores válidos em cada intervalo"))
        if operation == "decimate":
            form.addRow(self.average)
        self.output = QLineEdit()
        form.addRow(tr("New output channel", "Canal nuevo de salida", "Novo canal de saída"), self.output)
        for row in range(form.rowCount()):
            label = form.itemAt(row, qt_enum(QFormLayout, "ItemRole", "LabelRole"))
            if label and isinstance(label.widget(), QLabel):
                label.widget().setWordWrap(True)
                label.widget().setMinimumWidth(300)
                label.widget().setMaximumWidth(300)
        self._suggestion = ""
        self.channel.currentTextChanged.connect(self._suggest)
        self._suggest()
        notes = [tr(
            "All lines, independently; source row order. Null line/axis or a non-increasing axis starts a new segment. Originals remain immutable. Physical axes must already be in metres or seconds; no unit conversion.",
            "Todas las líneas, por separado; orden de filas original. Línea/eje nulo o eje no creciente inicia otro tramo. Originales inmutables. El eje físico debe estar en metros o segundos; no se convierten unidades.",
            "Todas as linhas, separadamente; ordem original. Linha/eixo nulo ou eixo não crescente inicia outro trecho. Originais imutáveis. O eixo físico deve estar em metros ou segundos; sem conversão de unidades.",
        )]
        if operation == "fill_gaps":
            notes.append(tr("No extrapolation; longer gaps remain null.", "Sin extrapolación; los huecos mayores quedan nulos.", "Sem extrapolação; lacunas maiores permanecem nulas."))
        elif operation == "decimate":
            notes.append(tr(
                "Source-row decimation: first row of each occupied interval is the anchor; other rows are null. Distance intervals do not create new coordinates. Averaging ignores nulls; an empty bin stays null.",
                "Decimación en filas originales: la primera fila de cada intervalo ocupado es el anclaje; las demás quedan nulas. Los intervalos de distancia no crean coordenadas nuevas. El promedio ignora nulos; un intervalo vacío queda nulo.",
                "Decimação nas linhas originais: a primeira linha de cada intervalo ocupado é a âncora; as demais ficam nulas. Intervalos de distância não criam coordenadas novas. A média ignora nulos; um intervalo vazio permanece nulo.",
            ))
        else:
            notes.append(tr("Finite segments only; central differences inside, one-sided at ends. Output units: input/m or input/s.", "Solo tramos válidos; diferencias centrales dentro, unilaterales en extremos. Unidades: entrada/m o entrada/s.", "Somente trechos válidos; diferenças centrais no interior, unilaterais nos extremos. Unidades: entrada/m ou entrada/s."))
        note = QLabel("\n\n".join(notes))
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(qt_enum(QDialogButtonBox, "StandardButton", "Ok") | qt_enum(QDialogButtonBox, "StandardButton", "Cancel"))
        buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).setText(tr("Create channel", "Crear canal", "Criar canal"))
        buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Cancel")).setText(tr("Cancel", "Cancelar", "Cancelar"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.domain.currentIndexChanged.connect(lambda: self.axis.setEnabled(self.domain.currentData() != "samples"))
        self.axis.setEnabled(self.domain.currentData() != "samples")

    def _suggest(self):
        if self.output.text() and self.output.text() != self._suggestion:
            return
        suffix = {"fill_gaps": "fill", "decimate": "dec", "derivative": "deriv"}.get(self.operation, self.operation)
        base = self.channel.currentText()[:160] + "_" + suffix
        name, n = base, 2
        while name in self.existing:
            name, n = f"{base}_{n}", n + 1
        self._suggestion = name
        self.output.setText(name)

    def accept(self):
        options = ChannelOperation(self.operation, self.line.currentData(), self.domain.currentData(),
                                   self.axis.currentData(), self.method.currentData(), self.limit.value(),
                                   self.limit.value(), self.average.isChecked())
        output = self.output.text().strip()
        valid = bool(options.line and output and output not in self.existing and len(output) <= 200)
        valid &= options.domain == "samples" or bool(options.axis)
        valid &= not (self.operation == "decimate" and options.domain == "samples" and options.interval != int(options.interval))
        if not valid:
            QMessageBox.warning(self, tr("Check parameters", "Revisa los parámetros", "Revise os parâmetros"), tr(
                "Choose a line channel, a physical axis when needed and a unique new output name. Sample intervals must be integers.",
                "Elige un canal de línea, un eje físico cuando corresponda y un nombre nuevo único. Los intervalos de muestras deben ser enteros.",
                "Escolha um canal de linha, um eixo físico quando necessário e um nome novo exclusivo. Intervalos de amostras devem ser inteiros."))
            return
        options.validate()
        self.options = options
        self.input_name, self.output_name = self.channel.currentData(), output
        super().accept()


class FillGapsDialog(ChannelOperationDialog):
    def __init__(self, store, database, selected, parent=None, **kwargs):
        super().__init__(store, database, selected, "fill_gaps", parent, **kwargs)


class DecimateChannelDialog(ChannelOperationDialog):
    def __init__(self, store, database, selected, parent=None, **kwargs):
        super().__init__(store, database, selected, "decimate", parent, **kwargs)


class AlongLineDerivativeDialog(ChannelOperationDialog):
    def __init__(self, store, database, selected, parent=None, **kwargs):
        super().__init__(store, database, selected, "derivative", parent, **kwargs)
