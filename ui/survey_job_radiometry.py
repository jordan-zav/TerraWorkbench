"""Localized controls for connected airborne radiometry."""

from ..terraworkbench_core.radiometry import DEFAULT_DOSE_COEFFICIENTS, IAEA_STRIPPING_GRADIENTS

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


def form(dialog):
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
            ("effective", ("Precomputed STP clearance", "Despeje STP calculado", "Altura STP calculada")),
            ("stp", ("Compute STP from temperature and pressure", "Calcular STP con temperatura y presión", "Calcular STP com temperatura e pressão")),
        ])
        dialog.note((
            "Use STP clearance in precomputed mode. With measured clearance, bind temperature and ambient pressure.",
            "Usa despeje STP en el modo precalculado. Con despeje medido, vincula temperatura y presión ambiental.",
            "Use altura STP no modo pré-calculado. Com altura medida, vincule temperatura e pressão atmosférica.",
        ))
        number("reference_m", ("Calibration reference clearance (m STP)", "Despeje de referencia de calibración (m STP)", "Altura de referência da calibração (m STP)"), 0)
        per_window("mu", ("{} attenuation magnitude (1/m)", "{} magnitud de atenuación (1/m)", "{} magnitude de atenuação (1/m)"), roles=("k", "u", "th", "total"))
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
        number("minimum_th", ("Minimum eTh for point ratios (ppm)", "eTh mínimo para razones por muestra (ppm)", "eTh mínimo para razões por amostra (ppm)"), 0)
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
        "rad_height": {"stp": ("temperature", "pressure"), "effective": ()},
        "rad_ratios": {"point": ("minimum_th",),
                       "accumulated": ("line", "time", "sum_k", "sum_u", "sum_th", "radius", "gap_seconds")},
    }[dialog.operation]
    visible = by_mode[mode]
    for key in set().union(*by_mode.values()):
        widget = dialog.fields.get(key) or dialog.parameters[key]
        widget.setVisible(key in visible)
        dialog.form.labelForField(widget).setVisible(key in visible)
