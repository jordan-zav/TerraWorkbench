"""Translate exceptions at host boundaries while retaining diagnostic causes."""

import re

from .i18n import language, translate


_MESSAGES = {
    "A valid input raster is required.": ("Se requiere un ráster de entrada válido.", "É necessário um raster de entrada válido."),
    "MIRAGE requires Python >= 3.11.": ("MIRAGE requiere Python >= 3.11.", "MIRAGE exige Python >= 3.11."),
    "GDAL could not open the input raster.": ("GDAL no pudo abrir el ráster de entrada.", "GDAL não conseguiu abrir o raster de entrada."),
    "The selected raster band does not exist.": ("La banda seleccionada no existe.", "A banda selecionada não existe."),
    "Unknown preparation operation.": ("Operación de preparación desconocida.", "Operação de preparação desconhecida."),
    "Compensation channels must have identical shapes.": ("Los canales de compensación deben tener la misma forma.", "Os canais de compensação devem ter a mesma forma."),
    "Wavelet numerical overflow.": ("Desbordamiento numérico de la wavelet.", "Estouro numérico da wavelet."),
    "Wavelet grid needs finite samples without infinities.": ("La grilla wavelet requiere muestras finitas y sin infinitos.", "A grade wavelet exige amostras finitas sem infinitos."),
    "Choose haar, db2, db4 or sym4.": ("Elija haar, db2, db4 o sym4.", "Escolha haar, db2, db4 ou sym4."),
    "Wavelet workspace exceeds limits or invalid raster shape.": ("El ráster wavelet tiene una forma inválida o supera los límites de memoria.", "O raster wavelet tem forma inválida ou excede os limites de memória."),
    "Wavelet suppression strength must be 0–1.": ("La fuerza de atenuación wavelet debe estar entre 0 y 1.", "A força de atenuação wavelet deve estar entre 0 e 1."),
}
_PARAMETERIZED = (
    (r"Wavelet levels must satisfy 1 <= first <= last <= decomposition <= (\d+)\.",
     "Los niveles deben cumplir 1 <= primero <= último <= descomposición <= {0}.",
     "Os níveis devem cumprir 1 <= primeiro <= último <= decomposição <= {0}."),
    (r"(.+) must be positive\.", "{0} debe ser positivo.", "{0} deve ser positivo."),
)


def host_error(error):
    """Localize known core templates before interpolation; keep unknown causes.

    Unknown third-party messages are diagnostic details, not silently discarded
    or presented as if they had been translated.
    """
    message = str(error)
    lang = language()
    if lang == "en":
        return message
    index = 0 if lang == "es" else 1
    if message in _MESSAGES:
        return _MESSAGES[message][index]
    for pattern, es, pt in _PARAMETERIZED:
        match = re.fullmatch(pattern, message)
        if match:
            return (es if lang == "es" else pt).format(*match.groups())
    localized = translate(message)
    if localized != message:
        return localized
    if isinstance(error, InterruptedError):
        return ("Operación cancelada." if lang == "es" else "Operação cancelada.")
    title = ("No se pudo completar la operación. Causa técnica: " if lang == "es"
             else "Não foi possível concluir a operação. Causa técnica: ")
    return title + message
