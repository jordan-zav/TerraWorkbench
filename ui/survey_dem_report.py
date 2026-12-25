"""Localized survey DEM results and QGIS raster presentation."""

from pathlib import Path

from qgis.core import (
    QgsColorRampShader, QgsProject, QgsRasterLayer, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
)
from qgis.PyQt.QtGui import QColor, QFontDatabase
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout

from .i18n import text
from .terrain_quality import terrain_quality_note


def product_names():
    return dict(survey_terrain=text("Survey DEM", "DEM del levantamiento", "MDE do levantamento"),
                survey_terrain_ellipsoidal=text("Survey DEM · WGS 84 ellipsoid", "DEM del levantamiento · elipsoide WGS 84",
                                               "MDE do levantamento · elipsoide WGS 84"),
                difference=text("Survey DEM − Copernicus", "DEM del levantamiento − Copernicus",
                                "MDE do levantamento − Copernicus"),
                derived_fusion=text("Blended DEM (derived)", "DEM fusionado (derivado)", "MDE combinado (derivado)"))


def report_text(result):
    lines = [text("Survey elevation report", "Informe de elevación del levantamiento", "Relatório de elevação do levantamento"),
             "", f"Copernicus GLO-30 · EGM2008 · {Path(result['reference_path']).name}", result["conversion"], ""]
    if result["mode"] == "clearance":
        lines.append(text("Clearance threshold", "Umbral de altura libre", "Limite de altura livre")
                     + f"  {result['threshold']:g} m")
        if result.get("channel"):
            lines.append(text("Published channel", "Canal publicado", "Canal publicado") + f"  {result['channel']}")
        for line in result["lines"]:
            name = line["line"] or text("Unassigned stations", "Estaciones sin línea", "Estações sem linha")
            lines.extend(("", name, _stats(line)))
            if line["count"]:
                lines.append(text("Minimum", "Mínimo", "Mínimo") + f"  {line['minimum']:.2f} m")
            if line["below"]:
                locations = ", ".join(f"{a}–{b}" for a, b in line["segments"])
                lines.append(text("Samples below threshold", "Muestras bajo el umbral", "Amostras abaixo do limite")
                             + f"  {line['below']}" + (f"  ({locations})" if line["line"] else ""))
        lines.extend(("", text("Clearance is relative to the Copernicus surface at observed stations.",
                               "La altura libre se refiere a la superficie Copernicus en las estaciones observadas.",
                               "A altura livre se refere à superfície Copernicus nas estações observadas.")))
    else:
        stats = result["statistics"]
        lines += [product_names()["difference"], _stats(stats),
                  text("Compared grid cells", "Celdas de la grilla comparadas", "Células da grade comparadas")
                  + f"  {result['coverage']:.1%}",
                  text("Isolated spikes discarded", "Picos aislados descartados", "Picos isolados descartados")
                  + f"  {result['rejected']}",
                  text("Missing or invalid elevations", "Cotas faltantes o inválidas", "Cotas ausentes ou inválidas")
                  + f"  {result['missing']}",
                  text("IDW cell size / maximum distance to survey lines",
                       "Celda IDW / distancia máxima a las líneas del levantamiento",
                       "Célula IDW / distância máxima às linhas do levantamento")
                  + f"  {result['cell']:g} / {result['radius']:g} m", ""]
        if stats.get("possible_datum_offset"):
            lines.append(text("A nearly constant offset warrants checking vertical datum and sensor calibration.",
                              "Un desplazamiento casi constante amerita revisar el datum vertical y la calibración del sensor.",
                              "Um deslocamento quase constante requer verificar o datum vertical e a calibração do sensor."))
        if stats["count"]:
            lines.append(text(
                "Positive local differences over forest may reflect radar returns from the canopy. "
                "Check vegetation and flight records. Isolated peaks may indicate altimeter errors, water or steep slopes.",
                "Las diferencias positivas locales en bosque pueden reflejar retornos radar del dosel. "
                "Revise la vegetación y los registros de vuelo. Los picos aislados pueden indicar errores del altímetro, agua o pendientes fuertes.",
                "Diferenças locais positivas em florestas podem refletir retornos de radar no dossel. "
                "Verifique a vegetação e os registros de voo. Picos isolados podem indicar erros do altímetro, água ou encostas íngremes."))
        if result["fusion_requested"]:
            lines.append((product_names()["derived_fusion"] if "derived_fusion" in result["paths"] else text(
                "Fusion withheld by overlap and residual criteria", "Fusión omitida por cobertura y residuos",
                "Combinação omitida por cobertura e resíduos")) + f"  (P5–P95: ±{result['fusion_tolerance']:g} m)")
        if result["display_grid_missing"]:
            lines.append(text("The EGM2008 grid is required to add this DEM to the ellipsoidal scene.",
                              "Se necesita la grilla EGM2008 para agregar este DEM a la escena elipsoidal.",
                              "A grade EGM2008 é necessária para adicionar este MDE à cena elipsoidal."))
    lines.extend(("", terrain_quality_note()))
    return "\n".join(lines) + "\n"


def _stats(stats):
    if not stats["count"]:
        return text("No valid overlap", "Sin solape válido", "Sem sobreposição válida")
    labels = (text("Mean", "Media", "Média"), text("Median", "Mediana", "Mediana"), "σ", "P5", "P95")
    measures = (stats[key] for key in ("mean", "median", "std", "p05", "p95"))
    return f"n = {stats['count']}   " + "   ".join(f"{label} {value:.2f} m" for label, value in zip(labels, measures))


def result_layers(result):
    layers = []
    for product, path in result["paths"].items():
        layer = QgsRasterLayer(str(path), product_names()[product])
        if not layer.isValid():
            raise OSError(str(path))
        layer.setCustomProperty("TerraWorkbench/surveyDemProduct", product)
        if product != "difference":
            ellipsoidal = product == "survey_terrain_ellipsoidal"
            layer.setCustomProperty("TerraWorkbench/verticalReference", "ellipsoidal" if ellipsoidal else "orthometric")
            layer.setCustomProperty("TerraWorkbench/verticalDatum", "WGS 84 ellipsoid" if ellipsoidal else "EGM2008")
        if product == "difference":
            stats = result["statistics"]
            scale = max(.1, abs(stats["p05"]), abs(stats["p95"]))
            shader = QgsColorRampShader(-scale, scale)
            shader.setColorRampType(QgsColorRampShader.Type.Interpolated)
            shader.setColorRampItemList([
                QgsColorRampShader.ColorRampItem(value, QColor(color), f"{value:,.1f} m")
                for value, color in ((-scale, "#08519c"), (0., "#f7f7f7"), (scale, "#b2182b"))
            ])
            raster_shader = QgsRasterShader(-scale, scale)
            raster_shader.setRasterShaderFunction(shader)
            renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, raster_shader)
            renderer.setClassificationMin(-scale)
            renderer.setClassificationMax(scale)
            layer.setRenderer(renderer)
        QgsProject.instance().addMapLayer(layer)
        layers.append(layer)
    return layers


class SurveyDemReport(QDialog):
    def __init__(self, parent, report, directory):
        super().__init__(parent)
        self.setWindowTitle(text("Survey elevation report", "Informe de elevación del levantamiento",
                                 "Relatório de elevação do levantamento"))
        self.resize(800, 440)
        layout = QVBoxLayout(self)
        self.output = QPlainTextEdit(report)
        self.output.setReadOnly(True)
        self.output.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.output)
        self.setToolTip(str(directory))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(text("Close", "Cerrar", "Fechar"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
