"""Presentation dictionary. Historical field identifiers remain unchanged."""

from .i18n import text


def quantity(key):
    """Return label, unit and convention for a canonical presentation quantity."""
    entries = {
        "flags": (text("QC bit mask", "Máscara de bits QC", "Máscara de bits QC"), "1", text("0 = passed; bits describe independent failures", "0 = aprobado; cada bit indica un fallo independiente", "0 = aprovado; cada bit indica uma falha independente")),
        "azimuth_grid": (text("Grid azimuth", "Azimut de grilla", "Azimute da grade"), "°", text("Clockwise from grid north; not true north", "Horario desde el norte de grilla; no es norte verdadero", "Horário desde o norte da grade; não é norte verdadeiro")),
        "residual": (text("Residual", "Residual", "Resíduo"), text("observation unit", "unidad observada", "unidade observada"), text("Observed minus predicted", "Observado menos predicho", "Observado menos previsto")),
        "gradient": (text("Magnetic gradient", "Gradiente magnético", "Gradiente magnético"), "nT/m", ""),
        "susceptibility": (text("Susceptibility", "Susceptibilidad", "Suscetibilidade"), "SI", text("Dimensionless; not magnetization (A/m)", "Adimensional; no es magnetización (A/m)", "Adimensional; não é magnetização (A/m)")),
        "magnetization": (text("Magnetization", "Magnetización", "Magnetização"), "A/m", ""),
        "inclination": (text("Inclination", "Inclinación", "Inclinação"), "°", text("Positive down", "Positiva hacia abajo", "Positiva para baixo")),
    }
    return entries[key]


def quantity_help():
    return "\n".join(f"{label} [{unit}]: {convention}" for label, unit, convention in (quantity(key) for key in ("flags", "azimuth_grid", "residual", "gradient", "susceptibility", "magnetization", "inclination")))
