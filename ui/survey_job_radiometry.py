"""Localized controls for connected airborne radiometry."""

from qgis.PyQt.QtWidgets import QComboBox

from ..terraworkbench_core.radiometry import DEFAULT_DOSE_COEFFICIENTS, IAEA_STRIPPING_GRADIENTS
from ..terraworkbench_core.survey_job_radiometry import (
    CONCENTRATION_NAMES, CONCENTRATION_UNITS, RATIO_THRESHOLDS, SOURCE_NAMES, STP_NAMES,
)
from .i18n import PRE_GRID_FILTER_LABEL, PRE_GRID_FILTER_OPTIONS
from .survey_sheet import tr

LABELS = {
    "rad_qc": ("Radiometry channel QC", "QC de canales radiométricos", "QC de canais radiométricos"),
    "rad_live": ("Live time / dead time", "Tiempo vivo / tiempo muerto", "Tempo vivo / tempo morto"),
    "rad_background": ("Aircraft and cosmic background", "Fondo de aeronave y cósmico", "Fundo da aeronave e cósmico"),
    "rad_radon": ("Atmospheric radon", "Radón atmosférico", "Radônio atmosférico"),
    "rad_stripping": ("Compton stripping", "Separación Compton", "Separação Compton"),
    "rad_height": ("STP height and attenuation", "Altura STP y atenuación", "Altura STP e atenuação"),
    "rad_concentration": ("Concentrations and absorbed dose rate", "Concentraciones y tasa de dosis absorbida", "Concentrações e taxa de dose absorvida"),
    "rad_ratios": ("Radioelement ratios", "Razones de radioelementos", "Razões de radioelementos"),
}
ROLES = {
    "k": ("K window (cps)", "Ventana K (cps)", "Janela K (cps)"),
    "u": ("eU window (cps)", "Ventana eU (cps)", "Janela eU (cps)"),
    "th": ("eTh window (cps)", "Ventana eTh (cps)", "Janela eTh (cps)"),
    "total": ("Total count (cps)", "Conteo total (cps)", "Contagem total (cps)"),
    "cosmic": ("Cosmic window (cps)", "Ventana cósmica (cps)", "Janela cósmica (cps)"),
    "upward": ("Upward U window (cps)", "Ventana U ascendente (cps)", "Janela U ascendente (cps)"),
    "radon": ("Radon contribution to downward U (cps)", "Aporte de radón al U descendente (cps)", "Contribuição de radônio ao U descendente (cps)"),
    "live": ("Live time (ms)", "Tiempo vivo (ms)", "Tempo vivo (ms)"),
    "clearance": ("Terrain clearance (m)", "Despeje sobre el terreno (m)", "Altura sobre o terreno (m)"),
    "temperature": ("Air temperature (°C)", "Temperatura del aire (°C)", "Temperatura do ar (°C)"),
    "pressure": ("Ambient pressure (kPa)", "Presión ambiental (kPa)", "Pressão atmosférica (kPa)"),
    "pressure_hpa": ("Ambient pressure (hPa)", "Presión ambiental (hPa)", "Pressão atmosférica (hPa)"),
    "barometric_altitude": ("Pressure altitude (m)", "Altitud de presión (m)", "Altitude de pressão (m)"),
    "time": ("Acquisition time (s)", "Tiempo de adquisición (s)", "Tempo de aquisição (s)"),
}
RATIO_ROLES = {
    "k": ("K concentration (%)", "Concentración K (%)", "Concentração K (%)"),
    "u": ("eU concentration (ppm)", "Concentración eU (ppm)", "Concentração eU (ppm)"),
    "th": ("eTh concentration (ppm)", "Concentración eTh (ppm)", "Concentração eTh (ppm)"),
}
WINDOWS = {"k": "K", "u": "eU", "th": "eTh", "total": "TC", "upward": "↑U"}
MODE = ("Correction method", "Método de corrección", "Método de correção")
INTERVAL = ("Acquisition interval (ms)", "Intervalo de adquisición (ms)", "Intervalo de aquisição (ms)")
GAP = ("Maximum gap within a line (s)", "Salto máximo dentro de una línea (s)", "Lacuna máxima dentro de uma linha (s)")


SMOOTH_PARAMETERS = ("smooth_samples", "smooth_gap_seconds", "smooth_gap_m")


TERNARY = ("Radioelement ternary RGB", "Ternario radioelemental RGB", "Ternário radioelementar RGB")
EFFECTIVE = ("Effective STP clearance (m)", "Despeje efectivo STP (m)", "Altura efetiva STP (m)")
TERNARY_FIELDS = {"ternary_k": "k", "u": "u", "th": "th"}
TERNARY_OPTIONS = ("ternary_lower", "ternary_upper", "ternary_limits")


HEIGHT_ERRORS = {
    "Choose exactly one pressure channel, in kPa or hPa.": (
        "Elige un solo canal de presión, en kPa o hPa.",
        "Escolha apenas um canal de pressão, em kPa ou hPa.",
    ),
    "ISA pressure altitude must be between -2000 and 11000 m.": (
        "La altitud de presión ISA debe estar entre −2.000 y 11.000 m.",
        "A altitude de pressão ISA deve estar entre −2.000 e 11.000 m.",
    ),
    "STP height requires nonnegative clearance, T > -273.15 C and P > 0 kPa.": (
        "La altura STP requiere despeje no negativo, T > −273,15 °C y P > 0 kPa.",
        "A altura STP exige altura livre não negativa, T > −273,15 °C e P > 0 kPa.",
    ),
    "Reference and measured terrain clearance must be nonnegative in metres.": (
        "Las alturas de referencia y sobre el terreno deben ser no negativas en metros.",
        "As alturas de referência e sobre o terreno devem ser não negativas em metros.",
    ),
}


def height_error(message):
    return tr(message, *HEIGHT_ERRORS[message]) if message in HEIGHT_ERRORS else message


def alias(rows, aliases, units=()):
    for name in aliases:
        for row in rows:
            unit = (row.get("unit") or "").strip().casefold()
            if name in (row["name"].casefold(), row.get("display_name", "").casefold()):
                if not units or not unit or unit in units:
                    return row["name"]
    return None


def concentration_channels(rows, previous):
    return {
        role: next((
            f"@{step['id']}.{role}" for step in reversed(previous)
            if step["operation"] == "rad_concentration"
        ), None) or alias(rows, names, (CONCENTRATION_UNITS[role],))
        for role, names in CONCENTRATION_NAMES.items()
    }


def channel_defaults(rows, previous, operation, preferred):
    """Suggest explicit channel roles without changing persisted bindings."""
    if operation == "rad_ratios":
        preferred.update({k: v for k, v in concentration_channels(rows, previous).items() if v})
    if operation in ("rad_qc", "rad_live"):
        for role in ("k", "u", "th", "total", "cosmic", "upward", "live"):
            if not (preferred.get(role) or "").startswith("@"):
                units = ("ms",) if role == "live" else ("cps", "counts/s", "count/s", "c/s", "s-1")
                preferred[role] = alias(rows, SOURCE_NAMES[role], units)
    if operation == "rad_stripping":
        preferred["clearance"] = alias(rows, (*STP_NAMES, *SOURCE_NAMES["clearance"]), ("m",))
    if operation == "rad_height":
        preferred["clearance"] = alias(rows, STP_NAMES, ("m",))
        preferred["pressure"] = alias(rows, SOURCE_NAMES["pressure"], ("kpa",))
        # An unlabelled PRESS channel is suggested as kPa only. The user can assign hPa.
        hpa = [row for row in rows if (row.get("unit") or "").strip().casefold() in ("hpa", "mbar")]
        preferred["pressure_hpa"] = alias(hpa, SOURCE_NAMES["pressure_hpa"]) or alias(
            rows, SOURCE_NAMES["pressure_hpa"][:2], ("hpa", "mbar"),
        )
        preferred["barometric_altitude"] = alias(rows, SOURCE_NAMES["barometric_altitude"], ("m",))
    return preferred


def height_defaults(rows, channels):
    effective = alias(rows, STP_NAMES, ("m",))
    measured = alias(rows, SOURCE_NAMES["clearance"], ("m",))
    if not effective and measured and channels.get("temperature"):
        if channels.get("pressure") or channels.get("pressure_hpa"):
            return "stp", measured
        if channels.get("barometric_altitude"):
            return "barometric", measured
    return "precomputed_stp", effective


def ternary_form(dialog, rows, previous):
    dialog.choice("ternary_stretch", TERNARY, [
        ("", ("Off", "Desactivado", "Desativado")),
        ("percentile", ("Percentile stretch", "Realce por percentiles", "Realce por percentis")),
        ("equalized", ("Histogram equalization", "Ecualización de histograma", "Equalização de histograma")),
        ("physical", ("Physical limits", "Límites físicos", "Limites físicos")),
    ])
    candidates = dialog.fields["value"]
    suggested = concentration_channels(rows, previous)
    for key, role in TERNARY_FIELDS.items():
        combo = dialog.fields[key] = QComboBox()
        for index in range(candidates.count()):
            combo.addItem(candidates.itemText(index), candidates.itemData(index))
        combo.setCurrentIndex(max(0, combo.findData(suggested[role])))
        dialog.form.addRow(tr(*RATIO_ROLES[role]), combo)
    for key, label, default in (
        ("ternary_lower", ("Lower percentile", "Percentil inferior", "Percentil inferior"), 2),
        ("ternary_upper", ("Upper percentile", "Percentil superior", "Percentil superior"), 98),
    ):
        dialog.number(key, label, default)
        dialog.parameters[key].setRange(0, 100)
    dialog.text_field("ternary_limits", (
        "Physical limits (K min,max, eTh min,max, eU min,max)",
        "Límites físicos (K mín,máx, eTh mín,máx, eU mín,máx)",
        "Limites físicos (K mín,máx, eTh mín,máx, eU mín,máx)",
    ))
    dialog.parameters["ternary_limits"].setPlaceholderText("0, 4, 0, 20, 0, 8")

    def refresh_ternary():
        stretch = dialog.parameters["ternary_stretch"].currentData()
        for key, visible in (
            ("value", not stretch), *((key, bool(stretch)) for key in TERNARY_FIELDS),
            ("ternary_lower", stretch in ("percentile", "equalized")),
            ("ternary_upper", stretch in ("percentile", "equalized")),
            ("ternary_limits", stretch == "physical"),
        ):
            widget = dialog.fields.get(key) or dialog.parameters[key]
            widget.setVisible(visible)
            dialog.form.labelForField(widget).setVisible(visible)

    dialog.parameters["ternary_stretch"].currentIndexChanged.connect(refresh_ternary)
    refresh_ternary()


def ternary_parameters(channels, parameters):
    selected = {key: channels.pop(key, None) for key in TERNARY_FIELDS}
    options = {key: parameters.pop(key) for key in TERNARY_OPTIONS}
    if not parameters["ternary_stretch"]:
        parameters.pop("ternary_stretch")
        return
    if not all(selected.values()) or len(set(selected.values())) != 3:
        raise ValueError(tr("Choose distinct K, eTh and eU channels.", "Elige canales distintos de K, eTh y eU.",
                            "Escolha canais distintos de K, eTh e eU."))
    channels.update(value=selected["ternary_k"], u=selected["u"], th=selected["th"])
    if parameters["ternary_stretch"] == "physical":
        try:
            values = [float(value) for value in options["ternary_limits"].split(",")]
            if len(values) != 6 or any(
                not float("-inf") < lo < hi < float("inf") for lo, hi in zip(values[::2], values[1::2])
            ):
                raise ValueError
        except ValueError as error:
            raise ValueError(tr(
                "Enter six finite limits, minimum then maximum for each element.",
                "Indica seis límites finitos, mínimo y máximo para cada elemento.",
                "Informe seis limites finitos, mínimo e máximo para cada elemento.",
            )) from error
        parameters["ternary_limits"] = list(zip(values[::2], values[1::2]))
    else:
        lo, hi = options["ternary_lower"], options["ternary_upper"]
        if hi <= lo:
            raise ValueError(tr("The upper percentile must exceed the lower percentile.",
                                "El percentil superior debe superar al inferior.",
                                "O percentil superior deve superar o inferior."))
        parameters.update(ternary_lower=lo, ternary_upper=hi)


def style_ternary(layer):
    from qgis.core import QgsMultiBandColorRenderer

    renderer = QgsMultiBandColorRenderer(layer.dataProvider(), 1, 2, 3)
    renderer.setAlphaBand(4)
    layer.setRenderer(renderer)


def grid_form(dialog):
    dialog.choice("pre_grid_smooth", PRE_GRID_FILTER_LABEL, PRE_GRID_FILTER_OPTIONS)
    dialog.number("smooth_samples", (
        "Odd filter width (samples)", "Ancho impar del filtro (muestras)", "Largura ímpar do filtro (amostras)",
    ), 5)
    samples = dialog.parameters["smooth_samples"]
    samples.setDecimals(0)
    samples.setRange(1, 1001)
    samples.setSingleStep(2)
    dialog.number("smooth_gap_seconds", GAP, 2)
    dialog.number("smooth_gap_m", (
        "Maximum spacing within a line (m)", "Espaciado máximo dentro de una línea (m)",
        "Espaçamento máximo dentro de uma linha (m)",
    ), 150)
    for key in SMOOTH_PARAMETERS[1:]:
        dialog.parameters[key].setMinimum(0.0001)


def form(dialog, rows=()):
    op = dialog.operation

    def number(key, labels, default, decimals=8):
        dialog.number(key, labels, default)
        widget = dialog.parameters[key]
        widget.setDecimals(decimals)
        widget.setValue(default)

    def per_window(prefix, labels, default=0, roles=WINDOWS):
        for role in roles:
            number(prefix + "_" + role, tuple(label.format(WINDOWS[role]) for label in labels), default)

    if op == "rad_qc":
        number("interval_ms", INTERVAL, 1000)
        dialog.note((
            "Bind the available QC windows. Flag bits 1/2/4/8 mark elemental windows, live time, radon and auxiliary windows. Flagged rows are blanked.",
            "Vincula las ventanas disponibles. Los bits 1/2/4/8 marcan ventanas elementales, tiempo vivo, radón y ventanas auxiliares. Las filas marcadas quedan vacías.",
            "Vincule as janelas disponíveis. Os bits 1/2/4/8 marcam janelas elementares, tempo vivo, radônio e janelas auxiliares. As linhas marcadas ficam vazias.",
        ))
    elif op == "rad_live":
        dialog.choice("mode", MODE, [
            ("live", ("Measured live time", "Tiempo vivo medido", "Tempo vivo medido")),
            ("dead", ("Non-paralyzable dead time", "Tiempo muerto no paralizable", "Tempo morto não paralisável")),
        ])
        number("interval_ms", INTERVAL, 1000)
        number("dead_time_s", ("Detector dead time (s)", "Tiempo muerto del detector (s)", "Tempo morto do detector (s)"), 0)
        dialog.note((
            "Use rates normalized by the acquisition interval. For counts in a 1 s interval the numbers are identical. Supply the measured live time or the detector total rate.",
            "Usa tasas normalizadas por el intervalo de adquisición. En un intervalo de 1 s las cuentas tienen el mismo valor numérico. Suministra tiempo vivo medido o la tasa total del detector.",
            "Use taxas normalizadas pelo intervalo de aquisição. Em um intervalo de 1 s as contagens têm o mesmo valor numérico. Forneça o tempo vivo medido ou a taxa total do detector.",
        ))
    elif op == "rad_background":
        number("hann_cosmic", ("Cosmic Hann length (samples)", "Longitud Hann cósmica (muestras)", "Comprimento Hann cósmico (amostras)"), 1, 0)
        number("gap_seconds", GAP, 2)
        per_window("aircraft", ("{} aircraft (cps)", "{} aeronave (cps)", "{} aeronave (cps)"))
        per_window("cosmic", ("{} cosmic slope (cps/cps)", "{} pendiente cósmica (cps/cps)", "{} inclinação cósmica (cps/cps)"))
    elif op == "rad_radon":
        dialog.choice("mode", MODE, [
            ("channel", ("Supplied downward U radon", "Radón suministrado en U descendente", "Radônio fornecido em U descendente")),
            ("upward", ("Calibrated upward detector", "Detector ascendente calibrado", "Detector ascendente calibrado")),
        ])
        number("gap_seconds", GAP, 2)
        for key, symbol in (("a1", "a₁"), ("a2", "a₂"), ("au", "aᵤ"), ("ath", "aₜₕ"), ("bu", "bᵤ"), ("bth", "bₜₕ")):
            labels = (f"{symbol} (cps)",) * 3 if key.startswith("b") else (f"{symbol} (cps/cps)",) * 3
            number(key, labels, 0)
        per_window("hann", ("{} Hann length (samples)", "{} longitud Hann (muestras)", "{} comprimento Hann (amostras)"), 1, ("u", "th", "upward"))
        per_window("response", ("{} radon slope (cps/cps)", "{} pendiente de radón (cps/cps)", "{} inclinação de radônio (cps/cps)"), roles=("k", "th", "total"))
        per_window("offset", ("{} radon intercept (cps)", "{} intercepto de radón (cps)", "{} intercepto de radônio (cps)"), roles=("k", "th", "total"))
        dialog.note((
            "The supplied channel represents radon in the downward U window. The upward method uses background-corrected U, Th and upward U.",
            "El canal suministrado representa el radón en U descendente. El método ascendente usa U, Th y U ascendente con fondo corregido.",
            "O canal fornecido representa o radônio em U descendente. O método ascendente usa U, Th e U ascendente com fundo corrigido.",
        ))
    elif op == "rad_stripping":
        for key, symbol, transition in (("alpha", "α", "Th → U"), ("beta", "β", "Th → K"),
                                        ("gamma", "γ", "U → K"), ("a", "a", "U → Th"),
                                        ("b", "b", "K → Th"), ("g", "g", "K → U")):
            number(key, (f"{symbol} · {transition} (cps/cps)",) * 3, 0)
        for key, symbol, value in zip(("alpha", "beta", "gamma"), ("α", "β", "γ"), IAEA_STRIPPING_GRADIENTS):
            number("slope_" + key, (f"Δ{symbol}/m",) * 3, value)
    elif op == "rad_height":
        dialog.choice("mode", MODE, [
            ("precomputed_stp", ("Precomputed STP clearance", "Despeje STP precalculado", "Altura STP pré-calculada")),
            ("stp", ("Radar clearance, temperature and pressure", "Despeje radar, temperatura y presión", "Altura radar, temperatura e pressão")),
            ("barometric", ("Radar clearance, temperature and ISA pressure altitude",
                            "Despeje radar, temperatura y altitud de presión ISA",
                            "Altura radar, temperatura e altitude de pressão ISA")),
        ])
        effective = alias(rows, STP_NAMES, ("m",))
        measured = alias(rows, SOURCE_NAMES["clearance"], ("m",))
        mode = dialog.parameters["mode"]
        suggested_mode, _ = height_defaults(rows, {key: field.currentData() for key, field in dialog.fields.items()})
        mode.setCurrentIndex(mode.findData(suggested_mode))
        clearance = dialog.fields["clearance"]
        choices = {}

        def swap_clearance():
            direct = mode.currentData() == "precomputed_stp"
            key = "effective" if direct else "measured"
            clearance.setCurrentIndex(max(0, clearance.findData(choices.get(key, effective if direct else measured))))
            dialog.form.labelForField(clearance).setText(tr(*(EFFECTIVE if direct else ROLES["clearance"])))

        def remember_clearance():
            choices["effective" if mode.currentData() == "precomputed_stp" else "measured"] = clearance.currentData()

        mode.currentIndexChanged.connect(swap_clearance)
        swap_clearance()
        clearance.activated.connect(remember_clearance)
        number("reference_m", ("Calibration reference clearance (m STP)", "Despeje de referencia de calibración (m STP)", "Altura de referência da calibração (m STP)"), 0)
        per_window("mu", ("{} attenuation magnitude (1/m)", "{} magnitud de atenuación (1/m)", "{} magnitude de atenuação (1/m)"), roles=("k", "u", "th", "total"))
        for key in ("reference_m", "mu_k", "mu_u", "mu_th", "mu_total"):
            dialog.parameters[key].setMinimum(0)
    elif op == "rad_concentration":
        for role, unit, dose in zip(("k", "u", "th"), ("%", "ppm", "ppm"), DEFAULT_DOSE_COEFFICIENTS):
            key = WINDOWS[role]
            number("sensitivity_" + role, (f"{key} (cps/{unit})",) * 3, 0)
            number("dose_" + role, (f"{key} (nGy/h)/{unit}",) * 3, dose)
        per_window("offset", ("{} calibration offset (cps)", "{} intercepto de calibración (cps)", "{} intercepto de calibração (cps)"), roles=("k", "u", "th"))
        number("total_sensitivity", ("TC sensitivity (cps/(nGy/h); 0 skips dose)", "Sensibilidad TC (cps/(nGy/h); 0 omite dosis)", "Sensibilidade TC (cps/(nGy/h); 0 omite dose)"), 0)
    else:
        dialog.choice("mode", ("Ratio method", "Método de razones", "Método de razões"), [
            ("point", ("Per sample", "Por muestra", "Por amostra")),
            ("accumulated", ("Accumulated within a line", "Acumuladas dentro de una línea", "Acumuladas dentro de uma linha")),
        ])
        number("minimum_k", ("Minimum K (%)", "K mínimo (%)", "K mínimo (%)"), 0.15)
        number("minimum_th", ("Minimum eTh denominator (ppm)", "Denominador eTh mínimo (ppm)", "Denominador eTh mínimo (ppm)"), 0)
        for key, label in zip(RATIO_THRESHOLDS, ("K (%)", "eU (ppm)", "eTh (ppm)")):
            number(key, (f"{label} sample threshold", f"Umbral por muestra de {label}",
                         f"Limiar por amostra de {label}"), -1)
            widget = dialog.parameters[key]
            widget.setMinimum(-1)
            widget.setSpecialValueText(tr("Unset", "Sin definir", "Não definido"))
        dialog.note((
            "Explicit thresholds use K ≥ minimum, eU > minimum and eTh > minimum. Point ratios mask only the participating elements. Accumulation splits at rejected samples.",
            "Los umbrales explícitos usan K ≥ mínimo, eU > mínimo y eTh > mínimo. Las razones puntuales enmascaran solo los elementos del cociente. La acumulación se corta en las muestras rechazadas.",
            "Os limiares explícitos usam K ≥ mínimo, eU > mínimo e eTh > mínimo. As razões pontuais mascaram apenas os elementos do quociente. A acumulação é interrompida nas amostras rejeitadas.",
        ))
        for role, label, default in zip(("k", "u", "th"), ("K (%)", "eU (ppm)", "eTh (ppm)"), (1, 5, 5)):
            number("sum_" + role, (f"Sum threshold {label}", f"Umbral acumulado {label}", f"Limiar acumulado {label}"), default)
        number("radius", ("Radius (samples per side)", "Radio (muestras por lado)", "Raio (amostras por lado)"), 20, 0)
        number("gap_seconds", GAP, 2)

    if "mode" in dialog.parameters:
        dialog.parameters["mode"].currentIndexChanged.connect(lambda: refresh(dialog))
        refresh(dialog)


def refresh(dialog):
    mode = dialog.parameters["mode"].currentData()
    by_mode = {
        "rad_live": {"live": ("live", "interval_ms"), "dead": ("dead_time_s",)},
        "rad_radon": {
            "channel": ("radon",),
            "upward": ("upward", "line", "time", "gap_seconds", "a1", "a2", "au", "ath", "bu", "bth",
                       "hann_u", "hann_th", "hann_upward"),
        },
        "rad_height": {"stp": ("temperature", "pressure", "pressure_hpa"), "precomputed_stp": (),
                       "barometric": ("temperature", "barometric_altitude")},
        "rad_ratios": {"point": ("minimum_th",),
                       "accumulated": ("line", "time", "sum_k", "sum_u", "sum_th", "radius", "gap_seconds")},
    }[dialog.operation]
    visible = by_mode[mode]
    for key in set().union(*by_mode.values()):
        widget = dialog.fields.get(key) or dialog.parameters[key]
        widget.setVisible(key in visible)
        dialog.form.labelForField(widget).setVisible(key in visible)
