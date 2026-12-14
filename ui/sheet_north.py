"""Localized labels and help for geodetic sheet parameters."""

from .i18n import text


def north_parameters():
    """Return labels and help for the date, magnetic declination and annual change."""
    return (
        ("survey_date", text("Survey date", "Fecha del levantamiento", "Data do levantamento"),
         text("A complete date (YYYY-MM-DD or DD/MM/YYYY) enables IGRF where available.",
              "Se admite AAAA-MM-DD o DD/MM/AAAA. Se requiere una fecha completa para calcular la declinación con IGRF.",
              "Informe uma data completa (AAAA-MM-DD ou DD/MM/AAAA) para calcular a declinação com o IGRF, quando disponível.")),
        ("declination_deg", text("Magnetic declination (degrees)", "Declinación magnética (grados)",
                                 "Declinação magnética (graus)"),
         text("Positive angles are clockwise from true north. A manual value overrides the IGRF estimate.",
              "Los grados son positivos hacia el este. La declinación manual tiene prioridad sobre IGRF.",
              "O valor manual tem prioridade sobre o IGRF. A declinação é positiva a leste do norte verdadeiro.")),
        ("annual_change_deg", text("Annual change (degrees/year)", "Variación anual (grados/año)",
                                   "Variação anual (graus/ano)"),
         text("Signed change in degrees per year for a manual declination.",
              "Variación en grados por año con signo para una declinación manual.",
              "Variação anual com sinal, em graus por ano, associada à declinação manual.")),
    )


def sheet_presentation_parameters():
    """Labels and help for render options exposed in the workflow graph."""
    return (
        ("language", text("Sheet language", "Idioma de la lámina", "Idioma da prancha"),
         text("en, es or pt for all generated sheet labels.",
              "en, es o pt para todos los rótulos generados de la lámina.",
              "Os rótulos gerados na prancha aceitam en (inglês), es (espanhol) ou pt (português).")),
        ("page_orientation", text("Page orientation", "Orientación de página", "Orientação da página"),
         text("Automatic fits the largest undistorted map. The options are auto, landscape and portrait.",
              "El modo automático elige la orientación que permite el mapa más grande a su proporción original. Las opciones son auto (automática), landscape (apaisada) y portrait (vertical).",
              "O modo automático escolhe o formato que comporta o maior mapa sem alterar suas proporções. As opções são auto, landscape (paisagem) e portrait (retrato).")),
    )
