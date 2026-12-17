"""Localized text for optional survey measurements."""

from .i18n import text


def microlevel_note(metrics):
    show = {name: "—" if metrics[name] is None else f"{metrics[name]:.4g}"
            for name in ("correction_rms", "crossover_rms", "field_amplitude")}
    note = text(
        "Microleveling · RMS correction {correction_rms} · RMS crossovers {crossover_rms} · field P95–P05 {field_amplitude} (field units).",
        "Micronivelación · RMS corrección {correction_rms} · RMS cruces {crossover_rms} · campo P95–P05 {field_amplitude} (unidades del campo).",
        "Micronivelamento · RMS correção {correction_rms} · RMS cruzamentos {crossover_rms} · campo P95–P05 {field_amplitude} (unidades do campo).",
    ).format(**show)
    if metrics["missing"]:
        note += " " + text("Comparison needs all three measurements.", "La comparación requiere las tres medidas.",
                           "A comparação requer as três medidas.")
    if metrics["negligible"]:
        note += " " + text(
            "Negligible correction (orientative: ≤10% of crossover RMS and ≤1% of field amplitude).",
            "Corrección despreciable (orientativo: ≤10% del RMS de cruces y ≤1% de la amplitud del campo).",
            "Correção desprezível (orientativo: ≤10% do RMS dos cruzamentos e ≤1% da amplitude do campo).",
        )
    return note + " " + text("The automatic cap was tested on two surveys.",
                            "El tope automático se probó en dos levantamientos.",
                            "O limite automático foi testado em dois levantamentos.")
