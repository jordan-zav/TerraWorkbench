"""Shared elevation model guidance."""

from .i18n import text


def terrain_quality_note():
    return text(
        "Copernicus GLO-30 is a 30 m digital surface model (DSM). It includes treetops and buildings and smooths steep relief, so estimated clearance can be below the true height above ground. Prefer a local bare-earth digital terrain model (DTM) when available.",
        "Copernicus GLO-30 es un modelo digital de superficie (DSM) de 30 m. Incluye copas de árboles y edificios y suaviza el relieve abrupto, por lo que la altura libre estimada puede ser menor que la real. Si existe, se prefiere un modelo digital del terreno (DTM) local de suelo desnudo.",
        "Copernicus GLO-30 é um modelo digital de superfície (DSM) de 30 m. Inclui copas de árvores e edifícios e suaviza o relevo abrupto, por isso a altura livre estimada pode ser menor que a real. Quando disponível, prefira um modelo digital do terreno (DTM) local de solo exposto.",
    )
