"""Structured survey-chain editor: channel selectors, saved recipes, no code."""

import json
from pathlib import Path
import re
import uuid

import numpy as np

from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .survey_sheet import tr
from .i18n import CONNECTED_GRAVITY_LABELS as GRAVITY_LABELS
from . import survey_job_radiometry as radiometry_ui
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.base_station_levels import MINIMUM_SHIFT_NT, base_station_levels
from ..terraworkbench_core.geomagnetism import SurveyCalendarDateError
from ..terraworkbench_core.survey_jobs import (
    create_survey_job, prepare_job_base, published_survey_grids, survey_job_channel_defaults,
    read_channels, survey_job_outputs, REQUIRED_CHANNELS, microlevel_crossover_rms,
)
from ..terraworkbench_core.gravity_tide import DEFAULT_TIDE_FACTOR, TideClockError, tide_epoch_utc
from ..terraworkbench_core.gravity_corrections import CoastalBouguerError, MARINE_WATER_DENSITY
from .host_errors import host_error
from ..terraworkbench_core.survey_job_gravity import (
    BOUGUER_STEPS, GRAVITY_STEPS, NETWORK_OUTPUTS, gravity_bouguer_roles, gravity_record_roles,
    _gravity_channel_defaults, _gravity_height_reference,
)
from ..terraworkbench_core.survey_job_radiometry import (
    RADIOMETRY_STEPS, required_radiometry_bindings,
)
from ..qgis_plugin.catalog_recipes import run_survey_job
from ..terraworkbench_core.survey_map import survey_map_channels, build_survey_map, qc_seconds_channel


def unique_chain_group_name(root, label):
    """Name a new execution without renaming any existing group."""
    names = {child.name() for child in root.children()}
    candidate = label
    counter = 2
    while candidate in names:
        candidate = f"{label} ({counter})"
        counter += 1
    return candidate

def survey_grid_defaults(store, database, channels):
    """Reuse detected traverse spacing; skip coverage geometry for this estimate."""
    spacing = survey_spacing_and_azimuth(store, database, channels).get("traverse_spacing_m")
    if spacing is not None and 0 < spacing < float("inf"):
        cell = spacing / 4
        return cell, cell * 5
    return 100., 500.


def survey_spacing_and_azimuth(store, database, channels):
    if not channels.line:
        return {}
    try:
        return build_survey_map(store, database, channels=channels,
                                boundary_builder=lambda *args: None).summary
    except (ValueError, ImportError):
        return {}


def control_mask_channels(channels):
    """Select declared boolean/mask channels, including reviewed map controls."""
    selected = []
    for channel in channels:
        name = channel["name"]
        tokens = name.lower().replace("-", "_").split("_")
        provenance = channel.get("provenance") or {}
        if isinstance(provenance, str):
            try:
                provenance = json.loads(provenance)
            except (ValueError, TypeError):
                provenance = {}
        if (channel.get("data_type", "").lower() in ("bool", "boolean")
                or "mask" in tokens or "boolean" in tokens
                or provenance.get("operation") == "reviewed_map_controls"):
            selected.append(name)
    return selected


SCOPE = (
    "Connected jobs cover magnetometry, gravity and airborne gamma spectrometry.",
    "Los trabajos conectados cubren magnetometría, gravimetría y espectrometría gamma aérea.",
    "Os trabalhos conectados cobrem magnetometria, gravimetria e espectrometria gama aérea.",
)

LABELS = {
    "despike": ("Remove sensor spikes", "Retirar picos del sensor", "Remover picos do sensor"),
    "compensation": ("Apply UAV sensor models", "Aplicar modelos de sensores UAV", "Aplicar modelos de sensores UAV"),
    "sensor_gradient": ("Synchronized sensor gradient", "Gradiente de sensores sincronizados", "Gradiente de sensores sincronizados"),
    "formula": ("Combine channels", "Combinar canales", "Combinar canais"),
    "clock": ("Normalize acquisition clock", "Normalizar reloj", "Normalizar relógio"),
    "segments": (
        "Build navigation segments",
        "Crear tramos de navegación",
        "Criar trechos de navegação",
    ),
    "qc": ("Flight QC", "QC de vuelo", "QC de voo"),
    "magnetic": ("Base, lag and heading", "Base, lag y rumbo", "Base, lag e rumo"),
    "igrf": ("Remove IGRF by date", "Retirar IGRF por fecha", "Remover IGRF por data"),
    "gravity_record": ("Gravity meter, drift, tide and Eötvös", "Gravímetro, deriva, marea y Eötvös", "Gravímetro, deriva, maré e Eötvös"),
    "gravity_normal": ("Normal gravity (GRS80)", "Gravedad normal (GRS80)", "Gravidade normal (GRS80)"),
    "gravity_free_air": ("Free-air gravity anomaly", "Anomalía gravimétrica de aire libre", "Anomalia gravimétrica ar livre"),
    "gravity_bouguer": ("Simple Bouguer anomaly", "Anomalía de Bouguer simple", "Anomalia Bouguer simples"),
    "gravity_density": ("Estimate Bouguer density", "Estimar densidad de Bouguer", "Estimar densidade Bouguer"),
    "gravity_complete": ("Complete Bouguer from DEM", "Bouguer completa con MDE", "Bouguer completa com MDE"),
    **radiometry_ui.LABELS,
    "level": (
        "Level accepted controls",
        "Nivelar con controles aceptados",
        "Nivelar com controles aceitos",
    ),
    "grid": (
        "Grid the full survey",
        "Interpolar todo el levantamiento",
        "Interpolar todo o levantamento",
    ),
    "microlevel": (
        "Directional microleveling",
        "Micronivelación direccional",
        "Micronivelamento direcional",
    ),
    "filter": (
        "Grid filter (magnetics or gravity)",
        "Filtro de grilla (magnetometría o gravimetría)",
        "Filtro de grade (magnetometria ou gravimetria)",
    ),
    "inversion": (
        "Invert and register model",
        "Invertir y registrar modelo",
        "Inverter e registrar modelo",
    ),
}
ROLES = {
    "normal": ("Normal gravity (mGal)", "Gravedad normal (mGal)", "Gravidade normal (mGal)"),
    "water_depth": ("Water depth (m, positive down)", "Profundidad de agua (m, positiva hacia abajo)", "Profundidade da água (m, positiva para baixo)"),
    "terrain_height": ("Ground height (m)", "Altura del terreno (m)", "Altura do terreno (m)"),
    "tide": ("Supplied tide to subtract (mGal)", "Marea suministrada a restar (mGal)", "Maré fornecida a subtrair (mGal)"),
    "base_repeat": ("Same-base repeat mask (0/1)", "Máscara de repeticiones en una base (0/1)", "Máscara de repetições na mesma base (0/1)"),
    "bx": ("Body X (nT)", "X del sensor (nT)", "X do sensor (nT)"),
    "by": ("Body Y (nT)", "Y del sensor (nT)", "Y do sensor (nT)"),
    "bz": ("Body Z (nT)", "Z del sensor (nT)", "Z do sensor (nT)"),
    "companion": (
        "Second sensor on the same platform (optional)",
        "Segundo sensor de la misma plataforma (opcional)",
        "Segundo sensor da mesma plataforma (opcional)",
    ),
    "value": ("Observation channel", "Canal de observaciones", "Canal de observações"),
    "reference": ("Reference channel", "Canal de referencia", "Canal de referência"),
    "base": (
        "Third channel / published base term",
        "Tercer canal / término de base publicado",
        "Terceiro canal / termo de base publicado",
    ),
    "x": ("Easting (m)", "Este (m)", "Leste (m)"),
    "y": ("Northing (m)", "Norte (m)", "Norte (m)"),
    "time": ("Clock channel", "Canal de reloj", "Canal de relógio"),
    "group": (
        "Flight grouping channel",
        "Canal de agrupación por vuelo",
        "Canal de agrupamento por voo",
    ),
    "flight": ("Flight channel (optional)", "Canal de vuelo (opcional)", "Canal de voo (opcional)"),
    "line": (
        "Navigation line channel",
        "Canal de línea de navegación",
        "Canal de linha de navegação",
    ),
    "sensor": (
        "Sensor channel (optional)",
        "Canal de sensor (opcional)",
        "Canal de sensor (opcional)",
    ),
    "date": (
        "Acquisition date channel (optional)",
        "Canal de fecha (opcional)",
        "Canal de data (opcional)",
    ),
    "height": (
        "Absolute elevation (m)",
        "Altura absoluta (m)",
        "Altitude absoluta (m)",
    ),
    "clearance": (
        "Terrain clearance (m, optional)",
        "Despeje sobre el terreno (m, opcional)",
        "Altura livre sobre o terreno (m, opcional)",
    ),
    "station": ("Station ID", "ID de estación", "ID da estação"),
    "circuit": ("Circuit or drift segment ID", "ID de circuito o tramo de deriva", "ID do circuito ou trecho de deriva"),
    "reading_std": ("Reading standard error (mGal)", "Error estándar de lectura (mGal)", "Erro padrão da leitura (mGal)"),
    "flight_height": GRAVITY_LABELS["flight_height"],
    "geoid_height": GRAVITY_LABELS["geoid_height"],
    "azimuth": (
        "Azimuth channel (optional)",
        "Canal de azimut (opcional)",
        "Canal de azimute (opcional)",
    ),
    "transverse_gradient": ("Optional transverse gradient (nT/m)", "Gradiente transversal opcional (nT/m)",
                            "Gradiente transversal opcional (nT/m)"),
    "control": (
        "Reviewed control mask",
        "Máscara de controles revisados",
        "Máscara de controles revisados",
    ),
}
INPUTS = {
    **{op: roles for op, (roles, _) in GRAVITY_STEPS.items()},
    **{op: req + opt for op, (req, opt, _) in RADIOMETRY_STEPS.items()},
    "gravity_record": ("value", "tide", "time", "base_repeat", "x", "y", "line", "height",
                       "station", "circuit", "reading_std", "flight_height", "geoid_height"),
    "despike": ("value", "companion", "time", "line"),
    "compensation": ("value", "bx", "by", "bz", "time", "sensor", "date"),
    "sensor_gradient": ("value", "sensor", "date", "time", "x", "y", "height"),
    "formula": ("value", "reference", "base"),
    "clock": ("time", "date"),
    "segments": ("x", "y", "time", "group"),
    "qc": ("value", "x", "y", "time", "line", "clearance"),
    "magnetic": ("value", "time", "line", "sensor", "date", "azimuth", "x", "y"),
    "igrf": ("value", "x", "y", "height", "date"),
    "level": ("value", "x", "y", "line", "control", "height"),
    "grid": ("value", "x", "y", "sensor", "line", "control", "time", "flight", "transverse_gradient"),
    "microlevel": ("value", "x", "y", "line"),
    "filter": ("x", "y"),
    "inversion": ("value", "x", "y", "height"),
}


def job_error(error):
    """Translate actionable acquisition causes while retaining engine diagnostics."""
    if isinstance(error, SurveyCalendarDateError):
        channel = error.channel or tr("constant date", "fecha constante", "data constante")
        return tr(
            "Invalid date {value!r} in {channel}. Use YYYY-MM-DD or YYYYMMDD (YYYY/MM/DD is also valid).",
            "Fecha no válida {value!r} en {channel}. Usa AAAA-MM-DD o AAAAMMDD (también se admite AAAA/MM/DD).",
            "Data inválida {value!r} em {channel}. Use AAAA-MM-DD ou AAAAMMDD (AAAA/MM/DD também é aceito).",
        ).format(channel=channel, value=error.value)
    message = str(error)
    if message in radiometry_ui.HEIGHT_ERRORS:
        return radiometry_ui.height_error(message)
    if isinstance(error, CoastalBouguerError) or message.startswith("Gravity input "):
        return host_error(error)
    if isinstance(error, TideClockError):
        return tr(
            "Enter the tide clock origin in ISO 8601 with Z or an explicit UTC offset.",
            "Indica el origen del reloj de marea en ISO 8601 con Z o un desfase UTC explícito.",
            "Informe a origem do relógio de maré em ISO 8601 com Z ou um deslocamento UTC explícito.",
        )
    if "gravity network" in message.lower():
        explanation = tr(
            "Review the fixed bases, circuit ties, repeated stations and reading errors.",
            "Revisa las bases fijas, los enlaces entre circuitos, las estaciones repetidas y los errores de lectura.",
            "Revise as bases fixas, as ligações entre circuitos, as estações repetidas e os erros de leitura.",
        )
    elif "DEM" in message or "Terrain cell" in message:
        explanation = tr(
            "Review the DEM file, projected CRS, vertical datum, coverage and cell budget.",
            "Revisa el archivo MDE, SRC proyectado, datum vertical, cobertura y límite de celdas.",
            "Revise o arquivo MDE, SRC projetado, datum vertical, cobertura e limite de células.",
        )
    elif any(term in message for term in ("gravity base", "stationary base", "Eotvos", "drift rate")):
        explanation = tr(
            "Review time in seconds, repeat coverage at a single base, and ordered projected lines for Eötvös.",
            "Revisa el tiempo en segundos, la cobertura de repeticiones en una misma base y las líneas proyectadas y ordenadas para Eötvös.",
            "Revise o tempo em segundos, a cobertura das repetições em uma só base e as linhas projetadas e ordenadas para Eötvös.",
        )
    elif "absolute terrestrial gravity" in message:
        explanation = tr(
            "Select absolute gravity in mGal. Tie relative readings to known base gravity before free-air reduction.",
            "Selecciona gravedad absoluta en mGal. Vincula las lecturas relativas a la gravedad conocida de base antes de reducir a aire libre.",
            "Selecione gravidade absoluta em mGal. Vincule leituras relativas à gravidade conhecida da base antes de reduzir a ar livre.",
        )
    elif any(term in message for term in ("Gravity input", "gravity step", "mGal/m", "kg/m3")):
        explanation = tr(
            "Review gravity in mGal, heights in metres, and densities in kg/m³.",
            "Revisa la gravedad en mGal, alturas en metros y densidades en kg/m³.",
            "Revise a gravidade em mGal, altitudes em metros e densidades em kg/m³.",
        )
    elif "known lag" in message:
        explanation = tr("Use one source for the lag: a known value with its test, or an accepted calibration.", "Usa una sola fuente para el lag: un valor conocido con su ensayo o una calibración aceptada.", "Use uma só fonte para o lag: um valor conhecido com seu ensaio ou uma calibração aceita.")
    elif "compensation calibration missing" in message or "compensation model" in message:
        explanation = tr("Select an accepted compensation model for every sensor and acquisition date.", "Selecciona un modelo de compensación aceptado para cada sensor y fecha de adquisición.", "Selecione um modelo de compensação aceito para cada sensor e data de aquisição.")
    elif "excitation" in message or "orientation coverage" in message:
        explanation = tr("The maneuver does not constrain this model. Review orientation coverage and the independent reference.", "La maniobra no permite determinar este modelo. Revisa la cobertura de orientaciones y la referencia independiente.", "A manobra não permite determinar este modelo. Revise a cobertura de orientações e a referência independente.")
    elif "temporal coverage" in message:
        explanation = tr(
            "The base does not cover every survey time. Select the missing station interval; extrapolation is forbidden.",
            "La base no cubre todos los tiempos del levantamiento. Selecciona el intervalo de estación faltante; no se permite extrapolar.",
            "A base não cobre todos os tempos do levantamento. Selecione o intervalo de estação ausente; extrapolação não é permitida.",
        )
    elif "interior temporal gap" in message:
        explanation = tr(
            "A base gap contains survey observations. Supply the missing records or review the allowed gap.",
            "Un hueco de la base contiene observaciones del levantamiento. Aporta los registros faltantes o revisa el hueco permitido.",
            "Uma lacuna da base contém observações do levantamento. Forneça os registros ausentes ou revise a lacuna permitida.",
        )
    elif "same normalized" in message or "clock" in message.lower():
        explanation = tr(
            "Review both declared clocks and normalize them to continuous GPS seconds; no automatic clock offset is inferred.",
            "Revisa ambos relojes declarados y normalízalos a segundos GPS continuos; no se infiere un desfase automático.",
            "Revise os dois relógios declarados e normalize para segundos GPS contínuos; nenhum deslocamento automático é inferido.",
        )
    else:
        explanation = tr(
            "The job stopped. Review the selected channels, versions and parameters. Technical detail:",
            "El trabajo se detuvo. Revisa canales, versiones y parámetros seleccionados. Detalle técnico:",
            "O trabalho parou. Revise canais, versões e parâmetros selecionados. Detalhe técnico:",
        )
    return explanation + "\n" + message


def step_channel_defaults(rows, detected, metadata, previous, operation):
    """Share the normal editor defaults with the guided checklist."""
    preferred = survey_job_channel_defaults(rows, detected, metadata, previous, operation) if detected else {}
    if operation in GRAVITY_STEPS or operation in ("level", "grid"):
        preferred = _gravity_channel_defaults(rows, operation, preferred)
    if operation in RADIOMETRY_STEPS:
        radiometry_ui.channel_defaults(rows, previous, operation, preferred)
    if operation == "qc" and detected:
        preferred["time"] = qc_seconds_channel(detected, rows)
        preferred["clearance"] = next((
            row["name"] for row in rows
            if row["name"].casefold() == "altrad_heli" and row["unit"].casefold() == "m"
        ), None)
    return preferred


class SurveyStepDialog(QDialog):
    def __init__(self, owner, operation, previous):
        super().__init__(owner)
        self.operation, self.previous, self.owner = operation, previous, owner
        self.setWindowTitle(tr(*LABELS[operation]))
        from .quantities import quantity_help
        self.setToolTip(quantity_help())
        self.setToolTip(self.toolTip() + "\n" + tr(*SCOPE))
        self.resize(720, 750)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        self.outer = outer
        self.form = QFormLayout(page)
        scroll.setWidget(page)
        outer.addWidget(scroll)
        self.fields, self.parameters = {}, {}
        rows = owner.store.channels(owner.database) if owner is not None else []
        names = [c["name"] for c in rows]
        for step in previous:
            names += [f"@{step['id']}.{key}" for key in survey_job_outputs(step)]
        detected, metadata = survey_map_channels(owner.store, owner.database) if owner is not None else (None, {})
        preferred = step_channel_defaults(rows, detected, metadata, previous, operation)
        display = {c["name"]: c.get("display_name", c["name"]) for c in rows}
        gravity = operation in GRAVITY_STEPS
        radiometry = operation in RADIOMETRY_STEPS
        roles = INPUTS[operation] + (("water_depth",) if operation in BOUGUER_STEPS else ())
        for role in roles:
            combo = self.fields[role] = QComboBox()
            optional = role in ("date", "sensor", "azimuth", "group", "clearance", "flight", "companion") or (
                operation == "grid" and role in ("line", "time", "transverse_gradient")
            ) or (
                role == "base" and operation == "formula"
            )
            if optional or ((gravity or radiometry) and role not in REQUIRED_CHANNELS[operation]):
                combo.addItem(
                    tr(
                        "Not supplied / explicit constant",
                        "No suministrado / constante explícita",
                        "Não fornecido / constante explícita",
                    ),
                    None,
                )
            if operation == "qc" and role == "time":
                combo.addItem(
                    tr("Choose a clock in seconds", "Elige un reloj en segundos", "Escolha um relógio em segundos"),
                    None,
                )
            elif gravity or (radiometry and role in REQUIRED_CHANNELS[operation]) or (
                not optional and role in ("value", "x", "y", "height")
            ):
                combo.addItem(tr("Choose a channel", "Elige un canal", "Escolha um canal"), None)
            candidates = control_mask_channels(rows) if role == "control" else names
            for name in candidates:
                combo.addItem(display.get(name, name), name)
            if preferred.get(role) and combo.findData(preferred[role]) >= 0:
                combo.setCurrentIndex(combo.findData(preferred[role]))
            labels = (radiometry_ui.RATIO_ROLES.get(role) if operation == "rad_ratios" else None)
            if labels is None:
                labels = radiometry_ui.ROLES.get(role) if radiometry else None
            if labels is None:
                labels = ROLES[role]
            if gravity and role == "value":
                labels = (
                    ("Calibrated meter reading (mGal)", "Lectura calibrada (mGal)", "Leitura calibrada (mGal)")
                    if operation == "gravity_record" else
                    ("Absolute gravity (mGal)", "Gravedad absoluta (mGal)", "Gravidade absoluta (mGal)")
                    if operation == "gravity_free_air" else
                    ("Free-air anomaly (mGal)", "Anomalía de aire libre (mGal)", "Anomalia ar livre (mGal)")
                )
            if gravity and role == "time":
                labels = ("Acquisition time (s)", "Tiempo de adquisición (s)", "Tempo de aquisição (s)")
            if gravity and role in ("x", "y") and operation in ("gravity_record", "gravity_normal"):
                labels = (("Survey X", "X del levantamiento", "X do levantamento") if role == "x"
                          else ("Survey Y", "Y del levantamiento", "Y do levantamento"))
            self.form.addRow(tr(*labels), combo)
        self.crs = (detected.crs or "") if detected else ""
        if gravity:
            self.gravity_form()
        elif radiometry:
            radiometry_ui.form(self, rows)
        elif operation == "formula":
            self.choice(
                "template",
                ("Arithmetic operation", "Operación aritmética", "Operação aritmética"),
                [
                    (
                        "subtract",
                        (
                            "Observed − reference",
                            "Observado − referencia",
                            "Observado − referência",
                        ),
                    ),
                    (
                        "base_station",
                        (
                            "Observed − base variation, one reference per station",
                            "Observado − variación de base, una referencia por estación",
                            "Observado − variação da base, uma referência por estação",
                        ),
                    ),
                    (
                        "add",
                        (
                            "Observed + reference",
                            "Observado + referencia",
                            "Observado + referência",
                        ),
                    ),
                    (
                        "published",
                        (
                            "Published corrected + reference − published base",
                            "Corregido publicado + referencia − base publicada",
                            "Corrigido publicado + referência − base publicada",
                        ),
                    ),
                    (
                        "vector",
                        (
                            "Vector magnitude from three components",
                            "Módulo vectorial de tres componentes",
                            "Módulo vetorial de três componentes",
                        ),
                    ),
                ],
            )
            self.base_levels_note()
            self.fields["reference"].currentIndexChanged.connect(self.review_base_channel)
            self.parameters["template"].currentIndexChanged.connect(self.review_base_channel)
            self.review_base_channel()
        elif operation == "clock":
            self.choice(
                "scale",
                ("Source clock", "Reloj de origen", "Relógio de origem"),
                [(s, (s, s, s)) for s in ("GPS", "UTC", "POSIX")],
            )
            self.choice(
                "unit",
                ("Source unit", "Unidad de origen", "Unidade de origem"),
                [("s", ("s", "s", "s")), ("ms", ("ms", "ms", "ms"))],
            )
        elif operation == "segments":
            self.text_field(
                "group",
                (
                    "Constant flight if no grouping channel",
                    "Vuelo constante si no hay canal de agrupación",
                    "Voo constante sem canal de agrupamento",
                ),
            )
            self.number(
                "max_gap_seconds",
                (
                    "Maximum time gap (s)",
                    "Hueco temporal máximo (s)",
                    "Lacuna temporal máxima (s)",
                ),
                2,
            )
            self.number(
                "maximum_turn",
                (
                    "Split before turns above (degrees)",
                    "Separar antes de giros mayores (grados)",
                    "Separar antes de curvas acima de (graus)",
                ),
                35,
            )
        elif operation == "qc":
            for key, label, value in [
                (
                    "maximum_time_gap",
                    (
                        "Maximum interval (s)",
                        "Intervalo máximo (s)",
                        "Intervalo máximo (s)",
                    ),
                    2,
                ),
                (
                    "maximum_spacing",
                    (
                        "Maximum sample distance (m); 0 off",
                        "Distancia máxima entre muestras (m); 0 desactiva",
                        "Distância máxima entre amostras (m); 0 desativa",
                    ),
                    0,
                ),
                (
                    "minimum_speed",
                    (
                        "Minimum speed (m/s); 0 off",
                        "Velocidad mínima (m/s); 0 desactiva",
                        "Velocidade mínima (m/s); 0 desativa",
                    ),
                    0,
                ),
                (
                    "maximum_speed",
                    (
                        "Maximum speed (m/s); 0 off",
                        "Velocidad máxima (m/s); 0 desactiva",
                        "Velocidade máxima (m/s); 0 desativa",
                    ),
                    0,
                ),
                (
                    "maximum_turn",
                    (
                        "Maximum turn (degrees)",
                        "Giro máximo (grados)",
                        "Curva máxima (graus)",
                    ),
                    35,
                ),
                (
                    "maximum_clearance",
                    (
                        "Maximum clearance (m); 0 off",
                        "Despeje máximo (m); 0 desactiva",
                        "Altura livre máxima (m); 0 desativa",
                    ),
                    0,
                ),
                (
                    "maximum_value_rate",
                    (
                        "Maximum field rate (nT/s); 0 off",
                        "Tasa máxima del campo (nT/s); 0 desactiva",
                        "Taxa máxima do campo (nT/s); 0 desativa",
                    ),
                    0,
                ),
            ]:
                self.number(key, label, value)
        elif operation == "despike":
            self.number("minimum_nt", ("Smallest fourth difference (nT)", "Cuarta diferencia mínima (nT)", "Quarta diferença mínima (nT)"), 10)
            self.number("ratio", ("Times the local level", "Veces el nivel local", "Vezes o nível local"), 15)
            self.number("maximum_samples", ("Longest event to repair (samples)", "Evento más largo a reparar (muestras)", "Evento mais longo a reparar (amostras)"), 30)
            self.number("max_gap_seconds", ("Maximum clock gap (s)", "Hueco máximo del reloj (s)", "Lacuna máxima do relógio (s)"), 2)
            self.note(("Choose the second sensor when the platform has two. Geology nearly cancels between them, and the healthy sensor guides the repair. Run the step once per sensor, on the raw channels. Flag 1 marks repaired rows. Flag 2 marks level shifts, long events and line ends, which keep their values for review in the profile.",
                       "Elige el segundo sensor si la plataforma lleva dos. La geología casi se cancela entre ambos y el sensor sano guía la reparación. Ejecuta el paso una vez por sensor, sobre los canales crudos. La bandera 1 marca filas reparadas. La bandera 2 marca escalones, eventos largos y extremos de línea, que conservan su valor para revisarlos en el perfil.",
                       "Escolha o segundo sensor se a plataforma tiver dois. A geologia quase se cancela entre eles e o sensor sadio guia o reparo. Execute a etapa uma vez por sensor, sobre os canais brutos. A marca 1 indica linhas reparadas. A marca 2 indica degraus, eventos longos e extremos de linha, que mantêm o valor para revisão no perfil."))
        elif operation == "compensation":
            self.number("max_gap_seconds", ("Maximum clock gap (s)", "Hueco máximo del reloj (s)", "Lacuna máxima do relógio (s)"), 2)
            self.text_field("sensor", ("Explicit sensor if no role", "Sensor explícito si no hay rol", "Sensor explícito sem papel"))
            self.text_field("date", ("Explicit acquisition date", "Fecha explícita de adquisición", "Data explícita de aquisição"))
            self.calibrations = QListWidget()
            self.calibrations.setSelectionMode(qt_enum(self.calibrations, "SelectionMode", "MultiSelection"))
            for path in self.calibration_paths():
                record = json.loads(path.read_text(encoding="utf-8"))
                if record.get("result", {}).get("kind") == "compensation":
                    d = record["result"]["diagnostics"]
                    source = record["input_versions"]
                    item = f"{record['sensor']} · {record['date']} · {d['identifiable_condition']:.5g} · {', '.join(source)} · {path.name}"
                    self.calibrations.addItem(item)
                    self.calibrations.item(self.calibrations.count() - 1).setData(256, [
                        record["sensor"], record["date"], record["created"], list(source)])

            def suggest_models():
                """Select the newest model fitted on this channel for each sensor and date."""
                name, newest = self.fields["value"].currentData(), {}
                for index in range(self.calibrations.count()):
                    sensor, day, created, sources = self.calibrations.item(index).data(256)
                    if name in sources and created >= newest.get((sensor, day), ("",))[0]:
                        newest[sensor, day] = created, index
                chosen = {index for _, index in newest.values()}
                for index in range(self.calibrations.count()):
                    self.calibrations.item(index).setSelected(index in chosen)

            self.fields["value"].currentIndexChanged.connect(suggest_models)
            suggest_models()
            self.form.addRow(tr("Accepted sensor/date models: condition", "Modelos aceptados por sensor/fecha: condición", "Modelos aceitos por sensor/data: condição"), self.calibrations)
            self.note(("Select one model for every sensor/date. Missing or mismatched models are rejected. Compare raw, removed and corrected channels on the map and profile by sensor; a lower RMS is not validation.", "Selecciona un modelo por cada sensor/fecha. Se rechazan modelos ausentes o de otro sensor. Compara canales crudos, retirados y corregidos en mapa y perfil por sensor; bajar RMS no es validación.", "Selecione um modelo para cada sensor/data. Modelos ausentes ou de outro sensor são rejeitados. Compare canais brutos, removidos e corrigidos no mapa e perfil por sensor; reduzir RMS não é validação."))
        elif operation == "sensor_gradient":
            self.text_field("date", ("Explicit date if no channel", "Fecha explícita si no hay canal", "Data explícita sem canal"))
            self.text_field("sensor_a", ("Sensor A ID", "ID sensor A", "ID sensor A"))
            self.text_field("sensor_b", ("Sensor B ID", "ID sensor B", "ID sensor B"))
            self.number("minimum_baseline", ("Minimum baseline (m)", "Separación mínima (m)", "Separação mínima (m)"), 0.01)
            self.note(("Exact normalized time/date pairs only. Use real sensor positions and common height datum. Result is (B-A)/distance along A to B, placed on A rows, not a full gradient vector. Unmatched samples remain NULL.", "Solo pares de fecha/tiempo normalizado exactos. Usa posiciones reales de los sensores y el mismo datum de altura. El resultado es (B-A)/distancia de A a B, en filas A; no es un vector gradiente completo. Muestras sin pareja quedan NULL.", "Apenas pares exatos de data/tempo normalizado. Use posições reais dos sensores e mesmo datum vertical. Resultado (B-A)/distância de A para B, nas linhas A; não é vetor gradiente completo. Amostras sem par ficam NULL."))
        elif operation == "magnetic":
            self.number(
                "max_gap_seconds",
                (
                    "Maximum interpolation gap (s)",
                    "Hueco máximo de interpolación (s)",
                    "Lacuna máxima de interpolação (s)",
                ),
                2,
            )
            self.text_field(
                "sensor",
                (
                    "Explicit sensor if no channel",
                    "Sensor explícito si no hay canal",
                    "Sensor explícito sem canal",
                ),
            )
            self.text_field(
                "date",
                (
                    "Explicit date YYYY-MM-DD",
                    "Fecha explícita AAAA-MM-DD",
                    "Data explícita AAAA-MM-DD",
                ),
            )
            self.number("known_lag", ("Known lag (s), 0 disables it", "Lag conocido (s), 0 lo desactiva", "Lag conhecido (s), 0 desativa"), 0)
            self.text_field("known_lag_evidence", ("Lag test or report that supports it", "Ensayo de lag o informe que lo respalda", "Ensaio de lag ou relatório que o sustenta"))
            self.parameters["known_lag"].setToolTip(tr(
                "Positive corrects a late response by sampling input(t + lag). It applies to every row of this step. Use accepted calibrations instead when the lag changes by sensor or date.",
                "Un valor positivo corrige una respuesta tardía tomando entrada(t + lag). Se aplica a todas las filas del paso. Usa calibraciones aceptadas si el lag cambia por sensor o fecha.",
                "Um valor positivo corrige uma resposta tardia amostrando entrada(t + lag). Aplica-se a todas as linhas da etapa. Use calibrações aceitas se o lag mudar por sensor ou data.",
            ))
            self.choice(
                "heading_frame",
                ("Azimuth reference", "Referencia del azimut", "Referência do azimute"),
                [
                    ("true", ("True north", "Norte verdadero", "Norte verdadeiro")),
                    ("grid", ("Grid north", "Norte de cuadrícula", "Norte da grade")),
                ],
            )
            self.calibrations = QListWidget()
            self.calibrations.setSelectionMode(
                qt_enum(self.calibrations, "SelectionMode", "MultiSelection")
            )
            for path in self.calibration_paths():
                record = json.loads(path.read_text(encoding="utf-8"))
                if record.get("result", {}).get("kind") == "compensation":
                    continue
                self.calibrations.addItem(
                    f"{record['sensor']} · {record['date']} · {record['result']['kind']} · {path.name}"
                )
            self.form.addRow(
                tr(
                    "Accepted calibrations only",
                    "Solo calibraciones aceptadas",
                    "Apenas calibrações aceitas",
                ),
                self.calibrations,
            )
            self.base_stations = []
            self.base_label = QLabel(
                tr(
                    "No separate base supplied",
                    "Sin base separada suministrada",
                    "Sem base separada fornecida",
                )
            )
            self.form.addRow(self.base_label)
            add = QPushButton(
                tr(
                    "Add workspace base station…",
                    "Añadir estación base del workspace…",
                    "Adicionar estação base do workspace…",
                )
            )
            add.clicked.connect(self.add_base)
            self.form.addRow(add)
            self.number(
                "base_reference",
                (
                    "Explicit base reference (nT)",
                    "Referencia explícita de base (nT)",
                    "Referência explícita da base (nT)",
                ),
                50000,
            )
            self.choice(
                "base_reference_mode",
                ("Base reference", "Referencia de base", "Referência da base"),
                [
                    (
                        "median",
                        (
                            "Median of selected station observations",
                            "Mediana de las observaciones de base seleccionadas",
                            "Mediana das observações de base selecionadas",
                        ),
                    ),
                    (
                        "per_station",
                        (
                            "One median per detected station",
                            "Una mediana por estación detectada",
                            "Uma mediana por estação detectada",
                        ),
                    ),
                    (
                        "specified",
                        (
                            "Explicit nT value",
                            "Valor explícito en nT",
                            "Valor explícito em nT",
                        ),
                    ),
                ],
            )
            self.base_levels_note()
            self.parameters["base_reference_mode"].currentIndexChanged.connect(self.review_base_stations)
            self.number(
                "base_gap",
                (
                    "Maximum base gap (s)",
                    "Hueco máximo de base (s)",
                    "Lacuna máxima da base (s)",
                ),
                2,
            )
            self.base_mean = QCheckBox(
                tr(
                    "I accept averaging repeated base timestamps",
                    "Acepto promediar tiempos repetidos de base",
                    "Aceito calcular a média dos horários repetidos da base",
                )
            )
            self.form.addRow(self.base_mean)
        elif operation == "igrf":
            self.text_field(
                "date",
                (
                    "Constant date only if no date channel (YYYY-MM-DD)",
                    "Fecha constante solo sin canal de fecha (AAAA-MM-DD)",
                    "Data constante apenas sem canal de data (AAAA-MM-DD)",
                ),
            )
            self.note(
                (
                    "Height must be ellipsoidal metres, not AGL.",
                    "La altura debe ser elipsoidal en metros, no AGL.",
                    "A altitude deve ser elipsoidal em metros, não AGL.",
                )
            )
        elif operation == "level":
            self.choice("method", ("Leveling method", "Método de nivelación", "Método de nivelamento"), (
                ("constant", ("Constant per line", "Constante por línea", "Constante por linha")),
                ("variable", ("Variable along the line", "Variable a lo largo de la línea",
                              "Variável ao longo da linha")),
            ))
            if not self.fields["control"].count():
                self.note((
                    "No reviewed control mask is available. Select real tie lines on the survey map and accept them in Controls, lag and heading before leveling. Observation channels cannot serve as masks.",
                    "No hay una máscara de controles revisados. Selecciona líneas de control reales en el mapa y acéptalas en Controles, lag y rumbo antes de nivelar. Los canales de observación no sirven como máscaras.",
                    "Não há máscara de controles revisados. Selecione linhas de controle reais no mapa e aceite em Controles, lag e rumo antes de nivelar. Canais de observação não servem como máscaras.",
                ))
            self.number(
                "outlier_sigma",
                (
                    "Robust rejection sigma",
                    "Sigma de rechazo robusto",
                    "Sigma de rejeição robusta",
                ),
                4.5,
            )
            self.number(
                "neighbor_weight",
                ("Weight on offset differences between adjacent flight lines",
                 "Peso de las diferencias de ajuste entre vuelos contiguos",
                 "Peso das diferenças de ajuste entre linhas de voo adjacentes"),
                0.0,
            )
            self.note((
                "Zero keeps the historical fit. Positive weights penalize offset jumps between adjacent, overlapping flight lines.",
                "Cero conserva el ajuste histórico. Un peso positivo penaliza los saltos de ajuste entre vuelos contiguos con solape.",
                "Zero mantém o ajuste histórico. Um peso positivo penaliza saltos de ajuste entre linhas de voo adjacentes com sobreposição.",
            ))
            self.note((
                "Variable mode uses observation height in metres on a common vertical datum, with reliable controls reserved for validation. Neighbor weight and rejection sigma apply to constant mode.",
                "El modo variable usa la altura de observación en metros con un datum vertical común y reserva controles fiables para validar. El peso de vecindad y el sigma de rechazo se aplican al modo constante.",
                "O modo variável usa a altitude de observação em metros com datum vertical comum e reserva controles confiáveis para validação. O peso de vizinhança e o sigma de rejeição se aplicam ao modo constante.",
            ))
            self.note(
                (
                    "Only the explicitly accepted map-control mask is used. Unconstrained rows stay NULL.",
                    "Solo se usa la máscara de controles aceptada en el mapa. Las filas sin solución quedan NULL.",
                    "Apenas a máscara de controles aceita no mapa é usada. Linhas sem solução ficam NULL.",
                )
            )
        elif operation == "grid":
            self.choice(
                "method", ("Support interpolation", "Interpolación de apoyo", "Interpolação de apoio"),
                [("idw", ("IDW", "IDW", "IDW")),
                 ("minimum_curvature", GRAVITY_LABELS["minimum_curvature"]),
                 ("traverse_cubic", ("Bidirectional natural cubic on traverses",
                                     "Cúbico natural bidireccional en líneas de vuelo",
                                     "Cúbica natural bidirecional em linhas de voo")),
                 ("traverse_pchip", ("Bidirectional PCHIP on traverses",
                                    "PCHIP bidireccional solo con vuelos",
                                    "PCHIP bidirecional nas linhas de voo"))],
            )
            if preferred.get("line") and self.fields["control"].currentData():
                method = self.parameters["method"]
                method.setCurrentIndex(method.findData("traverse_cubic"))
            self.number("working_factor", ("Working subdivisions per output cell",
                                           "Subdivisiones de trabajo por celda de salida",
                                           "Subdivisões de trabalho por célula de saída"), 4)
            self.parameters["working_factor"].setDecimals(0)
            self.parameters["working_factor"].setRange(1, 4)
            self.number("grid_line_azimuth", ("Traverse azimuth (degrees)", "Azimut de vuelo (grados)",
                                            "Azimute de voo (graus)"), -1)
            azimuth_field = self.parameters["grid_line_azimuth"]
            azimuth_field.setRange(-1, 360)
            azimuth_field.setSpecialValueText(tr("Estimated", "Estimado", "Estimado"))
            cell, radius = survey_grid_defaults(owner.store, owner.database, detected) if owner is not None else (0, 0)
            self.text_field("sensor_filter", ("Only this sensor ID (blank: all)", "Solo este ID sensor (vacío: todos)", "Apenas este ID sensor (vazio: todos)"))
            self.number(
                "cell_size",
                ("Grid cell (m)", "Celda de grilla (m)", "Célula da grade (m)"),
                cell,
            )
            self.number(
                "search_radius",
                (
                    "Finite support radius (m)",
                    "Radio de soporte finito (m)",
                    "Raio de suporte finito (m)",
                ),
                radius,
            )
            self.number(
                "neighbours", ("IDW neighbours", "Vecinos IDW", "Vizinhos IDW"), 8
            )
            for key, labels, value in (
                ("blanking_distance", ("Blanking distance (m)", "Distancia de blanqueo (m)", "Distância de máscara (m)"), max(500, 8 * cell)),
                ("max_line_gap", ("Maximum interline gap (m)", "Hueco máximo entre líneas (m)", "Lacuna máxima entre linhas (m)"), max(500, 10 * cell)),
                ("max_sample_gap", ("Maximum sample gap (m)", "Hueco máximo entre muestras (m)", "Lacuna máxima entre amostras (m)"), 100),
            ):
                self.number(key, labels, value)
                self.parameters[key].setMinimum(0)
            self.number("tension", GRAVITY_LABELS["tension"], 0)
            self.parameters["tension"].setRange(0, 1)
            self.number("max_iterations", GRAVITY_LABELS["max_iterations"], 100)
            self.parameters["max_iterations"].setDecimals(0)
            self.parameters["max_iterations"].setMinimum(1)
            self.choice("convex_hull", GRAVITY_LABELS["convex_hull"], [
                (False, ("No", "No", "Não")), (True, ("Yes", "Sí", "Sim")),
            ])
            radiometry_ui.ternary_form(self, rows, previous)
            radiometry_ui.grid_form(self)
            self.parameters["method"].currentIndexChanged.connect(self.refresh_grid_fields)
            self.parameters["pre_grid_smooth"].currentIndexChanged.connect(self.refresh_grid_fields)
            self.refresh_grid_fields()
        if operation in ("filter", "microlevel"):
            grid_steps = {s["id"]: s for s in previous if s["operation"] in ("grid", "microlevel", "filter")}
            candidates = [
                (step_id, (step_id,) * 3) for step_id in reversed(grid_steps)
            ]
            if operation == "microlevel" and owner is not None:
                candidates.extend((grid, (
                    f'Published · {grid["name"]}', f'Publicada · {grid["name"]}',
                    f'Publicada · {grid["name"]}',
                )) for grid in published_survey_grids(owner.store, owner.database, self.crs))
            self.choice(
                "grid_step",
                (
                    "Support grid",
                    "Grilla de apoyo",
                    "Grade de apoio",
                ),
                candidates,
            )
            if not candidates:
                self.parameters["grid_step"].addItem(self.no_grid_message(), None)
                self.parameters["grid_step"].setEnabled(False)
        if operation == "microlevel":
            grid_selector = self.parameters["grid_step"]

            def suggest_observation():
                source = grid_selector.currentData()
                if isinstance(source, dict):
                    observation = source.get("observation")
                elif source:
                    upstream = grid_steps[source]
                    while "value" not in upstream["channels"] and upstream.get("parameters", {}).get("grid_step") in grid_steps:
                        upstream = grid_steps[upstream["parameters"]["grid_step"]]
                    observation = upstream["channels"].get("value")
                else:
                    return
                index = self.fields["value"].findData(observation)
                if index >= 0:
                    self.fields["value"].setCurrentIndex(index)

            grid_selector.currentIndexChanged.connect(suggest_observation)
            suggest_observation()
            from ..terraworkbench_core.microlevel import suggest_microlevel_wavelengths

            summary = (survey_spacing_and_azimuth(owner.store, owner.database, detected)
                       if owner is not None else {})
            azimuth = summary.get("traverse_azimuth_deg")
            spacing = summary.get("traverse_spacing_m")
            across, along = suggest_microlevel_wavelengths(spacing)
            from ..terraworkbench_core.microlevel import suggest_microlevel_controls
            _, width = suggest_microlevel_controls([], spacing)
            permitted = {row["name"]: row for row in rows}
            cap_label = ("Maximum correction (field units)", "Corrección máxima (unidades del campo)",
                         "Correção máxima (unidades do campo)")
            self.number("maximum_correction", cap_label, -1)
            cap = self.parameters["maximum_correction"]
            cap.setMinimum(-1)
            cap.setSpecialValueText(tr("Automatic proposal (per-line medians)", "Propuesta automática (medianas por línea)",
                                       "Proposta automática (medianas por linha)"))
            self.number("along_smoothing", ("Along-line smoothing FWHM (m)", "Suavizado longitudinal FWHM (m)",
                                           "Suavização longitudinal FWHM (m)"), width)
            self.parameters["along_smoothing"].setMinimum(0)
            crossover = QLabel()
            crossover.setWordWrap(True)
            self.form.addRow(crossover)

            def show_crossover():
                rms = microlevel_crossover_rms(permitted, self.fields["value"].currentData())
                advice = tr(
                    "Start with the automatic proposal. If flight-parallel bands remain, try 1.5 times its value.",
                    "Empiece con la propuesta automática. Si quedan franjas paralelas al vuelo, pruebe 1,5 veces su valor.",
                    "Comece com a proposta automática. Se restarem faixas paralelas ao voo, tente 1,5 vez o valor.",
                )
                cap.setToolTip(advice if rms is None else advice + "\n" + tr(
                    "Post-leveling crossover RMS · {rms:.4g} field units",
                    "RMS de cruces tras nivelar · {rms:.4g} unidades del campo",
                    "RMS de cruzamentos após o nivelamento · {rms:.4g} unidades do campo",
                ).format(rms=rms))
                crossover.setText("" if rms is None else tr(
                    "Data proposal is limited by the crossover RMS ({rms:.4g} field units).",
                    "La propuesta de los datos queda limitada por el RMS de cruces ({rms:.4g} unidades del campo).",
                    "A proposta dos dados é limitada pelo RMS dos cruzamentos ({rms:.4g} unidades do campo).",
                ).format(rms=rms))

            self.fields["value"].currentIndexChanged.connect(show_crossover)
            show_crossover()
            for key, label, value in [
                (
                    "line_azimuth",
                    (
                        "Grid line azimuth (degrees)",
                        "Azimut de líneas en cuadrícula (grados)",
                        "Azimute das linhas na grade (graus)",
                    ),
                    azimuth if azimuth is not None else 90,
                ),
                (
                    "across_wavelength",
                    (
                        "Across-line wavelength (m)",
                        "Longitud de onda transversal (m)",
                        "Comprimento de onda transversal (m)",
                    ),
                    across,
                ),
                (
                    "along_wavelength",
                    (
                        "Along-line wavelength (m)",
                        "Longitud de onda longitudinal (m)",
                        "Comprimento de onda longitudinal (m)",
                    ),
                    along,
                ),
            ]:
                self.number(key, label, value)
            self.note(
                (
                    "Inspect the removed signal; microleveling may remove geology and never substitutes for absent controls.",
                    "Revisa la señal retirada: la micronivelación puede retirar geología y no sustituye controles ausentes.",
                    "Revise o sinal removido: o micronivelamento pode remover geologia e não substitui controles ausentes.",
                )
            )
        if operation == "filter":
            from .workflow_dock import available_algorithms
            self.catalog_algorithms = {a.id(): a for a in available_algorithms()}
            self.choice(
                "product",
                ("Grid product", "Producto de grilla", "Produto da grade"),
                [
                    (s, {"AS": ("TGA",) * 3, "Tilt": ("Tilt angle", "Ángulo Tilt", "Ângulo Tilt")}.get(s, (s,) * 3))
                    for s in ("RTP", "THDR", "DX", "DY", "DZ_1VD", "AS", "Tilt", "UC")
                ] + [(key, (a.displayName(),) * 3) for key, a in self.catalog_algorithms.items()],
            )
            self.number(
                "inclination",
                (
                    "Field inclination, down positive (degrees)",
                    "Inclinación del campo, positiva abajo (grados)",
                    "Inclinação do campo, positiva para baixo (graus)",
                ),
                60,
            )
            self.number(
                "declination",
                (
                    "Field declination from grid north (degrees)",
                    "Declinación desde norte de cuadrícula (grados)",
                    "Declinação desde o norte da grade (graus)",
                ),
                0,
            )
            self.number(
                "continuation_height",
                (
                    "Upward continuation height (m)",
                    "Altura de continuación ascendente (m)",
                    "Altura de continuação ascendente (m)",
                ),
                100,
            )
            self.filter_form = QFormLayout()
            self.form.addRow(self.filter_form)
            self.filter_editors = {}
            self.tilt_review = QCheckBox(tr(
                "Add noise review from the crossover RMS", "Agregar revisión de ruido a partir del RMS de cruces",
                "Adicionar revisão de ruído a partir do RMS dos cruzamentos",
            ))
            self.form.addRow(self.tilt_review)
            self.parameters["product"].currentIndexChanged.connect(self.refresh_filter_parameters)
            self.refresh_filter_parameters()
        if operation == "inversion":
            self.choice(
                "kind",
                ("Model", "Modelo", "Modelo"),
                [
                    (
                        "susceptibility",
                        ("Susceptibility", "Susceptibilidad", "Suscetibilidade"),
                    ),
                    ("mvi", ("MVI", "MVI", "MVI")),
                ],
            )
            for key, label, value in [
                (
                    "cell_xy",
                    (
                        "Horizontal cell (m)",
                        "Celda horizontal (m)",
                        "Célula horizontal (m)",
                    ),
                    100,
                ),
                (
                    "cell_z",
                    ("Vertical cell (m)", "Celda vertical (m)", "Célula vertical (m)"),
                    50,
                ),
                (
                    "depth",
                    (
                        "Depth below reference surface (m)",
                        "Profundidad bajo superficie de referencia (m)",
                        "Profundidade abaixo da superfície de referência (m)",
                    ),
                    200,
                ),
                (
                    "padding",
                    (
                        "Mesh padding cells per side",
                        "Celdas de margen por lado",
                        "Células de margem por lado",
                    ),
                    0,
                ),
                (
                    "sigma",
                    (
                        "Observation uncertainty (nT)",
                        "Incertidumbre de observación (nT)",
                        "Incerteza de observação (nT)",
                    ),
                    5,
                ),
                (
                    "iterations",
                    ("Maximum iterations", "Iteraciones máximas", "Iterações máximas"),
                    20,
                ),
                (
                    "max_cells",
                    (
                        "Maximum active cells",
                        "Máximo de celdas activas",
                        "Máximo de células ativas",
                    ),
                    10000,
                ),
                (
                    "field_inclination",
                    (
                        "Inducing inclination (degrees)",
                        "Inclinación inductora (grados)",
                        "Inclinação indutora (graus)",
                    ),
                    60,
                ),
                (
                    "field_amplitude",
                    (
                        "Inducing field amplitude (nT)",
                        "Amplitud del campo inductor (nT)",
                        "Amplitude do campo indutor (nT)",
                    ),
                    50000,
                ),
                (
                    "field_declination",
                    (
                        "Inducing declination from grid north (degrees)",
                        "Declinación inductora desde norte de cuadrícula (grados)",
                        "Declinação indutora desde norte da grade (graus)",
                    ),
                    0,
                ),
            ]:
                self.number(key, label, value)
            self.remove_median = QCheckBox(
                tr(
                    "Remove and record a constant median regional",
                    "Retirar y registrar una regional mediana constante",
                    "Remover e registrar uma regional mediana constante",
                )
            )
            self.form.addRow(self.remove_median)
            self.note(
                (
                    "No terrain is supplied in this form. The reference is a flat plane half a vertical cell below the lowest observation; it is not measured ground. Use absolute elevations and review the resulting model top before interpreting depth.",
                    "Este formulario no suministra terreno. La referencia es un plano a media celda vertical bajo la observación más baja; no es terreno medido. Usa alturas absolutas y revisa el techo del modelo antes de interpretar profundidades.",
                    "Este formulário não fornece terreno. A referência é um plano a meia célula vertical abaixo da observação mais baixa; não é terreno medido. Use altitudes absolutas e revise o topo do modelo antes de interpretar profundidades.",
                )
            )
            self.note(
                (
                    "Every finite original observation is used. Review absolute elevation, mesh, uncertainty and stopping diagnostics. Numerical completion is not geological acceptance.",
                    "Se usan todas las observaciones originales finitas. Revisa altura absoluta, malla, incertidumbre y diagnóstico de parada. Terminar el cálculo no es aceptación geológica.",
                    "Todas as observações originais finitas são usadas. Revise altitude absoluta, malha, incerteza e diagnóstico de parada. Conclusão numérica não é aceitação geológica.",
                )
            )
        self.confirm = QCheckBox(
            tr(
                "I reviewed references, units and these parameters",
                "Revisé referencias, unidades y estos parámetros",
                "Revisei referências, unidades e estes parâmetros",
            )
        )
        outer.addWidget(self.confirm)
        buttons = QDialogButtonBox(
            qt_enum(QDialogButtonBox, "StandardButton", "Ok")
            | qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        )
        self.buttons = buttons
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def calibration_paths(self):
        return sorted((self.owner.store.root / "calibrations").glob("*.json")) if self.owner is not None else []

    def gravity_form(self):
        op = self.operation
        if "x" in self.fields:
            self.note((f"Survey CRS · {self.crs}", f"SRC del levantamiento · {self.crs}",
                       f"SRC do levantamento · {self.crs}"))
        if op == "gravity_record":
            self.choice("tide_mode", ("Tide source", "Fuente de marea", "Fonte da maré"), [
                ("field", ("Supplied channel", "Canal suministrado", "Canal fornecido")),
                ("longman", ("Solid Earth · Longman 1959", "Tierra sólida · Longman 1959", "Terra sólida · Longman 1959")),
                ("none", ("Off", "Desactivada", "Desativada")),
            ])
            self.text_field("tide_epoch", ("Time at 0 s (ISO 8601 with offset)",
                                          "Hora a 0 s (ISO 8601 con desfase)",
                                          "Hora a 0 s (ISO 8601 com deslocamento)"))
            self.parameters["tide_epoch"].setPlaceholderText("2026-01-01T00:00:00Z")
            self.number("tide_factor", ("Gravimetric amplitude factor", "Factor gravimétrico de amplitud",
                                        "Fator gravimétrico de amplitude"), DEFAULT_TIDE_FACTOR)
            self.choice("drift_mode", ("Instrument drift", "Deriva instrumental", "Deriva instrumental"), [
                ("none", ("None", "Ninguna", "Nenhuma")),
                ("rate", ("Linear rate", "Tasa lineal", "Taxa linear")),
                ("repeat", ("Repeated stationary base", "Repeticiones en base fija", "Repetições em base fixa")),
                ("network", ("Multibase network · linear by circuit", "Red multibase · lineal por circuito",
                             "Rede multibase · linear por circuito")),
            ])
            self.text_field("anchors_mgal", ("Fixed bases (station ID and mGal, JSON)",
                                            "Bases fijas (ID de estación y mGal, JSON)",
                                            "Bases fixas (ID da estação e mGal, JSON)"))
            self.parameters["anchors_mgal"].setPlaceholderText('{"A": 978020, "B": 978022}')
            self.number("reading_error", ("Default reading error (mGal)", "Error de lectura por defecto (mGal)",
                                          "Erro de leitura padrão (mGal)"), 0.01)
            self.number("outlier_sigma", ("Outlier threshold (standard errors)", "Umbral de atípicos (errores estándar)",
                                           "Limiar de valores atípicos (erros padrão)"), 3)
            self.number("drift_rate", ("Linear drift (mGal/h)", "Deriva lineal (mGal/h)", "Deriva linear (mGal/h)"), 0)
            self.number("base_gravity", ("Known base gravity (mGal; 0 preserves datum)",
                                        "Gravedad conocida de base (mGal; 0 conserva datum)",
                                        "Gravidade conhecida da base (mGal; 0 preserva datum)"), 0)
            self.choice("eotvos_sign", ("Eötvös sign", "Signo de Eötvös", "Sinal de Eötvös"), [
                (0, ("Off / stationary", "Desactivado / estacionario", "Desativado / estacionário")),
                (1, ("Add term", "Sumar término", "Somar termo")),
                (-1, ("Subtract term", "Restar término", "Subtrair termo")),
            ])
            for key, options in (
                ("eotvos_model", ("spherical", "harlan_airborne")),
                ("eotvos_velocity_source", ("geographic", "projected")),
                ("flight_height_reference", ("ellipsoid", "MSL")),
            ):
                self.choice(key, GRAVITY_LABELS[key], [(value, GRAVITY_LABELS[value]) for value in options])
            self.choice("eotvos_ellipsoid", GRAVITY_LABELS["eotvos_ellipsoid"], [
                (name, (name,) * 3) for name in ("WGS84", "GRS80")
            ])
            self.note((
                "Supply the tide term to subtract, or synthesize it using seconds since the zoned time and observation height above sea level. For a network, use stationary readings and a unique ID for each independent drift circuit.",
                "Suministra la marea que se resta o sintetízala con segundos desde la hora con zona y altura de observación sobre el nivel del mar. Para una red, usa lecturas estacionarias y un ID por circuito de deriva independiente.",
                "Forneça a maré a subtrair ou sintetize-a usando segundos desde a hora com fuso e altura de observação acima do nível do mar. Para uma rede, use leituras estacionárias e um ID por circuito de deriva independente.",
            ))
            for key in ("tide_mode", "drift_mode", "eotvos_sign", "eotvos_model", "flight_height_reference"):
                self.parameters[key].currentIndexChanged.connect(self.refresh_gravity_fields)
            self.refresh_gravity_fields()
        elif op == "gravity_normal":
            self.note(("GRS80 uses geodetic latitude derived from the survey CRS.",
                       "GRS80 usa latitud geodésica derivada del SRC del levantamiento.",
                       "GRS80 usa latitude geodésica derivada do SRC do levantamento."))
        if op in ("gravity_free_air", *BOUGUER_STEPS):
            self.choice("height_reference", ("Vertical datum", "Datum vertical", "Datum vertical"), [
                ("MSL", GRAVITY_LABELS["orthometric"]),
                ("ellipsoid", GRAVITY_LABELS["geometric"]),
            ])
        if op == "gravity_free_air":
            self.number("vertical_gradient", ("Free-air gradient (mGal/m)", "Gradiente de aire libre (mGal/m)",
                                              "Gradiente ar livre (mGal/m)"), 0.3086)
            self.note(GRAVITY_LABELS["free_air_height"])
            self.fields["height"].setToolTip(tr(*GRAVITY_LABELS["free_air_height"]))
        if op in BOUGUER_STEPS:
            self.choice("bouguer_mode", ("Reduction setting", "Medio de reducción", "Ambiente da redução"), [
                ("land", ("Land", "Terrestre", "Terrestre")),
                ("coastal", ("Marine and coastal (water + land)", "Marino y costero (agua y tierra)", "Marinho e costeiro (água e terra)")),
            ])
            self.number("density", ("Rock density (kg/m³)", "Densidad de roca (kg/m³)", "Densidade da rocha (kg/m³)"), 2670)
            self.number("water_density", ("Water density (kg/m³)", "Densidad del agua (kg/m³)", "Densidade da água (kg/m³)"), 1040)
            self.note((
                "For coastal mode use metres above mean sea level for sensor and dry ground, and positive-down water depth (zero on land). The combined DEM uses negative bed elevations.",
                "Para el modo costero usa metros sobre el nivel medio del mar para sensor y terreno emergido, y profundidad del agua positiva hacia abajo (cero en tierra). El MDE combinado usa cotas negativas para el fondo.",
                "No modo costeiro use metros acima do nível médio do mar para sensor e terreno emerso, e profundidade da água positiva para baixo (zero em terra). O MDE combinado usa cotas negativas para o fundo.",
            ))
            self.parameters["bouguer_mode"].currentIndexChanged.connect(self.refresh_bouguer_fields)
            self.refresh_bouguer_fields()
        if op == "gravity_density":
            self.number("gravity_std", ("Gravity uncertainty (mGal)", "Incertidumbre gravimétrica (mGal)",
                                        "Incerteza gravimétrica (mGal)"), 1)
            self.note((
                "Review the fitted density and conditional uncertainty after running. Topography-correlated geology may bias this slab regression.",
                "Revisa la densidad estimada y su incertidumbre condicional al ejecutar. La geología correlacionada con el relieve puede sesgar el ajuste de la lámina.",
                "Revise a densidade estimada e a incerteza condicional após executar. Geologia correlacionada ao relevo pode enviesar o ajuste da placa.",
            ))
        if op == "gravity_complete":
            self.choice("terrain_mode", GRAVITY_LABELS["terrain_mode"], [
                (key, GRAVITY_LABELS[key]) for key in ("station_relative", "finite_mass")
            ])
            self.refresh_bouguer_fields()
            self.text_field("dem", ("Local DEM raster", "Ráster MDE local", "Raster MDE local"))
            from .terrain_quality import terrain_quality_note

            quality = QLabel(terrain_quality_note())
            quality.setWordWrap(True)
            self.form.addRow(quality)
            browse = QPushButton(tr("Browse DEM…", "Buscar MDE…", "Procurar MDE…"))

            def pick_dem():
                path, _ = QFileDialog.getOpenFileName(self, browse.text())
                if path:
                    self.parameters["dem"].setText(path)

            browse.clicked.connect(pick_dem)
            self.form.addRow(browse)
            self.number("dem_height_tolerance", ("DEM/station height tolerance (m)", "Tolerancia de altura MDE/estación (m)",
                                                 "Tolerância de altura MDE/estação (m)"), 10)
            self.number("minimum_clearance", ("Minimum prism clearance (m)", "Despeje mínimo sobre prismas (m)",
                                              "Altura mínima acima dos prismas (m)"), 0.1)
            self.note((
                "Use band 1 of a complete north-up DEM in the same projected metre CRS and vertical datum. Crop or resample to at most 250,000 cells. Check the finite DEM extent and station coverage.",
                "Usa la banda 1 de un MDE completo orientado al norte, con el mismo SRC proyectado en metros y datum vertical. Recorta o remuestrea a 250 000 celdas como máximo. Revisa extensión y cobertura.",
                "Use a banda 1 de um MDE completo orientado ao norte, com o mesmo SRC projetado em metros e datum vertical. Recorte ou reamostre até 250.000 células. Revise extensão e cobertura.",
            ))
        if op in ("gravity_free_air", *BOUGUER_STEPS):
            self.height_reference_hint("height_reference", ("height", "terrain_height"))
        elif op == "gravity_record":
            self.height_reference_hint("flight_height_reference", ("flight_height",))

    def height_reference_hint(self, parameter, roles):
        datum = self.parameters[parameter]
        fields = [self.fields[role] for role in roles if role in self.fields]
        warning = QLabel()
        warning.setWordWrap(True)
        self.form.addRow(warning)
        labels = {"MSL": "orthometric", "ellipsoid": "geometric"}

        def refresh():
            selected = datum.currentData()
            messages = []
            if self.operation == "gravity_free_air" and selected == "ellipsoid":
                messages.append(tr(*GRAVITY_LABELS["linear_ellipsoid"]))
            for field in fields:
                channel = field.currentData() or ""
                inferred = _gravity_height_reference(channel) or _gravity_height_reference(field.currentText())
                if inferred and inferred != selected and not field.isHidden():
                    messages.append(tr(*GRAVITY_LABELS["height_mismatch"]).format(
                        channel=field.currentText(), inferred=tr(*GRAVITY_LABELS[labels[inferred]]),
                        selected=tr(*GRAVITY_LABELS[labels[selected]]),
                    ))
            warning.setText("\n".join(messages))
            warning.setVisible(bool(messages))

        datum.currentIndexChanged.connect(refresh)
        for field in fields:
            field.currentIndexChanged.connect(refresh)
        if self.operation == "gravity_record":
            for key in ("eotvos_sign", "eotvos_model"):
                self.parameters[key].currentIndexChanged.connect(refresh)
        refresh()

    def number(self, key, labels, value):
        widget = QDoubleSpinBox()
        widget.setDecimals(4)
        widget.setRange(-1e12, 1e12)
        widget.setValue(value)
        if key in (
            "cell_xy",
            "cell_z",
            "depth",
            "sigma",
            "cell_size",
            "search_radius",
            "max_gap_seconds",
            "base_gap",
            "along_wavelength",
            "across_wavelength",
            "outlier_sigma",
            "field_amplitude",
        ):
            widget.setMinimum(0.0001)
        if key in ("neighbours", "iterations", "max_cells", "padding"):
            widget.setDecimals(0)
            widget.setRange(
                0 if key == "padding" else 1,
                64 if key in ("neighbours", "padding") else 250000,
            )
        if key in ("inclination", "field_inclination"):
            widget.setRange(-90, 90)
        if key in ("declination", "field_declination"):
            widget.setRange(-360, 360)
        if key == "line_azimuth":
            widget.setRange(0, 360)
        if key == "neighbor_weight":
            widget.setMinimum(0.0)
        self.parameters[key] = widget
        self.form.addRow(tr(*labels), widget)

    def refresh_bouguer_fields(self):
        coastal = self.parameters["bouguer_mode"].currentData() == "coastal"
        depth = self.fields["water_depth"]
        depth.setVisible(coastal)
        self.form.labelForField(depth).setVisible(coastal)
        datum = self.parameters["height_reference"]
        if coastal:
            datum.setCurrentIndex(datum.findData("MSL"))
        datum.setEnabled(not coastal)
        terrain = self.parameters.get("terrain_mode")
        if terrain is not None:
            if coastal:
                terrain.setCurrentIndex(terrain.findData("finite_mass"))
            terrain.setEnabled(not coastal)
        density = self.parameters["water_density"]
        if density.value() == (1040 if coastal else MARINE_WATER_DENSITY):
            density.setValue(MARINE_WATER_DENSITY if coastal else 1040)

    def refresh_gravity_fields(self):
        mode = self.parameters["drift_mode"].currentData()
        tide = self.parameters["tide_mode"].currentData()
        sign = self.parameters["eotvos_sign"]
        if mode == "network":
            sign.setCurrentIndex(0)
        sign.setEnabled(mode != "network")
        model = self.parameters["eotvos_model"].currentData()
        flight_datum = self.parameters["flight_height_reference"].currentData()
        airborne = bool(sign.currentData()) and model == "harlan_airborne"
        required, optional = gravity_record_roles({"drift_mode": mode, "tide_mode": tide,
                                                  "eotvos_sign": sign.currentData(), "eotvos_model": model,
                                                  "flight_height_reference": flight_datum})
        visible_fields = {key: key in required | optional for key in self.fields}
        visible_parameters = {
            "tide_epoch": tide == "longman", "tide_factor": tide == "longman",
            "drift_rate": mode == "rate", "base_gravity": mode == "repeat",
            "anchors_mgal": mode == "network", "reading_error": mode == "network",
            "outlier_sigma": mode == "network",
            "eotvos_model": bool(sign.currentData()),
            "eotvos_velocity_source": airborne, "eotvos_ellipsoid": airborne,
            "flight_height_reference": airborne,
        }
        for key, visible in (visible_fields | visible_parameters).items():
            widget = self.fields[key] if key in self.fields else self.parameters[key]
            widget.setVisible(visible)
            self.form.labelForField(widget).setVisible(visible)

    def refresh_grid_fields(self):
        method = self.parameters["method"].currentData()
        use_pchip = method in ("traverse_pchip", "traverse_cubic")
        use_curvature = method == "minimum_curvature"
        smooth = self.parameters["pre_grid_smooth"].currentData() != "none"
        for key, visible in (
            ("line", use_pchip or smooth), ("control", use_pchip),
            ("working_factor", method == "traverse_cubic"), ("transverse_gradient", use_pchip),
            ("grid_line_azimuth", use_pchip),
            ("time", smooth), ("flight", smooth),
            *((key, smooth) for key in radiometry_ui.SMOOTH_PARAMETERS),
            ("blanking_distance", use_pchip or use_curvature), ("max_line_gap", use_pchip),
            ("max_sample_gap", use_pchip), ("search_radius", method == "idw"),
            ("neighbours", method == "idw"), ("tension", use_curvature),
            ("max_iterations", use_curvature), ("convex_hull", use_curvature),
        ):
            widget = self.fields[key] if key in self.fields else self.parameters[key]
            widget.setVisible(visible)
            self.form.labelForField(widget).setVisible(visible)

    def refresh_filter_parameters(self):
        """Use owned definition copies for each filter editor."""
        from .workflow_dock import algorithm_defaults
        from ..qgis_plugin.qgis_compat import processing_parameter_is_optional
        while self.filter_form.rowCount():
            self.filter_form.removeRow(0)
        self.filter_editors = {}
        product = self.parameters["product"].currentData()
        algorithm = self.catalog_algorithms.get(product)
        self.tilt_review.setVisible(product == "Tilt")
        for key in ("inclination", "declination", "continuation_height"):
            widget = self.parameters[key]
            widget.setVisible(algorithm is None)
            self.form.labelForField(widget).setVisible(algorithm is None)
        if algorithm is None:
            return
        for key, default in algorithm_defaults(algorithm, diagnostics=True).items():
            definition = algorithm.parameterDefinition(key).clone()
            if definition.type() == "enum":
                editor = QComboBox()
                editor.addItems(definition.options())
                editor.setCurrentIndex(default)
            else:
                editor = QLineEdit("" if default is None else str(default))
                editor.setPlaceholderText(tr("Optional", "Opcional", "Opcional") if processing_parameter_is_optional(definition) else tr("Required", "Obligatorio", "Obrigatório"))
            self.filter_editors[key] = (editor, definition)
            self.filter_form.addRow(definition.description(), editor)

    def text_field(self, key, labels):
        widget = QLineEdit()
        self.parameters[key] = widget
        self.form.addRow(tr(*labels), widget)

    def choice(self, key, labels, values):
        widget = QComboBox()
        for value, text in values:
            widget.addItem(tr(*text), value)
        self.parameters[key] = widget
        self.form.addRow(tr(*labels), widget)

    @staticmethod
    def no_grid_message():
        return tr(
            "No support grid is available. Add a grid step first.",
            "No hay una grilla de apoyo disponible. Agrega primero un paso de grilla.",
            "Não há grade de apoio disponível. Adicione primeiro uma etapa de grade.",
        )

    def note(self, labels):
        widget = QLabel(tr(*labels))
        widget.setWordWrap(True)
        self.form.addRow(widget)

    def base_levels_note(self):
        self.base_warning = QLabel()
        self.base_warning.setWordWrap(True)
        self.base_warning.setVisible(False)
        self.form.addRow(self.base_warning)

    def show_base_levels(self, report, corrected):
        levels = report["levels"] if report else []
        self.base_warning.setVisible(len(levels) > 1)
        if len(levels) < 2:
            return
        listed = " · ".join(f"{entry['reference_nt']:.0f} nT ({entry['rows']})" for entry in levels[:6])
        listed += " · …" if len(levels) > 6 else ""
        self.base_warning.setText(tr(
            "The base record has {n} separate levels, {shift:.0f} nT apart at most: {levels}. This is typical of a base station that moved.",
            "El registro de base tiene {n} niveles separados, con hasta {shift:.0f} nT de diferencia: {levels}. Es típico de una estación base que cambió de sitio.",
            "O registro da base tem {n} níveis separados, com até {shift:.0f} nT de diferença: {levels}. É típico de uma estação base que mudou de lugar.",
        ).format(n=len(levels), shift=report["largest_shift_nt"], levels=listed) + " " + (tr(
            "Each level uses its own median. Leveling removes the remaining offset between stations.",
            "Cada nivel usa su propia mediana. La nivelación retira el desfase restante entre estaciones.",
            "Cada nível usa sua própria mediana. O nivelamento remove a defasagem restante entre estações.",
        ) if corrected else tr(
            "With a single reference that difference passes to the lines. Choose the option with one reference per station, or check the station log.",
            "Con una sola referencia, esa diferencia pasa a las líneas. Elige la opción con una referencia por estación o revisa el registro de la base.",
            "Com uma única referência, essa diferença passa para as linhas. Escolha a opção com uma referência por estação ou verifique o registro da base.",
        )))

    def review_base_channel(self, *_args):
        """Read a base-like reference channel and report separate station levels."""
        template, name = self.parameters["template"].currentData(), self.fields["reference"].currentData()
        self.show_base_levels(None, False)
        looks_like_base = name and re.search(r"base|diurn", name, re.I)
        if not name or name.startswith("@") or not (
                template == "base_station" or template == "subtract" and looks_like_base):
            return
        try:
            values = np.asarray(read_channels(self.owner.store, self.owner.database, [name])[name], float)
        except (TypeError, ValueError):
            return
        self.show_base_levels(base_station_levels(values)[2], template == "base_station")

    def review_base_stations(self, *_args):
        self.show_base_levels(None, False)
        if not self.base_stations:
            return
        store, stations = self.owner.store, []
        try:
            for station in self.base_stations:
                versions = {c["name"]: c["version_id"] for c in store.channels(station["database_id"])}
                used = [station["time"], *(station.get("vector") or [station["value"]])]
                stations.append({**station, "inputs": {name: versions[name] for name in used}})
            report = prepare_job_base(store, {"stations": stations, "duplicate_policy": "mean"})[2]
        except (KeyError, TypeError, ValueError):
            # The run reports an unusable clock or channel with its own message.
            return
        self.show_base_levels(report["base_levels"],
                              self.parameters["base_reference_mode"].currentData() == "per_station")

    def add_base(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(
            tr(
                "Workspace base station",
                "Estación base del workspace",
                "Estação base do workspace",
            )
        )
        form = QFormLayout(dialog)
        database = QComboBox()
        for row in self.owner.store.databases():
            database.addItem(row["name"], row["id"])
        fields = {key: QComboBox() for key in ("time", "value", "bx", "by", "bz")}

        def refresh():
            names = [
                c["name"] for c in self.owner.store.channels(database.currentData())
            ]
            for key, combo in fields.items():
                combo.clear()
                combo.addItems(names)
                preferred = {
                    "time": "t",
                    "value": "base",
                    "bx": "bx",
                    "by": "by",
                    "bz": "bz",
                }[key]
                if preferred in names:
                    combo.setCurrentText(preferred)

        database.currentIndexChanged.connect(refresh)
        refresh()
        form.addRow(
            tr("Station database", "Base de la estación", "Base da estação"), database
        )
        labels = {
            "time": tr(
                "Station clock channel",
                "Canal de reloj de la estación",
                "Canal de relógio da estação",
            ),
            "value": tr(
                "Total field channel (nT)",
                "Canal de campo total (nT)",
                "Canal de campo total (nT)",
            ),
            "bx": "Bx (nT)",
            "by": "By (nT)",
            "bz": "Bz (nT)",
        }
        for key, combo in fields.items():
            form.addRow(labels[key], combo)
        scale = QComboBox()
        scale.addItems(["GPS", "POSIX", "UTC"])
        form.addRow(tr("Source clock", "Reloj de origen", "Relógio de origem"), scale)
        vector = QCheckBox(
            tr(
                "Use vector magnitude bx/by/bz",
                "Usar módulo vectorial bx/by/bz",
                "Usar módulo vetorial bx/by/bz",
            )
        )
        form.addRow(vector)
        buttons = QDialogButtonBox(
            qt_enum(QDialogButtonBox, "StandardButton", "Ok")
            | qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            station = {
                "database_id": database.currentData(),
                "time": fields["time"].currentText(),
                "scale": scale.currentText(),
                "label": database.currentText(),
            }
            if vector.isChecked():
                station["vector"] = [
                    fields[k].currentText() for k in ("bx", "by", "bz")
                ]
            else:
                station["value"] = fields["value"].currentText()
            self.base_stations.append(station)
            self.base_label.setText(
                "\n".join(
                    s["label"] + " · " + s["time"] + " · " + s["scale"]
                    for s in self.base_stations
                )
            )
            self.review_base_stations()

    def step(self, key):
        if not self.confirm.isChecked():
            raise ValueError(
                tr(
                    "Review and confirm the step first.",
                    "Revisa y confirma primero el paso.",
                    "Revise e confirme primeiro a etapa.",
                )
            )
        channels = {
            k: v.currentData() for k, v in self.fields.items() if v.currentData() and (self.operation not in RADIOMETRY_STEPS or not v.isHidden())
        }
        p = {
            k: (
                v.currentData()
                if isinstance(v, QComboBox)
                else v.text().strip()
                if isinstance(v, QLineEdit)
                else v.value()
            )
            for k, v in self.parameters.items() if self.operation not in RADIOMETRY_STEPS or not v.isHidden()
        }
        op = self.operation
        if op in GRAVITY_STEPS:
            required = set(REQUIRED_CHANNELS[op])
            if op in BOUGUER_STEPS:
                required, optional = gravity_bouguer_roles(op, p)
                channels = {key: value for key, value in channels.items() if key in required | optional}
            if op == "gravity_record":
                required, optional = gravity_record_roles(p)
                channels = {key: value for key, value in channels.items() if key in required | optional}
                if p["tide_mode"] == "longman":
                    p["tide_epoch"] = tide_epoch_utc(p["tide_epoch"]).isoformat()
                if p["drift_mode"] == "network":
                    try:
                        p["anchors_mgal"] = json.loads(p["anchors_mgal"])
                    except ValueError as error:
                        raise ValueError("Gravity network bases require a JSON object with station IDs and mGal.") from error
                else:
                    p.pop("anchors_mgal")
                if p["tide_mode"] != "longman":
                    p.pop("tide_epoch")
                    p.pop("tide_factor")
                if not p["eotvos_sign"] or p["eotvos_model"] == "spherical":
                    for option in ("eotvos_model", "eotvos_velocity_source", "eotvos_ellipsoid",
                                   "flight_height_reference"):
                        p.pop(option)
            missing = required - channels.keys()
            if missing:
                raise ValueError(tr("Choose channels for", "Elige los canales para", "Escolha canais para") +
                                 " · " + ", ".join(tr(*ROLES[key]) for key in sorted(missing)))
            if "x" in required:
                p["crs"] = self.crs
        if op == "rad_concentration" and any(p["sensitivity_" + role] <= 0 for role in ("k", "u", "th")):
            raise ValueError(tr(
                "Enter positive calibration sensitivities for K, eU and eTh.",
                "Introduce sensibilidades de calibración positivas para K, eU y eTh.",
                "Informe sensibilidades de calibração positivas para K, eU e eTh.",
            ))
        if op == "rad_ratios":
            p["method"] = p.pop("mode")
            for threshold in radiometry_ui.RATIO_THRESHOLDS:
                if p[threshold] == -1:
                    p.pop(threshold)
                elif p[threshold] < 0:
                    raise ValueError(tr("Enter nonnegative thresholds.", "Introduce umbrales no negativos.",
                                        "Informe limiares não negativos."))
        if op == "rad_height" and p["mode"] == "stp" and (
            ("pressure" in channels) == ("pressure_hpa" in channels)
        ):
            raise ValueError(radiometry_ui.height_error("Choose exactly one pressure channel, in kPa or hPa."))
        if op in RADIOMETRY_STEPS:
            missing = required_radiometry_bindings(op, p) - channels.keys()
            if missing:
                raise ValueError(tr("Choose channels for", "Elige los canales para", "Escolha canais para") +
                                 " · " + ", ".join(tr(*(radiometry_ui.ROLES[key] if key in radiometry_ui.ROLES
                                                        else ROLES[key])) for key in sorted(missing)))
        if op == "qc" and "time" not in channels:
            raise ValueError(tr(
                "Choose a numeric acquisition time in seconds.",
                "Elige un tiempo numérico de adquisición en segundos.",
                "Escolha um tempo numérico de aquisição em segundos.",
            ))
        if op == "qc" and p["maximum_clearance"] and "clearance" not in channels:
            raise ValueError(tr(
                "Select a terrain clearance channel in metres.",
                "Selecciona un canal de despeje sobre el terreno en metros.",
                "Selecione um canal de altura livre sobre o terreno em metros.",
            ))
        if op == "formula":
            if p["template"] == "base_station":
                p["base_levels"] = {"minimum_nt": MINIMUM_SHIFT_NT}
            expression = {
                "subtract": "c('value')-c('reference')",
                "base_station": "c('value')-c('reference')",
                "add": "c('value')+c('reference')",
                "published": "c('value')+c('reference')-c('base')",
                "vector": "sqrt(c('value')**2+c('reference')**2+c('base')**2)",
            }[p.pop("template")]
            if "base" not in channels and "base" in expression:
                raise ValueError(
                    tr(
                        "Choose the third channel.",
                        "Elige el tercer canal.",
                        "Escolha o terceiro canal.",
                    )
                )
            p["expression"] = expression
            p["unit"] = "nT"
        if op == "compensation":
            p["calibrations"] = ["calibrations/" + item.text().rsplit(" · ", 1)[1] for item in self.calibrations.selectedItems()]
            if not p["calibrations"]:
                raise ValueError(tr("Select accepted sensor/date models first.", "Selecciona primero modelos aceptados por sensor/fecha.", "Selecione primeiro modelos aceitos por sensor/data."))
        if op == "sensor_gradient":
            p["crs"] = self.crs
        if op == "despike":
            p["maximum_samples"] = int(p["maximum_samples"])
            if min(p.values()) <= 0:
                raise ValueError(tr("Enter positive spike limits.", "Introduce límites de picos positivos.", "Informe limites de picos positivos."))
        if op == "magnetic":
            lag, evidence = p.pop("known_lag"), p.pop("known_lag_evidence", "").strip()
            if lag:
                if not evidence:
                    raise ValueError(tr(
                        "Name the lag test or report that supports the known lag.",
                        "Indica el ensayo de lag o el informe que respalda el lag conocido.",
                        "Indique o ensaio de lag ou o relatório que sustenta o lag conhecido.",
                    ))
                p["known_lag"] = {"seconds": lag, "evidence": evidence}
            p["corrections"] = {"max_gap_seconds": p.pop("max_gap_seconds")}
            p["calibrations"] = [
                "calibrations/" + item.text().rsplit(" · ", 1)[1]
                for item in self.calibrations.selectedItems()
            ]
            p["clock"] = "GPS_SECONDS_1980"
            gap = p.pop("base_gap")
            if self.base_stations:
                p["base"] = {
                    "stations": self.base_stations,
                    "duplicate_policy": "mean"
                    if self.base_mean.isChecked()
                    else "reject",
                    "maximum_gap_seconds": gap,
                }
        if op == "level":
            p["crs"] = self.crs
            if p["method"] == "variable":
                if "height" not in channels:
                    raise ValueError(tr(
                        "Select observation height in metres on a common vertical datum.",
                        "Selecciona la altura de observación en metros con un datum vertical común.",
                        "Selecione a altitude de observação em metros com datum vertical comum.",
                    ))
                p.pop("outlier_sigma")
                p.pop("neighbor_weight")
            else:
                p.pop("method")
        if op in ("igrf", "grid", "microlevel", "filter", "inversion", "magnetic"):
            p["crs"] = self.crs
        if op in ("microlevel", "filter") and not p.get("grid_step"):
            raise ValueError(self.no_grid_message())
        if isinstance(p.get("grid_step"), dict):
            p["published_grid"] = p.pop("grid_step")
        if op == "microlevel":
            if not channels.get("line"):
                raise ValueError(tr("Choose a flight-line channel.", "Elige el canal de líneas de vuelo.",
                                    "Escolha o canal das linhas de voo."))
            if p["maximum_correction"] == -1:
                p["maximum_correction"] = None
        if op == "grid":
            radiometry_ui.ternary_parameters(channels, p)
            smooth = p["pre_grid_smooth"] != "none"
            if smooth:
                if not {"line", "time"} <= channels.keys() or p["smooth_samples"] % 2 != 1:
                    raise ValueError(tr(
                        "Choose a line, acquisition time in seconds and an odd filter width.",
                        "Elige línea, tiempo de adquisición en segundos y un ancho de filtro impar.",
                        "Selecione linha, tempo de aquisição em segundos e uma largura ímpar de filtro.",
                    ))
            else:
                p.pop("pre_grid_smooth")
                for option in radiometry_ui.SMOOTH_PARAMETERS:
                    p.pop(option)
                for role in ("time", "flight"):
                    channels.pop(role, None)
            if p["method"] == "minimum_curvature":
                p["max_iterations"] = int(p["max_iterations"])
            else:
                for option in ("tension", "max_iterations", "convex_hull"):
                    p.pop(option)
            if p["method"] == "traverse_cubic":
                p["working_factor"] = int(p["working_factor"])
            else:
                p.pop("working_factor")
            grid_azimuth = p.pop("grid_line_azimuth")
            if p["method"] in ("traverse_pchip", "traverse_cubic"):
                if grid_azimuth != -1:
                    p["line_azimuth"] = grid_azimuth
                if not {"line", "control"} <= channels.keys():
                    raise ValueError(tr(
                        "Select the flight-line channel and a reviewed control mask.",
                        "Elige el canal de líneas de vuelo y una máscara de controles revisados.",
                        "Selecione o canal das linhas de voo e uma máscara de controles revisados.",
                    ))
                p.pop("search_radius")
                p.pop("neighbours")
            else:
                if p["method"] == "minimum_curvature":
                    if p.get("ternary_stretch") and p["blanking_distance"] <= 0:
                        raise ValueError(tr("Enter positive blanking distance in metres.",
                                            "Introduce una distancia de máscara positiva en metros.",
                                            "Informe uma distância de máscara positiva em metros."))
                    p.pop("search_radius")
                    p.pop("neighbours")
                else:
                    p.pop("method")
                    p["neighbours"] = int(p["neighbours"])
                    p.pop("blanking_distance")
                channels.pop("control", None)
                channels.pop("transverse_gradient", None)
                if not smooth:
                    channels.pop("line", None)
                for option in ("max_line_gap", "max_sample_gap"):
                    p.pop(option)
        if op == "filter" and p["product"] in self.catalog_algorithms:
            from ..qgis_plugin.qgis_compat import processing_parameter_is_optional, PROCESSING_NUMBER_INTEGER
            import math
            algorithm_id = p.pop("product")
            values = {}
            for name, (editor, definition) in self.filter_editors.items():
                if isinstance(editor, QComboBox):
                    values[name] = editor.currentIndex()
                    continue
                raw = editor.text().strip()
                if not raw and processing_parameter_is_optional(definition):
                    values[name] = None
                    continue
                value = float(raw)
                if not math.isfinite(value) or not definition.minimum() <= value <= definition.maximum():
                    raise ValueError(definition.description())
                if definition.dataType() == PROCESSING_NUMBER_INTEGER:
                    if int(value) != value:
                        raise ValueError(definition.description())
                    value = int(value)
                values[name] = value
            p["algorithm_id"] = algorithm_id
            p["filter_parameters"] = values
            for name in ("inclination", "declination", "continuation_height"):
                p.pop(name)
            p["unit"] = "SI" if algorithm_id.endswith(":apparent_susceptibility") else ""
        elif op == "filter":
            if p["product"] == "Tilt" and self.tilt_review.isChecked():
                p["noise_review"] = {}
            p["options"] = {
                k: p.pop(k)
                for k in ("inclination", "declination", "continuation_height")
            }
            p["unit"] = (
                "radians"
                if p["product"] == "Tilt"
                else "nT/m"
                if p["product"] in ("DX", "DY", "DZ_1VD", "THDR", "AS")
                else "nT"
            )
        if op == "inversion":
            p["remove_median"] = self.remove_median.isChecked()
            p["options"] = {
                k: p.pop(k)
                for k in (
                    "cell_xy",
                    "cell_z",
                    "depth",
                    "padding",
                    "iterations",
                    "max_cells",
                    "field_inclination",
                    "field_declination",
                    "field_amplitude",
                )
            }
            for integer in ("iterations", "max_cells", "padding"):
                p["options"][integer] = int(p["options"][integer])
        return {"id": key, "operation": op, "channels": channels, "parameters": p}


def history_parameter_labels(operation):
    """Read the job form's labels and choices without opening a workspace."""
    operation = operation.replace(" ", "_")
    ternary = operation == "Radioelement_ternary_RGB"
    if ternary:
        operation = "grid"
    if operation not in LABELS:
        return {}
    form = SurveyStepDialog(None, operation, [])
    if ternary:
        form.parameters["ternary_stretch"].setCurrentIndex(1)
    try:
        result = {}
        for key, widget in form.parameters.items():
            caption = form.form.labelForField(widget)
            if caption is None:
                continue
            choices = {}
            if isinstance(widget, QComboBox):
                for index in range(widget.count()):
                    value = widget.itemData(index)
                    if isinstance(value, (str, int, float)):
                        choices[value] = widget.itemText(index)
            result[key] = caption.text(), choices
        return result
    finally:
        form.deleteLater()


class SurveyJobDialog(QDialog):
    def __init__(self, owner, database):
        super().__init__(owner)
        self.owner, self.store, self.database = owner, owner.store, database
        self.steps = []
        self.plan = None
        self.last_record = None
        self.qc_pending = 0
        self.setWindowTitle(
            tr(
                "Connected survey job",
                "Trabajo conectado del levantamiento",
                "Trabalho conectado do levantamento",
            )
        )
        self.resize(1000, 640)
        layout = QVBoxLayout(self)
        scope = QLabel(tr(*SCOPE))
        scope.setWordWrap(True)
        layout.addWidget(scope)
        notice = QLabel(
            tr(
                "Original channels remain immutable. Each step reads reviewed versions or previous outputs and publishes aligned new channels. Save a recipe to repeat it without exporting intermediate files.",
                "Los originales se conservan. Cada paso toma versiones revisadas o salidas previas y publica canales nuevos alineados. Guarda una receta para repetir sin exportar archivos intermedios.",
                "Os originais são preservados. Cada etapa lê versões revisadas ou saídas anteriores e publica canais novos alinhados. Salve uma receita para repetir sem exportar arquivos intermediários.",
            )
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.recipe_name = QLineEdit()
        self.recipe_name.setPlaceholderText(
            tr("Recipe name", "Nombre de la receta", "Nome da receita")
        )
        layout.addWidget(self.recipe_name)
        actions = QHBoxLayout()
        self.operation = QComboBox()
        for key, labels in LABELS.items():
            self.operation.addItem(tr(*labels), key)
        actions.addWidget(self.operation)
        for labels, callback in [
            (("Add step…", "Añadir paso…", "Adicionar etapa…"), self.add_step),
            (
                (
                    "Remove selected step",
                    "Quitar paso seleccionado",
                    "Remover etapa selecionada",
                ),
                self.remove_step,
            ),
            (("Save recipe", "Guardar receta", "Salvar receita"), self.save_recipe),
            (
                (
                    "Run reviewed chain",
                    "Ejecutar cadena revisada",
                    "Executar cadeia revisada",
                ),
                self.run,
            ),
        ]:
            button = QPushButton(tr(*labels))
            button.clicked.connect(callback)
            actions.addWidget(button)
        layout.addLayout(actions)
        from .survey_job_templates import ADD, METHODS
        guide = QHBoxLayout()
        self.guided_method = QComboBox()
        for key, labels in METHODS.items():
            self.guided_method.addItem(tr(*labels), key)
        guide.addWidget(self.guided_method)
        guided = QPushButton(tr(*ADD))
        guided.clicked.connect(self.add_guided_chain)
        guide.addWidget(guided)
        advisory = QPushButton(tr("Survey QC…", "Control de calidad…", "Controle de qualidade…"))
        advisory.clicked.connect(self.open_survey_advice)
        advisory.setEnabled(getattr(self.owner, "iface", None) is not None)
        guide.addWidget(advisory)
        guide.addStretch()
        layout.addLayout(guide)
        self.table = QTableWidget(0, 3)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setHorizontalHeaderLabels(
            [
                tr("Step", "Paso", "Etapa"),
                tr("Operation", "Operación", "Operação"),
                tr("Input channels", "Canales de entrada", "Canais de entrada"),
            ]
        )
        layout.addWidget(self.table)
        recipes = QHBoxLayout()
        self.recipes = QComboBox()
        recipes.addWidget(self.recipes)
        load = QPushButton(
            tr(
                "Load workspace recipe",
                "Cargar receta del workspace",
                "Carregar receita do workspace",
            )
        )
        load.clicked.connect(self.load_recipe)
        recipes.addWidget(load)
        load_raster = QPushButton(tr(
            "Load ternary GeoTIFF recipe…", "Cargar receta de GeoTIFF ternario…",
            "Carregar receita de GeoTIFF ternário…",
        ))
        load_raster.clicked.connect(self.load_ternary_recipe)
        recipes.addWidget(load_raster)
        layout.addLayout(recipes)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.network_table = QTableWidget()
        self.network_table.setEditTriggers(qt_enum(QTableWidget, "EditTrigger", "NoEditTriggers"))
        self.network_table.hide()
        layout.addWidget(self.network_table)
        self.refresh_recipes()

    def show_network_residuals(self, step):
        """Preview residuals in the chain dialog. Full columns are published to the workspace."""
        channels = [step["channels"][key] for key in NETWORK_OUTPUTS]
        data = read_channels(self.store, self.database, channels)
        columns = [data[name] for name in channels]
        outlier, leverage = columns[3:5]
        rows = sorted(
            range(len(outlier)),
            key=lambda row: (outlier[row] == 1, leverage[row] >= 1 - 1e-12),
            reverse=True,
        )[:200]
        table = self.network_table
        table.setColumnCount(1 + len(NETWORK_OUTPUTS))
        table.setHorizontalHeaderLabels([
            tr("Row", "Fila", "Linha"),
            tr("Residual (mGal)", "Residuo (mGal)", "Resíduo (mGal)"),
            tr("Residual (σ)", "Residuo (σ)", "Resíduo (σ)"),
            tr("Station error (mGal)", "Error de estación (mGal)", "Erro da estação (mGal)"),
            tr("Outlier flag", "Marca de atípico", "Sinal de valor atípico"),
            tr("Leverage", "Apalancamiento", "Alavancagem"),
            tr("Station readings", "Lecturas de la estación", "Leituras da estação"),
        ])
        table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            table.setItem(index, 0, QTableWidgetItem(str(row + 1)))
            for column, values in enumerate(columns, 1):
                value = values[row]
                table.setItem(index, column, QTableWidgetItem(f"{value:.5g}" if value == value else ""))
        table.resizeColumnsToContents()
        table.setToolTip(tr(
            "Up to 200 rows from the latest network, flagged readings and rows without redundancy first. Leverage near 1 means the reading has no independent residual check.",
            "Hasta 200 filas de la última red, primero las marcadas y las que carecen de redundancia. Con apalancamiento cercano a 1, no hay control independiente del residuo.",
            "Até 200 linhas da última rede, com prioridade para as sinalizadas e sem redundância. Alavancagem próxima de 1 indica que não há controle independente do resíduo.",
        ))
        table.show()

    @staticmethod
    def grid_source_step(step, plan):
        """Follow the value channel to the operation that produced the raster values."""
        by_id = {item["id"]: item for item in plan["steps"]}
        source = by_id[step["id"]]
        while source["operation"] in ("grid", "level", "microlevel", "filter"):
            ref = source["channels"].get("value", "")
            parent = ref[1:].split(".", 1)[0] if ref.startswith("@") else source["parameters"].get("grid_step")
            if parent not in by_id:
                break
            source = by_id[parent]
        return source

    def gravity_grid_title(self, step, plan, group_name, fallback):
        """Describe the physical stage when a map derives from a gravity job output."""
        source = self.grid_source_step(step, plan)
        operation = source["operation"]
        if operation not in ("gravity_free_air", *BOUGUER_STEPS):
            return fallback
        stage = tr(*LABELS[operation])
        if operation in BOUGUER_STEPS:
            density = float(source["parameters"].get("density", 2670))
            stage += f" ({density / 1000:g} g/cm³)"
        if step["operation"] != "grid":
            stage += f" · {fallback}"
        return f"{group_name} · {stage}"

    def refresh_recipes(self):
        self.recipes.clear()
        for path in sorted((self.store.root / "recipes").glob("survey_job_*.json")):
            try:
                plan = json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            if plan.get("database_id") == self.database:
                self.recipes.addItem(plan.get("label") or path.stem, str(path))

    def update_steps(self):
        labels = {c["name"]: c.get("display_name", c["name"])
                  for c in self.store.channels(self.database)}
        self.table.setRowCount(len(self.steps))
        for i, step in enumerate(self.steps):
            for j, text in enumerate(
                (
                    step["id"],
                    tr(*(radiometry_ui.TERNARY if step.get("parameters", {}).get("ternary_stretch")
                         else LABELS[step["operation"]])),
                    "; ".join(k + " = " + labels.get(v, v) for k, v in step["channels"].items()),
                )
            ):
                self.table.setItem(i, j, QTableWidgetItem(text))
        self.table.resizeColumnsToContents()

    def open_survey_advice(self, *_):
        from .survey_dem_dialog import open_survey_dem

        if iface := getattr(self.owner, "iface", None):
            open_survey_dem(iface, survey=(self.store, self.database), initial_mode="spacing")

    def add_guided_chain(self):
        from .survey_job_guide import review_chain
        review_chain(self, self.guided_method.currentData())

    def next_step_id(self):
        number = 1
        while "step" + str(number) in {step["id"] for step in self.steps}:
            number += 1
        return "step" + str(number)

    def add_step(self):
        dialog = SurveyStepDialog(self, self.operation.currentData(), self.steps)
        if dialog.exec():
            try:
                self.steps.append(dialog.step(self.next_step_id()))
                self.update_steps()
            except TideClockError as error:
                self.status.setText(job_error(error))
            except Exception as error:
                self.status.setText(str(error))

    def remove_step(self):
        row = self.table.currentRow()
        if row >= 0:
            self.steps.pop(row)
            self.update_steps()

    def reviewed_plan(self):
        """Keep previously reviewed source pins when extending a saved chain."""
        plan = create_survey_job(self.store, self.database, self.steps)
        if self.plan:
            for name in set(plan["inputs"]).intersection(self.plan["inputs"]):
                plan["inputs"][name] = self.plan["inputs"][name]
                if name in self.plan.get("input_metadata", {}):
                    plan["input_metadata"][name] = self.plan["input_metadata"][name]
            previous = {step["id"]: step for step in self.plan["steps"]}
            for step in plan["steps"]:
                old = previous.get(step["id"])
                if old and old["parameters"] == next(
                    s["parameters"] for s in self.steps if s["id"] == step["id"]
                ):
                    step["parameters"] = json.loads(json.dumps(old["parameters"]))
        plan["label"] = self.recipe_name.text().strip()
        return plan

    def save_recipe(self):
        try:
            plan = self.reviewed_plan()
            plan["label"] = self.recipe_name.text().strip()
            folder = self.store.root / "recipes"
            folder.mkdir(exist_ok=True)
            path = folder / ("survey_job_" + uuid.uuid4().hex + ".json")
            with path.open("x", encoding="utf-8") as stream:
                json.dump(plan, stream, ensure_ascii=False, allow_nan=False, indent=2)
            self.plan = plan
            self.steps = json.loads(json.dumps(plan["steps"]))
            self.refresh_recipes()
            self.status.setText(tr("Recipe saved", "Receta guardada", "Receita salva"))
        except Exception as error:
            self.status.setText(str(error))

    def load_recipe(self):
        if self.recipes.currentData():
            self.plan = json.loads(
                Path(self.recipes.currentData()).read_text(encoding="utf-8")
            )
            self.steps = json.loads(json.dumps(self.plan["steps"]))
            self.update_steps()
            self.recipe_name.setText(self.plan.get("label", ""))

    def load_ternary_recipe(self):
        path, _ = QFileDialog.getOpenFileName(self, tr(*radiometry_ui.TERNARY), "", "GeoTIFF (*.tif *.tiff)")
        if not path:
            return
        try:
            self.load_ternary_plan(path)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            self.status.setText(str(error))

    def load_ternary_plan(self, path):
        from ..qgis_plugin.processing_history import read_raster_history
        from ..terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

        plan = ternary_recipe_from_history(read_raster_history(path))
        if plan["database_id"] != self.database:
            raise ValueError(tr(
                "Open the survey database used to create this ternary.",
                "Abre la base de levantamiento que generó este ternario.",
                "Abra o banco do levantamento que gerou este ternário.",
            ))
        self.plan = plan
        self.steps = json.loads(json.dumps(plan["steps"]))
        self.recipe_name.setText(plan.get("label", ""))
        self.update_steps()
        self.status.setText(tr("Ternary recipe loaded", "Receta ternaria cargada", "Receita ternária carregada"))

    def run(self):
        try:
            plan = json.loads(json.dumps(self.reviewed_plan()))
        except Exception as error:
            self.status.setText(job_error(error))
            return

        self.plan = json.loads(json.dumps(plan))
        self.steps = json.loads(json.dumps(plan["steps"]))

        def compute(cancel, progress):
            try:
                return run_survey_job(self.store, plan, canceled=cancel)
            except ValueError as error:
                raise ValueError(job_error(error)) from error

        def done(result):
            record, path = result
            self.last_record = record
            self.owner.refresh_channels()
            self.status.setText(
                tr(
                    "Numerical job complete. Review QC, support, stopping diagnostics and data limitations; this is not geological acceptance.",
                    "Trabajo numérico terminado. Revisa QC, soporte, parada y límites de los datos; no es aceptación geológica.",
                    "Trabalho numérico concluído. Revise QC, suporte, parada e limites dos dados; não é aceitação geológica.",
                )
            )
            gravity_summary = []
            self.network_table.hide()
            for step in record["steps"]:
                details = step["details"]
                if advice := details.get("microlevel_advice"):
                    from .survey_advice_text import microlevel_note

                    gravity_summary.append(microlevel_note(advice))
                if metrics := details.get("microlevel"):
                    gravity_summary.append(tr(
                        "Microleveling · cap {maximum_correction:.4g} · clipped {capped_percent:.2f}% · mean-square energy {correction_mean_square:.4g}",
                        "Micronivelación · tope {maximum_correction:.4g} · {capped_percent:.2f}% de muestras topadas · energía cuadrática media {correction_mean_square:.4g}",
                        "Micronivelamento · limite {maximum_correction:.4g} · {capped_percent:.2f}% de amostras limitadas · energia quadrática média {correction_mean_square:.4g}",
                    ).format(**metrics))
                    if metrics["exceeds_crossover_rms"]:
                        gravity_summary.append(tr(
                            "Microlevel correction exceeds the post-leveling crossover RMS.",
                            "La corrección de micronivelación supera el RMS de cruces tras nivelar.",
                            "A correção de micronivelamento excede o RMS dos cruzamentos após o nivelamento.",
                        ))
                if diagnostics := details.get("tilt_noise_advice"):
                    if diagnostics["missing"]:
                        gravity_summary.append(tr(
                            "Tilt angle noise review needs a crossover RMS or a noise scale.",
                            "La revisión de ruido del Ángulo Tilt requiere un RMS de cruces o una escala de ruido.",
                            "A revisão de ruído do Ângulo Tilt requer RMS de cruzamentos ou uma escala de ruído.",
                        ))
                    else:
                        gravity_summary.append(tr(
                            "Tilt angle noise review · {flagged}/{cells} cells · scale {scale:.4g} nT/m",
                            "Revisión de ruido del Ángulo Tilt · {flagged}/{cells} celdas · escala {scale:.4g} nT/m",
                            "Revisão de ruído do Ângulo Tilt · {flagged}/{cells} células · escala {scale:.4g} nT/m",
                        ).format(**diagnostics))
                if "network" in details:
                    self.show_network_residuals(step)
                    network = details["network"]
                    single = len(network["single_reading_stations"])
                    gravity_summary.append(tr(
                        "{circuits} circuits · {anchored_bases} fixed bases · {degrees_of_freedom} degrees of freedom · weighted RMS {residual_rms_weighted_mgal:.4g} mGal",
                        "{circuits} circuitos · {anchored_bases} bases fijas · {degrees_of_freedom} grados de libertad · RMS ponderado {residual_rms_weighted_mgal:.4g} mGal",
                        "{circuits} circuitos · {anchored_bases} bases fixas · {degrees_of_freedom} graus de liberdade · RMS ponderado {residual_rms_weighted_mgal:.4g} mGal",
                    ).format(**network))
                    gravity_summary.append(tr(
                        "{single} single-reading stations · {rows_without_residual_redundancy} readings without redundancy · {flagged_rows} possible outliers (|r/σ| > {outlier_sigma:g})",
                        "{single} estaciones con una lectura · {rows_without_residual_redundancy} lecturas sin redundancia · {flagged_rows} posibles atípicos (|r/σ| > {outlier_sigma:g})",
                        "{single} estações com uma leitura · {rows_without_residual_redundancy} leituras sem redundância · {flagged_rows} possíveis valores atípicos (|r/σ| > {outlier_sigma:g})",
                    ).format(single=single, **network))
                if step["operation"] == "gravity_density":
                    density = details["density_kg_m3"]
                    uncertainty = details["conditional_density_std_kg_m3"]
                    gravity_summary.append(tr("Estimated density", "Densidad estimada", "Densidade estimada")
                                           + f" · {density:.1f} ± {uncertainty:.1f} kg/m³")
                if step["operation"] in GRAVITY_STEPS and details["missing_rows"]:
                    gravity_summary.append(
                        f"{tr(*LABELS[step['operation']])} · {details['missing_rows']} "
                        + tr("rows without a result", "filas sin resultado", "linhas sem resultado"))
            if gravity_summary:
                self.status.setText(self.status.text() + "\n" + "\n".join(gravity_summary))
            from qgis.core import QgsProject, QgsRasterLayer

            project = QgsProject.instance()
            group_name = plan.get("label", "").strip() or next(
                row["name"] for row in self.store.databases() if row["id"] == self.database)
            group = None
            for step in record["steps"]:
                if step["operation"] == "level":
                    from .survey_level_dialog import SurveyLevelDialog

                    self.level_dialog = SurveyLevelDialog(step["details"], self)
                    self.level_dialog.show()
                if step["operation"] == "qc":
                    self.prepare_qc(plan, step, record)
                if step["operation"] == "compensation":
                    try:
                        from ..qgis_plugin.survey_compensation_layers import comparison_layers

                        comparison_layers(self.store, self.database, plan, step, record)
                    except Exception as error:
                        self.status.setText(job_error(error))
                if review := step["details"].get("tilt_noise_review"):
                    diagnostic = QgsRasterLayer(
                        str(self.store.root / review),
                        tr("Tilt angle noise review", "Revisión de ruido del Ángulo Tilt", "Revisão de ruído do Ângulo Tilt"),
                    )
                    if diagnostic.isValid():
                        QgsProject.instance().addMapLayer(diagnostic)
                ternary = step["details"].get("ternary_raster")
                raster_path = ternary or step["details"].get("raster")
                if raster_path:
                    raster = QgsRasterLayer(
                        str(self.store.root / raster_path),
                        tr(*radiometry_ui.TERNARY) if ternary else self.gravity_grid_title(
                            step, plan, group_name, step["channels"].get("value", step["operation"])
                        ),
                    )
                    if raster.isValid():
                        if ternary:
                            radiometry_ui.style_ternary(raster)
                        else:
                            from ..qgis_plugin.georamp import apply_default_ramp, product_preset

                            source = self.grid_source_step(step, plan)
                            preset = product_preset(source["operation"])
                            channel = source["channels"].get("value", "")
                            preset = preset or product_preset(channel)
                            if preset:
                                apply_default_ramp(raster, preset=preset)
                        if group is None:
                            root = project.layerTreeRoot()
                            group = root.addGroup(unique_chain_group_name(root, group_name))
                            group.setCustomProperty("terraworkbench/job", record["id"])
                        project.addMapLayer(raster, False)
                        group.addLayer(raster)
                if step["details"].get("model"):
                    self.owner.inversionRequested.emit(
                        str(self.store.root / step["details"]["model"])
                    )

        self.owner.start(compute, done)

    def prepare_qc(self, plan, step, record):
        """Keep map construction off the GUI thread after numerical completion."""
        from qgis.PyQt.QtCore import QTimer
        from ..qgis_plugin.survey_qc import prepare_qc_map, publish_qc_map, show_qc

        self.qc_pending += 1

        def launch():
            if self.owner._dispose or self.owner._close_requested:
                self.qc_pending -= 1
                return
            if self.owner.worker is not None:
                QTimer.singleShot(20, launch)
                return

            def compute(cancel, progress):
                return prepare_qc_map(self.store, self.database, plan, step, record,
                                      canceled=cancel, progress=progress)

            def done(prepared):
                try:
                    layer, report = publish_qc_map(prepared)
                    self.qc_dialog = show_qc(layer, report, self)
                except Exception as error:
                    self.status.setText(job_error(error))

            self.owner.start(compute, done, tr("QC map and summary", "Mapa y resumen QC", "Mapa e resumo QC"))
            self.owner.worker.finished.connect(lambda: setattr(self, "qc_pending", self.qc_pending-1))

        QTimer.singleShot(0, launch)
