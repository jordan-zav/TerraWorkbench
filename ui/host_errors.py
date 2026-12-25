"""Translate exceptions at host boundaries while retaining diagnostic causes."""

import re

from .i18n import language, translate


_MESSAGES = {
    "The requested area exceeds the DEM size limit": (
        "El área solicitada supera el límite de tamaño del DEM.",
        "A área solicitada excede o limite de tamanho do MDE.",
    ),
    "Invalid WGS84 bounds": (
        "La extensión no es válida en WGS84. Selecciona un área dentro de un solo lado del antimeridiano.",
        "A extensão é inválida em WGS84. Selecione uma área em apenas um lado do antimeridiano.",
    ),
    "A colour raster must be placed as a map.": (
        "Un ráster de color se debe colocar como mapa.", "Um raster colorido deve ser posicionado como mapa.",
    ),
    "Cannot reproject map raster": ("No se pudo reproyectar el mapa.", "Não foi possível reprojetar o mapa."),
    "The map and the selected terrain do not overlap": (
        "El mapa no coincide con el terreno seleccionado.", "O mapa não se sobrepõe ao terreno selecionado.",
    ),
    "The selected scene surface is unavailable": (
        "La superficie seleccionada no está disponible.", "A superfície selecionada não está disponível.",
    ),
    "Drape limit exceeded. Reduce resolution or extent.": (
        "Se superó el límite de drapeado. Reduce la resolución o la extensión.",
        "O limite de drapeamento foi atingido. Reduza a resolução ou a extensão.",
    ),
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
    "3D sample limit exceeded; increase sampling spacing": (
        "Se superó el límite de muestras 3D. Aumenta el espaciado de muestreo.",
        "O limite de amostras 3D foi excedido. Aumente o espaçamento de amostragem.",
    ),
    "Provide one to eight different finite thresholds with opacity from 0 to 1": (
        "Se requieren de uno a ocho umbrales finitos distintos, con opacidad de 0 a 1.",
        "Informe de um a oito limiares finitos distintos, com opacidade de 0 a 1.",
    ),
    "3D triangle limit exceeded; increase sampling spacing": (
        "Se superó el límite de triángulos 3D. Aumenta el espaciado de muestreo.",
        "O limite de triângulos 3D foi excedido. Aumente o espaçamento de amostragem.",
    ),
    "A geoid operation requires explicit vertical CRS definitions": (
        "La conversión mediante el geoide requiere definir explícitamente el CRS vertical.",
        "A conversão com geoide exige definições explícitas do SRC vertical.",
    ),
    "A horizontal map requires increasing X and Y extents": (
        "Un mapa horizontal requiere que el máximo supere al mínimo en X y en Y.",
        "Um mapa horizontal exige que o máximo seja maior que o mínimo em X e em Y.",
    ),
    "A vertical map requires distinct endpoints and bottom < top": (
        "Un mapa vertical requiere extremos distintos y una cota inferior menor que la superior.",
        "Um mapa vertical exige extremidades distintas e uma cota inferior menor que a superior.",
    ),
    "CRS must be a WKT or authority string": (
        "El CRS debe expresarse en WKT o con un código de autoridad.",
        "O SRC deve ser expresso em WKT ou por um código de autoridade.",
    ),
    "Cannot read map raster": (
        "No se pudo leer el ráster del mapa.",
        "Não foi possível ler o raster do mapa.",
    ),
    "Cannot read vector dataset": (
        "No se pudo leer el archivo vectorial.",
        "Não foi possível ler o arquivo vetorial.",
    ),
    "Choose a separate colour field.": (
        "El color requiere un campo distinto.",
        "Escolha um campo de cor distinto.",
    ),
    "Choose a valid CRS.": (
        "Se requiere un CRS válido.",
        "Escolha um SRC válido.",
    ),
    "Choose density contrast or absolute density and its units": (
        "Selecciona densidad absoluta o contraste de densidad e indica sus unidades.",
        "Selecione densidade absoluta ou contraste de densidade e informe suas unidades.",
    ),
    "Choose susceptibility SI or cgs": (
        "Selecciona las unidades de susceptibilidad, SI o cgs.",
        "Selecione as unidades de suscetibilidade, SI ou cgs.",
    ),
    "Choose the vertical reference.": (
        "Se requiere indicar la referencia vertical.",
        "Escolha a referência vertical.",
    ),
    "Cyclic TSurf vertex alias": (
        "La referencia a un vértice de TSurf es cíclica.",
        "A referência a um vértice de TSurf é cíclica.",
    ),
    "Expected a three-dimensional UBC mesh": (
        "Se requiere una malla UBC tridimensional.",
        "É necessária uma malha UBC tridimensional.",
    ),
    "GDAL failed while converting the selected grid.": (
        "GDAL no pudo convertir la cuadrícula seleccionada.",
        "O GDAL não conseguiu converter a grade selecionada.",
    ),
    "GX could not read this voxel. Export it as UBC or GOCAD Voxet.": (
        "GX no pudo leer el volumen. Se puede importar tras exportarlo a UBC o GOCAD Voxet.",
        "O GX não conseguiu ler esse voxel. Exporte-o como UBC ou GOCAD Voxet.",
    ),
    "Incomplete Voxet binary": (
        "El archivo binario de Voxet está incompleto.",
        "O arquivo binário do Voxet está incompleto.",
    ),
    "Invalid CRS": (
        "CRS no válido.",
        "SRC inválido.",
    ),
    "Invalid active-cell mask": (
        "La máscara de celdas activas no es válida.",
        "A máscara de células ativas é inválida.",
    ),
    "Map the required fields to distinct columns.": (
        "Cada campo obligatorio requiere una columna distinta.",
        "Mapeie os campos obrigatórios para colunas distintas.",
    ),
    "Multidimensional NetCDF reader unavailable": (
        "El lector multidimensional de NetCDF no está disponible.",
        "O leitor multidimensional de NetCDF está indisponível.",
    ),
    "NetCDF requires explicit X, Y and Z indexing variables": (
        "NetCDF requiere variables de indexación explícitas para X, Y y Z.",
        "O NetCDF exige variáveis de indexação explícitas para X, Y e Z.",
    ),
    "NetCDF requires uniformly spaced XYZ coordinates": (
        "NetCDF requiere coordenadas XYZ con espaciado uniforme.",
        "O NetCDF exige coordenadas XYZ com espaçamento uniforme.",
    ),
    "No PointZ or LineStringZ features found": (
        "No se encontraron entidades PointZ ni LineStringZ.",
        "Nenhuma feição PointZ ou LineStringZ foi encontrada.",
    ),
    "No finite XYZ points": (
        "No hay puntos con coordenadas XYZ finitas.",
        "Não há pontos com coordenadas XYZ finitas.",
    ),
    "No finite block values": (
        "No hay valores finitos en los bloques.",
        "Os blocos não têm valores finitos.",
    ),
    "No numeric rows": (
        "No hay filas con datos numéricos.",
        "Não há linhas com dados numéricos.",
    ),
    "No suitable local PROJ geoid grid.": (
        "PROJ no dispone de una cuadrícula local de geoide compatible.",
        "O PROJ não dispõe de um geoide local adequado.",
    ),
    "No supported model properties": (
        "El modelo no contiene propiedades compatibles.",
        "O modelo não contém propriedades compatíveis.",
    ),
    "No triangles in selected surface": (
        "La superficie seleccionada no contiene triángulos.",
        "A superfície selecionada não contém triângulos.",
    ),
    "No valid mesh triangles": (
        "La malla no contiene triángulos válidos.",
        "A malha não contém triângulos válidos.",
    ),
    "PLY/STL requires meshio; export to OBJ": (
        "PLY y STL requieren meshio. Puedes exportar a OBJ.",
        "PLY e STL exigem meshio. Você pode exportar para OBJ.",
    ),
    "Point clouds require the QGIS PDAL provider and the scene CRS": (
        "Las nubes de puntos requieren el proveedor PDAL de QGIS y el mismo CRS que la escena.",
        "Nuvens de pontos exigem o provedor PDAL do QGIS e o mesmo SRC da cena.",
    ),
    "QGIS could not establish the Z range of the point cloud": (
        "QGIS no pudo determinar el intervalo de cotas de la nube de puntos.",
        "O QGIS não conseguiu determinar o intervalo de cotas da nuvem de pontos.",
    ),
    "QGIS could not open the LAS/LAZ dataset": (
        "QGIS no pudo abrir el archivo LAS/LAZ.",
        "O QGIS não conseguiu abrir o arquivo LAS/LAZ.",
    ),
    "Raster has no usable affine transform": (
        "El ráster no tiene una transformación afín utilizable.",
        "O raster não tem uma transformação afim utilizável.",
    ),
    "Reproject volumetric cells to the scene CRS before import": (
        "Reproyecta las celdas volumétricas al CRS de la escena antes de importar.",
        "Reprojete as células volumétricas para o SRC da cena antes de importar.",
    ),
    "Rotated or skewed Voxet needs resampling before import": (
        "El Voxet rotado u oblicuo requiere remuestreo antes de importarlo.",
        "Um Voxet rotacionado ou oblíquo exige reamostragem antes da importação.",
    ),
    "Select a projected scene CRS in metres.": (
        "La escena requiere un CRS proyectado en metros.",
        "Selecione um SRC de cena projetado em metros.",
    ),
    "Select a scalar cell variable in the VTK dataset": (
        "Selecciona una variable escalar por celda en el archivo VTK.",
        "Selecione uma variável escalar por célula no arquivo VTK.",
    ),
    "Select one three-dimensional NetCDF variable": (
        "Selecciona una sola variable tridimensional de NetCDF.",
        "Selecione uma única variável tridimensional do NetCDF.",
    ),
    "The map has no finite cells or coordinates": (
        "El mapa no tiene celdas o coordenadas finitas.",
        "O mapa não tem células ou coordenadas finitas.",
    ),
    "The surface cannot be reduced to the selected triangle budget": (
        "No se puede reducir la superficie al límite de triángulos seleccionado.",
        "Não é possível reduzir a superfície ao limite de triângulos selecionado.",
    ),
    "The surface has no spatial extent": (
        "La superficie no tiene extensión espacial.",
        "A superfície não tem extensão espacial.",
    ),
    "Undetected Voxet companion file": (
        "No se detectó el archivo asociado al Voxet.",
        "O arquivo associado ao Voxet não foi detectado.",
    ),
    "Use PointZ or LineStringZ, or export polygon faces as OBJ/TSurf": (
        "Usa PointZ o LineStringZ, o exporta las caras de polígonos como OBJ o TSurf.",
        "Use PointZ ou LineStringZ, ou exporte as faces dos polígonos como OBJ ou TSurf.",
    ),
    "Use metre-based Z coordinates for a geoid conversion.": (
        "La conversión mediante el geoide requiere coordenadas Z en metros.",
        "Use coordenadas Z em metros para converter com geoide.",
    ),
    "VTK Python reader unavailable; export to UBC or GOCAD Voxet": (
        "El lector VTK de Python no está disponible. Exporta a UBC o GOCAD Voxet.",
        "O leitor VTK do Python está indisponível. Exporte para UBC ou GOCAD Voxet.",
    ),
    "VTK requires axis-aligned volumetric cells": (
        "VTK requiere celdas volumétricas alineadas con los ejes.",
        "O VTK exige células volumétricas alinhadas aos eixos.",
    ),
    "Vertical grid conversion can deform cell boxes. Export and resample first.": (
        "La conversión de la cuadrícula vertical puede deformar las celdas. Exporta y remuestrea antes de importar.",
        "A conversão da grade vertical pode deformar as células. Exporte e reamostre antes de importar.",
    ),
    "Volume dimensions do not match its coordinates": (
        "Las dimensiones del volumen no coinciden con sus coordenadas.",
        "As dimensões do volume não correspondem às suas coordenadas.",
    ),
    "Voxet must have at least two samples per axis": (
        "El Voxet debe tener al menos dos muestras por eje.",
        "O Voxet precisa ter pelo menos duas amostras por eixo.",
    ),
    "Voxet requires an external RAW IEEE float32 property": (
        "Voxet requiere una propiedad externa en formato RAW IEEE float32.",
        "O Voxet exige uma propriedade externa no formato RAW IEEE float32.",
    ),
    "Warp the rotated DEM to a north-up grid": (
        "Remuestrea el MDE rotado a una cuadrícula con el norte hacia arriba.",
        "Reamostre o MDE rotacionado para uma grade orientada para o norte.",
    ),
}
_PARAMETERIZED = (
    (r"(.+), row (\d+): invalid numeric field",
     "{0}, fila {1}. Campo numérico no válido.",
     "{0}, linha {1}. Campo numérico inválido."),
    (r"(.+) · Assign each required field once\.",
     "{0} · Cada campo obligatorio se asigna una sola vez.",
     "{0} · Atribua cada campo obrigatório uma vez."),
    (r"Unknown model property: (.+)", "Propiedad del modelo desconocida ({0}).", "Propriedade do modelo desconhecida ({0})."),
    (r"Unknown volume: (.+)", "Formato de volumen desconocido ({0}).", "Formato de volume desconhecido ({0})."),
    (r"Unsupported input: (.+)", "Tipo de entrada incompatible ({0}).", "Tipo de entrada incompatível ({0})."),
    (r"Input does not exist: (.+)", "El archivo no existe ({0}).", "O arquivo não existe ({0})."),
    (r"GX could not read this voxel\. Export it as UBC or GOCAD Voxet\. · ([\s\S]*)",
     "GX no pudo leer el volumen. Se puede importar tras exportarlo a UBC o GOCAD Voxet. Detalle técnico: {0}",
     "O GX não conseguiu ler esse voxel. Exporte-o como UBC ou GOCAD Voxet. Detalhe técnico: {0}"),
    (r"Gravity input (.+) requires (.+); channel declares (.+)\.",
     "El canal de gravedad {0} requiere {1}. El canal declara {2}.",
     "O canal de gravidade {0} exige {1}. O canal declara {2}."),
    (r"Wavelet levels must satisfy 1 <= first <= last <= decomposition <= (\d+)\.",
     "Los niveles deben cumplir 1 <= primero <= último <= descomposición <= {0}.",
     "Os níveis devem cumprir 1 <= primeiro <= último <= decomposição <= {0}."),
    (r"3D cell limit exceeded: (\d+) cells reach the threshold and the limit is (\d+)\. Raise the threshold or the limit\.",
     "{0} celdas alcanzan el umbral y el límite 3D es {1}. Se requiere subir el umbral o el límite.",
     "{0} células atingem o limiar e o limite 3D é {1}. Aumente o limiar ou o limite."),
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
