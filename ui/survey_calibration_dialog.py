"""Map-reviewed control selection and signed acquisition calibration."""

import uuid
import numpy as np
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .survey_sheet import tr
from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.survey_calibration import (
    fit_lag,
    fit_heading,
    save_calibration,
    true_heading,
)
from ..terraworkbench_core.survey_map import survey_map_channels
from ..qgis_plugin.survey_selection import selected_survey_rows


class SurveyCalibrationDialog(QDialog):
    def __init__(self, owner, database):
        super().__init__(owner)
        self.owner, self.store, self.database = owner, owner.store, database
        self.fit_result = None
        self.setWindowTitle(
            tr(
                "Controls, lag and heading",
                "Controles, lag y rumbo",
                "Controles, lag e rumo",
            )
        )
        self.resize(870, 780)
        layout = QVBoxLayout(self)
        notice = QLabel(
            tr(
                "Select real control lines or calibration passes on this survey map. Transit and inferred perpendicular lines are not accepted controls. Positive lag corrects a late response by sampling input(t + lag); negative lag samples earlier. Heading is clockwise from true north; add c·cos + s·sin. A better fit alone does not validate the reference, sensor spacing or acquisition.",
                "Selecciona controles reales o tramos de calibración en el mapa de este levantamiento. Un tránsito o una perpendicular inferida no son controles aceptados. El lag positivo corrige una respuesta tardía tomando entrada(t + lag); el negativo toma antes. El rumbo va en sentido horario desde el norte verdadero; se suma c·cos + s·sin. Mejorar el ajuste no valida por sí solo la referencia, la separación entre sensores ni la adquisición.",
                "Selecione controles reais ou trechos de calibração no mapa deste levantamento. Trânsito e perpendiculares inferidas não são controles aceitos. Lag positivo corrige uma resposta tardia amostrando entrada(t + lag); negativo amostra antes. Rumo cresce no sentido horário desde o norte verdadeiro; soma-se c·cos + s·sin. Melhor ajuste não valida por si só a referência, a separação dos sensores ou a aquisição.",
            )
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        form = QFormLayout()
        self.fields = {}
        channels = self.store.channels(database)
        detected, _ = survey_map_channels(self.store, database)
        specs = [
            ("value", ("Observed channel", "Canal observado", "Canal observado")),
            (
                "reference",
                (
                    "Physical reference channel",
                    "Canal de referencia física",
                    "Canal de referência física",
                ),
            ),
            (
                "time",
                (
                    "Normalized clock (s)",
                    "Reloj normalizado (s)",
                    "Relógio normalizado (s)",
                ),
            ),
            (
                "azimuth",
                (
                    "Azimuth channel (degrees)",
                    "Canal de azimut (grados)",
                    "Canal de azimute (graus)",
                ),
            ),
            (
                "line",
                (
                    "Navigation line channel",
                    "Canal de líneas de navegación",
                    "Canal de linhas de navegação",
                ),
            ),
            (
                "sensor_channel",
                (
                    "Sensor channel (optional)",
                    "Canal de sensor (opcional)",
                    "Canal de sensor (opcional)",
                ),
            ),
            (
                "date_channel",
                (
                    "Date channel (optional)",
                    "Canal de fecha (opcional)",
                    "Canal de data (opcional)",
                ),
            ),
        ]
        for key, labels in specs:
            combo = self.fields[key] = QComboBox()
            if key in ("sensor_channel", "date_channel"):
                combo.addItem(
                    tr(
                        "Explicit constant below",
                        "Constante explícita abajo",
                        "Constante explícita abaixo",
                    ),
                    None,
                )
            for row in channels:
                combo.addItem(f"{row['name']} [{row['unit']}]", row["name"])
            preferred = {
                "time": "time_gps_seconds",
                "line": detected.line,
                "date_channel": detected.date,
            }.get(key)
            if preferred and combo.findData(preferred) >= 0:
                combo.setCurrentIndex(combo.findData(preferred))
            form.addRow(tr(*labels), combo)
        self.sensor, self.day = QLineEdit(), QLineEdit()
        self.day.setPlaceholderText("YYYY-MM-DD")
        form.addRow(
            tr(
                "Sensor identifier",
                "Identificador del sensor",
                "Identificador do sensor",
            ),
            self.sensor,
        )
        form.addRow(
            tr("Acquisition date", "Fecha de adquisición", "Data de aquisição"),
            self.day,
        )
        self.reference_description = QLineEdit()
        form.addRow(
            tr(
                "Reference and acquisition evidence",
                "Referencia y evidencia de adquisición",
                "Referência e evidência de aquisição",
            ),
            self.reference_description,
        )
        self.frame = QComboBox()
        self.frame.addItem(
            tr("True north", "Norte verdadero", "Norte verdadeiro"), "true"
        )
        self.frame.addItem(
            tr(
                "Grid north: convert using survey CRS",
                "Norte de cuadrícula: convertir con el CRS",
                "Norte da grade: converter pelo SRC",
            ),
            "grid",
        )
        form.addRow(
            tr("Heading reference", "Referencia de rumbo", "Referência de rumo"),
            self.frame,
        )
        self.maximum_lag, self.lag_step, self.gap = (
            QDoubleSpinBox(),
            QDoubleSpinBox(),
            QDoubleSpinBox(),
        )
        for spin, value in [
            (self.maximum_lag, 1),
            (self.lag_step, 0.01),
            (self.gap, 2),
        ]:
            spin.setDecimals(4)
            spin.setRange(0.0001, 3600)
            spin.setValue(value)
        form.addRow(
            tr(
                "Maximum absolute lag (s)",
                "Lag absoluto máximo (s)",
                "Lag absoluto máximo (s)",
            ),
            self.maximum_lag,
        )
        form.addRow(
            tr(
                "Lag search step (s)",
                "Paso de búsqueda del lag (s)",
                "Passo de busca do lag (s)",
            ),
            self.lag_step,
        )
        form.addRow(
            tr(
                "Maximum clock gap (s)",
                "Hueco máximo del reloj (s)",
                "Lacuna máxima do relógio (s)",
            ),
            self.gap,
        )
        layout.addLayout(form)
        self.review = QCheckBox(
            tr(
                "I accept the physical reference, sensor/date and map selection.",
                "Acepto la referencia física, el sensor/fecha y la selección del mapa.",
                "Aceito a referência física, o sensor/data e a seleção do mapa.",
            )
        )
        layout.addWidget(self.review)
        actions = QHBoxLayout()
        for labels, callback in [
            (
                (
                    "Accept selected control lines",
                    "Aceptar controles seleccionados",
                    "Aceitar controles selecionados",
                ),
                self.publish_controls,
            ),
            (
                (
                    "Estimate lag from map selection",
                    "Estimar lag de la selección",
                    "Estimar lag da seleção",
                ),
                lambda: self.fit("lag"),
            ),
            (
                (
                    "Estimate heading from map selection",
                    "Estimar rumbo de la selección",
                    "Estimar rumo da seleção",
                ),
                lambda: self.fit("heading"),
            ),
        ]:
            button = QPushButton(tr(*labels))
            button.clicked.connect(callback)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.preview = QTableWidget(0, 4)
        self.preview.setHorizontalHeaderLabels(
            [
                tr("Original row", "Fila original", "Linha original"),
                tr("Before", "Antes", "Antes"),
                tr("Reference", "Referencia", "Referência"),
                tr("After", "Después", "Depois"),
            ]
        )
        layout.addWidget(self.preview)
        buttons = QHBoxLayout()
        for labels, accepted in [
            (
                (
                    "Save scenario only",
                    "Guardar solo escenario",
                    "Salvar apenas cenário",
                ),
                False,
            ),
            (
                (
                    "Save accepted calibration",
                    "Guardar calibración aceptada",
                    "Salvar calibração aceita",
                ),
                True,
            ),
        ]:
            button = QPushButton(tr(*labels))
            button.clicked.connect(
                lambda _checked=False, accepted=accepted: self.save(accepted)
            )
            buttons.addWidget(button)
        layout.addLayout(buttons)

    def publish_controls(self):
        if not self.review.isChecked():
            self.status.setText(
                tr(
                    "Review and confirm the control geometry first.",
                    "Revisa y confirma primero la geometría de control.",
                    "Revise e confirme primeiro a geometria de controle.",
                )
            )
            return
        try:
            rows, evidence = selected_survey_rows(
                self.owner.iface,
                self.store,
                self.database,
                line_channel=self.fields["line"].currentData(),
                controls=True,
            )
            count = next(
                d["rows"] for d in self.store.databases() if d["id"] == self.database
            )
            mask = np.zeros(count)
            mask[rows] = 1
            name = "reviewed_controls_" + uuid.uuid4().hex[:8]
            self.store.publish_channels(
                self.database,
                {name: mask},
                units={name: "1"},
                inputs=evidence["input_versions"],
                provenance={
                    "operation": "reviewed_map_controls",
                    "selection": evidence,
                    "acceptance": "explicit operator review",
                },
            )
            self.owner.refresh_channels()
            self.status.setText(
                tr(
                    "Control mask saved: ",
                    "Máscara de controles guardada: ",
                    "Máscara de controles salva: ",
                )
                + name
            )
        except Exception as error:
            self.status.setText(str(error))

    def fit(self, kind):
        try:
            rows, evidence = selected_survey_rows(
                self.owner.iface,
                self.store,
                self.database,
                line_channel=self.fields["line"].currentData(),
            )
            if (
                not self.sensor.text().strip()
                or not self.day.text().strip()
                or not self.reference_description.text().strip()
            ):
                self.status.setText(
                    tr(
                        "Declare sensor, date and a physical reference.",
                        "Declara sensor, fecha y una referencia física.",
                        "Declare sensor, data e uma referência física.",
                    )
                )
                return
            fields = {k: v.currentData() for k, v in self.fields.items()}
            metadata = {c["name"]: c for c in self.store.channels(self.database)}
            if (
                not metadata[fields["value"]]["unit"]
                or metadata[fields["value"]]["unit"]
                != metadata[fields["reference"]]["unit"]
            ):
                self.status.setText(
                    tr(
                        "Observed and reference channels need identical declared units.",
                        "Observado y referencia requieren unidades declaradas idénticas.",
                        "Observado e referência precisam de unidades declaradas idênticas.",
                    )
                )
                return
            if fields["value"] == fields["reference"]:
                self.status.setText(
                    tr(
                        "Choose an independent physical reference channel.",
                        "Elige un canal de referencia física independiente.",
                        "Escolha um canal de referência física independente.",
                    )
                )
                return
            if kind == "heading" and metadata[fields["azimuth"]]["unit"] not in (
                "degrees",
                "deg",
                "°",
            ):
                self.status.setText(
                    tr(
                        "Declare heading angles in degrees first.",
                        "Declara primero los ángulos de rumbo en grados.",
                        "Declare primeiro os ângulos de rumo em graus.",
                    )
                )
                return
            if kind == "lag" and metadata[fields["time"]]["unit"] != "s":
                self.status.setText(
                    tr(
                        "Normalize the clock to seconds first.",
                        "Normaliza primero el reloj a segundos.",
                        "Normalize primeiro o relógio para segundos.",
                    )
                )
                return
            sensor, day, reference = (
                self.sensor.text().strip(),
                self.day.text().strip(),
                self.reference_description.text().strip(),
            )
            frame = self.frame.currentData()
            parameters = dict(
                maximum_lag=self.maximum_lag.value(),
                lag_step=self.lag_step.value(),
                maximum_gap_seconds=self.gap.value(),
            )
            detected, _ = survey_map_channels(self.store, self.database)
            names = [v for v in fields.values() if v]
            if kind == "heading" and frame == "grid":
                names += [detected.x, detected.y]
            inputs = {n: metadata[n]["version_id"] for n in names}

            def run(cancel, progress):
                from ..terraworkbench_core.geomagnetism import survey_calendar_day

                data = read_channels(self.store, self.database, names)
                current = {
                    c["name"]: c["version_id"]
                    for c in self.store.channels(self.database)
                }
                if any(current.get(n) != v for n, v in inputs.items()):
                    raise ValueError(
                        "Calibration input versions changed; select and review again."
                    )
                selected = rows.copy()
                if fields["sensor_channel"] and any(
                    str(v) != sensor for v in data[fields["sensor_channel"]][selected]
                ):
                    raise ValueError("Selected rows contain another sensor.")
                if fields["date_channel"] and any(
                    survey_calendar_day(v).isoformat() != day
                    for v in data[fields["date_channel"]][selected]
                ):
                    raise ValueError("Selected rows contain another acquisition date.")
                observed, ref = (
                    data[fields["value"]][selected].astype(float),
                    data[fields["reference"]][selected].astype(float),
                )
                if kind == "lag":
                    t = data[fields["time"]][selected].astype(float)
                    result = fit_lag(t, observed, ref, **parameters)
                    after = np.interp(
                        t + result["lag_seconds"],
                        t,
                        observed,
                        left=np.nan,
                        right=np.nan,
                    )
                    comparable = np.isfinite(after)
                    selected, observed, ref, after = (
                        selected[comparable],
                        observed[comparable],
                        ref[comparable],
                        after[comparable],
                    )
                else:
                    angle = data[fields["azimuth"]][selected].astype(float)
                    if frame == "grid":
                        angle = true_heading(
                            angle,
                            data[detected.x][selected],
                            data[detected.y][selected],
                            detected.crs,
                        )
                    valid = (
                        np.isfinite(observed) & np.isfinite(ref) & np.isfinite(angle)
                    )
                    selected, observed, ref, angle = (
                        selected[valid],
                        observed[valid],
                        ref[valid],
                        angle[valid],
                    )
                    result = fit_heading(observed, ref, angle)
                    after = (
                        observed
                        + result["heading_cosine"] * np.cos(np.deg2rad(angle))
                        + result["heading_sine"] * np.sin(np.deg2rad(angle))
                    )
                result["selection"] = evidence
                return (
                    result,
                    selected,
                    observed,
                    ref,
                    after,
                    dict(
                        sensor=sensor,
                        date=day,
                        reference=reference,
                        inputs=inputs,
                        unit=metadata[fields["value"]]["unit"],
                    ),
                )

            def done(result):
                self.fit_result = result
                self.review.setChecked(False)
                fit, selected, before, reference_values, after, _ = result
                self.status.setText(
                    tr(
                        "Samples / RMS before / RMS after: ",
                        "Muestras / RMS antes / RMS después: ",
                        "Amostras / RMS antes / RMS depois: ",
                    )
                    + f"{fit['samples']} / {fit['rms_before']:.6g} / {fit['rms_after']:.6g}\n"
                    + str(
                        {
                            k: v
                            for k, v in fit.items()
                            if k
                            in (
                                "lag_seconds",
                                "heading_cosine",
                                "heading_sine",
                                "nuisance_offset",
                            )
                        }
                    )
                )
                self.preview.setRowCount(min(30, len(selected)))
                for i in range(self.preview.rowCount()):
                    for j, value in enumerate(
                        (selected[i], before[i], reference_values[i], after[i])
                    ):
                        self.preview.setItem(i, j, QTableWidgetItem(str(value)))

            self.owner.start(run, done)
        except Exception as error:
            self.status.setText(str(error))

    def save(self, accepted):
        if not self.fit_result or (accepted and not self.review.isChecked()):
            self.status.setText(
                tr(
                    "Estimate and review a calibration before accepting it.",
                    "Estima y revisa la calibración antes de aceptarla.",
                    "Estime e revise a calibração antes de aceitá-la.",
                )
            )
            return
        try:
            result, rows, _, _, _, metadata = self.fit_result
            current = {
                c["name"]: c["version_id"] for c in self.store.channels(self.database)
            }
            if any(current.get(n) != v for n, v in metadata["inputs"].items()):
                raise ValueError(
                    "Calibration sources changed; repeat the estimation before acceptance."
                )
            path = save_calibration(
                self.store.root, result, row_ids=rows, accepted=accepted, **metadata
            )
            self.status.setText(
                tr("Saved: ", "Guardado: ", "Salvo: ")
                + str(path.relative_to(self.store.root))
            )
        except Exception as error:
            self.status.setText(str(error))
