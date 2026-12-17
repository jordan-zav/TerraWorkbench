"""Explicit per-sensor calibration and wide-table preparation in the workspace."""

import json
import uuid

import numpy as np
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from .survey_sheet import tr
from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.survey_calibration import save_calibration
from ..terraworkbench_core.survey_compensation import fit_compensation, normalize_sensor_layout
from ..terraworkbench_core.survey_map import survey_map_channels


class SurveyCompensationDialog(QDialog):
    def __init__(self, owner, database):
        super().__init__(owner)
        self.owner, self.store, self.database = owner, owner.store, database
        self.fit_result = None
        self.setWindowTitle(tr("UAV sensor compensation", "Compensación de sensores UAV", "Compensação de sensores UAV"))
        self.resize(940, 850)
        layout = QVBoxLayout(self)
        self.flight_notice = tr(
            "Choose one sensor and calibration date at a time, in the calibration database. Use body-frame vectors and an independent low-gradient reference. Reoriented earth-frame vectors do not identify aircraft interference. Review condition and excitation, not only RMS. Accepted models remain separate from scenarios and can be reused in Connected survey job. Long input uses the sensor role; wide input can be expanded below.",
            "Elige un sensor y una fecha por vez en la base de calibración. Usa vectores en ejes del sensor y una referencia independiente de bajo gradiente. Los vectores reorientados al terreno no identifican la interferencia de la aeronave. Revisa condición y excitación, además del RMS. Los modelos aceptados se separan de escenarios y se reutilizan en Trabajo conectado. El formato largo usa el rol sensor; el ancho se expande abajo.",
            "Escolha um sensor e uma data por vez na base de calibração. Use vetores nos eixos do sensor e referência independente de baixo gradiente. Vetores reorientados ao terreno não identificam interferência da aeronave. Revise condição e excitação, além do RMS. Modelos aceitos ficam separados dos cenários e são reutilizados em Trabalho conectado. O formato longo usa o papel sensor; o largo pode ser expandido abaixo.")
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        form = QFormLayout()
        layout.addLayout(form)
        self.method = QComboBox()
        self.method.addItem(tr("Scalar TL (18 terms)", "TL escalar (18 términos)", "TL escalar (18 termos)"), "tolles_lawson")
        self.method.addItem(tr("Static vector norm (orientation not identified)", "Módulo vectorial estático (orientación no identificada)", "Módulo vetorial estático (orientação não identificada)"), "vector_norm")
        self.method.addItem(tr("Scalar TL from production lines (no calibration flight)", "TL escalar desde líneas de producción (sin vuelo de calibración)", "TL escalar a partir de linhas de produção (sem voo de calibração)"), "production_lines")
        form.addRow(tr("Model", "Modelo", "Modelo"), self.method)
        self.fields = {}
        metadata = self.store.channels(database)
        detected, dbmeta = survey_map_channels(self.store, database)
        by_id = {c["id"]: c["name"] for c in metadata}
        defaults = {"time": detected.time, "date": detected.date, "line": detected.line,
                    "sensor": by_id.get(dbmeta.get("channel_roles", {}).get("sensor"))}
        for key, labels in (
            ("value", ("Scalar field (nT)", "Campo escalar (nT)", "Campo escalar (nT)")),
            ("bx", ("Body X (nT)", "X del sensor (nT)", "X do sensor (nT)")),
            ("by", ("Body Y (nT)", "Y del sensor (nT)", "Y do sensor (nT)")),
            ("bz", ("Body Z (nT)", "Z del sensor (nT)", "Z do sensor (nT)")),
            ("line", ("Navigation line", "Línea de navegación", "Linha de navegação")),
            ("time", ("Normalized seconds", "Segundos normalizados", "Segundos normalizados")),
            ("reference", ("Reference channel or constant below", "Canal de referencia o constante abajo", "Canal de referência ou constante abaixo")),
            ("sensor", ("Sensor role or explicit ID below", "Rol sensor o ID explícito abajo", "Papel sensor ou ID explícito abaixo")),
            ("date", ("Date role or explicit date below", "Rol fecha o fecha explícita abajo", "Papel data ou data explícita abaixo")),
        ):
            combo = self.fields[key] = QComboBox()
            if key in ("reference", "sensor", "date"):
                combo.addItem(tr("Explicit constant", "Constante explícita", "Constante explícita"), None)
            for c in metadata:
                combo.addItem(f"{c['name']} [{c['unit']}]", c["name"])
            candidate = "sensor_"+key if any(c["name"] == "sensor_"+key for c in metadata) else defaults.get(key) or key
            if combo.findData(candidate) >= 0:
                combo.setCurrentIndex(combo.findData(candidate))
            form.addRow(tr(*labels), combo)
        self.sensor, self.date, self.reference = QLineEdit(), QLineEdit(), QLineEdit()
        self.date.setPlaceholderText("YYYY-MM-DD")
        form.addRow(tr("Sensor ID to fit", "ID del sensor a ajustar", "ID do sensor a ajustar"), self.sensor)
        form.addRow(tr("Calibration / acquisition date", "Fecha de calibración / adquisición", "Data de calibração / aquisição"), self.date)
        form.addRow(tr("Reference evidence", "Evidencia de la referencia", "Evidência da referência"), self.reference)
        self.reference_nt, self.gap = QDoubleSpinBox(), QDoubleSpinBox()
        self.reference_nt.setRange(1, 100000)
        self.reference_nt.setValue(50000)
        self.gap.setDecimals(4)
        self.gap.setRange(0.0001, 3600)
        self.gap.setValue(2)
        form.addRow(tr("Constant reference (nT)", "Referencia constante (nT)", "Referência constante (nT)"), self.reference_nt)
        form.addRow(tr("Maximum clock gap (s)", "Hueco máximo del reloj (s)", "Lacuna máxima do relógio (s)"), self.gap)
        self.band_low, self.band_high = QDoubleSpinBox(), QDoubleSpinBox()
        for editor, value in ((self.band_low, .2), (self.band_high, 1.5)):
            editor.setDecimals(3)
            editor.setRange(.001, 100)
            editor.setValue(value)
            editor.setToolTip(tr(
                "Manoeuvre band for production lines. Start near speed / (1.4 × height above ground), where geology has decayed. The upper limit stops at 0.4 times the sampling rate.",
                "Banda de maniobras para líneas de producción. Empieza cerca de velocidad / (1,4 × altura sobre el terreno), donde la geología ya decayó. El límite superior se detiene en 0,4 veces la frecuencia de muestreo.",
                "Banda de manobras para linhas de produção. Comece perto de velocidade / (1,4 × altura sobre o terreno), onde a geologia já decaiu. O limite superior para em 0,4 vez a taxa de amostragem."))
        form.addRow(tr("Manoeuvre band, lower (Hz)", "Banda de maniobras, inferior (Hz)", "Banda de manobras, inferior (Hz)"), self.band_low)
        form.addRow(tr("Manoeuvre band, upper (Hz)", "Banda de maniobras, superior (Hz)", "Banda de manobras, superior (Hz)"), self.band_high)
        self.form = form
        self.low_gradient = QCheckBox(tr("Independent low-gradient maneuver confirmed", "Maniobra independiente de bajo gradiente confirmada", "Manobra independente de baixo gradiente confirmada"))
        self.review = QCheckBox(tr("I reviewed condition, excitation, reference and sensor/date", "Revisé condición, excitación, referencia y sensor/fecha", "Revisei condição, excitação, referência e sensor/data"))
        layout.addWidget(self.low_gradient)
        layout.addWidget(self.review)
        actions = QHBoxLayout()
        for labels, callback in (
            (("Estimate", "Estimar", "Estimar"), self.fit),
            (("Save scenario", "Guardar escenario", "Salvar cenário"), lambda: self.save(False)),
            (("Save accepted model", "Guardar modelo aceptado", "Salvar modelo aceito"), lambda: self.save(True)),
            (("Prepare wide sensors…", "Preparar sensores anchos…", "Preparar sensores largos…"), self.wide),
        ):
            button = QPushButton(tr(*labels))
            button.clicked.connect(callback)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.method.currentIndexChanged.connect(self.show_method)
        self.show_method()
        self.preview = QTableWidget(0, 3)
        self.preview.setHorizontalHeaderLabels([tr("Original row", "Fila original", "Linha original"), tr("Before (nT)", "Antes (nT)", "Antes (nT)"), tr("After (nT)", "Después (nT)", "Depois (nT)")])
        layout.addWidget(self.preview)

    def show_method(self):
        """Show only the inputs used by the selected estimation."""
        lines = self.method.currentData() == "production_lines"
        self.notice.setText(tr(
            "Use this estimate only when no calibration flight is available. It fits manoeuvre noise in a frequency band, on the quietest quarter of the lines. Choose one sensor on one aircraft. Remove spikes first. A calibration flight constrains the heading offset better, so compare opposing lines and crossings afterwards.",
            "Usa esta estimación solo si no hay vuelo de calibración. Ajusta el ruido de maniobra en una banda de frecuencia, sobre la cuarta parte más tranquila de las líneas. Elige un sensor de una aeronave. Retira antes los picos. Un vuelo de calibración determina mejor el desfase por rumbo; compara después líneas opuestas y cruces.",
            "Use esta estimativa somente se não houver voo de calibração. Ela ajusta o ruído de manobra em uma banda de frequência, no quarto mais calmo das linhas. Escolha um sensor de uma aeronave. Remova antes os picos. Um voo de calibração determina melhor o desvio por rumo; compare depois linhas opostas e cruzamentos.",
        ) if lines else self.flight_notice)
        for widget in (self.fields["reference"], self.reference_nt, self.reference, self.low_gradient):
            widget.setVisible(not lines)
        for widget in (self.fields["line"], self.band_low, self.band_high):
            widget.setVisible(lines)
        for widget in (self.fields["reference"], self.reference_nt, self.reference, self.fields["line"],
                       self.band_low, self.band_high):
            self.form.labelForField(widget).setVisible(widget.isVisibleTo(self))
        self.date.setPlaceholderText(tr("YYYY-MM-DD, empty fits every date", "AAAA-MM-DD, vacío ajusta todas las fechas", "AAAA-MM-DD, vazio ajusta todas as datas") if lines else "YYYY-MM-DD")

    def fit_lines(self):
        """Fit one sensor over every selected date, without a calibration flight."""
        fields = {k: self.fields[k].currentData() for k in ("value", "bx", "by", "bz", "time", "line", "sensor", "date")}
        sensor, day = self.sensor.text().strip(), self.date.text().strip()
        if not sensor or not (fields["date"] or day):
            raise ValueError(tr("Declare the sensor and choose a date channel or a date.", "Declara el sensor y elige un canal de fecha o una fecha.", "Declare o sensor e escolha um canal de data ou uma data."))
        rows = {r["name"]: r for r in self.store.channels(self.database)}
        if any(rows[fields[k]]["unit"] != "nT" for k in ("value", "bx", "by", "bz")):
            raise ValueError(tr("Declare field channels in nT first.", "Declara primero los canales de campo en nT.", "Declare primeiro os canais de campo em nT."))
        if rows[fields["time"]]["unit"] != "s":
            raise ValueError(tr("Normalize the clock to seconds first.", "Normaliza primero el reloj a segundos.", "Normalize primeiro o relógio para segundos."))
        inputs = {name: rows[name]["version_id"] for name in fields.values() if name}
        band, gap = (self.band_low.value(), self.band_high.value()), self.gap.value()
        self.fit_result = None

        def run(cancel, progress):
            import pandas as pd
            from ..terraworkbench_core.geomagnetism import survey_calendar_day
            from ..terraworkbench_core.production_compensation import fit_compensation_from_lines

            data = read_channels(self.store, self.database, inputs)
            count = len(next(iter(data.values())))
            selected = np.ones(count, dtype=bool)
            if fields["sensor"]:
                selected &= np.asarray([str(v) == sensor for v in data[fields["sensor"]]])
            if fields["date"]:
                names = {v: survey_calendar_day(v).isoformat() for v in set(data[fields["date"]]) if v is not None}
                days = np.asarray([names.get(v, "") for v in data[fields["date"]]])
            else:
                days = np.full(count, survey_calendar_day(day).isoformat())
            selected &= days == survey_calendar_day(day).isoformat() if day else days != ""
            ids = np.flatnonzero(selected)
            if not len(ids):
                raise ValueError(tr("No rows match this sensor and date.", "Ninguna fila coincide con este sensor y fecha.", "Nenhuma linha corresponde a este sensor e data."))
            frame = pd.DataFrame({k: np.asarray(data[fields[k]])[ids] for k in ("value", "bx", "by", "bz", "time", "line")})
            for k in ("value", "bx", "by", "bz", "time"):
                frame[k] = frame[k].astype(float)
            result, after = fit_compensation_from_lines(
                frame, magnetic_column="value", vector_columns=["bx", "by", "bz"], time_column="time",
                line_column="line", band=band, max_gap_seconds=gap, canceled=cancel)
            evidence = f"Production lines, {band[0]:g}-{result['model']['band_hz'][1]:g} Hz"
            return result, ids, frame["value"].to_numpy(), after, dict(
                sensor=sensor, date=days[ids], reference=evidence, inputs=inputs)

        self.owner.start(run, self.display_fit)

    def fit(self):
        try:
            if self.method.currentData() == "production_lines":
                self.fit_lines()
                return
            fields = {k: v.currentData() for k, v in self.fields.items() if k != "line"}
            sensor, day = self.sensor.text().strip(), self.date.text().strip()
            evidence = self.reference.text().strip()
            if not sensor or not day or not evidence or fields["reference"] == fields["value"]:
                raise ValueError(tr("Declare sensor, date and an independent physical reference.", "Declara sensor, fecha y una referencia física independiente.", "Declare sensor, data e referência física independente."))
            rows = {r["name"]: r for r in self.store.channels(self.database)}
            for k in ("value", "bx", "by", "bz", "reference"):
                if fields[k] and rows[fields[k]]["unit"] != "nT":
                    raise ValueError(tr("Declare field channels in nT first.", "Declara primero los canales de campo en nT.", "Declare primeiro os canais de campo em nT."))
            if rows[fields["time"]]["unit"] != "s":
                raise ValueError(tr("Normalize the clock to seconds first.", "Normaliza primero el reloj a segundos.", "Normalize primeiro o relógio para segundos."))
            inputs = {name: rows[name]["version_id"] for name in fields.values() if name}
            method, confirmed, gap, constant = self.method.currentData(), self.low_gradient.isChecked(), self.gap.value(), self.reference_nt.value()
            self.fit_result = None

            def run(cancel, progress):
                import pandas as pd
                from ..terraworkbench_core.geomagnetism import survey_calendar_day

                data = read_channels(self.store, self.database, inputs)
                count = len(next(iter(data.values())))
                selected = np.ones(count, dtype=bool)
                if fields["sensor"]:
                    selected &= np.asarray([str(v) == sensor for v in data[fields["sensor"]]])
                if fields["date"]:
                    selected &= np.asarray([v is not None and survey_calendar_day(v).isoformat() == day for v in data[fields["date"]]])
                ids = np.flatnonzero(selected)
                frame = pd.DataFrame({k: np.asarray(data[fields[k]])[ids].astype(float) for k in ("value", "bx", "by", "bz", "time")})
                ref = np.asarray(data[fields["reference"]])[ids].astype(float) if fields["reference"] else constant
                result, after = fit_compensation(frame, method=method, magnetic_column="value", vector_columns=["bx", "by", "bz"], time_column="time", reference_field_nt=ref, low_gradient_confirmed=confirmed, max_gap_seconds=gap, canceled=cancel)
                return result, ids, frame["value"].to_numpy(), after, dict(sensor=sensor, date=day, reference=evidence, inputs=inputs)

            def done(value):
                self.display_fit(value)
            self.owner.start(run, done)
        except Exception as error:
            from .survey_job_dialog import job_error

            self.status.setText(job_error(error))

    def display_fit(self, value):
        self.fit_result = value
        self.review.setChecked(False)
        result, ids, before, after, _ = value
        d = result["diagnostics"]
        self.status.setText(tr("Samples / RMS before / after / condition / rank: ", "Muestras / RMS antes / después / condición / rango: ", "Amostras / RMS antes / depois / condição / posto: ") + f"{result['samples']} / {d['rms_before']:.5g} / {d['rms_after']:.5g} / {d['identifiable_condition']:.5g} / {d.get('rank', 9)}\n" + tr("Review excitation and reference; this fit is not validated.", "Revisa excitación y referencia; este ajuste no está validado.", "Revise excitação e referência; este ajuste não está validado."))
        if d.get("estimation") == "production_lines":
            days = np.unique(value[4]["date"])
            self.status.setText(tr("Samples / band noise before / after / dates: ", "Muestras / ruido en banda antes / después / fechas: ", "Amostras / ruído na banda antes / depois / datas: ") + f"{result['samples']} / {d['rms_before']:.3g} / {d['rms_after']:.3g} nT / {len(days)}\n" + (
                tr("Withheld lines before / after: ", "Líneas reservadas antes / después: ", "Linhas reservadas antes / depois: ") + f"{d['heldout_rms_before']:.3g} / {d['heldout_rms_after']:.3g} nT\n" if d["heldout_rms_before"] else "") + tr(
                "Part of the heading offset can remain. Compare opposing lines before accepting. Saving writes one model per date.",
                "Puede quedar parte del desfase por rumbo. Compara líneas de sentidos opuestos antes de aceptar. Al guardar se escribe un modelo por fecha.",
                "Parte do desvio por rumo pode permanecer. Compare linhas de sentidos opostos antes de aceitar. Ao salvar grava-se um modelo por data."))
        self.status.setToolTip(json.dumps(d, indent=2))
        ranges = "; ".join(f"{lo:.5g} … {hi:.5g}" for lo, hi in d["vector_range_nt"])
        self.status.setText(self.status.text() + "\n" + tr("Excitation: body vector ranges (nT): ", "Excitación: rangos vectoriales del sensor (nT): ", "Excitação: intervalos vetoriais do sensor (nT): ") + ranges)
        self.preview.setRowCount(min(40, len(ids)))
        for i in range(self.preview.rowCount()):
            for j, v in enumerate((ids[i], before[i], after[i])):
                self.preview.setItem(i, j, QTableWidgetItem(str(v)))

    def save(self, accepted):
        try:
            if self.fit_result is None or (accepted and not self.review.isChecked()):
                raise ValueError(tr("Estimate and review the model first.", "Estima y revisa primero el modelo.", "Estime e revise primeiro o modelo."))
            result, ids, _, _, metadata = self.fit_result
            current = {c["name"]: c["version_id"] for c in self.store.channels(self.database)}
            if any(current.get(k) != v for k, v in metadata["inputs"].items()):
                raise ValueError(tr("Sources changed; estimate again.", "Las fuentes cambiaron; estima otra vez.", "As fontes mudaram; estime novamente."))
            positions = np.asarray(result["used_positions"], dtype=int)
            if isinstance(metadata["date"], str):
                groups = {metadata["date"]: positions}
            else:
                days = metadata["date"][positions]
                groups = {str(day): positions[days == day] for day in np.unique(days)}
            for day, chosen in groups.items():
                stored = {**result, "samples": len(chosen)}
                if len(chosen) < len(positions) or not isinstance(metadata["date"], str):
                    # The record already lists its source rows.
                    stored.pop("used_positions")
                path = save_calibration(self.store.root, stored, row_ids=ids[chosen], accepted=accepted, **{**metadata, "date": day})
            self.status.setText(tr("Saved: ", "Guardado: ", "Salvo: ") + (
                str(path.relative_to(self.store.root)) if len(groups) == 1 else
                tr("{count} models, one per date", "{count} modelos, uno por fecha", "{count} modelos, um por data").format(count=len(groups))))
        except Exception as error:
            self.status.setText(str(error))

    def wide(self):
        dialog = WideSensorDialog(self.owner, self.database)
        dialog.exec()


class WideSensorDialog(QDialog):
    def __init__(self, owner, database):
        super().__init__(owner)
        self.owner, self.database = owner, database
        self.setWindowTitle(tr("Wide to long sensor layout", "Sensores de formato ancho a largo", "Sensores de formato largo a longo"))
        self.resize(1050, 400)
        layout = QVBoxLayout(self)
        text = QLabel(tr("Import the original with Review text import first. Map each sensor below; navigation remains shared unless mapped here. Original channels and source row identities are retained in a new database. Long inputs already use the sensor role.", "Importa primero el original con Revisar importación de texto. Asigna cada sensor abajo; la navegación queda compartida salvo que se asigne aquí. Los canales originales y las filas de origen se conservan en una base nueva. El formato largo ya usa el rol sensor.", "Importe primeiro o original com Revisar importação de texto. Mapeie cada sensor abaixo; a navegação é compartilhada salvo mapeamento aqui. Canais originais e linhas de origem ficam em nova base. O formato longo já usa o papel sensor."))
        text.setWordWrap(True)
        layout.addWidget(text)
        self.table = QTableWidget(0, 9)
        self.keys = tuple("sensor_"+k for k in ("value", "bx", "by", "bz", "x", "y", "height", "time"))
        self.table.setHorizontalHeaderLabels([tr("Sensor ID", "ID sensor", "ID sensor"), "nT", "X nT", "Y nT", "Z nT", tr("Easting m", "Este m", "Leste m"), tr("Northing m", "Norte m", "Norte m"), tr("Height m", "Altura m", "Altura m"), tr("Time s", "Tiempo s", "Tempo s")])
        layout.addWidget(self.table)
        add = QPushButton(tr("Add sensor", "Añadir sensor", "Adicionar sensor"))
        add.clicked.connect(self.add_sensor)
        layout.addWidget(add)
        run = QPushButton(tr("Create long database", "Crear base larga", "Criar base longa"))
        run.clicked.connect(self.convert)
        layout.addWidget(run)
        self.status = QLabel()
        layout.addWidget(self.status)
        self.add_sensor()
        self.add_sensor()

    def add_sensor(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(str(row+1)))
        for i, key in enumerate(self.keys, 1):
            combo = QComboBox()
            combo.addItem(tr("Shared / omit", "Compartido / omitir", "Compartilhado / omitir"), None)
            for c in self.owner.store.channels(self.database):
                combo.addItem(c["name"], c["name"])
            self.table.setCellWidget(row, i, combo)

    def convert(self):
        try:
            mappings = {}
            for row in range(self.table.rowCount()):
                sensor = self.table.item(row, 0).text().strip()
                if sensor in mappings or not sensor:
                    raise ValueError(tr("Sensor IDs must be unique.", "Los ID de sensor deben ser únicos.", "IDs de sensor devem ser únicos."))
                mappings[sensor] = {key: self.table.cellWidget(row, i).currentData() for i, key in enumerate(self.keys, 1) if self.table.cellWidget(row, i).currentData()}
            store = self.owner.store
            columns = store.channels(self.database)
            by_name = {c["name"]: c for c in columns}
            for key in next(iter(mappings.values())):
                units = {by_name[m[key]]["unit"] for m in mappings.values() if key in m}
                if len(units) != 1:
                    raise ValueError(tr("Mapped sensor channels must have identical units.", "Los canales asignados deben tener unidades idénticas.", "Canais mapeados devem ter unidades idênticas."))
            versions = {c["name"]: c["version_id"] for c in columns}
            source_db = self.database

            def run(cancel, progress):
                import pandas as pd
                from ..terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions

                frame = pd.DataFrame(read_channels(store, source_db, versions))
                current = {c["name"]: c["version_id"] for c in store.channels(source_db)}
                if current != versions:
                    raise ValueError("Wide source versions changed; review mappings again.")
                normalized = normalize_sensor_layout(frame, mappings)
                path = store.root / ("sensor_import_"+uuid.uuid4().hex+".csv")
                normalized.to_csv(path, index=False)
                metadata = {c["name"]: c for c in columns}
                detected, original = survey_map_channels(store, source_db)
                role_by_name = {c["name"]: role for c in columns for role, identity in original.get("channel_roles", {}).items() if identity == c["id"] and role != "sensor"}
                for key in ("x", "y", "time"):
                    if "sensor_"+key in next(iter(mappings.values())):
                        role_by_name = {n: r for n, r in role_by_name.items() if r != key}
                        role_by_name["sensor_"+key] = key
                if "sensor_height" in next(iter(mappings.values())):
                    role_by_name = {n: r for n, r in role_by_name.items() if r not in ("height_agl", "height_ellipsoidal", "height_orthometric")}
                    height_roles = {r for c in columns for r, identity in original.get("channel_roles", {}).items() if identity == c["id"] and c["name"] in [m.get("sensor_height") for m in mappings.values()] and r.startswith("height_")}
                    if len(height_roles) == 1:
                        role_by_name["sensor_height"] = height_roles.pop()
                role_by_name["sensor_id"] = "sensor"
                specs = []
                first = next(iter(mappings.values()))
                for name in normalized:
                    source = first.get(name, name)
                    unit = metadata.get(source, {}).get("unit", "")
                    specs.append(ColumnSpec(name, "integer" if name == "source_row" else "text" if normalized[name].dtype.kind in "OUS" else "float", role_by_name.get(name, ""), unit))
                options = TextImportOptions(columns=specs, null_values=("", "NaN", "nan"))
                result = store.import_file(path, name="Sensors "+uuid.uuid4().hex[:6], text_options=options, canceled=cancel,
                                           metadata={"sensor_layout": {"source_database": source_db, "source_versions": versions, "mappings": mappings}})
                x = "sensor_x" if "sensor_x" in normalized else detected.x
                y = "sensor_y" if "sensor_y" in normalized else detected.y
                if detected.crs and x and y:
                    store.configure_geometry(result, x, y, detected.crs)
                return result

            def done(database):
                self.owner.refresh()
                self.owner.select_database(store.root, database)
                self.accept()
            self.owner.start(run, done)
        except Exception as error:
            self.status.setText(str(error))
