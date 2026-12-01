"""Translate exceptions at host boundaries while retaining diagnostic causes."""

import re

from .i18n import language, translate


_MESSAGES = {
    "Water depth must be nonnegative in metres (positive down). Check for inverted bathymetry.": (
        "La profundidad de agua debe ser no negativa, en metros hacia abajo. Revisa el signo de la batimetría.",
        "A profundidade da água deve ser não negativa, em metros para baixo. Revise o sinal da batimetria.",
    ),
    "Marine sensor heights must be nonnegative in metres above mean sea level.": (
        "La altura del sensor marino debe ser no negativa, en metros sobre el nivel medio del mar.",
        "A altura do sensor marinho deve ser não negativa, em metros acima do nível médio do mar.",
    ),
    "Marine Bouguer requires heights relative to mean sea level.": (
        "Bouguer marina requiere alturas referidas al nivel medio del mar.",
        "Bouguer marinha exige alturas referidas ao nível médio do mar.",
    ),
    "Supply the dry ground height in metres for stations with zero water depth.": (
        "Indica la altura del terreno emergido en metros para estaciones con profundidad de agua cero.",
        "Informe a altura do terreno emerso em metros para estações com profundidade da água zero.",
    ),
    "At zero water depth, ground height must be nonnegative in metres.": (
        "Con profundidad de agua cero, la altura del terreno debe ser no negativa y estar en metros.",
        "Com profundidade da água zero, a altura do terreno deve ser não negativa e estar em metros.",
    ),
    "The combined DEM must cover every usable station, including the submerged bed.": (
        "El MDE combinado debe cubrir todas las estaciones utilizables, incluido el fondo sumergido.",
        "O MDE combinado deve cobrir todas as estações utilizáveis, incluindo o fundo submerso.",
    ),
    "The DEM must contain negative bed elevations at submerged stations. Check coverage and bathymetry sign.": (
        "El MDE debe contener cotas de fondo negativas en estaciones sobre agua. Revisa la cobertura y el signo.",
        "O MDE deve conter cotas negativas do fundo nas estações sobre água. Revise a cobertura e o sinal.",
    ),
    "The DEM must contain nonnegative elevations at dry stations. Check the coastline and vertical datum.": (
        "El MDE debe contener cotas no negativas en estaciones en tierra. Revisa la costa y el datum vertical.",
        "O MDE deve conter cotas não negativas nas estações em terra. Revise a costa e o datum vertical.",
    ),
    "Station depth or ground height disagrees with the combined DEM. Check metres and the vertical datum.": (
        "La profundidad o altura de estación difiere del MDE combinado. Revisa las unidades en metros y el datum vertical.",
        "A profundidade ou altura da estação difere do MDE combinado. Revise as unidades em metros e o datum vertical.",
    ),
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
    (r"Gravity input (.+) requires (.+); channel declares (.+)\.",
     "El canal de gravedad {0} requiere {1}. El canal declara {2}.",
     "O canal de gravidade {0} exige {1}. O canal declara {2}."),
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
