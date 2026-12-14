"""Qt dialogs backed by the streaming survey import and formula APIs."""

import json
import re
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from terraworkbench_core.survey_text_import import (
    inspect_text,
    preview,
    suggest_columns,
)

from ..engine.i18n import tr, bind_view, translator

from ._compat import BackgroundJobs, crs_info, translate

_DATUMS = (
    ("Seleccione una referencia", ""),
    ("Ortométrica MSL / NAVD88", "orthometric"),
    ("Elipsoidal GPS / WGS84", "ellipsoidal"),
    ("Despeje AGL", "agl"),
    ("No declarada", "undeclared"),
)
_UNITS = {
    "g_obs": "mGal",
    "cba": "mGal",
    "sba": "mGal",
    "faa": "mGal",
    "bouguer_anomaly": "mGal",
    "magnetic_gradient": "nT/m",
    "gravity_gradient": "mGal/m",
    "f_pot": "%",
    "f_ura": "ppm",
    "f_tho": "ppm",
    "k_pct": "%",
    "eu_ppm": "ppm",
    "eth_ppm": "ppm",
    "dose_ngy_h": "nGy/h",
    "total_count_cps": "cps",
    "k_cps": "cps",
    "u_cps": "cps",
    "th_cps": "cps",
}


def _unit(column, crs_kind):
    if column.unit:
        return column.unit
    if column.role in ("longitude", "latitude"):
        return "deg"
    if column.role in ("x", "y"):
        if crs_kind == "geographic":
            return "deg"
        if crs_kind == "projected":
            return ""
    name = column.name.strip().casefold()
    return _UNITS.get(name, "")


class _DataDialog(QDialog):
    def __init__(self, title, parent):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._jobs = BackgroundJobs(self)
        self._busy = False
        self.result_value = None
        self.body = QVBoxLayout(self)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def finish_layout(self):
        self.body.addWidget(self.message)
        self.body.addWidget(self.buttons)

    def reject(self):
        if not self._busy:
            super().reject()

    def _run(self, operation):
        if self._busy:
            return
        self._busy = True
        self.buttons.setEnabled(False)
        self.message.setText(tr('Procesando…'))

        def ready(value, error):
            self._busy = False
            self.buttons.setEnabled(True)
            if error is not None:
                self.message.setText(str(error))
                return
            self.result_value = value
            QDialog.accept(self)

        self._jobs.submit(operation, ready)


class TextImportWizardDialog(_DataDialog):
    """Review the exact parser options and navigation metadata before import."""

    def __init__(self, store=None, path=None, parent=None, *, destination=None):
        title = (
            tr('Anexar archivo a base actual')
            if destination
            else tr('Importar CSV / XYZ / TSV')
        )
        super().__init__(title, parent)
        self.resize(880, 600)
        self.store = store
        self.destination = destination
        self.options = None
        self._detected = None
        self._inspected_path = None
        self._unit_edits = {}
        self._revision = 0
        self._timer = QTimer(self, singleShot=True, interval=180)
        self._timer.timeout.connect(self._submit_preview)
        self.source = QLineEdit()
        browse = QPushButton(tr('Seleccionar archivo'))
        browse.clicked.connect(self._browse)
        source_row = QHBoxLayout()
        source_row.addWidget(self.source, 1)
        source_row.addWidget(browse)
        self.name = QLineEdit()
        self.delimiter = QComboBox()
        for label, data in (
            (tr('Detectado'), None),
            (tr('Coma'), ","),
            (tr('Tabulación'), "\t"),
            (tr('Punto y coma'), ";"),
            (tr('Espacios'), "whitespace"),
        ):
            self.delimiter.addItem(label, data)
        self.header = QSpinBox()
        self.header.setRange(-1, 1_000_000)
        self.header.setSpecialValueText(tr('Detectado'))
        self.header.setValue(-1)
        self.crs = QComboBox()
        self.crs.setEditable(True)
        self.crs.addItems(
            ("", "EPSG:26909", "EPSG:26910", "EPSG:26911", "EPSG:32718", "EPSG:4326")
        )
        self.crs.lineEdit().setPlaceholderText("EPSG:…")
        self.vertical_reference = QComboBox()
        for label, value in _DATUMS:
            self.vertical_reference.addItem(tr(label), value)
        self.vertical_detail = QLineEdit()
        self.vertical_detail.setPlaceholderText(tr('Ej. NAVD88, MSL o WGS84'))
        form = QFormLayout()
        form.addRow(tr('Archivo'), source_row)
        if not destination:
            form.addRow(tr('Base de levantamiento'), self.name)
        form.addRow(tr('Separador'), self.delimiter)
        form.addRow(tr('Fila del encabezado (0 = sin encabezado)'), self.header)
        form.addRow(tr('CRS horizontal obligatorio'), self.crs)
        form.addRow(tr('Referencia vertical obligatoria'), self.vertical_reference)
        form.addRow(
            translate("field.vertical_datum", "Datum vertical"), self.vertical_detail
        )
        self.detection = QLabel()
        self.detection.setWordWrap(True)
        self.columns = QTableWidget(0, 3)
        self.columns.setHorizontalHeaderLabels((tr('Canal'), tr('Tipo'), tr('Unidad editable')))
        self.columns.setMaximumHeight(145)
        self.preview_table = QTableWidget()
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.body.addLayout(form)
        self.body.addWidget(self.detection)
        self.body.addWidget(self.columns)
        self.body.addWidget(self.preview_table, 1)
        self.finish_layout()
        self.source.textChanged.connect(self._queue_preview)
        self.delimiter.currentIndexChanged.connect(self._queue_preview)
        self.header.valueChanged.connect(self._queue_preview)
        self.crs.currentTextChanged.connect(self._crs_changed)
        self.vertical_reference.currentIndexChanged.connect(self._validate)
        self.vertical_detail.textChanged.connect(self._validate)
        self.columns.itemChanged.connect(self._save_unit)
        if destination:
            metadata = json.loads(destination["metadata"])
            self.crs.setCurrentText(
                metadata.get("geometry", {}).get("crs") or metadata.get("crs", "")
            )
            datum = metadata.get("vertical_datum", "")
            self.vertical_reference.setCurrentIndex(
                max(0, self.vertical_reference.findData(datum))
            )
            self.vertical_detail.setText(metadata.get("vertical_datum_detail", ""))
        if path is not None:
            self.set_source(path)
        self._validate()
        self._translation = bind_view(self, exclude=(self.preview_table,))
        translator.language_changed.connect(self._language_changed)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr('Archivo de levantamiento'),
            "",
            tr('Texto delimitado (*.csv *.xyz *.tsv *.txt);;Archivos (*)'),
        )
        if path:
            self.set_source(path)

    def set_source(self, path):
        self.source.setText(str(path))

    def _queue_preview(self, *_):
        self._revision += 1
        self.options = None
        self._timer.start()
        self._validate()

    def _crs_changed(self, *_):
        if self.options is not None:
            self._fill_options()
        self._validate()

    def _submit_preview(self):
        text = self.source.text().strip()
        if not text:
            return
        path = Path(text)
        revision = self._revision
        delimiter = self.delimiter.currentData()
        header = self.header.value()

        def read():
            options, warnings, _ = inspect_text(path)
            if delimiter is not None or header >= 0:
                if delimiter == "whitespace":
                    options = replace(options, mode="whitespace")
                elif delimiter is not None:
                    options = replace(options, mode="delimited", delimiter=delimiter)
                if header >= 0:
                    options = replace(options, header_row=header, data_row=header + 1)
                options = replace(options, columns=suggest_columns(path, options))
            return options, warnings, preview(path, options, limit=50)

        def ready(result, error):
            if revision != self._revision:
                return
            if error is not None:
                self.columns.setRowCount(0)
                self.preview_table.setRowCount(0)
                self.detection.setText(str(error))
                self.options = None
                self._validate()
                return
            detected, warnings, rows = result
            self._detected = detected
            self._inspected_path = path
            if not self.name.text().strip():
                self.name.setText(path.stem)
            self._preview_rows = len(rows)
            self._preview_warnings = warnings
            self._render_detection()
            self._fill_options()
            names = [column.name for column in detected.columns]
            self.preview_table.setColumnCount(len(names))
            self.preview_table.setHorizontalHeaderLabels(names)
            self.preview_table.setRowCount(len(rows))
            for row, (_, values) in enumerate(rows):
                for index in range(len(names)):
                    value = values[index]
                    self.preview_table.setItem(
                        row,
                        index,
                        QTableWidgetItem("" if value is None else str(value)),
                    )
            self._validate()

        self._jobs.submit(read, ready)

    def _language_changed(self, *_):
        if self._detected is not None:
            self._render_detection()
        self._validate()

    def _render_detection(self):
        separator = {"\t": tr('tabulación'), ",": tr('coma'), ";": tr('punto y coma')}.get(
            self._detected.delimiter, self._detected.delimiter
        )
        mode = separator if self._detected.mode == "delimited" else self._detected.mode
        self.detection.setText(
            tr("view.preview", mode=mode, header=self._detected.header_row, count=self._preview_rows)
            + (" · " + " · ".join(self._preview_warnings) if self._preview_warnings else "")
        )

    def _fill_options(self):
        crs = self.crs.currentText().strip()
        kind, factor = crs_info(crs)
        columns = []
        with QSignalBlocker(self.columns):
            self.columns.setRowCount(len(self._detected.columns))
            for row, column in enumerate(self._detected.columns):
                unit = _unit(column, kind)
                if (
                    not unit
                    and column.role in ("x", "y")
                    and kind == "projected"
                    and factor == 1
                ):
                    unit = "m"
                unit = self._unit_edits.get(column.name, unit)
                columns.append(replace(column, unit=unit))
                for index, text in enumerate((column.name, column.data_type, unit)):
                    item = QTableWidgetItem(text)
                    if index != 2:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.columns.setItem(row, index, item)
        self.options = replace(self._detected, columns=columns)

    def _save_unit(self, item):
        if item.column() == 2 and self.options is not None:
            column = self.options.columns[item.row()]
            unit = item.text().strip()
            self._unit_edits[column.name] = unit
            column.unit = unit

    def _validate(self, *_):
        text = self.crs.currentText().strip().upper()
        datum = self.vertical_reference.currentData()
        kind, _ = crs_info(text)
        valid = bool(
            re.fullmatch(r"EPSG:\d+", text)
            and kind in ("geographic", "projected")
            and datum
        )
        warning = []
        if not valid:
            warning.append(
                tr('Seleccione un CRS EPSG válido y declare la referencia vertical.')
            )
        if kind == "geographic":
            warning.append(
                tr('Coordenadas en grados. Reproyecte antes de calcular distancias o áreas métricas.')
            )
        if datum == "undeclared":
            warning.append(
                tr('Datum vertical sin declarar. Verifique la referencia antes de combinar alturas.')
            )
        if self.options is not None:
            roles = {column.role for column in self.options.columns}
            height_roles = roles & {
                "height_agl",
                "height_ellipsoidal",
                "height_orthometric",
            }
            if len(height_roles) > 1 or (
                height_roles and datum and f"height_{datum}" not in height_roles
            ):
                warning.append(
                    tr('Los canales indican referencias verticales distintas. Verifique los datums y el despeje.')
                )
            if (
                kind == "projected"
                and roles & {"latitude", "longitude"}
                and not {"x", "y"} <= roles
            ):
                valid = False
                warning.append(
                    tr('La navegación detectada está en grados. Seleccione el CRS geográfico de origen.')
                )
        if self.destination:
            from pyproj import CRS

            metadata = json.loads(self.destination["metadata"])
            old_crs = metadata.get("geometry", {}).get("crs") or metadata.get("crs")
            old_datum = metadata.get("vertical_datum")
            if old_crs and valid:
                valid = crs_info(old_crs)[0] != "invalid" and CRS(old_crs).equals(
                    CRS(text), ignore_axis_order=True
                )
                if not valid:
                    warning.append(
                        tr('El CRS del archivo difiere del CRS de la base. Reproyecte antes de anexar.')
                    )
            elif not old_crs:
                warning.append(
                    tr('La base no declara CRS. Compruebe el origen de las coordenadas antes de anexar.')
                )
            old_detail = metadata.get("vertical_datum_detail", "").strip().casefold()
            detail = self.vertical_detail.text().strip().casefold()
            if (old_detail and detail != old_detail) or (
                old_datum not in (None, "", "undeclared") and old_datum != datum
            ):
                valid = False
                warning.append(
                    tr('La referencia vertical difiere de la base. Unifique los datums antes de anexar.')
                )
        self.message.setText(" ".join(warning))
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            valid and self.options is not None and not self._busy
        )
        return valid

    def accept(self):
        if self._busy or not self._validate() or self.options is None:
            return
        path = self._inspected_path
        options = replace(
            self.options, columns=[replace(column) for column in self.options.columns]
        )
        metadata = {
            "crs": self.crs.currentText().strip().upper(),
            "vertical_datum": self.vertical_reference.currentData(),
            "vertical_datum_detail": self.vertical_detail.text().strip(),
        }
        if self.store is None:
            self.result_value = path, options, metadata
            super().accept()
        elif self.destination:
            store, database_id = self.store, self.destination["id"]
            self._run(
                lambda: store.append_file(database_id, path, text_options=options)
            )
        else:
            store, name = self.store, self.name.text().strip()
            self._run(
                lambda: store.import_file(
                    path, name=name, metadata=metadata, text_options=options
                )
            )


class AppendSurveyDialog(TextImportWizardDialog):
    def __init__(self, store, database_id, path=None, parent=None):
        database = next(row for row in store.databases() if row["id"] == database_id)
        super().__init__(store, path, parent, destination=database)


class ChannelCalculatorDialog(_DataDialog):
    def __init__(self, store, database_id, parent=None):
        super().__init__(tr('Calculadora de canales'), parent)
        self.store = store
        self.database_id = database_id
        self.name = QLineEdit()
        self.expression = QLineEdit()
        self.unit = QLineEdit()
        self.channels = QComboBox()
        self.channels.addItems(
            [column["name"] for column in store.channels(database_id)]
        )
        insert = QPushButton(tr('Insertar canal'))
        insert.clicked.connect(self._insert)
        form = QFormLayout()
        form.addRow(tr('Nuevo canal'), self.name)
        form.addRow(tr('Unidad'), self.unit)
        form.addRow(tr('Fórmula'), self.expression)
        form.addRow(self.channels, insert)
        self.body.addLayout(form)
        self.finish_layout()
        self._translation = bind_view(self, exclude=(self.channels,))

    def _insert(self):
        name = self.channels.currentText()
        if name:
            self.expression.insert(f"c({name!r})")

    def accept(self):
        if self._busy:
            return
        name, expression = self.name.text().strip(), self.expression.text().strip()
        if not name or not expression:
            self.message.setText(tr('Indique un nombre y una fórmula para el canal nuevo.'))
            return
        store, database_id, unit = (
            self.store,
            self.database_id,
            self.unit.text().strip(),
        )
        self._run(
            lambda: store.derive(
                database_id, name, expression, unit, new_channel_only=True
            )
        )


def channel_statistics(store, database_id, name):
    from .workspace_panel import numeric_array

    batches = [
        numeric_array(batch.column(0)) for batch in store.batches(database_id, [name])
    ]
    data = np.concatenate(batches) if batches else np.array([], dtype=float)
    values = data[np.isfinite(data)]
    stats = {"Válidos": len(values), "Nulos": len(data) - len(values)}
    if len(values):
        p2, median, p98 = np.percentile(values, (2, 50, 98))
        stats.update(
            {
                "Mínimo": values.min(),
                "Máximo": values.max(),
                "Media": values.mean(),
                "Mediana": median,
                "Desv. estándar": values.std(),
                "P2": p2,
                "P98": p98,
            }
        )
        histogram = np.histogram(values, bins=40)
    else:
        stats.update(
            dict.fromkeys(
                ("Mínimo", "Máximo", "Media", "Mediana", "Desv. estándar", "P2", "P98")
            )
        )
        histogram = np.histogram([], bins=40)
    return stats, histogram


class _Histogram(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.histogram = None
        self.setMinimumSize(340, 180)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#19272f"))
        if self.histogram is not None:
            counts, edges = self.histogram
            rect = QRectF(35, 14, self.width() - 60, self.height() - 48)
            width = rect.width() / len(counts)
            highest = int(counts.max(initial=0))
            for index, count in enumerate(counts):
                height = rect.height() * count / max(1, highest)
                painter.fillRect(
                    QRectF(
                        rect.left() + index * width,
                        rect.bottom() - height,
                        max(1, width - 1),
                        height,
                    ),
                    QColor("#6bc4dc"),
                )
            painter.setPen(QColor("#eaf5f8"))
            painter.drawText(5, 15, str(highest))
            painter.drawText(25, self.height() - 10, f"{edges[0]:.5g}")
            painter.drawText(self.width() - 62, self.height() - 10, f"{edges[-1]:.5g}")
        painter.end()


class ChannelStatsDialog(QDialog):
    def __init__(self, store, database_id, channel=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Estadísticas e histograma'))
        self._jobs = BackgroundJobs(self)
        self._revision = 0
        self.stats = None
        self.channels = QComboBox()
        for column in store.channels(database_id):
            unit = column["unit"]
            label = f"{column['name']} ({unit})" if unit else column["name"]
            self.channels.addItem(label, column["name"])
        if channel is not None and self.channels.findData(channel) >= 0:
            self.channels.setCurrentIndex(self.channels.findData(channel))
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.histogram = _Histogram(self)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.channels)
        layout.addWidget(self.summary)
        layout.addWidget(self.histogram)
        layout.addWidget(close)
        self.channels.currentIndexChanged.connect(
            lambda: self._load(store, database_id)
        )
        self._translation = bind_view(self, exclude=(self.channels,))
        translator.language_changed.connect(self._render_summary)
        self._load(store, database_id)

    def _render_summary(self, *_):
        if self.stats is not None:
            self.summary.setText("   ·   ".join(
                f"{tr(key)} {value:.7g}" if value is not None else f"{tr(key)} —"
                for key, value in self.stats.items()))

    def _load(self, store, database_id):
        name = self.channels.currentData()
        if name is None:
            return
        self._revision += 1
        revision = self._revision
        self.summary.setText(tr('Calculando…'))

        def ready(result, error):
            if self._revision != revision:
                return
            if error is not None:
                self.summary.setText(str(error))
                return
            self.stats, self.histogram.histogram = result
            self._render_summary()
            self.histogram.update()

        self._jobs.submit(lambda: channel_statistics(store, database_id, name), ready)
