"""Review measured crossover misties without recalculating the level solution."""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from ..qgis_plugin.qgis_compat import qt_enum
from .survey_sheet import tr


class SurveyLevelDialog(QDialog):
    def __init__(self, details, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Tie-line misties", "Misties de líneas de control", "Misties de linhas de controle"))
        self.resize(990, 600)
        layout = QVBoxLayout(self)
        stats = details["statistics"]
        self.summary = QLabel(tr(
            "Accepted crossovers: {count} · RMS before: {before:.4g} nT · RMS after: {after:.4g} nT",
            "Cruces aceptados: {count} · RMS antes: {before:.4g} nT · RMS después: {after:.4g} nT",
            "Cruzamentos aceitos: {count} · RMS antes: {before:.4g} nT · RMS depois: {after:.4g} nT",
        ).format(count=stats["count"], before=stats["rms_before"], after=stats["rms_after"]))
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        note = QLabel(tr(
            "RMS uses accepted crossovers only. Rejected misties remain listed. A lower RMS is not independent geological validation; compare the leveled and original grids.",
            "El RMS usa solo cruces aceptados. Se conservan los misties rechazados. Reducir el RMS no valida la geología de forma independiente; compara las grillas nivelada y original.",
            "O RMS usa apenas cruzamentos aceitos. Misties rejeitados permanecem na lista. Reduzir o RMS não valida a geologia de forma independente; compare as grades nivelada e original.",
        ))
        note.setWordWrap(True)
        layout.addWidget(note)
        if "unconstrained_rows" in details:
            layout.addWidget(QLabel(tr(
                "Rows without a solution: {count:,}",
                "Filas sin solución: {count:,}",
                "Linhas sem solução: {count:,}",
            ).format(count=details["unconstrained_rows"])))
        rows = details.get("misties", [])
        self.table = QTableWidget(len(rows), 8)
        self.table.setHorizontalHeaderLabels([
            tr("Crossing ID", "ID de cruce", "ID do cruzamento"),
            tr("Line A", "Línea A", "Linha A"), tr("Line B", "Línea B", "Linha B"),
            "X (m)", "Y (m)", tr("Before (nT)", "Antes (nT)", "Antes (nT)"),
            tr("After (nT)", "Después (nT)", "Depois (nT)"),
            tr("Accepted", "Aceptado", "Aceito"),
        ])
        for i, row in enumerate(rows):
            values = [i + 1, row["line_a"], row["line_b"], row["x"], row["y"], row["before"], row["after"],
                      tr("Yes", "Sí", "Sim") if row["accepted"] else tr("No", "No", "Não")]
            for j, value in enumerate(values):
                item = QTableWidgetItem()
                item.setData(qt_enum(Qt, "ItemDataRole", "DisplayRole"), value)
                self.table.setItem(i, j, item)
        self.table.setEditTriggers(qt_enum(QTableWidget, "EditTrigger", "NoEditTriggers"))
        self.table.setSortingEnabled(True)
        self.table.sortItems(0, qt_enum(Qt, "SortOrder", "AscendingOrder"))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)
