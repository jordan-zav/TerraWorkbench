"""Histogram presentation; calculation and active-view selection are in Core."""

from qgis.PyQt.QtWidgets import QDialog, QLabel, QVBoxLayout, QDialogButtonBox
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from ..qgis_plugin.qgis_compat import qt_enum
from .survey_sheet import tr


class ChannelHistogramDialog(QDialog):
    def __init__(self, result, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Channel histogram", "Histograma del canal", "Histograma do canal"))
        self.resize(720, 480)
        layout = QVBoxLayout(self)
        title = QLabel(result["name"] + " · " + tr("Active line and view filters", "Línea y filtros de vista activos", "Linha e filtros de visualização ativos"))
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(QLabel(tr("Valid: {valid} · Excluded: {excluded}", "Válidas: {valid} · Excluidas: {excluded}", "Válidas: {valid} · Excluídas: {excluded}").format(valid=result["valid_rows"], excluded=result["excluded_rows"])))
        figure = Figure(figsize=(7, 4), tight_layout=True)
        self.canvas = FigureCanvasQTAgg(figure)
        ax = figure.add_subplot(111)
        edges = result["edges"]
        ax.bar(edges[:-1], result["counts"], width=edges[1:] - edges[:-1], align="edge", color="#277a94", edgecolor="white")
        ax.set_xlabel(result["name"] + (f" [{result['unit']}]" if result["unit"] else ""))
        ax.set_ylabel(tr("Samples", "Muestras", "Amostras"))
        layout.addWidget(self.canvas)
        buttons = QDialogButtonBox(qt_enum(QDialogButtonBox, "StandardButton", "Close"))
        buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Close")).setText(tr("Close", "Cerrar", "Fechar"))
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)
