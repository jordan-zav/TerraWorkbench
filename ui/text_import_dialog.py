"""Explicit text import review: format, physical lines, typed channels, preview."""

import csv
import json
import re
from dataclasses import replace
from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qgis.PyQt.QtCore import QEvent, Qt
from qgis.core import QgsCoordinateReferenceSystem
from qgis.gui import QgsProjectionSelectionWidget

from .i18n import language
from ..qgis_plugin.data_import import read_sidecar_metadata, _projection_from_metadata
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.survey_header_advice import suggest_declared_crs
from ..compat.text_import import (
    ColumnSpec,
    TextImportOptions,
    inspect_text,
    preview,
    suggest_columns,
)


def tr(en, es, pt):
    return {"en": en, "es": es, "pt": pt}.get(language(), en)


# Explicit naming conventions used only to prefill the editable unit cells.
_UNIT_NAMES = (
    ("m", r"x|y|z|easting|northing|utmx.*|utmy.*|elev.*|alt.*|ralt.*|balt.*|mslz.*|gpsz.*|dem.*|bterrain"),
    ("deg", r"lat.*|lon.*"),
    ("s", r"time|time_s|sec.*|live_time"),
    ("nT", r"mag.*|tmi.*|rmi.*|igrf.*|diurnal.*|bcorr"),
    ("mGal/m", r"(?:grav_?|grv_?)?fvd.*"),
    ("mGal", r"grav.*|grv.*|g_obs|gobs|faa.*|sba.*|cba.*|boug.*|eot.*|tide.*|drift.*|sbgcor|bter|.*_mgal"),
    ("cps", r"r_(?:pot|ura|tho|tot|cos|upu|rdn)|.*_cps|c_(?:pot|ura|tho)|tc"),
    ("%", r"k_pct|f_pot"),
    ("ppm", r"eu|eth|eu_ppm|eth_ppm|f_ura|f_tho"),
    ("nGy/h", r"(?:air_)?dose.*"),
)


def _suggest_unit(name):
    key = re.sub(r"[\s-]+", "_", name.strip().casefold())
    if key == "latency" or key.endswith(("_flag", "_id", "_code", "_quality")):
        return ""
    return next((unit for unit, pattern in _UNIT_NAMES if re.fullmatch(pattern, key)), "")


class ImportFieldLabel(QLabel):
    """Reserve complete wrapped lines after font or width changes."""

    def __init__(self, text):
        super().__init__(text)
        self.setWordWrap(True)
        self._fit_height()

    def _fit_height(self):
        if getattr(self, "_fitting_height", False):
            return
        self._fitting_height = True
        try:
            # Include native glyph descent beyond QLabel's tight wrap bounds.
            # QLabel.heightForWidth honours minimumHeight. Feeding it back into
            # that minimum plus descent grows the dialog on every layout pass.
            width = max(1, self.contentsRect().width() - 2 * self.margin())
            height = self.fontMetrics().boundingRect(
                0, 0, width, 100000, Qt.TextFlag.TextWordWrap, self.text()
            ).height()
            height = max(self.fontMetrics().height(), height)
            height += 2 * self.fontMetrics().descent()
            if self.minimumHeight() != height:
                self.setMinimumHeight(height)
        finally:
            self._fitting_height = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_height()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit_height()


class TextImportDialog(QDialog):
    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = Path(path)
        self.options = None
        self.survey_metadata = read_sidecar_metadata(path)
        self.setWindowTitle(
            tr(
                "Review text import",
                "Revisar importación de texto",
                "Revisar importação de texto",
            )
            + " — "
            + self.path.name
        )
        self.resize(1000, 760)
        try:
            detected, warnings, lines = inspect_text(path)
        except Exception as error:
            detected, warnings, lines = TextImportOptions(), [str(error)], []
        self.warnings = warnings
        layout = QVBoxLayout(self)
        self.notice = QLabel(
            tr(
                "Suggestions only. Review the numbered source, first data line and types. A CRS is proposed only when the coordinate names declare its datum and zone.",
                "Son sugerencias. Revisa el texto numerado, la primera fila de datos y los tipos. El CRS se propone solo si los nombres de las coordenadas declaran datum y zona.",
                "São sugestões. Revise o texto numerado, a primeira linha de dados e os tipos. O SRC é proposto apenas se os nomes das coordenadas declararem datum e zona.",
            )
        )
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)
        layout.addLayout(form)
        self.encoding = QComboBox()
        self.encoding.setEditable(True)
        for codec in (
            "utf-8-sig",
            "utf-8",
            "cp1252",
            "latin-1",
            "cp850",
            "utf-16",
            "utf-16-le",
            "utf-16-be",
            "utf-32",
        ):
            self.encoding.addItem(codec, codec)
        self.mode = QComboBox()
        for labels, value in (
            (("Delimited", "Delimitado", "Delimitado"), "delimited"),
            (("Whitespace", "Espacios", "Espaços"), "whitespace"),
            (("Geosoft XYZ sections", "Secciones XYZ de Geosoft", "Seções XYZ Geosoft"), "geosoft"),
            (("Fixed width", "Ancho fijo", "Largura fixa"), "fixed"),
        ):
            self.mode.addItem(tr(*labels), value)
        self.delimiter = QComboBox()
        for labels, value in (
            (("Comma (,)", "Coma (,)", "Vírgula (,)"), ","),
            (("Semicolon (;)", "Punto y coma (;)", "Ponto e vírgula (;)"), ";"),
            (("Tab", "Tabulador", "Tabulação"), "\t"),
            (("Pipe (|)", "Barra (|)", "Barra (|)"), "|"),
        ):
            self.delimiter.addItem(tr(*labels), value)
        self.header = QSpinBox()
        self.header.setRange(0, 1000000)
        self.header.setToolTip(tr(
            "Use the line number shown in the source preview. Enter 0 if the file has no header.",
            "Usa el número que aparece en el texto numerado. Escribe 0 si el archivo no tiene encabezado.",
            "Use o número que aparece no texto numerado. Digite 0 se o arquivo não tiver cabeçalho.",
        ))
        self.data = QSpinBox()
        self.data.setRange(1, 1000001)
        self.decimal = QComboBox()
        self.decimal.addItems([".", ","])
        self.widths = QLineEdit()
        self.widths.setPlaceholderText("10,12,8")
        self.comments = QLineEdit()
        self.nulls = QLineEdit()
        self.trim = QCheckBox(
            tr(
                "Trim outer whitespace",
                "Quitar espacios exteriores",
                "Remover espaços externos",
            )
        )
        self.trim.setChecked(detected.trim)
        fields = [
            (("Encoding", "Codificación", "Codificação"), self.encoding),
            (("Layout", "Formato", "Formato"), self.mode),
            (("Separator", "Separador", "Separador"), self.delimiter),
            (
                (
                    "Header line (0 = none)",
                    "Fila de encabezado (0 = ninguna)",
                    "Linha de cabeçalho (0 = nenhuma)",
                ),
                self.header,
            ),
            (
                (
                    "First data line (1-based)",
                    "Primera fila de datos (desde 1)",
                    "Primeira linha de dados (a partir de 1)",
                ),
                self.data,
            ),
            (
                ("Decimal separator", "Separador decimal", "Separador decimal"),
                self.decimal,
            ),
            (
                (
                    "Fixed widths (characters)",
                    "Anchos fijos (caracteres)",
                    "Larguras fixas (caracteres)",
                ),
                self.widths,
            ),
            (
                (
                    "Comment prefixes (| separated)",
                    "Prefijos de comentario (separados por |)",
                    "Prefixos de comentário (separados por |)",
                ),
                self.comments,
            ),
            (
                (
                    "Null markers (; separated; empty is always null)",
                    "Valores nulos (separados por ;, vacío siempre es nulo)",
                    "Valores nulos (separados por ;, vazio sempre é nulo)",
                ),
                self.nulls,
            ),
        ]
        for i, (labels, widget) in enumerate(fields):
            row, col = (i // 3) * 2, i % 3
            label = ImportFieldLabel(tr(*labels))
            form.addWidget(label, row, col)
            form.addWidget(widget, row + 1, col)
        form.addWidget(self.trim, 6, 0, 1, 2)
        self.crs = QgsProjectionSelectionWidget()
        self.crs.setCrs(
            QgsCoordinateReferenceSystem(
                _projection_from_metadata(self.survey_metadata)
            )
        )
        form.addWidget(
            QLabel(
                tr(
                    "Survey CRS (optional)",
                    "CRS del levantamiento (opcional)",
                    "SRC do levantamento (opcional)",
                )
            ),
            6,
            2,
        )
        form.addWidget(self.crs, 7, 2)
        self.time_scale = QComboBox()
        self.time_scale.addItem(tr("Unspecified", "Sin declarar", "Não declarada"), "")
        for scale in ("GPS", "UTC", "POSIX"):
            self.time_scale.addItem(scale, scale)
        form.addWidget(
            QLabel(
                tr(
                    "Time scale (source)",
                    "Escala de tiempo (origen)",
                    "Escala de tempo (origem)",
                )
            ),
            7,
            0,
        )
        form.addWidget(self.time_scale, 8, 0)
        self.create_map = QCheckBox(tr(
            "Create survey map after import",
            "Crear mapa del levantamiento al importar",
            "Criar mapa do levantamento ao importar",
        ))
        self.create_map.setChecked(True)
        self.create_map.setToolTip(tr(
            "Coverage without navigation lines can take several minutes on large surveys. Uncheck to import the table first, then normalize the clock and segment tracks before mapping.",
            "La cobertura sin líneas de navegación puede tardar varios minutos en levantamientos grandes. Desmarca para importar primero la tabla; después normaliza el reloj y segmenta las trayectorias antes de crear el mapa.",
            "A cobertura sem linhas de navegação pode levar vários minutos em levantamentos grandes. Desmarque para importar primeiro a tabela; depois normalize o relógio e segmente as trajetórias antes de criar o mapa.",
        ))
        form.addWidget(self.create_map, 8, 1, 1, 2)
        for column in range(3):
            form.setColumnStretch(column, 1)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setPlainText(
            "\n".join(f"{i + 1:5d}  {line}" for i, line in enumerate(lines[:80]))
        )
        self.tabs.addTab(
            self.raw, tr("Numbered source", "Texto numerado", "Texto numerado")
        )
        channel_tab = QWidget()
        channel_layout = QVBoxLayout(channel_tab)
        channel_layout.addWidget(
            QLabel(
                tr(
                    "Names, types, roles and units are editable. Suggest channels preserves existing units.",
                    "Puedes editar nombres, tipos, roles y unidades. Sugerir canales conserva las unidades existentes.",
                    "Você pode editar nomes, tipos, funções e unidades. Sugerir canais preserva as unidades existentes.",
                )
            )
        )
        self.channels = QTableWidget(0, 4)
        self.channels.setWordWrap(False)
        self.channels.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.channels.setHorizontalHeaderLabels(
            [
                tr("Name", "Nombre", "Nome"),
                tr("Type", "Tipo", "Tipo"),
                tr("Role", "Rol", "Função"),
                tr("Unit", "Unidad", "Unidade"),
            ]
        )
        channel_layout.addWidget(self.channels)
        self.tabs.addTab(channel_tab, tr("Channels", "Canales", "Canais"))
        self.sample = QTableWidget()
        self.sample.setWordWrap(False)
        self.sample.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.sample.setEditTriggers(
            qt_enum(QAbstractItemView, "EditTrigger", "NoEditTriggers")
        )
        self.tabs.addTab(
            self.sample,
            tr("Parsed preview", "Vista interpretada", "Prévia interpretada"),
        )
        buttons = QHBoxLayout()
        for labels, callback in (
            (("Suggest channels", "Sugerir canales", "Sugerir canais"), self.suggest),
            (
                ("Refresh preview", "Actualizar vista previa", "Atualizar prévia"),
                self.refresh_preview,
            ),
        ):
            button = QPushButton(tr(*labels))
            button.clicked.connect(callback)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        detection_warning = (
            "Detection uses a limited sample. Review the physical line numbers, "
            "names and types before importing."
        )
        localized_warning = tr(
            detection_warning,
            "La detección usa una muestra limitada. Revise los números de línea, "
            "los nombres y los tipos antes de importar.",
            "A detecção usa uma amostra limitada. Revise os números das linhas, "
            "os nomes e os tipos antes de importar.",
        )
        self.status = QLabel("\n".join(
            localized_warning if warning == detection_warning else warning
            for warning in warnings
        ))
        self.status.setWordWrap(True)
        self.crs_note = QLabel()
        self.crs_note.setWordWrap(True)
        self.crs_note.setVisible(False)
        layout.addWidget(self.crs_note)
        self.unit_note = QLabel()
        self.unit_note.setWordWrap(True)
        layout.addWidget(self.unit_note)
        layout.addWidget(self.status)
        box = QDialogButtonBox(
            qt_enum(QDialogButtonBox, "StandardButton", "Ok")
            | qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        )
        box.button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).setText(
            tr(
                "Import with these settings",
                "Importar con esta configuración",
                "Importar com esta configuração",
            )
        )
        box.button(qt_enum(QDialogButtonBox, "StandardButton", "Cancel")).setText(
            tr("Cancel", "Cancelar", "Cancelar")
        )
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self.encoding.setCurrentIndex(self.encoding.findData(detected.encoding))
        self.mode.setCurrentIndex(self.mode.findData(detected.mode))
        self.delimiter.setCurrentIndex(
            max(0, self.delimiter.findData(detected.delimiter))
        )
        self.header.setValue(detected.header_row)
        self.data.setValue(detected.data_row)
        self.decimal.setCurrentText(detected.decimal)
        self.comments.setText("|".join(detected.comments))
        self.nulls.setText(";".join(v for v in detected.null_values if v))
        self._suggested_units = {}
        self.suggest_units(detected.columns)
        self._proposed_crs = ""
        self.propose_crs(detected, detected.columns)
        self._preview_signature = None
        self._preview_source = None
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.update_mode()

    def update_mode(self):
        self.delimiter.setEnabled(self.mode.currentData() == "delimited")
        self.widths.setEnabled(self.mode.currentData() == "fixed")
        self.delimiter.setToolTip(tr(
            "Choose the character that separates columns in delimited files.",
            "Elige el carácter que separa las columnas en los archivos delimitados.",
            "Escolha o caractere que separa as colunas nos arquivos delimitados.",
        ) if self.delimiter.isEnabled() else tr(
            "This control is available when the format is Delimited.",
            "Este control está disponible con el formato Delimitado.",
            "Este controle está disponível com o formato Delimitado.",
        ))
        self.widths.setToolTip(tr(
            "Enter column widths in characters, separated by commas, for fixed-width files.",
            "Para el ancho fijo, ingresa los anchos de columna en caracteres, separados por comas.",
            "Para largura fixa, informe as larguras das colunas em caracteres, separadas por vírgulas.",
        ))

    def configuration(self, include_columns=True):
        widths = (
            tuple(int(v.strip()) for v in self.widths.text().split(",") if v.strip())
            if self.mode.currentData() == "fixed"
            else ()
        )
        result = TextImportOptions(
            encoding=self.encoding.currentText().strip(),
            mode=self.mode.currentData(),
            delimiter=self.delimiter.currentData(),
            header_row=self.header.value(),
            data_row=self.data.value(),
            widths=widths,
            decimal=self.decimal.currentText(),
            comments=tuple(
                p.strip() for p in self.comments.text().split("|") if p.strip()
            ),
            null_values=tuple(
                dict.fromkeys(
                    [
                        "",
                        *(v.strip() for v in self.nulls.text().split(";") if v.strip()),
                    ]
                )
            ),
            trim=self.trim.isChecked(),
            time_scale=self.time_scale.currentData() if include_columns else "",
        )
        if include_columns:
            for i in range(self.channels.rowCount()):
                result.columns.append(
                    ColumnSpec(
                        self.channels.item(i, 0).text().strip(),
                        self.channels.cellWidget(i, 1).currentData(),
                        self.channels.cellWidget(i, 2).currentData(),
                        self.channels.item(i, 3).text().strip(),
                    )
                )
        result.validate()
        return result

    def set_columns(self, columns):
        for row in range(self.channels.rowCount()):
            for column in (1, 2):
                widget = self.channels.cellWidget(row, column)
                if widget is not None:
                    widget.hide()
        self.channels.setRowCount(0)
        self.channels.setRowCount(len(columns))
        for i, column in enumerate(columns):
            self.channels.setItem(i, 0, QTableWidgetItem(column.name))
            self.channels.setItem(i, 3, QTableWidgetItem(column.unit))
            kind = QComboBox()
            for labels, value in [
                (("Text", "Texto", "Texto"), "text"),
                (("Integer", "Entero", "Inteiro"), "integer"),
                (("Decimal", "Decimal", "Decimal"), "float"),
            ]:
                kind.addItem(tr(*labels), value)
            kind.setCurrentIndex(kind.findData(column.data_type))
            self.channels.setCellWidget(i, 1, kind)
            role = QComboBox()
            for labels, value in [
                (("None", "Ninguno", "Nenhuma"), ""),
                (("X", "X", "X"), "x"),
                (("Y", "Y", "Y"), "y"),
                (("Time", "Tiempo", "Tempo"), "time"),
                (("Line", "Línea", "Linha"), "line"),
                (("Sensor", "Sensor", "Sensor"), "sensor"),
                (("Flight", "Vuelo", "Voo"), "flight"),
                (("Date", "Fecha", "Data"), "date"),
                (("Magnetic", "Magnético", "Magnético"), "magnetic"),
                (("IGRF", "IGRF", "IGRF"), "igrf"),
                (("Diurnal", "Diurna", "Diurna"), "diurnal"),
                (("Latitude", "Latitud", "Latitude"), "latitude"),
                (("Longitude", "Longitud", "Longitude"), "longitude"),
                (
                    (
                        "Line type (survey/control)",
                        "Tipo de línea (levantamiento/control)",
                        "Tipo de linha (levantamento/controle)",
                    ),
                    "line_type",
                ),
                (
                    (
                        "Height above ground (AGL)",
                        "Altura sobre el terreno (AGL)",
                        "Altura acima do terreno (AGL)",
                    ),
                    "height_agl",
                ),
                (
                    ("Ellipsoidal height", "Altura elipsoidal", "Altura elipsoidal"),
                    "height_ellipsoidal",
                ),
                (
                    ("Orthometric height", "Altura ortométrica", "Altura ortométrica"),
                    "height_orthometric",
                ),
            ]:
                role.addItem(tr(*labels), value)
            role.setCurrentIndex(role.findData(column.role))
            self.channels.setCellWidget(i, 2, role)
        self.channels.resizeColumnsToContents()

    def suggest_units(self, columns, existing=None):
        existing = existing or {}
        suggested = {}
        updated = []
        for column in columns:
            unit = existing.get(column.name, "").strip() or column.unit
            if not unit.strip() and column.data_type != "text":
                unit = _suggest_unit(column.name)
                if unit:
                    suggested[column.name] = unit
            elif unit == self._suggested_units.get(column.name):
                suggested[column.name] = unit
            updated.append(replace(column, unit=unit))
        self._suggested_units = suggested
        self.set_columns(updated)
        self.unit_note.setText(tr(
            "Automatically suggested units: {n}. Review them before importing.",
            "Unidades sugeridas automáticamente: {n}. Revísalas antes de importar.",
            "Unidades sugeridas automaticamente: {n}. Revise-as antes de importar.",
        ).format(n=len(suggested)))

    def propose_crs(self, options, columns):
        """Offer the UTM CRS declared by the coordinate names; keep a chosen CRS."""
        current = self.crs.crs()
        if current.isValid() and current.authid() != self._proposed_crs:
            return
        roles = {column.role: column.name for column in columns if column.role}
        names = [column.name for column in columns]
        try:
            rows = [row for _, row in preview(self.path, replace(options, columns=columns))]
            found = suggest_declared_crs(roles.get("x"), roles.get("y"), names, rows)
        except (OSError, UnicodeError, ValueError, csv.Error):
            found = None
        usable = found is not None and found["status"] != "inconsistent"
        self._proposed_crs = found["crs"] if usable else ""
        if usable or current.isValid():
            self.crs.setCrs(QgsCoordinateReferenceSystem(self._proposed_crs))
        self.crs_note.setVisible(found is not None)
        if found is None:
            return
        label = f"{found['datum']} / UTM {found['zone']} ({found['crs']})"
        offset = found["offset_m"]
        self.crs_note.setText({
            "checked": tr(
                "CRS read from the channel names: {label}. It matches the latitude and longitude channels within {offset:.1f} m. Confirm it with the survey report.",
                "CRS leído de los nombres de los canales: {label}. Coincide con los canales de latitud y longitud a {offset:.1f} m. Confírmalo con el informe del levantamiento.",
                "SRC lido dos nomes dos canais: {label}. Coincide com os canais de latitude e longitude a {offset:.1f} m. Confirme com o relatório do levantamento."),
            "unchecked": tr(
                "CRS read from the channel names: {label}. There are no usable latitude and longitude channels to check it. Confirm it with the survey report.",
                "CRS leído de los nombres de los canales: {label}. No hay canales de latitud y longitud utilizables para comprobarlo. Confírmalo con el informe del levantamiento.",
                "SRC lido dos nomes dos canais: {label}. Não há canais de latitude e longitude utilizáveis para verificá-lo. Confirme com o relatório do levantamento."),
            "inconsistent": tr(
                "The channel names declare {label}, but the latitude and longitude channels disagree ({offset} m). Choose the CRS from the survey report.",
                "Los nombres de los canales declaran {label}, pero los canales de latitud y longitud no coinciden ({offset} m). Elige el CRS según el informe del levantamiento.",
                "Os nomes dos canais declaram {label}, mas os canais de latitude e longitude não coincidem ({offset} m). Escolha o SRC conforme o relatório do levantamento."),
        }[found["status"]].format(label=label, offset=offset if found["status"] != "inconsistent"
                                  else "–" if offset is None else f"{offset:.0f}"))

    def reload_source(self, options):
        import codecs
        from ..compat.text_import import SAMPLE_BYTES

        with self.path.open("rb") as handle:
            raw = handle.read(SAMPLE_BYTES)
        value = codecs.getincrementaldecoder(options.encoding)(errors="strict").decode(
            raw, final=False
        )
        self.raw.setPlainText(
            "\n".join(
                f"{i + 1:5d}  {line}" for i, line in enumerate(value.splitlines()[:80])
            )
        )

    def suggest(self):
        try:
            options = self.configuration(False)
            self.reload_source(options)
            columns = suggest_columns(self.path, options)
            existing = {
                self.channels.item(i, 0).text().strip(): self.channels.item(i, 3).text()
                for i in range(self.channels.rowCount())
            }
            self.suggest_units(columns, existing)
            self.propose_crs(options, columns)
            self._preview_signature = None
            self.tabs.setCurrentIndex(1)
            self.status.setText(
                tr(
                    "Suggestions updated. Review channels and refresh the preview.",
                    "Sugerencias actualizadas. Revisa los canales y actualiza la vista previa.",
                    "Sugestões atualizadas. Revise os canais e atualize a prévia.",
                )
            )
        except Exception as error:
            self.status.setText(str(error))

    def refresh_preview(self):
        try:
            before = self.path.stat()
            options = self.configuration()
            self.reload_source(options)
            rows = preview(self.path, options)
            if not rows:
                raise ValueError("No records at the chosen first data line.")
            after = self.path.stat()
            if (before.st_size, before.st_mtime_ns) != (
                after.st_size,
                after.st_mtime_ns,
            ):
                raise ValueError(
                    "The source changed during preview; retry from a stable file."
                )
            self.sample.clear()
            self.sample.setColumnCount(len(options.columns))
            self.sample.setRowCount(len(rows))
            self.sample.setHorizontalHeaderLabels([c.name for c in options.columns])
            for j, column in enumerate(options.columns):
                count = sum(values[j] is None for _, values in rows)
                self.sample.horizontalHeaderItem(j).setToolTip(
                    tr(
                        "{name}: {count} nulls in {rows} preview rows",
                        "{name}: {count} nulos en {rows} filas de vista previa",
                        "{name}: {count} nulos em {rows} linhas da prévia",
                    ).format(name=column.name, count=count, rows=len(rows))
                )
            self.sample.setVerticalHeaderLabels([str(number) for number, _ in rows])
            for i, (_, values) in enumerate(rows):
                for j, value in enumerate(values):
                    self.sample.setItem(
                        i, j, QTableWidgetItem("NULL" if value is None else str(value))
                    )
            self.sample.resizeColumnsToContents()
            self._preview_signature = json.dumps(options.to_dict(), sort_keys=True)
            self._preview_source = (after.st_size, after.st_mtime_ns)
            self.tabs.setCurrentIndex(2)
            self.status.setText(
                tr(
                    "Preview: {nulls} null cells (NULL) in {rows} rows. Full import validates every row.",
                    "Vista previa: {nulls} celdas nulas (NULL) en {rows} filas. La importación valida todas las filas.",
                    "Prévia: {nulls} células nulas (NULL) em {rows} linhas. A importação valida todas as linhas.",
                ).format(
                    nulls=sum(value is None for _, values in rows for value in values),
                    rows=len(rows),
                )
            )
            return True
        except Exception as error:
            self._preview_signature = None
            self.status.setText(str(error))
            return False

    def accept(self):
        try:
            current = self.configuration()
            signature = json.dumps(current.to_dict(), sort_keys=True)
            stat = self.path.stat()
            if (
                signature != self._preview_signature
                or (stat.st_size, stat.st_mtime_ns) != self._preview_source
            ):
                self.refresh_preview()
                # Deliberately require a second explicit click after viewing the
                # parsed result, rather than importing immediately on a guess.
                return
            current.source_size, current.source_mtime_ns = self._preview_source
            self.options = current
            if self.crs.crs().isValid():
                self.survey_metadata["crs"] = (
                    self.crs.crs().authid() or self.crs.crs().toWkt()
                )
            super().accept()
        except Exception as error:
            QMessageBox.warning(self, "TerraWorkbench", str(error))
