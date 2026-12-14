"""Author the matching EN/ES/PT lineament chapter and its coverage entry."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {'es': '31_lineamientos.md', 'en': '31_lineaments.md', 'pt': '31_lineamentos.md'}
INSTALL_NOTE = {
    'en': 'The dependency manager also provides Install optional ONNX Runtime (CPU). This installs only the inference library from requirements/lineaments-nn.txt, never weights; select an external verified model manifest separately.',
    'es': 'El administrador también ofrece Instalar ONNX Runtime opcional (CPU). Instala únicamente la biblioteca de inferencia de requirements/lineaments-nn.txt, nunca pesos; seleccione por separado un manifiesto externo de modelo verificado.',
    'pt': 'O administrador também oferece Instalar ONNX Runtime opcional (CPU). Instala somente a biblioteca de inferência de requirements/lineaments-nn.txt, nunca pesos; selecione separadamente um manifesto externo de modelo verificado.',
}
THRESHOLD_NOTE = {
    'en': 'Starting response thresholds are 0.2 for Geomatic and 0.5 for Neural network. In Processing, leaving the optional threshold blank uses that route default. These are starting settings, not calibrated geological probabilities; select thresholds through validation for the actual grid and model.',
    'es': 'Los umbrales iniciales de respuesta son 0,2 para Geomática y 0,5 para Red neuronal. En Processing, dejar vacío el umbral opcional usa ese valor de la ruta. Son valores de partida, no probabilidades geológicas calibradas; seleccione umbrales mediante validación para la grilla y el modelo concretos.',
    'pt': 'Os limiares iniciais de resposta são 0,2 para Geomática e 0,5 para Rede neural. No Processing, deixar vazio o limiar opcional usa esse padrão da rota. São valores iniciais, não probabilidades geológicas calibradas; selecione limiares por validação para a grade e o modelo utilizados.',
}

CONTENT = {
'en': ('Lineaments with the installed MIRAGE engine', [
('Purpose and limits', 'TerraWorkbench prepares a metric input grid and calls the public API of an independently installed MIRAGE 1.4.1. The engine remains in its own repository. Neither route identifies the geological origin of a feature. Detected curves can reflect acquisition, processing, surface or subsurface contrasts; interpretation requires independent evidence.'),
('Installation', 'Open the dependency manager and select MIRAGE dependency. It installs the fixed MIRAGE 1.4.1 release from PyPI (mirage-geo==1.4.1), as declared in requirements/lineaments.txt. A missing or incompatible engine gives a translated diagnostic; other TerraWorkbench tools remain usable. Wavelets and neural inference require the optional MIRAGE wavelets and nn extras. Models are external, explicitly selected and SHA-256 verified. No download occurs when importing the plugin or opening this panel.'),
('Workflow', 'Open MIRAGE lineaments from the Raster menu. Select a finite raster in a projected CRS measured in metres, with north-up square pixels. Choose an optional preparation from original, reduction to pole, tilt, THDR or derivatives; these operations belong to the TerraWorkbench core. For RTP enter the field inclination and declination using the survey convention; remanence is not inferred. Choose Geomatic or Neural network, then a method. Review recommended physical scales, the response threshold and minimum curve length. Recommendations do not choose a geological interpretation or substitute for parameter sensitivity testing.'),
('Preview and execution', 'Preview in a window computes the central window of up to 192 by 192 native cells. It preserves pixel size and updates the window origin; it is not a regional result or a downsampled full-grid prediction. Curves appear in red over the normalized response. Extract and load runs in the QGIS task manager, writes a new GeoPackage and response GeoTIFF, then loads them into QGIS. Cancel is cooperative; existing destinations are refused. Full-grid processing is limited to 16 million cells and is not out of core. Processing exposes mirage_extract, mirage_worming, mirage_wavelets and mirage_anisotropy in the TerraWorkbench provider.'),
('Methods and outputs', 'The geomatic route offers legacy MIRAGE TDR ridges, horizontal-gradient ridges, worming at user-selected continuation heights, multiscale Gaussian derivative wavelets and local structure-tensor anisotropy. Worming height is not inferred source depth. A GeoPackage lineaments layer contains route, method, length, azimuth, strength, scale and height, with null for inapplicable values. Worming adds a worms point layer with height and original gradient amplitude per vertex. Anisotropy produces two raster bands: tangent azimuth and coherence; its line layer is empty by design. The neural route requires an external ONNX manifest and runs only in ONNX Runtime on CPU; its curves use the same linking/vectorization functions as the geomatic route. Neural outputs remain experimental until benchmark and external validation support them.'),
('Provenance and evidence', 'The adjacent provenance JSON records the MIRAGE version, build commit, dirty-source marker, numerical source hashes, preparation and parameters. A dirty marker requires checking the source hashes rather than treating the commit alone as an exact build identity. The physical benchmark uses disjoint synthetic prism scenes, positional tolerance in cells, precision, recall, mean position error, azimuth error, continuity and time. Training and validation curves are separate from held-out test metrics. Natural-image pretrained weights do not establish geophysical accuracy. A synthetic comparison does not establish field validity.'),
('Implementation', 'The thin adapter is terraworkbench_core/lineaments.py. It delegates all extraction, recommendations and previews to MIRAGE. Processing parameters and task orchestration belong to the host. No MIRAGE code or model weights are included in the TerraWorkbench plugin ZIP. Source and license information: https://github.com/jordan-zav/MIRAGE and https://github.com/xavysp/TEED .'),
]),
'es': ('Lineamientos con el motor MIRAGE instalado', [
('Propósito y límites', 'TerraWorkbench prepara una grilla métrica y llama a la API pública de MIRAGE 1.4.1 instalado por separado. El motor conserva su propio repositorio. Ninguna ruta identifica el origen geológico de un rasgo. Las curvas detectadas pueden reflejar contrastes de adquisición, procesamiento, superficie o subsuelo; interpretarlas requiere evidencia independiente.'),
('Instalación', 'Abra el administrador de dependencias y seleccione Dependencia MIRAGE. Instala la versión fija MIRAGE 1.4.1 desde PyPI (mirage-geo==1.4.1), según requirements/lineaments.txt. La ausencia o incompatibilidad del motor produce un diagnóstico traducido; las demás herramientas de TerraWorkbench siguen disponibles. Wavelets e inferencia neuronal requieren los extras opcionales wavelets y nn de MIRAGE. Los modelos son externos, se eligen expresamente y se verifican por SHA-256. Importar el complemento o abrir este panel no descarga archivos.'),
('Flujo de trabajo', 'Abra Lineamientos MIRAGE desde el menú Ráster. Seleccione un ráster completo con CRS proyectado en metros y píxeles cuadrados orientados al norte. Elija una preparación opcional: original, reducción al polo, tilt, THDR o derivadas; estas operaciones pertenecen al núcleo de TerraWorkbench. Para RTP introduzca la inclinación y declinación del campo con la convención del levantamiento; no se infiere remanencia. Elija Geomática o Red neuronal y después un método. Revise las escalas físicas recomendadas, el umbral de respuesta y la longitud mínima de curva. Las recomendaciones no eligen una interpretación geológica ni reemplazan el análisis de sensibilidad.'),
('Vista previa y ejecución', 'Vista previa en una ventana calcula la ventana central de hasta 192 por 192 celdas nativas. Conserva el tamaño de celda y actualiza el origen; no representa un resultado regional ni una predicción de toda la grilla remuestreada. Las curvas aparecen en rojo sobre la respuesta normalizada. Extraer y cargar ejecuta una tarea QGIS, escribe un GeoPackage y un GeoTIFF de respuesta nuevos y los carga en QGIS. Cancelar es cooperativo; se rechazan destinos existentes. El procesamiento completo está limitado a 16 millones de celdas y no funciona fuera de memoria. Processing expone mirage_extract, mirage_worming, mirage_wavelets y mirage_anisotropy en el proveedor TerraWorkbench.'),
('Métodos y salidas', 'La ruta geomática ofrece crestas TDR históricas de MIRAGE, crestas del gradiente horizontal, worming por alturas de continuación elegidas por el usuario, wavelets gaussianas derivativas multiescala y anisotropía local por tensor de estructura. La altura de worming no es una profundidad de fuente inferida. La capa lineaments del GeoPackage contiene route, method, length, azimuth, strength, scale y height, con valores nulos donde no corresponden. Worming añade la capa de puntos worms con altura y amplitud original del gradiente por vértice. Anisotropía produce dos bandas ráster: azimut tangente y coherencia; su capa de líneas queda vacía por diseño. La ruta neuronal exige un manifiesto ONNX externo y ejecuta solamente ONNX Runtime en CPU; sus curvas usan las mismas funciones de enlace y vectorización de la ruta geomática. La salida neuronal sigue siendo experimental hasta contar con respaldo del banco y de validación externa.'),
('Procedencia y evidencia', 'El JSON de procedencia adjunto registra versión de MIRAGE, commit de compilación, indicador de fuente modificada, hashes del código numérico, preparación y parámetros. Si la fuente estaba modificada, revise los hashes en vez de considerar que el commit identifica por sí solo la compilación exacta. El banco físico usa escenas sintéticas de prismas disjuntas, tolerancia de posición en celdas, precisión, recall, error medio de posición, error de azimut, continuidad y tiempo. Las curvas de entrenamiento y validación se conservan separadas de las métricas de prueba reservada. Los pesos preentrenados con fotografías no demuestran precisión geofísica. Una comparación sintética no demuestra validez de campo.'),
('Implementación', 'El adaptador fino es terraworkbench_core/lineaments.py. Delega toda extracción, recomendación y vista previa a MIRAGE. Los parámetros Processing y la coordinación de tareas pertenecen al anfitrión. El ZIP del complemento TerraWorkbench no incluye código MIRAGE ni pesos. Fuentes y licencias: https://github.com/jordan-zav/MIRAGE y https://github.com/xavysp/TEED .'),
]),
'pt': ('Lineamentos com o motor MIRAGE instalado', [
('Finalidade e limites', 'O TerraWorkbench prepara uma grade métrica e chama a API pública do MIRAGE 1.4.1 instalado separadamente. O motor mantém seu próprio repositório. Nenhuma rota identifica a origem geológica de uma feição. As curvas detectadas podem refletir contrastes de aquisição, processamento, superfície ou subsolo; a interpretação exige evidências independentes.'),
('Instalação', 'Abra o administrador de dependências e selecione Dependência MIRAGE. Instala a versão fixa MIRAGE 1.4.1 do PyPI (mirage-geo==1.4.1), conforme requirements/lineaments.txt. A ausência ou incompatibilidade do motor gera um diagnóstico traduzido; as demais ferramentas do TerraWorkbench continuam disponíveis. Wavelets e inferência neural exigem os extras opcionais wavelets e nn do MIRAGE. Os modelos são externos, selecionados explicitamente e verificados por SHA-256. Importar o complemento ou abrir este painel não baixa arquivos.'),
('Fluxo de trabalho', 'Abra Lineamentos MIRAGE pelo menu Raster. Selecione um raster completo com SRC projetado em metros e pixels quadrados orientados ao norte. Escolha uma preparação opcional: original, redução ao polo, tilt, THDR ou derivadas; essas operações pertencem ao núcleo do TerraWorkbench. Para RTP informe a inclinação e a declinação do campo conforme a convenção do levantamento; a remanência não é inferida. Escolha Geomática ou Rede neural e depois um método. Revise as escalas físicas recomendadas, o limiar de resposta e o comprimento mínimo da curva. As recomendações não escolhem uma interpretação geológica nem substituem a análise de sensibilidade.'),
('Prévia e execução', 'Prévia em uma janela calcula a janela central de até 192 por 192 células nativas. Preserva o tamanho da célula e atualiza a origem; não representa um resultado regional nem uma previsão de toda a grade reamostrada. As curvas aparecem em vermelho sobre a resposta normalizada. Extrair e carregar executa uma tarefa QGIS, grava um GeoPackage e um GeoTIFF de resposta novos e os carrega no QGIS. Cancelar é cooperativo; destinos existentes são recusados. O processamento completo é limitado a 16 milhões de células e não funciona fora da memória. O Processing expõe mirage_extract, mirage_worming, mirage_wavelets e mirage_anisotropy no provedor TerraWorkbench.'),
('Métodos e saídas', 'A rota geomática oferece cristas TDR históricas do MIRAGE, cristas do gradiente horizontal, worming em alturas de continuação escolhidas pelo usuário, wavelets gaussianas derivativas multiescala e anisotropia local pelo tensor de estrutura. A altura do worming não é uma profundidade inferida da fonte. A camada lineaments do GeoPackage contém route, method, length, azimuth, strength, scale e height, com valores nulos quando não aplicáveis. Worming adiciona a camada de pontos worms com altura e amplitude original do gradiente por vértice. A anisotropia produz duas bandas raster: azimute tangente e coerência; sua camada de linhas fica vazia por definição. A rota neural exige um manifesto ONNX externo e executa somente ONNX Runtime em CPU; suas curvas usam as mesmas funções de conexão e vetorização da rota geomática. A saída neural permanece experimental até contar com evidências do banco e de validação externa.'),
('Proveniência e evidências', 'O JSON de proveniência adjacente registra a versão do MIRAGE, o commit de construção, o indicador de fonte modificada, hashes do código numérico, preparação e parâmetros. Se a fonte estava modificada, revise os hashes em vez de considerar que o commit identifica sozinho a construção exata. O banco físico usa cenas sintéticas de prismas disjuntas, tolerância de posição em células, precisão, recall, erro médio de posição, erro de azimute, continuidade e tempo. As curvas de treinamento e validação ficam separadas das métricas do teste reservado. Pesos pré-treinados com fotografias não demonstram precisão geofísica. Uma comparação sintética não demonstra validade de campo.'),
('Implementação', 'O adaptador fino é terraworkbench_core/lineaments.py. Delega toda extração, recomendação e prévia ao MIRAGE. Os parâmetros Processing e a coordenação de tarefas pertencem ao hospedeiro. O ZIP do complemento TerraWorkbench não inclui código MIRAGE nem pesos. Fontes e licenças: https://github.com/jordan-zav/MIRAGE e https://github.com/xavysp/TEED .'),
])}


def main():
    added = ['algorithms/lineaments.py','terraworkbench_core/lineaments.py',
             'qgis_plugin/lineaments.py','ui/lineament_text.py','ui/lineaments_dialog.py',
             'requirements/lineaments.txt','requirements/lineaments-nn.txt','tests/test_lineaments.py','tests/qgis_lineaments_smoke.py',
             'scripts/add_lineament_manual.py']
    coverage_path = ROOT/'docs/manuals/_meta/coverage.json'
    coverage = json.loads(coverage_path.read_text(encoding='utf-8'))
    if any('lineaments' in row['modules'] for row in coverage):
        return
    coverage.append({'file':FILES['es'],'title':CONTENT['es'][0],'modules':['lineaments'],
                     'localized_files':{locale:FILES[locale] for locale in ('en', 'pt')},
                     'titles':{locale:content[0] for locale,content in CONTENT.items()}})
    coverage_path.write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for locale,(title,sections) in CONTENT.items():
        navigation = ' · '.join(f'[{label}](../{key}/{FILES[key]})' for key, label in
                                (('en', 'English'), ('es', 'Español'), ('pt', 'Português')))
        content = f'# {title}\n\n[← README](README.md)\n\n{navigation}\n\n'
        for heading,body in sections:
            content += f'## {heading}\n\n{body}\n\n'
            if heading in ('Installation','Instalación','Instalação'):
                content += INSTALL_NOTE[locale]+'\n\n'
                content += THRESHOLD_NOTE[locale]+'\n\n'
        content += f'![MIRAGE](../assets/{locale}/lineamientos.png)\n'
        filename = FILES[locale]
        path = ROOT/'docs/manuals'/locale/filename
        path.write_text(content,encoding='utf-8')
        index = path.parent/'README.md'
        text = index.read_text(encoding='utf-8')
        if filename not in text:
            text += f'\n[31. {title}]({filename})\n'
        index.write_text(text,encoding='utf-8')
        added.extend([f'docs/manuals/{locale}/{filename}',f'docs/manuals/assets/{locale}/lineamientos.png'])
    path = ROOT/'public_manifest.txt'
    entries = set(path.read_text(encoding='utf-8').splitlines())
    entries.update(added)
    path.write_text('\n'.join(sorted(entries))+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()
