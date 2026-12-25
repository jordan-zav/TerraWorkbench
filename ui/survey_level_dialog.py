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
        variable = details.get("variable_leveling")
        if variable:
            state = {
                "validated": tr("Variable correction applied", "Corrección variable aplicada",
                                "Correção variável aplicada"),
                "within_fold_variation": tr(
                    "Weighted constant retained · gain within fold variability",
                    "Constante ponderada · ganancia dentro de la variación entre particiones",
                    "Constante ponderada · ganho dentro da variação entre partições",
                ),
                "insufficient_controls": tr(
                    "Weighted constant retained · insufficient independent controls",
                    "Constante ponderada · controles independientes insuficientes",
                    "Constante ponderada · controles independentes insuficientes",
                ),
            }
            layout.addWidget(QLabel(state[variable["reason"]]))
            layout.addWidget(QLabel(tr(
                "Reliable crossings: {reliable_crossovers} · median uncertainty: {median_sigma:.3g} nT · peak correction: {maximum_correction:.3g} nT",
                "Cruces fiables: {reliable_crossovers} · incertidumbre mediana: {median_sigma:.3g} nT · corrección máxima: {maximum_correction:.3g} nT",
                "Cruzamentos confiáveis: {reliable_crossovers} · incerteza mediana: {median_sigma:.3g} nT · correção máxima: {maximum_correction:.3g} nT",
            ).format(**variable)))
            if variable.get("median_gain") is not None:
                folds = variable.get("folds", [])
                validation = QLabel(tr(
                    "Controls improved: {improved}/{total} · median gain: {gain:+.3f} nT · fold variation: {variation:.3f} nT",
                    "Controles que mejoran: {improved}/{total} · ganancia mediana: {gain:+.3f} nT · variación entre particiones: {variation:.3f} nT",
                    "Controles com melhora: {improved}/{total} · ganho mediano: {gain:+.3f} nT · variação entre partições: {variation:.3f} nT",
                ).format(
                    improved=variable.get("improved_controls",
                                          sum(fold["variable"] < fold["constant"] for fold in folds)),
                    total=variable.get("evaluated_controls", len(folds)),
                    gain=variable["median_gain"], variation=variable["fold_variation"],
                ))
                validation.setWordWrap(True)
                layout.addWidget(validation)
        self.summary = QLabel(tr(
            "Accepted crossovers: {count} · RMS before: {before:.4g} nT · RMS after: {after:.4g} nT",
            "Cruces aceptados: {count} · RMS antes: {before:.4g} nT · RMS después: {after:.4g} nT",
            "Cruzamentos aceitos: {count} · RMS antes: {before:.4g} nT · RMS depois: {after:.4g} nT",
        ).format(count=stats["count"], before=stats["rms_before"] if stats["rms_before"] is not None else float("nan"),
                 after=stats["rms_after"] if stats["rms_after"] is not None else float("nan")))
        self.summary.setVisible(not variable or stats["count"] > 0)
        if variable and stats["count"] > 0:
            self.summary.setText(tr(
                "Reliable crossings · RMS before {rms_before:.4g} nT · RMS after {rms_after:.4g} nT",
                "Cruces fiables · RMS antes {rms_before:.4g} nT · RMS después {rms_after:.4g} nT",
                "Cruzamentos confiáveis · RMS antes {rms_before:.4g} nT · RMS depois {rms_after:.4g} nT",
            ).format(**stats))
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        note = QLabel(tr(
            "RMS uses accepted crossovers only. Rejected misties remain listed. A lower RMS is not independent geological validation; compare the leveled and original grids.",
            "El RMS usa solo cruces aceptados. Se conservan los misties rechazados. Reducir el RMS no valida la geología de forma independiente; compara las grillas nivelada y original.",
            "O RMS usa apenas cruzamentos aceitos. Misties rejeitados permanecem na lista. Reduzir o RMS não valida a geologia de forma independente; compare as grades nivelada e original.",
        ))
        if variable:
            note.setText(tr(
                "The nested comparison holds out whole controls. View the correction channel in the survey sheet.",
                "La comparación anidada reserva controles completos. Consulta el canal de corrección en la hoja.",
                "A comparação aninhada reserva controles completos. Consulte o canal de correção na planilha.",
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
        labels = [
            tr("Crossing ID", "ID de cruce", "ID do cruzamento"),
            tr("Line A", "Línea A", "Linha A"), tr("Line B", "Línea B", "Linha B"),
            "X (m)", "Y (m)", tr("Before (nT)", "Antes (nT)", "Antes (nT)"),
            tr("After (nT)", "Después (nT)", "Depois (nT)"),
            tr("Accepted", "Aceptado", "Aceito"),
        ]
        if variable:
            labels += [tr("Reliable", "Fiable", "Confiável"), tr("Uncertainty (nT)", "Incertidumbre (nT)", "Incerteza (nT)")]
        labels += [tr("Local gradient (nT/m)", "Gradiente local (nT/m)", "Gradiente local (nT/m)"),
                   tr("Height difference (m)", "Diferencia de altura (m)", "Diferença de altura (m)"),
                   tr("Review", "Revisión", "Revisão")]
        if advice := details.get("crossover_advice"):
            explanation = QLabel(tr(
                "Review is orientative: values above Q3 + 1.5 IQR within the survey (at least 8 crossings).",
                "Revisión orientativa: valores sobre Q3 + 1,5 RIC dentro del levantamiento (mínimo 8 cruces).",
                "Revisão orientativa: valores acima de Q3 + 1,5 AIQ no levantamento (mínimo 8 cruzamentos).",
            ))
            explanation.setWordWrap(True)
            layout.addWidget(explanation)
            if advice["missing"]:
                missing = QLabel(tr(
                    "Some limits are unavailable. Check the metre CRS, magnetic units, observation heights and crossover count.",
                    "Faltan algunos límites. Revise el SRC en metros, las unidades magnéticas, las alturas y el número de cruces.",
                    "Faltam alguns limites. Confira o SRC em metros, as unidades magnéticas, as alturas e o número de cruzamentos.",
                ))
                missing.setWordWrap(True)
                layout.addWidget(missing)
        reasons = {
            "sigma": tr("Uncertainty", "Incertidumbre", "Incerteza"),
            "gradient": tr("Gradient", "Gradiente", "Gradiente"),
            "height_difference": tr("Height difference", "Diferencia de altura", "Diferença de altura"),
        }
        self.table = QTableWidget(len(rows), len(labels))
        self.table.setHorizontalHeaderLabels(labels)
        for i, row in enumerate(rows):
            values = [i + 1, row["line_a"], row["line_b"], row["x"], row["y"], row["before"], row["after"],
                      tr("Yes", "Sí", "Sim") if row["accepted"] else tr("No", "No", "Não")]
            if variable:
                values += [tr("Yes", "Sí", "Sim") if row["reliable"] else tr("No", "No", "Não"), row["sigma"]]
            values += [row.get("gradient"), row.get("height_difference"),
                       ", ".join(reasons[key] for key in row.get("review_reasons", ()))]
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
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)
