"""Runtime desktop translations shared by views and workflows."""

from PySide6.QtCore import QObject, Signal

LANGUAGES = ("en", "es", "pt")
_LOCALE_TEXT: dict[str, tuple[str, str, str]] = {
    "app.title": ("TerraWorkbench Desktop", "TerraWorkbench Desktop", "TerraWorkbench Desktop"),
    "menu.file": ("File", "Archivo", "Arquivo"),
    "menu.view": ("View", "Vista", "Exibir"),
    "menu.survey": ("Survey", "Levantamiento", "Levantamento"),
    "menu.processing": ("Processing", "Procesamiento", "Processamento"),
    "menu.settings": ("Settings", "Preferencias", "Configurações"),
    "menu.help": ("Help", "Ayuda", "Ajuda"),
    "action.open": ("Open", "Abrir", "Abrir"),
    "action.open_project": ("Open project", "Abrir proyecto", "Abrir projeto"),
    "action.new_project": ("New project", "Nuevo proyecto", "Novo projeto"),
    "action.open_raster": ("Open raster", "Abrir ráster", "Abrir raster"),
    "action.import_survey": ("Import survey", "Importar levantamiento", "Importar levantamento"),
    "action.save": ("Save", "Guardar", "Salvar"),
    "action.export": ("Export", "Exportar", "Exportar"),
    "action.close": ("Close", "Cerrar", "Fechar"),
    "action.quit": ("Quit", "Salir", "Sair"),
    "action.apply": ("Apply", "Aplicar", "Aplicar"),
    "action.cancel": ("Cancel", "Cancelar", "Cancelar"),
    "action.run": ("Run", "Ejecutar", "Executar"),
    "action.reset": ("Reset", "Restablecer", "Redefinir"),
    "action.refresh": ("Refresh", "Actualizar", "Atualizar"),
    "action.remove": ("Remove", "Quitar", "Remover"),
    "action.browse": ("Browse", "Examinar", "Procurar"),
    "action.previous": ("Previous", "Anterior", "Anterior"),
    "action.next": ("Next", "Siguiente", "Próximo"),
    "action.fit": ("Zoom to extent", "Acercar a la extensión", "Zoom para extensão"),
    "panel.map": ("Map", "Mapa", "Mapa"),
    "panel.layers": ("Layers", "Capas", "Camadas"),
    "panel.profile": ("Profiles", "Perfiles", "Perfis"),
    "panel.table": ("Data table", "Tabla de datos", "Tabela de dados"),
    "panel.surveys": ("Surveys", "Levantamientos", "Levantamentos"),
    "panel.channels": ("Channels", "Canales", "Canais"),
    "panel.properties": ("Properties", "Propiedades", "Propriedades"),
    "panel.history": ("Processing history", "Historial de procesamiento", "Histórico de processamento"),
    "panel.tasks": ("Tasks", "Tareas", "Tarefas"),
    "panel.log": ("Log", "Registro", "Registro"),
    "panel.workflows": ("Workflows", "Flujos de trabajo", "Fluxos de trabalho"),
    "panel.engines": ("Optional engines", "Motores opcionales", "Motores opcionais"),
    "panel.view_3d": ("3D view", "Vista 3D", "Vista 3D"),
    "field.name": ("Name", "Nombre", "Nome"),
    "field.file": ("File", "Archivo", "Arquivo"),
    "field.project": ("Project", "Proyecto", "Projeto"),
    "field.crs": ("CRS", "SRC", "SRC"),
    "field.vertical_datum": ("Vertical datum", "Datum vertical", "Datum vertical"),
    "field.unit": ("Unit", "Unidad", "Unidade"),
    "field.value": ("Value", "Valor", "Valor"),
    "field.row": ("Row", "Fila", "Linha"),
    "field.line": ("Line", "Línea", "Linha de voo"),
    "field.station": ("Station", "Estación", "Estação"),
    "field.distance": ("Distance", "Distancia", "Distância"),
    "field.area": ("Area (km²)", "Área (km²)", "Área (km²)"),
    "field.channel_a": ("Channel A", "Canal A", "Canal A"),
    "field.channel_b": ("Channel B", "Canal B", "Canal B"),
    "field.x": ("X coordinate", "Coordenada X", "Coordenada X"),
    "field.y": ("Y coordinate", "Coordenada Y", "Coordenada Y"),
    "field.operation": ("Operation", "Operación", "Operação"),
    "field.parameters": ("Parameters", "Parámetros", "Parâmetros"),
    "field.inputs": ("Inputs", "Entradas", "Entradas"),
    "field.outputs": ("Outputs", "Salidas", "Saídas"),
    "field.language": ("Language", "Idioma", "Idioma"),
    "field.theme": ("Theme", "Tema", "Tema"),
    "raster.colormap": ("Color palette", "Paleta de colores", "Paleta de cores"),
    "raster.stretch": ("Stretch", "Estiramiento", "Realce"),
    "raster.percentiles": ("2nd–98th percentiles", "Percentiles 2–98", "Percentis 2–98"),
    "raster.equalize": ("Histogram equalization", "Ecualización de histograma", "Equalização de histograma"),
    "raster.minimum": ("Minimum", "Mínimo", "Mínimo"),
    "raster.maximum": ("Maximum", "Máximo", "Máximo"),
    "grid.review.title": ("Grid review", "Revisión de la grilla", "Revisão da grade"),
    "grid.review.along": ("Along flight · {angle:g}°", "A lo largo del vuelo · {angle:g}°", "Ao longo do voo · {angle:g}°"),
    "grid.review.across": ("Across flight · {angle:g}°", "A través del vuelo · {angle:g}°", "Através do voo · {angle:g}°"),
    "grid.review.derivative": ("First vertical derivative", "Primera derivada vertical", "Primeira derivada vertical"),
    "grid.review.coverage": (
        "{cells_used}/{cells_available} cells · {profiles_used}/{profiles_available} lines · {azimuth_samples_used}/{azimuth_samples_available} stations for azimuth",
        "{cells_used}/{cells_available} celdas · {profiles_used}/{profiles_available} líneas · {azimuth_samples_used}/{azimuth_samples_available} estaciones para azimut",
        "{cells_used}/{cells_available} células · {profiles_used}/{profiles_available} linhas · {azimuth_samples_used}/{azimuth_samples_available} estações para azimute",
    ),
    "grid.review.guidance": (
        'Stripes follow flight lines. Beads interrupt oblique features into aligned patches. <a href="https://github.com/jordan-zav/TerraWorkbench/blob/v1.5.0/docs/manuals/en/07_leveling_gridding.md#how-to-distinguish-artifacts">How to distinguish artifacts</a>',
        'Las franjas siguen las líneas de vuelo. Las cuentas interrumpen los rasgos oblicuos en manchas alineadas. <a href="https://github.com/jordan-zav/TerraWorkbench/blob/v1.5.0/docs/manuals/es/07_nivelacion_gridding.md#cómo-distinguir-artefactos">Cómo distinguir artefactos</a>',
        'As faixas seguem as linhas de voo. As contas interrompem feições oblíquas em manchas alinhadas. <a href="https://github.com/jordan-zav/TerraWorkbench/blob/v1.5.0/docs/manuals/pt/07_nivelamento_interpolacao.md#como-distinguir-artefatos">Como distinguir artefatos</a>',
    ),
    "raster.hillshade": ("Hillshade", "Sombreado", "Sombreamento"),
    "raster.azimuth": ("Azimuth (°)", "Azimut (°)", "Azimute (°)"),
    "raster.altitude": ("Light altitude (°)", "Elevación de la luz (°)", "Elevação da luz (°)"),
    "raster.strength": ("Shading strength", "Intensidad del sombreado", "Intensidade do sombreamento"),
    "raster.opacity": ("Opacity", "Opacidad", "Opacidade"),
    "raster.reverse": ("Reverse palette", "Invertir paleta", "Inverter paleta"),
    "raster.nodata": ("No data", "Sin datos", "Sem dados"),
    "survey.stations": ("Discrete stations", "Estaciones discretas", "Estações discretas"),
    "survey.flight_lines": ("Flight lines", "Líneas de vuelo", "Linhas de voo"),
    "profile.shared_axis": ("Shared axis", "Eje compartido", "Eixo compartilhado"),
    "profile.dual_axis": ("Dual axes", "Doble eje", "Eixos duplos"),
    "profile.centered": ("Centered", "Centrado", "Centralizado"),
    "workflow.gravity": ("Gravity", "Gravimetría", "Gravimetria"),
    "workflow.magnetic": ("Magnetics", "Magnetometría", "Magnetometria"),
    "workflow.radiometry": ("Radiometry", "Radiometría", "Radiometria"),
    "workflow.ternary": ("K–eTh–eU ternary", "Ternario K–eTh–eU", "Ternário K–eTh–eU"),
    "workflow.gridding": ("Gridding", "Interpolación de grillas", "Interpolação de grades"),
    "workflow.inversion": ("Inversion", "Inversión", "Inversão"),
    "workflow.lineaments": ("Lineaments", "Lineamientos", "Lineamentos"),
    "status.ready": ("Ready", "Listo", "Pronto"),
    "status.running": ("Running", "En ejecución", "Em execução"),
    "status.done": ("Completed", "Completado", "Concluído"),
    "status.canceled": ("Canceled", "Cancelado", "Cancelado"),
    "status.error": ("Error", "Error", "Erro"),
    "status.available": ("Available", "Disponible", "Disponível"),
    "status.unavailable": ("Unavailable", "No disponible", "Indisponível"),
    "status.empty": ("No data to display", "Sin datos para mostrar", "Sem dados para exibir"),
    "status.progress": ("{value}% complete", "{value}% completado", "{value}% concluído"),
    "theme.dark": ("Dark", "Oscuro", "Escuro"),
    "theme.light": ("Light", "Claro", "Claro"),
    "crs.missing": ("No coordinate reference system is assigned.",
                    "El levantamiento carece de sistema de referencia.",
                    "O levantamento não tem sistema de referência."),
    "crs.geographic": ("Geographic CRS in degrees. Use a suitable projected CRS for planar distances.",
                       "SRC geográfico en grados. Usa un SRC proyectado adecuado para distancias planas.",
                       "SRC geográfico em graus. Use um SRC projetado adequado para distâncias planas."),
    "crs.invalid": ("Invalid coordinate reference system.", "Sistema de referencia inválido.",
                    "Sistema de referência inválido."),
    "crs.unsupported": ("A horizontal geographic or projected CRS is required.",
                        "Se requiere un SRC horizontal geográfico o proyectado.",
                        "É necessário um SRC horizontal geográfico ou projetado."),
    "crs.unverified": ("Install pyproj to verify the CRS.", "Instala pyproj para verificar el SRC.",
                       "Instale pyproj para verificar o SRC."),
    "crs.horizontal_missing": ("Horizontal datum is unspecified.", "Datum horizontal sin especificar.",
                               "Datum horizontal não especificado."),
    "crs.vertical_missing": ("Vertical datum is unspecified.", "Datum vertical sin especificar.",
                             "Datum vertical não especificado."),
}


# GUI-owned source messages; scientific data and identifiers are never looked up.
_LOCALE_TEXT.update({'Capas': ('Layers', 'Capas', 'Camadas'),
 'Capas del mapa': ('Map layers', 'Capas del mapa', 'Camadas do mapa'),
 'Ecualizado': ('Equalized', 'Ecualizado', 'Equalizado'),
 'Cotas fijas': ('Fixed limits', 'Cotas fijas', 'Limites fixos'),
 'Sombreado (Hillshade)': ('Hillshade', 'Sombreado (Hillshade)', 'Sombreamento (Hillshade)'),
 'Zoom a capa': ('Zoom to layer', 'Zoom a capa', 'Zoom para camada'),
 'Ver historial de procesamiento': ('View processing history',
                                    'Ver historial de procesamiento',
                                    'Ver histórico de processamento'),
 'Quitar capa': ('Remove layer', 'Quitar capa', 'Remover camada'),
 'Rampa': ('Color palette', 'Rampa', 'Paleta de cores'),
 'Estiramiento': ('Stretch', 'Estiramiento', 'Realce'),
 'Mínimo fijo': ('Fixed minimum', 'Mínimo fijo', 'Mínimo fixo'),
 'Máximo fijo': ('Fixed maximum', 'Máximo fijo', 'Máximo fixo'),
 'Indique un mínimo y un máximo finitos, en orden ascendente.': ('Enter finite minimum and maximum '
                                                                 'values in ascending order.',
                                                                 'Indique un mínimo y un máximo '
                                                                 'finitos, en orden ascendente.',
                                                                 'Informe mínimo e máximo finitos '
                                                                 'em ordem crescente.'),
 'Ajustar extensión': ('Fit extent', 'Ajustar extensión', 'Ajustar extensão'),
 'Exportar vista PNG': ('Export view PNG', 'Exportar vista PNG', 'Exportar vista PNG'),
 'Las soluciones requieren al menos las coordenadas X e Y.': ('Solutions require at least X and Y '
                                                              'coordinates.',
                                                              'Las soluciones requieren al menos '
                                                              'las coordenadas X e Y.',
                                                              'As soluções exigem pelo menos as '
                                                              'coordenadas X e Y.'),
 'Cada punto requiere un valor o un nulo.': ('Each point requires a value or a null.',
                                             'Cada punto requiere un valor o un nulo.',
                                             'Cada ponto exige um valor ou um nulo.'),
 'CRS geográfico en grados · escala métrica no disponible': ('Geographic CRS in degrees · metric '
                                                             'scale unavailable',
                                                             'CRS geográfico en grados · escala '
                                                             'métrica no disponible',
                                                             'SRC geográfico em graus · escala '
                                                             'métrica indisponível'),
 'CRS sin declarar · escala métrica no disponible': ('Undeclared CRS · metric scale unavailable',
                                                     'CRS sin declarar · escala métrica no '
                                                     'disponible',
                                                     'SRC não declarado · escala métrica '
                                                     'indisponível'),
 'CRS sin escala métrica verificable': ('CRS without verifiable metric scale',
                                        'CRS sin escala métrica verificable',
                                        'SRC sem escala métrica verificável'),
 'Capas con CRS distinto: se requiere reproyección': ('Layers with different CRS: reprojection '
                                                      'required',
                                                      'Capas con CRS distinto: se requiere '
                                                      'reproyección',
                                                      'Camadas com SRC diferente: reprojeção '
                                                      'necessária'),
 'CRS sin declarar': ('Undeclared CRS', 'CRS sin declarar', 'SRC não declarado'),
 'sin declarar': ('undeclared', 'sin declarar', 'não declarado'),
 'No se pudo guardar la imagen PNG.': ('Could not save the PNG image.',
                                       'No se pudo guardar la imagen PNG.',
                                       'Não foi possível salvar a imagem PNG.'),
 'Muestra': ('Sample', 'Muestra', 'Amostra'),
 'Distancia en línea (m)': ('Distance along line (m)',
                            'Distancia en línea (m)',
                            'Distância na linha (m)'),
 'Tiempo / Fiducial': ('Time / Fiducial', 'Tiempo / Fiducial', 'Tempo / Fiducial'),
 'Este X': ('Easting X', 'Este X', 'Leste X'),
 'Norte Y': ('Northing Y', 'Norte Y', 'Norte Y'),
 'Eje compartido': ('Shared axis', 'Eje compartido', 'Eixo compartilhado'),
 'Doble eje (A izq. / B der.)': ('Dual axes (A left / B right)',
                                 'Doble eje (A izq. / B der.)',
                                 'Eixos duplos (A esq. / B dir.)'),
 'Centrado (retirar media)': ('Centered (remove mean)',
                              'Centrado (retirar media)',
                              'Centralizado (remover média)'),
 'Comparar A/B': ('Compare A/B', 'Comparar A/B', 'Comparar A/B'),
 '< Anterior': ('< Previous', '< Anterior', '< Anterior'),
 'Siguiente >': ('Next >', 'Siguiente >', 'Próximo >'),
 'Ajustar vista': ('Fit view', 'Ajustar vista', 'Ajustar vista'),
 'Mueva el cursor sobre el perfil': ('Move the cursor over the profile',
                                     'Mueva el cursor sobre el perfil',
                                     'Mova o cursor sobre o perfil'),
 'Levantamiento': ('Survey', 'Levantamiento', 'Levantamento'),
 'Línea / Circuito': ('Line / Circuit', 'Línea / Circuito', 'Linha / Circuito'),
 'Eje horizontal': ('Horizontal axis', 'Eje horizontal', 'Eixo horizontal'),
 'Escala': ('Scale', 'Escala', 'Escala'),
 'Las filas de origen del perfil deben ser únicas': ('Profile source rows must be unique',
                                                     'Las filas de origen del perfil deben ser '
                                                     'únicas',
                                                     'As linhas de origem do perfil devem ser '
                                                     'únicas'),
 'Todas las muestras': ('All samples', 'Todas las muestras', 'Todas as amostras'),
 'Sin pares válidos para Media(A − B) y RMS(A − B)': ('No valid pairs for Mean(A − B) and RMS(A − '
                                                      'B)',
                                                      'Sin pares válidos para Media(A − B) y RMS(A '
                                                      '− B)',
                                                      'Sem pares válidos para Média(A − B) e RMS(A '
                                                      '− B)'),
 'Media y RMS requieren unidades declaradas e iguales.': ('Mean and RMS require declared matching '
                                                          'units.',
                                                          'Media y RMS requieren unidades '
                                                          'declaradas e iguales.',
                                                          'Média e RMS exigem unidades declaradas '
                                                          'e iguais.'),
 'La distancia métrica requiere CRS proyectado y declarado.': ('Metric distance requires a '
                                                               'declared projected CRS.',
                                                               'La distancia métrica requiere CRS '
                                                               'proyectado y declarado.',
                                                               'A distância métrica exige SRC '
                                                               'projetado e declarado.'),
 'No hay valores para este eje.': ('No values for this axis.',
                                   'No hay valores para este eje.',
                                   'Sem valores para este eixo.'),
 'Seleccione una referencia': ('Select a reference',
                               'Seleccione una referencia',
                               'Selecione uma referência'),
 'Ortométrica MSL / NAVD88': ('Orthometric MSL / NAVD88',
                              'Ortométrica MSL / NAVD88',
                              'Ortométrica MSL / NAVD88'),
 'Elipsoidal GPS / WGS84': ('Ellipsoidal GPS / WGS84',
                            'Elipsoidal GPS / WGS84',
                            'Elipsoidal GPS / WGS84'),
 'Despeje AGL': ('Clearance AGL', 'Despeje AGL', 'Altura AGL'),
 'No declarada': ('Undeclared', 'No declarada', 'Não declarada'),
 'Anexar archivo a base actual': ('Append file to current database',
                                  'Anexar archivo a base actual',
                                  'Anexar arquivo à base atual'),
 'Importar CSV / XYZ / TSV': ('Import CSV / XYZ / TSV',
                              'Importar CSV / XYZ / TSV',
                              'Importar CSV / XYZ / TSV'),
 'Procesando…': ('Processing…', 'Procesando…', 'Processando…'),
 'Seleccionar archivo': ('Select file', 'Seleccionar archivo', 'Selecionar arquivo'),
 'Detectado': ('Detected', 'Detectado', 'Detectado'),
 'Coma': ('Comma', 'Coma', 'Vírgula'),
 'Tabulación': ('Tab', 'Tabulación', 'Tabulação'),
 'Punto y coma': ('Semicolon', 'Punto y coma', 'Ponto e vírgula'),
 'Espacios': ('Whitespace', 'Espacios', 'Espaços'),
 'Ej. NAVD88, MSL o WGS84': ('E.g. NAVD88, MSL or WGS84',
                             'Ej. NAVD88, MSL o WGS84',
                             'Ex. NAVD88, MSL ou WGS84'),
 'Archivo': ('File', 'Archivo', 'Arquivo'),
 'Base de levantamiento': ('Survey database', 'Base de levantamiento', 'Base de levantamento'),
 'Separador': ('Delimiter', 'Separador', 'Separador'),
 'Fila del encabezado (0 = sin encabezado)': ('Header row (0 = no header)',
                                              'Fila del encabezado (0 = sin encabezado)',
                                              'Linha do cabeçalho (0 = sem cabeçalho)'),
 'CRS horizontal obligatorio': ('Required horizontal CRS',
                                'CRS horizontal obligatorio',
                                'SRC horizontal obrigatório'),
 'Referencia vertical obligatoria': ('Required vertical reference',
                                     'Referencia vertical obligatoria',
                                     'Referência vertical obrigatória'),
 'Canal': ('Channel', 'Canal', 'Canal'),
 'Tipo': ('Type', 'Tipo', 'Tipo'),
 'Unidad editable': ('Editable unit', 'Unidad editable', 'Unidade editável'),
 'Archivo de levantamiento': ('Survey file', 'Archivo de levantamiento', 'Arquivo de levantamento'),
 'Texto delimitado (*.csv *.xyz *.tsv *.txt);;Archivos (*)': ('Delimited text (*.csv *.xyz *.tsv '
                                                              '*.txt);;Files (*)',
                                                              'Texto delimitado (*.csv *.xyz *.tsv '
                                                              '*.txt);;Archivos (*)',
                                                              'Texto delimitado (*.csv *.xyz *.tsv '
                                                              '*.txt);;Arquivos (*)'),
 'tabulación': ('tab', 'tabulación', 'tabulação'),
 'coma': ('comma', 'coma', 'vírgula'),
 'punto y coma': ('semicolon', 'punto y coma', 'ponto e vírgula'),
 'Seleccione un CRS EPSG válido y declare la referencia vertical.': ('Select a valid EPSG CRS and '
                                                                     'declare the vertical '
                                                                     'reference.',
                                                                     'Seleccione un CRS EPSG '
                                                                     'válido y declare la '
                                                                     'referencia vertical.',
                                                                     'Selecione um SRC EPSG válido '
                                                                     'e declare a referência '
                                                                     'vertical.'),
 'Coordenadas en grados. Reproyecte antes de calcular distancias o áreas métricas.': ('Coordinates '
                                                                                      'in degrees. '
                                                                                      'Reproject '
                                                                                      'before '
                                                                                      'calculating '
                                                                                      'metric '
                                                                                      'distances '
                                                                                      'or areas.',
                                                                                      'Coordenadas '
                                                                                      'en grados. '
                                                                                      'Reproyecte '
                                                                                      'antes de '
                                                                                      'calcular '
                                                                                      'distancias '
                                                                                      'o áreas '
                                                                                      'métricas.',
                                                                                      'Coordenadas '
                                                                                      'em graus. '
                                                                                      'Reprojete '
                                                                                      'antes de '
                                                                                      'calcular '
                                                                                      'distâncias '
                                                                                      'ou áreas '
                                                                                      'métricas.'),
 'Datum vertical sin declarar. Verifique la referencia antes de combinar alturas.': ('Undeclared '
                                                                                     'vertical '
                                                                                     'datum. '
                                                                                     'Verify the '
                                                                                     'reference '
                                                                                     'before '
                                                                                     'combining '
                                                                                     'heights.',
                                                                                     'Datum '
                                                                                     'vertical sin '
                                                                                     'declarar. '
                                                                                     'Verifique la '
                                                                                     'referencia '
                                                                                     'antes de '
                                                                                     'combinar '
                                                                                     'alturas.',
                                                                                     'Datum '
                                                                                     'vertical não '
                                                                                     'declarado. '
                                                                                     'Verifique a '
                                                                                     'referência '
                                                                                     'antes de '
                                                                                     'combinar '
                                                                                     'alturas.'),
 'Los canales indican referencias verticales distintas. Verifique los datums y el despeje.': ('Channels '
                                                                                              'indicate '
                                                                                              'different '
                                                                                              'vertical '
                                                                                              'references. '
                                                                                              'Verify '
                                                                                              'datums '
                                                                                              'and '
                                                                                              'clearance.',
                                                                                              'Los '
                                                                                              'canales '
                                                                                              'indican '
                                                                                              'referencias '
                                                                                              'verticales '
                                                                                              'distintas. '
                                                                                              'Verifique '
                                                                                              'los '
                                                                                              'datums '
                                                                                              'y '
                                                                                              'el '
                                                                                              'despeje.',
                                                                                              'Os '
                                                                                              'canais '
                                                                                              'indicam '
                                                                                              'referências '
                                                                                              'verticais '
                                                                                              'diferentes. '
                                                                                              'Verifique '
                                                                                              'os '
                                                                                              'datums '
                                                                                              'e a '
                                                                                              'altura.'),
 'La navegación detectada está en grados. Seleccione el CRS geográfico de origen.': ('Detected '
                                                                                     'navigation '
                                                                                     'is in '
                                                                                     'degrees. '
                                                                                     'Select the '
                                                                                     'source '
                                                                                     'geographic '
                                                                                     'CRS.',
                                                                                     'La '
                                                                                     'navegación '
                                                                                     'detectada '
                                                                                     'está en '
                                                                                     'grados. '
                                                                                     'Seleccione '
                                                                                     'el CRS '
                                                                                     'geográfico '
                                                                                     'de origen.',
                                                                                     'A navegação '
                                                                                     'detectada '
                                                                                     'está em '
                                                                                     'graus. '
                                                                                     'Selecione o '
                                                                                     'SRC '
                                                                                     'geográfico '
                                                                                     'de origem.'),
 'El CRS del archivo difiere del CRS de la base. Reproyecte antes de anexar.': ('File CRS differs '
                                                                                'from database '
                                                                                'CRS. Reproject '
                                                                                'before appending.',
                                                                                'El CRS del '
                                                                                'archivo difiere '
                                                                                'del CRS de la '
                                                                                'base. Reproyecte '
                                                                                'antes de anexar.',
                                                                                'O SRC do arquivo '
                                                                                'difere do SRC da '
                                                                                'base. Reprojete '
                                                                                'antes de anexar.'),
 'La base no declara CRS. Compruebe el origen de las coordenadas antes de anexar.': ('Database has '
                                                                                     'no declared '
                                                                                     'CRS. Check '
                                                                                     'coordinate '
                                                                                     'origin '
                                                                                     'before '
                                                                                     'appending.',
                                                                                     'La base no '
                                                                                     'declara CRS. '
                                                                                     'Compruebe el '
                                                                                     'origen de '
                                                                                     'las '
                                                                                     'coordenadas '
                                                                                     'antes de '
                                                                                     'anexar.',
                                                                                     'A base não '
                                                                                     'declara SRC. '
                                                                                     'Verifique a '
                                                                                     'origem das '
                                                                                     'coordenadas '
                                                                                     'antes de '
                                                                                     'anexar.'),
 'La referencia vertical difiere de la base. Unifique los datums antes de anexar.': ('Vertical '
                                                                                     'reference '
                                                                                     'differs from '
                                                                                     'the '
                                                                                     'database. '
                                                                                     'Unify datums '
                                                                                     'before '
                                                                                     'appending.',
                                                                                     'La '
                                                                                     'referencia '
                                                                                     'vertical '
                                                                                     'difiere de '
                                                                                     'la base. '
                                                                                     'Unifique los '
                                                                                     'datums antes '
                                                                                     'de anexar.',
                                                                                     'A referência '
                                                                                     'vertical '
                                                                                     'difere da '
                                                                                     'base. '
                                                                                     'Unifique os '
                                                                                     'datums antes '
                                                                                     'de anexar.'),
 'Calculadora de canales': ('Channel calculator',
                            'Calculadora de canales',
                            'Calculadora de canais'),
 'Insertar canal': ('Insert channel', 'Insertar canal', 'Inserir canal'),
 'Nuevo canal': ('New channel', 'Nuevo canal', 'Novo canal'),
 'Unidad': ('Unit', 'Unidad', 'Unidade'),
 'Fórmula': ('Formula', 'Fórmula', 'Fórmula'),
 'Indique un nombre y una fórmula para el canal nuevo.': ('Enter a name and formula for the new '
                                                          'channel.',
                                                          'Indique un nombre y una fórmula para el '
                                                          'canal nuevo.',
                                                          'Informe um nome e uma fórmula para o '
                                                          'novo canal.'),
 'Estadísticas e histograma': ('Statistics and histogram',
                               'Estadísticas e histograma',
                               'Estatísticas e histograma'),
 'Calculando…': ('Calculating…', 'Calculando…', 'Calculando…'),
 'Válidos': ('Valid', 'Válidos', 'Válidos'),
 'Nulos': ('Nulls', 'Nulos', 'Nulos'),
 'Mínimo': ('Minimum', 'Mínimo', 'Mínimo'),
 'Máximo': ('Maximum', 'Máximo', 'Máximo'),
 'Media': ('Mean', 'Media', 'Média'),
 'Mediana': ('Median', 'Mediana', 'Mediana'),
 'Desv. estándar': ('Standard deviation', 'Desv. estándar', 'Desv. padrão'),
 'Levantamiento / Canal': ('Survey / Channel', 'Levantamiento / Canal', 'Levantamento / Canal'),
 'Filas / Versión': ('Rows / Version', 'Filas / Versión', 'Linhas / Versão'),
 'Tipo / Unidad': ('Type / Unit', 'Tipo / Unidad', 'Tipo / Unidade'),
 'Levantamientos': ('Surveys', 'Levantamientos', 'Levantamentos'),
 'Tabla': ('Table', 'Tabla', 'Tabela'),
 'Crear workspace': ('Create workspace', 'Crear espacio de trabajo', 'Criar espaço de trabalho'),
 'Abrir workspace': ('Open workspace', 'Abrir espacio de trabajo', 'Abrir espaço de trabalho'),
 'Enviar al Mapa': ('Send to Map', 'Enviar al Mapa', 'Enviar ao Mapa'),
 'Ver en Perfiles': ('View in Profiles', 'Ver en Perfiles', 'Ver em Perfis'),
 'Propiedades del levantamiento': ('Survey properties',
                                   'Propiedades del levantamiento',
                                   'Propriedades do levantamento'),
 'Carpeta del workspace': ('Workspace folder',
                           'Carpeta del workspace',
                           'Pasta do espaço de trabalho'),
 'Estaciones / circuitos': ('Stations / circuits',
                            'Estaciones / circuitos',
                            'Estações / circuitos'),
 'Líneas de vuelo': ('Flight lines', 'Líneas de vuelo', 'Linhas de voo'),
 'Leyendo levantamiento…': ('Reading survey…', 'Leyendo levantamiento…', 'Lendo levantamento…'),
 'Grafo de flujo…': ('Workflow graph…', 'Grafo de flujo…', 'Grafo de fluxo…'),
 'El tamaño de bloque y el límite de caché deben ser positivos': ('Chunk size and cache limit must '
                                                                  'be positive',
                                                                  'El tamaño de bloque y el límite '
                                                                  'de caché deben ser positivos',
                                                                  'O tamanho do bloco e o limite '
                                                                  'do cache devem ser positivos'),
 'Envolvente convexa  requiere navegación y CRS proyectado': ('Convex hull  requires navigation '
                                                              'and projected CRS',
                                                              'Envolvente convexa  requiere '
                                                              'navegación y CRS proyectado',
                                                              'Envoltória convexa  exige navegação '
                                                              'e SRC projetado'),
 'Sin declarar': ('Undeclared', 'Sin declarar', 'Não declarado'),
 'Circuitos': ('Circuits', 'Circuitos', 'Circuitos'),
 'Líneas': ('Lines', 'Líneas', 'Linhas'),
 'No finite profile samples.': ('No finite profile samples.',
                                'Sin muestras finitas en el perfil.',
                                'Sem amostras finitas no perfil.'),
 'Workspace': ('Workspace', 'Espacio de trabajo', 'Espaço de trabalho'),
 'Select a GeoTIFF layer.': ('Select a GeoTIFF layer.',
                             'Selecciona una capa GeoTIFF.',
                             'Selecione uma camada GeoTIFF.'),
 'Bundled CC0 examples are unavailable.': ('Bundled CC0 examples are unavailable.',
                                           'Los ejemplos CC0 incluidos no están disponibles.',
                                           'Os exemplos CC0 incluídos estão indisponíveis.'),
 'Loading bundled CC0 examples…': ('Loading bundled CC0 examples…',
                                   'Cargando ejemplos CC0 incluidos…',
                                   'Carregando exemplos CC0 incluídos…'),
 'Open or create a workspace first.': ('Open or create a workspace first.',
                                       'Abre o crea un espacio de trabajo primero.',
                                       'Abra ou crie um espaço de trabalho primeiro.'),
 'Survey observations': ('Survey observations',
                         'Observaciones del levantamiento',
                         'Observações do levantamento'),
 'Coordinate reference system': ('Coordinate reference system',
                                 'Sistema de referencia de coordenadas',
                                 'Sistema de referência de coordenadas'),
 'Importing observations…': ('Importing observations…',
                             'Importando observaciones…',
                             'Importando observações…'),
 'Select a survey database.': ('Select a survey database.',
                               'Selecciona una base de levantamiento.',
                               'Selecione uma base de levantamento.'),
 'Select a raster.': ('Select a raster.', 'Selecciona un ráster.', 'Selecione um raster.'),
 'Inversion result': ('Inversion result', 'Resultado de inversión', 'Resultado da inversão'),
 'Canceling running tasks…': ('Canceling running tasks…',
                              'Cancelando tareas en ejecución…',
                              'Cancelando tarefas em execução…')})


def _language_code(lang: str) -> str:
    return lang.lower().replace("-", "_").split("_", 1)[0]


class Translator(QObject):
    language_changed = Signal(str)

    def __init__(self, lang: str = "en", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lang = "en"
        self.set_language(lang)

    @property
    def language(self) -> str:
        return self._lang

    def set_language(self, lang: str) -> None:
        code = _language_code(lang)
        if code not in LANGUAGES:
            raise ValueError(f"Unsupported desktop language: {lang}")
        if code != self._lang:
            self._lang = code
            self.language_changed.emit(code)

    def tr(self, key: str, lang: str | None = None, **kwargs) -> str:
        code = _language_code(lang) if lang else self._lang
        index = LANGUAGES.index(code) if code in LANGUAGES else 0
        text = _LOCALE_TEXT[key][index] if key in _LOCALE_TEXT else key
        return text.format(**kwargs) if kwargs else text


translator = Translator()


def set_language(lang: str) -> None:
    translator.set_language(lang)


def tr(key: str, lang: str | None = None, **kwargs) -> str:
    return translator.tr(key, lang, **kwargs)


class _ViewTranslation(QObject):
    """Translate registered presentation properties without rebuilding models.

    Only static GUI text is registered. Editable values, channel selectors,
    survey names, scientific table headers and cell contents are excluded.
    """

    def __init__(self, owner, excluded):
        super().__init__(owner)
        from PySide6.QtWidgets import (
            QAbstractButton, QComboBox, QLabel, QLineEdit, QSpinBox,
            QTabWidget, QTreeWidget, QTableWidget,
        )
        self.bindings = []
        reverse = {text: key for key, values in _LOCALE_TEXT.items() for text in values}

        def register(widget, getter, setter):
            key = reverse.get(getter())
            if key is not None or isinstance(widget, QLabel):
                self.bindings.append((widget, getter, setter, key))

        for widget in [owner, *owner.findChildren(QObject)]:
            if widget in excluded:
                continue
            if widget is owner:
                register(widget, widget.windowTitle, widget.setWindowTitle)
            if isinstance(widget, (QLabel, QAbstractButton)):
                register(widget, widget.text, widget.setText)
            if isinstance(widget, QLineEdit):
                register(widget, widget.placeholderText, widget.setPlaceholderText)
            if isinstance(widget, QSpinBox):
                register(widget, widget.specialValueText, widget.setSpecialValueText)
            if hasattr(widget, "accessibleName"):
                register(widget, widget.accessibleName, widget.setAccessibleName)
            if isinstance(widget, QComboBox) and not widget.isEditable():
                for index in range(widget.count()):
                    register(widget, lambda w=widget, i=index: w.itemText(i),
                             lambda text, w=widget, i=index: w.setItemText(i, text))
            if isinstance(widget, QTabWidget):
                for index in range(widget.count()):
                    register(widget, lambda w=widget, i=index: w.tabText(i),
                             lambda text, w=widget, i=index: w.setTabText(i, text))
            if isinstance(widget, QTreeWidget):
                header = widget.headerItem()
                for index in range(widget.columnCount()):
                    register(widget, lambda h=header, i=index: h.text(i),
                             lambda text, h=header, i=index: h.setText(i, text))
            if isinstance(widget, QTableWidget):
                for index in range(widget.columnCount()):
                    item = widget.horizontalHeaderItem(index)
                    if item is not None:
                        register(widget, item.text, item.setText)
        translator.language_changed.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        from PySide6.QtCore import QSignalBlocker
        reverse = {text: source for source, values in _LOCALE_TEXT.items() for text in values}
        for widget, getter, setter, key in self.bindings:
            if key is None:
                key = reverse.get(getter())
                if key is None:
                    continue
            # A dynamic label may have replaced its initial hint. Leave it to
            # its explicit renderer, rather than restoring a stale hint.
            if getter() in _LOCALE_TEXT[key]:
                with QSignalBlocker(widget):
                    setter(tr(key))


def bind_view(owner, *, exclude=()):
    """Register static view controls; retain all indexes, models and signals."""
    binding = _ViewTranslation(owner, exclude)
    return binding


def _load_qt_language(owner):
    """Use Qt's existing translations, without copying runtime resources."""
    from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator
    app = QCoreApplication.instance()
    if app is None:
        return
    previous = getattr(owner, "_qt_translator", None)
    if previous is not None:
        app.removeTranslator(previous)
        previous.deleteLater()
    qt = QTranslator(app)
    loaded = qt.load(QLocale(owner.language), "qtbase", "_",
                     QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    if loaded:
        app.installTranslator(qt)
        owner._qt_translator = qt
    else:
        qt.deleteLater()
        owner._qt_translator = None
    owner.qt_language_available = loaded or owner.language == "en"


_LOCALE_TEXT.update({
    "view.row": ("Row {value}", "Fila {value}", "Linha {value}"),
    "view.line": ("Line {value}", "Línea {value}", "Linha {value}"),
    "view.station": ("Station {value}", "Estación {value}", "Estação {value}"),
    "view.difference": ("Mean(A − B) {mean} {unit}   RMS(A − B) {rms} {unit}",
                        "Media(A − B) {mean} {unit}   RMS(A − B) {rms} {unit}",
                        "Média(A − B) {mean} {unit}   RMS(A − B) {rms} {unit}"),
    "view.observations": ("Observations  {value}", "Observaciones  {value}", "Observações  {value}"),
    "view.unique_stations": ("Unique stations  {value}", "Estaciones únicas  {value}", "Estações únicas  {value}"),
    "view.hull": ("Convex hull  {value} km²", "Envolvente convexa  {value} km²", "Envoltória convexa  {value} km²"),
    "view.preview": ("Delimiter: {mode} · Header: {header} · {count} preview rows",
                     "Separador: {mode} · Encabezado: {header} · {count} filas de vista previa",
                     "Separador: {mode} · Cabeçalho: {header} · {count} linhas de prévia"),
})


def translate_labels(en, es, pt, *, lang=None):
    """Shared translator for the shell's existing three-label calling convention."""
    index = LANGUAGES.index(_language_code(lang or translator.language))
    return (en, es, pt)[index]


_LOCALE_TEXT.update({
    "La grilla ternaria requiere cuatro bandas": (
        "The ternary grid requires four bands", "La grilla ternaria requiere cuatro bandas",
        "A grade ternária exige quatro bandas"),
    "La grilla de color requiere tres o cuatro bandas": (
        "The color grid requires three or four bands", "La grilla de color requiere tres o cuatro bandas",
        "A grade colorida exige três ou quatro bandas"),
    "crs.vertical_label": ("Vertical datum  {value}", "Datum vertical  {value}", "Datum vertical  {value}"),
})


_LOCALE_TEXT.update({
    "shell.welcome": ("Open a workspace or load the bundled CC0 examples.",
                      "Abre un espacio de trabajo o carga los ejemplos CC0.",
                      "Abra um espaço de trabalho ou carregue os exemplos CC0."),
    "shell.raster_crs": ("Declare raster CRS before combining coordinate frames.",
                         "Declara el CRS del ráster antes de combinar sistemas de coordenadas.",
                         "Declare o SRC do raster antes de combinar sistemas de coordenadas."),
    "shell.point_crs": ("Declare the point layer CRS before displaying it with projected grids.",
                        "Declara el CRS de puntos antes de mostrarlos con grillas proyectadas.",
                        "Declare o SRC dos pontos antes de exibi-los com grades projetadas."),
    "shell.readings": ("{count} readings   ·   {lo} … {hi}",
                       "{count} lecturas   ·   {lo} … {hi}",
                       "{count} leituras   ·   {lo} … {hi}"),
    "shell.tables": ("Tables (*.csv *.txt *.xyz)", "Tablas (*.csv *.txt *.xyz)", "Tabelas (*.csv *.txt *.xyz)"),
    "shell.crs_example": ("CRS (e.g. EPSG:32631)", "CRS (ej. EPSG:32631)", "SRC (por exemplo, EPSG:32631)"),
})


def translate_message(text):
    """Retranslate a complete known GUI message; leave engine diagnostics intact."""
    for key, labels in _LOCALE_TEXT.items():
        if text in labels:
            return tr(key)
    return text


# Only the shared application translator changes Qt's application-wide dialogs.
# Independent Translator instances keep their existing, isolated API behavior.
translator.language_changed.connect(lambda _language: _load_qt_language(translator))
