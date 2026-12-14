"""Presentation-only workflow translations; recipe and engine values stay canonical.

Only captions are visited. Editable values, table cells, provenance documents and
channel selectors are deliberately excluded. Unknown (including external) messages
pass through unchanged. This module does not extend the main-window i18n contract.
"""

from functools import wraps
import re
import weakref

from PySide6.QtCore import QObject, QSignalBlocker, Slot
from PySide6.QtWidgets import (
    QAbstractButton, QComboBox, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
    QTableWidget, QTabWidget, QTreeWidget, QWidget,
)

from ..engine.i18n import LANGUAGES, translator


# English is the source caption, not a recipe key. Technical identifiers and units
# inside captions remain verbatim. Exact matching avoids translating arbitrary data.
_ROWS = """
Grid filter stack|Pila de filtros de grilla|Pilha de filtros de grade
Input|Entrada|Entrada
Output|Salida|Saída
Operator|Operador|Operador
Parameters|Parámetros|Parâmetros
Filter parameters as a JSON object|Parámetros del filtro como objeto JSON|Parâmetros do filtro como objeto JSON
Add|Agregar|Adicionar
Update|Actualizar|Atualizar
Remove|Quitar|Remover
Save recipe|Guardar receta|Salvar receita
Load recipe|Cargar receta|Carregar receita
Quick preview|Vista previa rápida|Prévia rápida
Run to GeoTIFF|Ejecutar a GeoTIFF|Executar para GeoTIFF
Cancel|Cancelar|Cancelar
Source GeoTIFF|GeoTIFF de origen|GeoTIFF de origem
Output GeoTIFF|GeoTIFF de salida|GeoTIFF de saída
Filter recipe|Receta de filtros|Receita de filtros
Unsupported filter recipe.|Receta de filtros no compatible.|Receita de filtros não compatível.
Choose source and output GeoTIFF paths.|Elige las rutas GeoTIFF de origen y salida.|Escolha os caminhos GeoTIFF de origem e saída.
Decimated preview · verify the full-resolution product before interpretation.|Vista previa submuestreada · verifica el producto de resolución completa antes de interpretarlo.|Prévia subamostrada · verifique o produto de resolução completa antes da interpretação.
Processing history|Historial de procesamiento|Histórico de processamento
Processing history · {value}|Historial de procesamiento · {value}|Histórico de processamento · {value}
History|Historial|Histórico
Value|Valor|Valor
Ternary · K / eTh / eU|Ternario · K / eTh / eU|Ternário · K / eTh / eU
3 branches|3 ramas|3 ramos
Copy summary|Copiar resumen|Copiar resumo
Export JSON|Exportar JSON|Exportar JSON
Export history|Exportar historial|Exportar histórico
Upward continuation|Continuación ascendente|Continuação ascendente
Stabilized downward continuation|Continuación descendente estabilizada|Continuação descendente estabilizada
First vertical derivative|Primera derivada vertical|Primeira derivada vertical
Second vertical derivative|Segunda derivada vertical|Segunda derivada vertical
Easting derivative|Derivada este|Derivada leste
Northing derivative|Derivada norte|Derivada norte
Total horizontal derivative|Derivada horizontal total|Derivada horizontal total
Total gradient amplitude|Amplitud del gradiente total|Amplitude do gradiente total
Tilt|Ángulo de inclinación|Ângulo de inclinação
Reduction to pole|Reducción al polo|Redução ao polo
Reduction to equator|Reducción al ecuador|Redução ao equador
Gaussian regional|Regional gaussiano|Regional gaussiano
Gaussian residual|Residual gaussiano|Residual gaussiano
Butterworth regional|Regional Butterworth|Regional Butterworth
Butterworth residual|Residual Butterworth|Residual Butterworth
Directional cosine|Coseno direccional|Cosseno direcional
Matched layer filter|Filtro de capas ajustadas|Filtro de camadas ajustadas
Apparent susceptibility|Susceptibilidad aparente|Suscetibilidade aparente
Apparent density|Densidad aparente|Densidade aparente
Pseudogravity|Pseudogravedad|Pseudogravidade
Simple Bouguer from free-air|Bouguer simple desde aire libre|Bouguer simples a partir de ar livre
Terrain correction from DEM|Corrección topográfica desde DEM|Correção topográfica a partir de DEM
Airy Moho depth|Profundidad del Moho de Airy|Profundidade do Moho de Airy
Spatial Airy residual|Residual de Airy espacial|Residual de Airy espacial
FFT Airy residual|Residual de Airy por FFT|Residual de Airy por FFT
Ternary RGBA · K / eTh / eU|Ternario RGBA · K / eTh / eU|Ternário RGBA · K / eTh / eU
Radiometric F parameter · K / eTh / eU|Parámetro F radiométrico · K / eTh / eU|Parâmetro F radiométrico · K / eTh / eU
MIRAGE lineaments|Lineamientos MIRAGE|Lineamentos MIRAGE
Multibase QC|Control de calidad multibase|Controle de qualidade multibase
Diagnostic / row|Diagnóstico / fila|Diagnóstico / linha
Additional rows|Filas adicionales|Linhas adicionais
{value} · see published diagnostic channels|{value} · consulta los canales de diagnóstico publicados|{value} · consulte os canais de diagnóstico publicados
Minimum curvature|Mínima curvatura|Mínima curvatura
None|Ninguno|Nenhum
Moving average|Media móvil|Média móvel
Off|Desactivado|Desativado
Equalized|Ecualizado|Equalizado
Fixed limits|Límites fijos|Limites fixos
Flight QC|Control de calidad de vuelo|Controle de qualidade de voo
Diurnal / base correction|Corrección diurna / base|Correção diurna / base
IGRF removal|Eliminación de IGRF|Remoção de IGRF
Meter calibration / channel formula|Calibración del instrumento / fórmula de canal|Calibração do instrumento / fórmula de canal
Meter, drift, tides and Eötvös|Instrumento, deriva, mareas y Eötvös|Instrumento, deriva, marés e Eötvös
Normal gravity · GRS80|Gravedad normal · GRS80|Gravidade normal · GRS80
Free-air / gravity disturbance|Aire libre / perturbación de gravedad|Ar livre / perturbação de gravidade
Simple Bouguer|Bouguer simple|Bouguer simples
Complete / coastal Bouguer · TC_Omega|Bouguer completo / costero · TC_Omega|Bouguer completo / costeiro · TC_Omega
Density estimate|Estimación de densidad|Estimativa de densidade
Window and live-time QC|Control de ventanas y tiempo vivo|Controle de janelas e tempo vivo
Live / dead time|Tiempo vivo / muerto|Tempo vivo / morto
Aircraft and cosmic background|Fondo de aeronave y cósmico|Fundo da aeronave e cósmico
Compton stripping|Separación Compton|Separação Compton
STP effective height|Altura efectiva STP|Altura efetiva STP
Concentrations and absorbed dose|Concentraciones y dosis absorbida|Concentrações e dose absorvida
Radioelement ratios|Razones de radioelementos|Razões de radioelementos
Control-line levelling|Nivelación con líneas de control|Nivelamento com linhas de controle
Gridding / ternary RGBA|Interpolación / ternario RGBA|Interpolação / ternário RGBA
Microlevelling|Micronivelación|Micronivelamento
Airy isostatic residual|Residual isostático de Airy|Residual isostático de Airy
Median|Mediana|Mediana
First reference|Primera referencia|Primeira referência
Linear rate|Tasa lineal|Taxa linear
Fixed base repeats|Repeticiones de base fija|Repetições de base fixa
Sparse circuit network · multibase_linear|Red dispersa de circuitos · multibase_linear|Rede esparsa de circuitos · multibase_linear
Measured|Medido|Medido
Spherical|Esférico|Esférico
Harlan airborne (1968)|Harlan aéreo (1968)|Harlan aéreo (1968)
Ellipsoid|Elipsoide|Elipsoide
Orthometric · MSL|Ortométrico · MSL|Ortométrico · MSL
First-order ellipsoidal disturbance|Perturbación elipsoidal de primer orden|Perturbação elipsoidal de primeira ordem
Land|Terrestre|Terrestre
Coastal / marine|Costero / marino|Costeiro / marinho
TC_Omega · station plane|TC_Omega · plano de estación|TC_Omega · plano da estação
Finite mass|Masa finita|Massa finita
Live time|Tiempo vivo|Tempo vivo
Dead time|Tiempo muerto|Tempo morto
Supplied channel|Canal proporcionado|Canal fornecido
Calibrated upward detector|Detector superior calibrado|Detector superior calibrado
Direct effective height|Altura efectiva directa|Altura efetiva direta
Measured pressure and T|Presión medida y T|Pressão medida e T
ISA barometric altitude and T|Altitud barométrica ISA y T|Altitude barométrica ISA e T
Point|Puntual|Pontual
Window accumulation|Acumulación por ventana|Acumulação por janela
DEM GeoTIFF…|DEM GeoTIFF…|DEM GeoTIFF…
Magnetic base|Base magnética|Base magnética
Survey database|Base de datos del levantamiento|Banco de dados do levantamento
Time channel|Canal de tiempo|Canal de tempo
Time scale|Escala de tiempo|Escala de tempo
Total field channel (nT)|Canal de campo total (nT)|Canal de campo total (nT)
This recipe pins inputs in a different survey database.|Esta receta fija entradas de otra base de levantamiento.|Esta receita fixa entradas de outro banco de levantamento.
Source-depth estimation|Estimación de profundidad de fuentes|Estimativa de profundidade de fontes
Method|Método|Método
Radial power spectrum|Espectro radial de potencia|Espectro radial de potência
Optional Core options as JSON|Opciones del Core como JSON (opcional)|Opções do Core como JSON (opcional)
Options|Opciones|Opções
Send solutions to map|Enviar soluciones al mapa|Enviar soluções ao mapa
Export CSV|Exportar CSV|Exportar CSV
Run|Ejecutar|Executar
Cancel / Close|Cancelar / Cerrar|Cancelar / Fechar
Options must be a JSON object.|Las opciones deben ser un objeto JSON.|As opções devem ser um objeto JSON.
Computing {value}|Calculando {value}|Calculando {value}
Canceled|Cancelado|Cancelado
Radial spectrum requires square cells.|El espectro radial requiere celdas cuadradas.|O espectro radial requer células quadradas.
Fitted depth {value} m|Profundidad ajustada {value} m|Profundidade ajustada {value} m
{value} solutions|{value} soluciones|{value} soluções
Power|Potencia|Potência
Easting|Este|Leste
Northing|Norte|Norte
Depth (m)|Profundidad (m)|Profundidade (m)
Source depth|Profundidad de fuentes|Profundidade de fontes
Depth results|Resultados de profundidad|Resultados de profundidade
3D inversion · SimPEG|Inversión 3D · SimPEG|Inversão 3D · SimPEG
Model|Modelo|Modelo
Density contrast (g/cm³)|Contraste de densidad (g/cm³)|Contraste de densidade (g/cm³)
Scalar susceptibility (SI)|Susceptibilidad escalar (SI)|Suscetibilidade escalar (SI)
Vector MVI (effective SI)|MVI vectorial (SI efectivo)|MVI vetorial (SI efetivo)
Remove regional|Eliminar regional|Remover regional
Local plane|Plano local|Plano local
Horizontal cell (m)|Celda horizontal (m)|Célula horizontal (m)
Vertical cell (m)|Celda vertical (m)|Célula vertical (m)
Padding cells|Celdas de relleno|Células de preenchimento
Maximum iterations|Iteraciones máximas|Iterações máximas
Lower bound|Límite inferior|Limite inferior
Upper bound|Límite superior|Limite superior
Constant uncertainty (mGal or nT)|Incertidumbre constante (mGal o nT)|Incerteza constante (mGal ou nT)
Field inclination (°)|Inclinación del campo (°)|Inclinação do campo (°)
Field declination (°)|Declinación del campo (°)|Declinação do campo (°)
Field amplitude (nT)|Amplitud del campo (nT)|Amplitude do campo (nT)
Gravity component|Componente de gravedad|Componente de gravidade
Positive down|Positivo hacia abajo|Positivo para baixo
Positive up|Positivo hacia arriba|Positivo para cima
Receiver elevation (positive up)|Elevación del receptor (positiva hacia arriba)|Elevação do receptor (positiva para cima)
Corrected data|Datos corregidos|Dados corrigidos
Uncertainty channel (optional)|Canal de incertidumbre (opcional)|Canal de incerteza (opcional)
Survey NPZ (optional)|NPZ del levantamiento (opcional)|NPZ do levantamento (opcional)
Terrain GeoTIFF (optional)|GeoTIFF del terreno (opcional)|GeoTIFF do terreno (opcional)
Projected CRS|SRC proyectado|SRC projetado
New output directory|Nueva carpeta de salida|Nova pasta de saída
Choose a new output directory.|Elige una nueva carpeta de salida.|Escolha uma nova pasta de saída.
Choose workspace channels or a survey NPZ.|Elige canales del proyecto o un NPZ del levantamiento.|Escolha canais do projeto ou um NPZ do levantamento.
Specify uncertainty in data units.|Especifica la incertidumbre en las unidades de los datos.|Especifique a incerteza nas unidades dos dados.
{value} finite observations · {other} omitted|{value} observaciones finitas · {other} omitidas|{value} observações finitas · {other} omitidas
No finite observations.|No hay observaciones finitas.|Não há observações finitas.
Inversion coordinates require a projected metre CRS.|Las coordenadas de inversión requieren un SRC proyectado en metros.|As coordenadas da inversão requerem um SRC projetado em metros.
Terrain and inversion coordinates must have the same declared CRS.|El terreno y la inversión deben declarar el mismo SRC.|O terreno e a inversão devem declarar o mesmo SRC.
Starting SimPEG|Iniciando SimPEG|Iniciando SimPEG
SimPEG iteration {value}/{other}|Iteración SimPEG {value}/{other}|Iteração SimPEG {value}/{other}
Weighted RMS {value}|RMS ponderado {value}|RMS ponderado {value}
Inversion viewer|Visor de inversión|Visualizador de inversão
Property|Propiedad|Propriedade
Elevation / coordinate (m)|Elevación / coordenada (m)|Elevação / coordenada (m)
XY depth below mesh top|Profundidad XY bajo el techo de la malla|Profundidade XY abaixo do topo da malha
Map observed|Mapear observados|Mapear observados
Map predicted|Mapear predichos|Mapear previstos
Map residual|Mapear residuales|Mapear resíduos
Observed|Observado|Observado
Predicted|Predicho|Previsto
Residual|Residual|Resíduo
Data fit|Ajuste a los datos|Ajuste aos dados
Data fit unavailable|Ajuste a los datos no disponible|Ajuste aos dados indisponível
Isometric projection|Proyección isométrica|Projeção isométrica
Isometric|Isométrico|Isométrico
PyVista voxels|Vóxeles PyVista|Voxels PyVista
PyVista isosurface|Isosuperficie PyVista|Isossuperfície PyVista
Isometric · active cell centers|Isométrico · centros de celdas activas|Isométrico · centros de células ativas
Rendering with PyVista…|Renderizando con PyVista…|Renderizando com PyVista…
VTK rendering failed|Falló el renderizado VTK|Falha na renderização VTK
VTK unavailable · isometric projection|VTK no disponible · proyección isométrica|VTK indisponível · projeção isométrica
A task is already running.|Ya hay una tarea en ejecución.|Já há uma tarefa em execução.
A north-up raster in a projected metre CRS is required.|Se requiere un ráster orientado al norte con SRC proyectado en metros.|É necessário um raster orientado ao norte com SRC projetado em metros.
Choose spatial or periodic Airy treatment.|Elige el tratamiento de Airy espacial o periódico.|Escolha o tratamento de Airy espacial ou periódico.
Unsupported connected raster operator: {value}|Operador ráster conectado no compatible: {value}|Operador raster conectado não compatível: {value}
Airy DEM must share the upstream gridding bounds, spacing and CRS.|El DEM de Airy debe compartir extensión, espaciado y SRC con la grilla previa.|O DEM de Airy deve compartilhar extensão, espaçamento e SRC com a grade anterior.
Support grids must share the source grid alignment and CRS.|Las grillas auxiliares deben compartir alineación y SRC con la grilla de origen.|As grades auxiliares devem compartilhar alinhamento e SRC com a grade de origem.
Add at least one filter.|Agrega al menos un filtro.|Adicione pelo menos um filtro.
Filter stack canceled.|Pila de filtros cancelada.|Pilha de filtros cancelada.
An RGBA product must be last in the stack.|El producto RGBA debe ser el último de la pila.|O produto RGBA deve ser o último da pilha.
Sequential FFT filters require square cells.|Los filtros FFT secuenciales requieren celdas cuadradas.|Os filtros FFT sequenciais requerem células quadradas.
MIRAGE did not return an aligned raster response.|MIRAGE no devolvió una respuesta ráster alineada.|MIRAGE não retornou uma resposta raster alinhada.
Choose a new GeoTIFF path: {value}|Elige una nueva ruta GeoTIFF: {value}|Escolha um novo caminho GeoTIFF: {value}
Parameters must be a JSON object.|Los parámetros deben ser un objeto JSON.|Os parâmetros devem ser um objeto JSON.
Enter a JSON object for filter parameters.|Introduce un objeto JSON para los parámetros del filtro.|Insira um objeto JSON para os parâmetros do filtro.
Source grid|Grilla de origen|Grade de origem
Output grid|Grilla de salida|Grade de saída
Grid a point channel|Interpolar un canal puntual|Interpolar canal pontual
Clock|Reloj|Relógio
Base|Base|Base
Corrections|Correcciones|Correções
Base reference mode|Modo de referencia base|Modo de referência base
Date|Fecha|Data
Expression|Expresión|Expressão
Unit|Unidad|Unidade
Drift mode|Modo de deriva|Modo de deriva
Drift rate|Tasa de deriva|Taxa de deriva
Base gravity|Gravedad base|Gravidade base
Anchors mgal|Anclajes (mGal)|Âncoras (mGal)
Tide mode|Modo de mareas|Modo de marés
Tide epoch|Época de mareas|Época de marés
Tide factor|Factor de mareas|Fator de marés
Eotvos sign|Signo de Eötvös|Sinal de Eötvös
Eotvos model|Modelo de Eötvös|Modelo de Eötvös
Eotvos ellipsoid|Elipsoide de Eötvös|Elipsoide de Eötvös
Flight height reference|Referencia de altura de vuelo|Referência de altura de voo
Reading error|Error de lectura|Erro de leitura
Outlier sigma|Umbral atípico (sigma)|Limiar de atípicos (sigma)
Height reference|Referencia de altura|Referência de altura
Density|Densidad|Densidade
Water density|Densidad del agua|Densidade da água
Bouguer mode|Modo Bouguer|Modo Bouguer
Dem|DEM|DEM
Terrain mode|Modo topográfico|Modo topográfico
Interval ms|Intervalo (ms)|Intervalo (ms)
Mode|Modo|Modo
Dead time s|Tiempo muerto (s)|Tempo morto (s)
Hann cosmic|Ventana Hann cósmica|Janela Hann cósmica
Aircraft k|Fondo de aeronave K|Fundo da aeronave K
Aircraft u|Fondo de aeronave U|Fundo da aeronave U
Aircraft th|Fondo de aeronave Th|Fundo da aeronave Th
Aircraft total|Fondo de aeronave total|Fundo da aeronave total
Aircraft upward|Fondo de aeronave superior|Fundo da aeronave superior
Cosmic k|Fondo cósmico K|Fundo cósmico K
Cosmic u|Fondo cósmico U|Fundo cósmico U
Cosmic th|Fondo cósmico Th|Fundo cósmico Th
Cosmic total|Fondo cósmico total|Fundo cósmico total
Cosmic upward|Fondo cósmico superior|Fundo cósmico superior
Response k|Respuesta K|Resposta K
Response u|Respuesta U|Resposta U
Response th|Respuesta Th|Resposta Th
Response total|Respuesta total|Resposta total
Hann u|Ventana Hann U|Janela Hann U
Hann th|Ventana Hann Th|Janela Hann Th
Hann upward|Ventana Hann superior|Janela Hann superior
Slope alpha|Gradiente alpha|Gradiente alpha
Slope beta|Gradiente beta|Gradiente beta
Slope gamma|Gradiente gamma|Gradiente gamma
Reference m|Referencia (m)|Referência (m)
Mu k|Coeficiente mu K|Coeficiente mu K
Mu u|Coeficiente mu U|Coeficiente mu U
Mu th|Coeficiente mu Th|Coeficiente mu Th
Mu total|Coeficiente mu total|Coeficiente mu total
Sensitivity k|Sensibilidad K|Sensibilidade K
Sensitivity u|Sensibilidad U|Sensibilidade U
Sensitivity th|Sensibilidad Th|Sensibilidade Th
Total sensitivity|Sensibilidad total|Sensibilidade total
Min k pct|Mínimo K (%)|Mínimo K (%)
Min eu ppm|Mínimo eU (ppm)|Mínimo eU (ppm)
Min eth ppm|Mínimo eTh (ppm)|Mínimo eTh (ppm)
Radius|Radio|Raio
Sum k|Acumulación K|Acumulação K
Sum u|Acumulación U|Acumulação U
Sum th|Acumulación Th|Acumulação Th
Cell size|Tamaño de celda|Tamanho da célula
Search radius|Radio de búsqueda|Raio de busca
Blanking distance|Distancia de enmascaramiento|Distância de mascaramento
Pre grid smooth|Suavizado previo a interpolar|Suavização prévia à interpolação
Smooth samples|Muestras de suavizado|Amostras de suavização
Ternary stretch|Realce ternario|Realce ternário
Ternary limits|Límites del ternario|Limites do ternário
Tension|Tensión|Tensão
Max iterations|Iteraciones máximas|Iterações máximas
Grid step|Paso de interpolación|Etapa de interpolação
Algorithm id|Identificador del algoritmo|Identificador do algoritmo
Filter parameters|Parámetros del filtro|Parâmetros do filtro
Line azimuth|Azimut de línea|Azimute da linha
Across wavelength|Longitud de onda transversal|Comprimento de onda transversal
Along wavelength|Longitud de onda longitudinal|Comprimento de onda longitudinal
Crs|SRC|SRC
Line|Línea|Linha
Clearance|Altura sobre terreno|Altura sobre o terreno
Azimuth|Azimut|Azimute
Sensor|Sensor|Sensor
Time|Tiempo|Tempo
Height|Altura|Altura
Tide|Marea|Maré
Flight height|Altura de vuelo|Altura de voo
Geoid height|Altura del geoide|Altura do geoide
Station|Estación|Estação
Circuit|Circuito|Circuito
Reading std|Desviación estándar de lectura|Desvio padrão da leitura
Base repeat|Repetición de base|Repetição da base
Water depth|Profundidad de agua|Profundidade da água
Control|Control|Controle
Total|Total|Total
Upward|Detector superior|Detector superior
Cosmic|Cósmico|Cósmico
Temperature|Temperatura|Temperatura
Pressure|Presión|Pressão
Pressure hpa|Presión (hPa)|Pressão (hPa)
Barometric altitude|Altitud barométrica|Altitude barométrica
Latitude|Latitud|Latitude
Longitude|Longitud|Longitude
Altitude|Altitud|Altitude
Uncertainty|Incertidumbre|Incerteza
Live|Tiempo vivo|Tempo vivo
Normal|Gravedad normal|Gravidade normal
Terrain height|Elevación del terreno|Elevação do terreno
"""
CATALOG = {row[0]: tuple(row) for line in _ROWS.strip().splitlines() if (row := line.split('|'))}


def register(labels):
    CATALOG[labels[0]] = tuple(labels)


def text(source, language=None):
    """Translate known captions, also accepting their previous locale for live UI."""
    index = LANGUAGES.index(language or translator.language)
    for labels in CATALOG.values():
        if source in labels:
            return labels[index]
    if match := re.fullmatch(r'(\d+/\d+  )(.+)', source):
        return match[1] + text(match[2], language)
    for labels in CATALOG.values():
        if '{value}' not in labels[0]:
            continue
        for template in labels:
            pattern = re.escape(template).replace(r'\{value\}', '(?P<value>.+?)').replace(r'\{other\}', '(?P<other>.+?)')
            if match := re.fullmatch(pattern, source):
                return labels[index].format(**match.groupdict())
    # Preserve exception types and unknown external diagnostics verbatim.
    if ': ' in source:
        prefix, body = source.split(': ', 1)
        if prefix.endswith(('Error', 'Exception')):
            return prefix + ': ' + text(body, language)
    return source


class WorkflowLocale(QObject):
    def __init__(self, widget, language=None):
        super().__init__(widget)
        self._widget = weakref.ref(widget)
        self.language = language or translator.language
        translator.language_changed.connect(self.change)
        self.refresh()

    @Slot(str)
    def change(self, language):
        self.language = language
        widget = self._widget()
        if widget is None:
            return
        if isinstance(getattr(widget, 'language', None), str):
            widget.language = language
        self.refresh()

    def refresh(self):
        root = self._widget()
        if root is None:
            return
        def tr(value):
            return text(value, self.language)
        root.setWindowTitle(tr(root.windowTitle()))
        if branch := getattr(root, 'branch_item', None):
            branch.setText(0, tr('Ternary · K / eTh / eU'))
            branch.setText(1, tr('3 branches'))
        if overflow := getattr(root, '_qc_overflow', None):
            index, value = overflow
            root.qc_table.item(index, 0).setText(tr('Additional rows'))
            root.qc_table.item(index, 1).setText(tr(value))
        for widget in root.findChildren(QWidget):
            # Caption setters must never emit recipe-editing signals.
            blocker = QSignalBlocker(widget)
            if isinstance(widget, (QLabel, QAbstractButton)):
                source = widget.text()
                caption = tr(source)
                if caption != source:
                    widget.setText(caption)
            if isinstance(widget, QLineEdit):
                widget.setPlaceholderText(tr(widget.placeholderText()))
            if isinstance(widget, QComboBox) and widget.property('workflowCaptions'):
                for i in range(widget.count()):
                    widget.setItemText(i, tr(widget.itemText(i)))
            if isinstance(widget, QListWidget) and widget is getattr(root, 'stack', None):
                for i in range(widget.count()):
                    widget.item(i).setText(tr(widget.item(i).text()))
            if isinstance(widget, QTabWidget):
                for i in range(widget.count()):
                    widget.setTabText(i, tr(widget.tabText(i)))
            if isinstance(widget, QTableWidget):
                for i in range(widget.columnCount()):
                    if item := widget.horizontalHeaderItem(i):
                        item.setText(tr(item.text()))
            if isinstance(widget, QTreeWidget):
                for i in range(widget.columnCount()):
                    item = widget.headerItem()
                    item.setText(i, tr(item.text(i)))
            if isinstance(widget, QPlainTextEdit):
                source = widget.toPlainText()
                translated = '\n'.join(tr(line) for line in source.split('\n'))
                if translated != source:
                    widget.setPlainText(translated)
            del blocker
        if hasattr(root, 'step_list'):
            for i, step in enumerate(root.steps):
                from .survey_job_studio import OPERATIONS
                root.step_list.item(i).setText(f"{step['id']} · {tr(OPERATIONS.get(step['operation'], step['operation']))}")
                root.step_list.item(i).setToolTip(root.step_list.item(i).text())


def localized(cls):
    """Bind a workflow's existing widgets without rebuilding or editing its recipe."""
    original = cls.__init__

    @wraps(original)
    def init(self, *args, **kwargs):
        original(self, *args, **kwargs)
        # Subclasses of a localized studio finish constructing before binding.
        old = getattr(self, '_workflow_locale', None)
        if old is not None:
            old.refresh()
        else:
            self._workflow_locale = WorkflowLocale(self, kwargs.get('language'))
    cls.__init__ = init
    for name in ('_show_step', '_completed', '_status', 'add_filter', '_recipe_file',
                 'load_result', '_show_iso', '_render_failed', '_rendered', '_vtk',
                 '_replace', 'run'):
        if name not in cls.__dict__:
            continue
        method = getattr(cls, name)

        @wraps(method)
        def update(self, *args, _method=method, **kwargs):
            result = _method(self, *args, **kwargs)
            if locale := getattr(self, '_workflow_locale', None):
                locale.refresh()
            return result
        setattr(cls, name, update)
    return cls
