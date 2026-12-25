# Cena 3D integrada no QGIS

[English](../en/integrated_3d_scene.md) · [Español](../es/integrated_3d_scene.md) · [Português](integrated_3d_scene.md)

O QGIS exibe a cena ao vivo na vista 3D nativa. As figuras identificadas como prévias foram exportadas pelo TerraWorkbench com a câmera e as camadas ativas.

1. **Abrir o painel.** Define-se no QGIS um SRC projetado em metros e salva-se o projeto para estabelecer onde serão armazenados os dados da cena. Abre-se **Raster → TerraWorkbench → Adicionar à cena 3D…** e seleciona-se um MDE. Confirma-se o assistente para abrir o painel. Para retornar ao estado vazio, seleciona-se o nome do único conjunto na árvore e clica-se em **Remover**. Em seguida, podem-se soltar arquivos na árvore ou clicar em **Adicionar à cena**.

   ![Painel após a primeira importação](../assets/integrated_3d/panel-first-pt.png)

   *Figura 1. Painel após a primeira importação.*

   ![Painel vazio com o destino para soltar arquivos](../assets/integrated_3d/panel-empty-pt.png)

   *Figura 2. Painel vazio com o destino para soltar arquivos.*

2. **Importar vários arquivos.** Arrastam-se para a árvore uma grade Surfer ou Geosoft (.grd), um MDE GeoTIFF (.tif), um raster RGB, uma malha Wavefront (.obj), uma malha e um modelo UBC (.msh e .sus) e um CSV com pontos XYZ. O assistente agrupa os pares e mostra o formato detectado e o nível de confiança. Seleciona-se cada origem para verificar a ação e preencher os campos. Grades geofísicas e rasters RGB abrem os controles de posicionamento do mapa. Os MDEs fornecem as cotas da cena.

   ![Assistente com modelo UBC e controles de volume](../assets/integrated_3d/wizard-model-pt.png)

   *Figura 3. Assistente com modelo UBC e controles de volume.*

   ![Posicionamento de um GeoTIFF RGB no assistente](../assets/integrated_3d/wizard-map-rgb-pt.png)

   *Figura 4. Posicionamento de um GeoTIFF RGB no assistente.*

   ![Mapeamento dos campos de pontos XYZ](../assets/integrated_3d/wizard-samples-pt.png)

   *Figura 5. Mapeamento dos campos de pontos XYZ.*

   ![Detecção de grade Surfer](../assets/integrated_3d/wizard-anomaly-pt.png)

   *Figura 6. Detecção de grade Surfer.*

   ![Detecção de malha Wavefront](../assets/integrated_3d/wizard-surface-pt.png)

   *Figura 7. Detecção de malha Wavefront.*

3. **Verificar coordenadas e unidades.** Confirma-se o SRC horizontal do arquivo, do projeto ou um SRC explícito. Declara-se a referência vertical de cada origem e escolhe-se m ou ft para Z. As cotas da cena usam metros com Z positivo para cima. Verifica-se a compatibilidade de alturas ortométricas, elipsoidais e profundidades, pois a declaração de referência por si só não converte o datum. Pontos e superfícies compatíveis podem usar um SRC de destino composto ou 3D e um geoide PROJ local. Registram-se separadamente a unidade do atributo de cor e, quando aplicável, o tipo de densidade. Para um volume, escolhem-se isossuperfícies ou centros de células. Define-se o exagero vertical inicial ao iniciar a cena para ajustar a visualização. Clica-se em **Importar tudo** e verifica-se o aviso do painel sobre referências verticais diferentes.

   ![Referência vertical, unidades Z e exagero inicial](../assets/integrated_3d/wizard-first-pt.png)

   *Figura 8. Referência vertical, unidades Z e exagero inicial.*

4. **Usar a árvore e os menus.** Expande-se cada conjunto e marca-se a caixa do elemento a exibir. As setas reordenam a lista entregue ao QGIS. Os objetos mantêm suas posições em profundidade. **Adicionar** reúne arquivos, mapas e faixas de falha. **Vista** controla câmera, iluminação e recortes. **Estilo** reúne ajustes de elementos, elevação de camadas e rótulos dos eixos. **Exportar** reúne prévia, animação e diagnóstico. Alguns comandos ficam disponíveis depois de carregar a cena ou selecionar um elemento adequado.

   ![Árvore com superfícies, volume, pontos e mapa](../assets/integrated_3d/panel-tree-pt.png)

   *Figura 9. Árvore com superfícies, volume, pontos e mapa.*

   ![Menu Adicionar](../assets/integrated_3d/menu-add-pt.png)

   *Figura 10. Menu Adicionar.*

   ![Menu Vista](../assets/integrated_3d/menu-view-pt.png)

   *Figura 11. Menu Vista.*

   ![Menu Estilo](../assets/integrated_3d/menu-style-pt.png)

   *Figura 12. Menu Estilo.*

   ![Menu Exportar](../assets/integrated_3d/menu-export-pt.png)

   *Figura 13. Menu Exportar.*

   ![Prévia do TerraWorkbench com os arquivos importados](../assets/integrated_3d/preview-mixed-pt.png)

   *Figura 14. Prévia do TerraWorkbench com os arquivos importados.*

5. **Estilizar e empilhar superfícies.** Seleciona-se a linha do elemento e ajusta-se **Opacidade (%)**. Em **Estilo → Elemento selecionado…**, verificam-se os controles disponíveis de cor e material. Para empilhar superfícies, importa-se cada uma separadamente, seleciona-se sua linha e abre-se **Vista → Deslocamento Z da superfície…**. Um valor positivo eleva a cópia exibida. Ajusta-se a opacidade de cada superfície para distinguir as que se sobrepõem.

   ![Opacidade do elemento selecionado](../assets/integrated_3d/panel-opacity-pt.png)

   *Figura 15. Opacidade do elemento selecionado.*

   ![Diálogo de estilo do elemento](../assets/integrated_3d/element-style-pt.png)

   *Figura 16. Diálogo de estilo do elemento.*

   ![Deslocamento da superfície em metros](../assets/integrated_3d/surface-offset-pt.png)

   *Figura 17. Deslocamento da superfície em metros.*

   ![Prévia do TerraWorkbench com superfícies empilhadas](../assets/integrated_3d/preview-stacked-pt.png)

   *Figura 18. Prévia do TerraWorkbench com superfícies empilhadas.*

6. **Posicionar um mapa em um plano.** Abre-se **Adicionar → Colocar mapa em um plano…** e seleciona-se **De um arquivo…** ou uma camada do projeto. Para um plano horizontal, verifica-se a extensão e define-se a cota. Para um plano vertical, informam-se as duas extremidades XY do traço e as cotas inferior e superior. Um arquivo georreferenciado fornece a extensão inicial. Também é possível sobrepor o mapa a um MDE ou a uma superfície da cena. Os mapas RGB mantêm as cores amostradas e as grades escalares usam uma rampa numérica.

   ![Arquivo RGB posicionado em um plano horizontal](../assets/integrated_3d/map-file-pt.png)

   *Figura 19. Arquivo RGB posicionado em um plano horizontal.*

   ![Camada do projeto posicionada em um plano vertical](../assets/integrated_3d/map-layer-pt.png)

   *Figura 20. Camada do projeto posicionada em um plano vertical.*

   ![Prévia do TerraWorkbench com um mapa horizontal e outro vertical](../assets/integrated_3d/preview-planes-pt.png)

   *Figura 21. Prévia do TerraWorkbench com um mapa horizontal e outro vertical.*

7. **Elevar camadas 2D.** Abre-se **Estilo → Elevação da camada…** e escolhe-se uma camada do projeto. Para um raster, é possível definir uma cota fixa com deslocamento, deslocar as amostras de elevação de um MDE ou drapear um mapa sobre outro MDE com cobertura comum. No modo de deslocamento, o MDE se torna o terreno do projeto. Para um vetor 2D, escolhe-se **Absoluta**, **Relativa ao terreno** ou **Sobre o terreno**. Informa-se um campo ou expressão de Z quando as feições precisam de cotas individuais e verifica-se a camada 3D derivada no projeto. Os modos de terreno permitem selecionar um MDE do projeto.

   ![Cota fixa de um raster](../assets/integrated_3d/elevation-fixed-pt.png)

   *Figura 22. Cota fixa de um raster.*

   ![Deslocamento aplicado às amostras do MDE](../assets/integrated_3d/elevation-offset-pt.png)

   *Figura 23. Deslocamento aplicado às amostras do MDE.*

   ![Cota de um vetor obtida de um campo](../assets/integrated_3d/elevation-field-pt.png)

   *Figura 24. Cota de um vetor obtida de um campo.*

   ![Raster sobreposto a um MDE](../assets/integrated_3d/elevation-drape-pt.png)

   *Figura 25. Raster sobreposto a um MDE.*

   ![Prévia do TerraWorkbench das cópias raster elevadas](../assets/integrated_3d/preview-elevation-pt.png)

   *Figura 26. Prévia do TerraWorkbench das cópias raster elevadas.*

8. **Orientar, recortar e iluminar.** Em **Vista**, escolhe-se **Planta**, **Perfil N–S**, **Perfil L–O** ou **Oblíqua**. **Salvar ou substituir vista…** conserva o enquadramento com um nome. Em **Extensão da caixa de recorte…**, definem-se mínimos e máximos X, Y e Z do modelo antes do exagero vertical. A caixa pode ser combinada com planos de recorte de uma inversão. Em **Luz principal…**, ajustam-se o azimute horário a partir do norte, a altura angular e a intensidade. A luz sombreia o terreno, os tubos das sondagens e as imagens exportadas com relevo. Na janela 3D, os corpos do modelo conservam a cor exata da legenda.

   ![Planta na prévia do TerraWorkbench](../assets/integrated_3d/view-plan-pt.png)

   *Figura 27. Planta na prévia do TerraWorkbench.*

   ![Perfil N–S na prévia do TerraWorkbench](../assets/integrated_3d/view-ns-pt.png)

   *Figura 28. Perfil N–S na prévia do TerraWorkbench.*

   ![Perfil L–O na prévia do TerraWorkbench](../assets/integrated_3d/view-ew-pt.png)

   *Figura 29. Perfil L–O na prévia do TerraWorkbench.*

   ![Vista oblíqua na prévia do TerraWorkbench](../assets/integrated_3d/view-oblique-pt.png)

   *Figura 30. Vista oblíqua na prévia do TerraWorkbench.*

   ![Nome de um enquadramento salvo](../assets/integrated_3d/view-save-pt.png)

   *Figura 31. Nome de um enquadramento salvo.*

   ![Limites da caixa em coordenadas do modelo](../assets/integrated_3d/clip-box-pt.png)

   *Figura 32. Limites da caixa em coordenadas do modelo.*

   ![Prévia do TerraWorkbench com o limite oeste aplicado](../assets/integrated_3d/preview-clip-pt.png)

   *Figura 33. Prévia do TerraWorkbench com o limite oeste aplicado.*

   ![Configurações da luz principal](../assets/integrated_3d/main-light-pt.png)

   *Figura 34. Configurações da luz principal.*

9. **Criar faixas de falha e dimensionar pontos.** Carrega-se uma camada de linhas no QGIS. Em **Adicionar → Criar faixa de falha…**, escolhe-se o traço e informam-se o mergulho, a direção no sentido horário a partir do norte e a profundidade vertical. Para um traço 2D, informa-se também a cota inicial. Em seguida, seleciona-se um elemento de pontos e abre-se **Vista → Escalar pontos por atributo…**. Escolhem-se um campo numérico e dois tamanhos em metros. A cena distribui cinco classes entre esses tamanhos. Valores ausentes e campos constantes usam o menor tamanho.

   ![Seleção do traço da falha](../assets/integrated_3d/fault-source-pt.png)

   *Figura 35. Seleção do traço da falha.*

   ![Geometria da faixa de falha](../assets/integrated_3d/fault-geometry-pt.png)

   *Figura 36. Geometria da faixa de falha.*

   ![Atributo de tamanho](../assets/integrated_3d/point-attribute-pt.png)

   *Figura 37. Atributo de tamanho.*

   ![Tamanhos extremos dos pontos](../assets/integrated_3d/point-sizes-pt.png)

   *Figura 38. Tamanhos extremos dos pontos.*

   ![Prévia do TerraWorkbench de uma faixa e pontos escalonados](../assets/integrated_3d/preview-structures-pt.png)

   *Figura 39. Prévia do TerraWorkbench de uma faixa e pontos escalonados.*

   **Mostrar as sondagens como tubos.** Seleciona-se na árvore uma camada de sondagens com linhas e abre-se **Estilo → Elemento selecionado…**. Em **Raio do tubo (m)**, escreve-se o raio, e com zero recuperam-se as linhas. **Colorir tubos por** oferece os atributos numéricos da camada e **Rótulo do furo** escreve o nome junto à boca de cada sondagem na prévia e nas imagens. Os trechos sem dado ficam em cinza. O raio é medido na horizontal e a seção permanece circular ao exagerar a Z. As coordenadas e os valores salvos são preservados.

   ![Opções dos tubos de sondagens](../assets/integrated_3d/tube-options-pt.png)

   *Figura 40. Raio, atributo de cor e rótulo das sondagens.*

   **Mostrar vários limiares no modelo.** Seleciona-se na árvore o elemento do modelo e abre-se **Estilo → Elemento selecionado… → Limiares, cores e opacidade…**. Cada linha contém um limiar, sua cor e sua opacidade, até oito. Em **Caixas de células** e **Vóxeis** a linha abrange os valores do seu limiar até o próximo. Em **Isossuperfícies** corresponde a uma superfície. **Cor da escala** usa a cor da barra. Um limiar menor que o usado ao criar a cena reconstrói a geometria e conserva os estilos. Os valores do modelo são mantidos.

   ![Limiares com cor e opacidade próprias](../assets/integrated_3d/levels-options-pt.png)

   *Figura 41. Limiares com cor e opacidade próprias.*

10. **Abrir um resultado de inversão e traçar seções.** Abre-se um resultado salvo no **Visualizador de inversões**. Em **Ver em 3D**, escolhem-se a propriedade, a representação e os limiares e clica-se em **Adicionar à cena 3D integrada**. O modelo deve usar o SRC projetado da cena e referência vertical compatível. Seleciona-se a inversão e ativam-se seções por coordenada leste, norte ou elevação. Os controles deslizantes movem os planos. Pode-se manter o volume completo ou recortar um dos lados. Ao desenhar a cortina no mapa QGIS, marcam-se os vértices e finaliza-se com o botão direito. Pode-se abrir a prancha ou exportar a seção em CSV ou PNG.

   [Guia de inversão em profundidade](depth_inversion.md) · [Guia de transecto de inversão](inversion_transect.md) · [Capítulo do visualizador de inversões](../../manuals/pt/29_visualizador_inversoes.md) · [Inversão de campos potenciais](../../manuals/pt/15_inversao_potenciais.md) · [Inversão MVI conjunta](../../manuals/pt/16_mvi_conjunta.md)

   ![Controles das seções de volume e da cortina](../assets/integrated_3d/sections-pt.png)

   *Figura 42. Controles das seções de volume e da cortina.*

   ![Prévia do TerraWorkbench com as seções da inversão](../assets/integrated_3d/preview-sections-pt.png)

   *Figura 43. Prévia do TerraWorkbench com as seções da inversão.*

11. **Preparar sondagens.** Solta-se o conjunto de CSV de bocas, trajetórias e ensaios ou intervalos. Verificam-se as três abas, os campos obrigatórios e as referências para cota da boca e profundidade ao longo do furo. Após clicar em **Importar tudo**, o diálogo do OpenLog mostra o mapeamento e os links do complemento ou de seu importador ativo. **Sondagens e contexto**, em **Ver em 3D**, também mostra a disponibilidade do OpenLog e Geoscience e oferece acesso ao gerenciador de complementos. Geoscience permite calcular trajetórias. Com as camadas resultantes no projeto, adicionam-se as geometrias com Z ou um campo de cota absoluta para linhas e pontos 2D.

   ![Campos da boca do furo](../assets/integrated_3d/wizard-collar-pt.png)

   *Figura 44. Campos da boca do furo.*

   ![Campos da trajetória](../assets/integrated_3d/wizard-survey-pt.png)

   *Figura 45. Campos da trajetória.*

   ![Campos dos intervalos](../assets/integrated_3d/wizard-intervals-pt.png)

   *Figura 46. Campos dos intervalos.*

   ![Mapeamento e opção de instalação do OpenLog](../assets/integrated_3d/openlog-offer-pt.png)

   *Figura 47. Mapeamento e opção de instalação do OpenLog.*

   ![Disponibilidade do OpenLog e Geoscience](../assets/integrated_3d/drillhole-plugins-pt.png)

   *Figura 48. Disponibilidade do OpenLog e Geoscience.*

12. **Publicar, salvar e recuperar.** Clica-se em **Adicionar ao projeto 3D** para usar as camadas persistentes nas vistas nativas do QGIS. Se a vista usa um tema de mapa fixo, inclui-se nesse tema o grupo de camadas da cena 3D integrada. Em **Vista → Usar escala Z do projeto**, adota-se a escala personalizada de outra vista 3D. Arquivos importados com outra escala precisam ser importados novamente com o novo fator. Salvar o projeto preserva as configurações da cena. Mantêm-se juntos o projeto, seus GeoPackages e os arquivos de resultados. Após uma interrupção, pode-se aceitar a recuperação em modo seguro, que reduz o detalhamento e desativa a sobreposição no terreno e as nuvens de pontos. **Exportar → Copiar diagnóstico 3D** copia o registro para a área de transferência.

   ![Escala Z personalizada de uma vista QGIS](../assets/integrated_3d/project-scale-pt.png)

   *Figura 49. Escala Z personalizada de uma vista QGIS.*

   ![Confirmação após adicionar as camadas ao projeto](../assets/integrated_3d/project-published-pt.png)

   *Figura 50. Confirmação após adicionar as camadas ao projeto.*

   ![Aviso de recuperação de sessão interrompida](../assets/integrated_3d/safe-mode-pt.png)

   *Figura 51. Aviso de recuperação de sessão interrompida.*

   ![Painel restaurado em modo seguro](../assets/integrated_3d/safe-restored-pt.png)

   *Figura 52. Painel restaurado em modo seguro.*

   ![Confirmação da cópia do diagnóstico](../assets/integrated_3d/diagnostics-confirmation-pt.png)

   *Figura 53. Confirmação da cópia do diagnóstico.*

13. **Exportar imagem e animação.** Em **Exportar → Exportar imagem (PNG)…**, escrevem-se a largura e a altura em centímetros ou polegadas e a resolução em DPI. A janela calcula os pixels e a altura do menor texto em pontos, e avisa quando a leitura será difícil. **Tamanho de textos e linhas** os amplia ou reduz sem mudar o tamanho da imagem. O fundo pode ser o da cena, branco ou transparente. As caixas de seleção mostram ou ocultam o título, as legendas e a caixa com os eixos e a seta norte.

   A imagem é desenhada pelo motor 3D do QGIS na resolução pedida, com a câmera, os recortes, as opacidades e a luz da cena. **Relevo com a luz principal** dá volume aos corpos e modifica seu tom. Ao desmarcá-la, a cor coincide com a legenda. **Sombras projetadas** e **Oclusão ambiental** são opcionais. Em um computador sem OpenGL usa-se um desenho simplificado, que ordena as peças pela distância à câmera e pode falhar onde superfícies translúcidas se cruzam.

   ![Opções da imagem](../assets/integrated_3d/image-options-pt.png)

   *Figura 54. Tamanho, resolução e conteúdo da imagem.*

   ![Imagem exportada do modelo de Lightning Creek com sondagens sintéticas](../assets/integrated_3d/export-scene-pt.png)

   *Figura 55. Imagem exportada do modelo de amplitude MVI de Lightning Creek com cinco sondagens sintéticas.*

   **Comparar limiares ou modelos.** Em **Exportar → Exportar comparação (PNG)…** escolhem-se de dois a quatro limiares de um modelo ou de dois a quatro modelos visíveis com as mesmas unidades. Todas as vistas usam a câmera atual, os recortes e uma única escala de cores. Depois definem-se o tamanho e a resolução como em uma imagem simples. Para um modelo importado, os limiares devem estar dentro dos valores salvos na cena.

   ![Três limiares com a mesma câmera e escala de cores](../assets/integrated_3d/compare-scene-pt.png)

   *Figura 56. Três limiares do modelo de Lightning Creek com sondagens sintéticas.*

   **Gerar imagens a partir de um script.** As funções scene_image e comparison_image criam as mesmas figuras no console Python do QGIS, sem abrir a janela 3D. Recebem o NPZ de uma inversão e apenas leem os dados de entrada. A câmera, os limiares, o recorte e o tamanho ficam escritos no script, de modo que a figura pode ser repetida.

   ~~~python
   from pathlib import Path
   from qgis.core import QgsProject
   from TerraWorkbench.qgis_plugin.scene_script import comparison_image, scene_image

   pasta = Path(QgsProject.instance().homePath())
   modelo = pasta / "inversion_model.npz"
   camera = {"heading": 32, "pitch": 66, "distance": 4000}
   scene_image(pasta / "figura.png", modelo, property="amplitude", representation="blocks",
               thresholds=[{"threshold": 0.12, "color": "#2a9d8f", "opacity": 0.12},
                           {"threshold": 0.19, "color": "#d7263d"}],
               drillholes=pasta / "sondagens.gpkg", hole_radius=20, hole_label="hole_id",
               depth_threshold=0.19, camera=camera, size=(16, 10.5), dpi=300)
   comparison_image(pasta / "comparacao.png", modelo, property="amplitude", representation="blocks",
                    thresholds=[0.12, 0.15, 0.19], camera=camera)
   ~~~

   pitch é medido em graus a partir da vertical, com zero para a vista em planta. distance é expressa em metros. A ajuda Python de scene_image descreve todas as opções, entre elas clip_box, exaggeration, terrain e as da imagem. Os arquivos existentes são conservados, salvo com overwrite=True.

   Em **Exportar animação…**, seleciona-se uma órbita ou um percurso pelas vistas na ordem em que foram salvas. O percurso requer pelo menos duas vistas e usa até oito. Escolhe-se uma pasta de destino e o visor cria uma subpasta com os quadros PNG. Quando o FFmpeg é detectado, oferece-se também MP4 a 12 quadros por segundo.

   ![Seleção do percurso no exportador](../assets/integrated_3d/animation-dialog-pt.png)

   *Figura 57. Seleção do percurso no exportador.*

   ![Quadro PNG exportado pelo TerraWorkbench](../assets/integrated_3d/animation-frame-pt.png)

   *Figura 58. Quadro PNG exportado pelo TerraWorkbench.*

## Grades geofísicas e MDE da área

1. **Verificar a detecção.** Arrasta-se uma grade TMI, RTP, Bouguer, Ângulo Tilt ou um GeoTIFF de banda única. O assistente usa o nome da camada ou do arquivo e as unidades disponíveis para identificar dados de elevação. Confirma-se **Mapa colorido**. Se houver MDE, o assistente sugere **Drapear sobre o terreno**. Caso contrário, sugere **Cota fixa** e oferece **Obter MDE da área…**.

   ![Grade TMI detectada como mapa colorido](../assets/integrated_3d/grid-wizard-pt.png)

   *Figura 59. TMI sintética detectada como mapa no assistente do QGIS.*

2. **Ajustar as cores e o sombreamento.** Seleciona-se o MDE e escolhe-se **Linear**, **Percentis 2–98** ou **Equalização de histograma**. A equalização é a opção inicial para grades magnéticas. A rampa da camada é mantida quando disponível. Escolhe-se a elevação do terreno ou os valores da grade como fonte do sombreamento e ajustam-se o azimute, a altura da luz e a intensidade. O sombreamento da grade realça as variações dos seus valores. Ele também está disponível em cota fixa. A legenda mostra as unidades e o realce. As exportações PNG, HTML e GLB mantêm as cores e o sombreamento.

   ![Controles de equalização e sombreamento](../assets/integrated_3d/grid-shading-pt.png)

   *Figura 60. Equalização de histograma e luz a partir do noroeste configuradas no assistente.*

   ![Grade TMI drapeada com sombreamento](../assets/integrated_3d/grid-draped-pt.png)

   *Figura 61. Prévia do TerraWorkbench da TMI drapeada sobre o MDE sintético.*

   Para grades drapeadas com mais de 256 células (grades normais de levantamento), gera-se uma textura com o estiramento e o sombreamento selecionados. A textura conserva a resolução da grade até 2.048 pixels no maior lado. O ajuste da resolução da malha controla a geometria do terreno. A vista nativa recorta as áreas sem dados com uma máscara de até 256 pixels no maior lado. A prévia, o GLB e o HTML preservam a transparência do PNG. Mantém-se o PNG junto ao GeoPackage para reabrir a cena.

   ![Comparação entre cor por célula e textura raster](../assets/integrated_3d/drape-comparison-pt.png)

   *Figura 62. Prévias do TerraWorkbench da mesma grade de 1000 × 1000. Acima se observa a cor por célula e abaixo a textura sobre a malha. A vista 3D nativa é exibida ao vivo no QGIS.*

3. **Representar a altura de voo.** Seleciona-se o mapa na árvore e abre-se **Estilo → Elemento selecionado…**. Escolhe-se **Flutuar acima do terreno** e informa-se a altura em metros sobre o MDE, por exemplo 140 m. A separação acompanha o terreno. O mesmo posicionamento está disponível para mapas RGB.

   ![Grade a 140 m acima do terreno](../assets/integrated_3d/grid-floating-pt.png)

   *Figura 63. Prévia do TerraWorkbench da grade a 140 m acima do MDE.*

4. **Explorar o relevo 2.5D.** No mesmo diálogo, seleciona-se **Relevo 2.5D** e ajusta-se o exagero. Z representa os valores da grade escalados em torno da cota de referência. Para interpretar elevações físicas, usa-se o posicionamento drapeado, flutuante ou em cota fixa.

   ![Controle de exagero do relevo 2.5D](../assets/integrated_3d/grid-relief-dialog-pt.png)

   *Figura 64. Controle de exagero e aviso sobre o significado de Z.*

   ![Relevo 2.5D dos valores magnéticos](../assets/integrated_3d/grid-relief-pt.png)

   *Figura 65. Prévia do TerraWorkbench do relevo produzido com os valores TMI.*

5. **Obter o MDE da área.** Abre-se **Adicionar → Obter MDE da área…** e confere-se a extensão com margem. O assistente do mapa também oferece a ação. O QGIS baixa o recorte Copernicus GLO-30 via HTTPS, salva-o na pasta de trabalho ou no cache do perfil e adiciona-o à cena. É possível cancelar no diálogo de progresso. O modelo de superfície tem resolução aproximada de 30 m e alturas ortométricas referidas ao geoide EGM2008, próximo do nível médio do mar. As alturas elipsoidais de GPS requerem um referencial vertical compatível antes da comparação com o MDE. Confere-se o resultado e a atribuição. [Licença e atribuição Copernicus](../../legal/THIRD_PARTY_LICENSES.md#copernicus-dem-glo-30-public).

   ![Confirmação da extensão e atribuição do MDE](../assets/integrated_3d/dem-area-dialog-pt.png)

   *Figura 66. Extensão com margem e referencial vertical antes do download.*

   ![MDE Copernicus adicionado à cena](../assets/integrated_3d/dem-area-result-pt.png)

   *Figura 67. Prévia do TerraWorkbench do MDE Copernicus recortado para uma área inferior a 10 km².*

## Compartilhar a cena

1. **Preparar os elementos visíveis.** Marcam-se na árvore as camadas a compartilhar e conferem-se os recortes, as cotas e as cores. A exportação usa a geometria desenhada pela cena. O GLB e o HTML incorporam o PNG da textura e suas coordenadas.

   ![Prévia do TerraWorkbench antes do compartilhamento](../assets/integrated_3d/web-export-preview-pt.png)

   *Figura 68. Prévia do TerraWorkbench antes do compartilhamento. A cena nativa é exibida ao vivo no QGIS.*

2. **Salvar um visualizador web.** Seleciona-se **Exportar → Exportar cena web (HTML)…** e salva-se o arquivo. A tarefa mostra o progresso e pode ser cancelada pelo gerenciador de tarefas do QGIS. Quando o tamanho exige, a exportação faz uma amostragem dos triângulos, segmentos e pontos e exibe um aviso. O limite do arquivo é de 50 MB. O painel também informa se uma nuvem LAS/LAZ nativa foi omitida.

   ![Menu Exportar com as ações HTML e glTF](../assets/integrated_3d/web-export-menu-pt.png)

   *Figura 69. Ações HTML e glTF no menu Exportar.*

3. **Abrir o HTML.** Compartilha-se o arquivo único e abre-se localmente em um navegador com WebGL 2. Arrasta-se para girar e usa-se a roda para aproximar ou afastar. Arrasta-se com Shift ou com o botão direito para deslocar. As caixas controlam as camadas e suas legendas. Os eixos mostram coordenadas do SRC e a seta indica o norte da quadrícula. O controle de exagero vertical altera a escala visual das elevações.

   ![Visualizador local com o modelo 3D, eixos, norte e legendas](../assets/integrated_3d/web-export-browser-pt.png)

   *Figura 70. HTML autônomo aberto a partir do disco com exagero vertical de 1,5×.*

4. **Intercambiar o modelo.** Seleciona-se **Exportar → Exportar glTF (.glb)…** para abrir a geometria em um aplicativo compatível com glTF 2.0. Os metadados da cena em extras registram o SRC horizontal, as unidades em metros, a origem Este/Norte/elevação e o exagero. Cada camada registra a legenda disponível e seu pivô vertical. Os vértices locais antes da transformação do nó usam Este, cima e sul. Para recuperar a posição da cena em metros, somam-se X e Y do glTF às coordenadas Este e elevação da origem e subtrai-se Z da coordenada Norte da origem. A escala do nó preserva o exagero visível.

   ![Caixa de diálogo para salvar a cena glTF](../assets/integrated_3d/web-export-save-pt.png)

   *Figura 71. Seleção do arquivo glTF binário.*

5. **Salvar uma nuvem de pontos.** Exibem-se na árvore os pontos, as amostras, as estações de voo ou os modelos de interesse. Em **Exportar → Exportar pontos (LAS/LAZ)…** seleciona-se o destino. O cabeçalho LAS 1.4 registra o SRC da cena e os pontos conservam suas cotas originais. Cada modelo fornece um ponto por centro de célula ativa. O campo adicional Value armazena o valor e HasValue indica sua presença. SourceId identifica a camada no arquivo e SourceType indica pontos (1), estações de voo (2) ou células (3). O PDAL é necessário. Se ele não oferecer compressão LAZ, a exportação usa LAS.

   ![Comando de exportação de pontos da cena](../assets/integrated_3d/point-export-pt.png)

   *Figura 72. Comando LAS/LAZ no menu Exportar.*

## Interpretar a cena

1. **Identificar feições.** Em **Interpretar → Identificar**, seleciona-se uma feição visível na janela 3D do QGIS. Em **Interpretar → Abrir prévia…**, usa-se **Identificar** sobre a imagem. O painel permite copiar X, Y e Z no SRC da cena, com Z em metros e sem exagero. Exibe-se o valor com as unidades disponíveis. Para uma isosuperfície, consulta-se a célula ativa que contém o ponto, quando existe. Um intervalo de sondagem apresenta os campos originais, incluindo o identificador do furo e as profundidades inicial e final quando disponíveis. Usa-se Esc ou **Encerrar consulta** para sair da consulta na janela nativa.

   ![Identificação de uma estação de voo](../assets/integrated_3d/interpret-identify-pt.png)

   *Figura 73. Consulta do TMI na prévia do TerraWorkbench. A vista 3D nativa é exibida ao vivo no QGIS.*

2. **Medir distância e profundidade.** Em **Medir distância**, selecionam-se duas feições para obter a distância espacial, a distância horizontal e o desnível. O desnível é positivo quando o segundo ponto está mais alto. Em **Profundidade sob o terreno**, o painel indica a altura acima do terreno ou a profundidade abaixo dele. A medida exige cobertura do terreno. O terreno original permanece disponível para medição após o corte. Usa-se **Atualizar vista** para adotar a câmera atual na prévia. A escala gráfica da prévia e do PNG é calculada no centro da vista. No HTML, ela é atualizada com o zoom. Os dois formatos de exportação mostram as legendas das feições visíveis.

   ![Medição de distância 3D](../assets/integrated_3d/interpret-measure-pt.png)

   *Figura 74. Distância, projeção horizontal e desnível na prévia do TerraWorkbench. A vista 3D nativa é exibida ao vivo no QGIS.*

   ![Medição de profundidade sob o terreno](../assets/integrated_3d/interpret-depth-pt.png)

   *Figura 75. Diferença de cota em relação ao terreno na prévia do TerraWorkbench. A vista 3D nativa é exibida ao vivo no QGIS.*

3. **Medir a profundidade a um limiar.** Em **Interpretar → Profundidade a um limiar…** escolhem-se as sondagens, o modelo e o limiar e pressiona-se **Calcular**. Para cada sondagem, a tabela mostra o primeiro ponto abaixo da boca em que o traçado entra em uma célula que atinge o limiar. Indica a profundidade ao longo do furo, a profundidade vertical, a cota e a altura dessa célula. As sondagens sem contato aparecem como **Não atinge**. **Adicionar à cena** coloca um marcador rotulado em cada contato e um cinza no final das sondagens que não atingem o limiar. O contato fica em uma face de célula, portanto a profundidade não pode ser mais precisa que a altura da célula. O rótulo permanece quando o corpo oculta o marcador.

   ![Blocos por limiar e profundidade ao primeiro contato](../assets/integrated_3d/levels-scene-pt.png)

   *Figura 76. Amplitude MVI de Lightning Creek com três limiares e profundidade a 0.19 SI em cinco sondagens sintéticas.*

4. **Configurar o levantamento aéreo.** Em **Interpretar → Dados de voo e perfis…**, seleciona-se uma camada de pontos ou linhas do projeto. Escolhe-se uma cota absoluta pelo campo ou pela geometria Z, ou soma-se a altitude radar em metros ao MDE. Indica-se a referência vertical do campo absoluto ou do MDE externo. Com o terreno da cena e a altitude radar, herda-se a referência do terreno. O painel sinaliza a mistura de referências elipsoidais e ortométricas. Escolhe-se o campo de cor e podem-se exibir postes até o terreno onde há cobertura.

   ![Configuração de alturas e perfis de voo](../assets/integrated_3d/interpret-flight-settings-pt.png)

   *Figura 77. Altura do sensor, postes e perfil do TMI.*

5. **Desenhar perfis empilhados.** No mesmo diálogo, seleciona-se **Cortina vertical** ou **Curva deslocada**. Para pontos, selecionam-se o ID da linha de voo e a ordem das estações. Para linhas, usam-se a ordem dos vértices e o valor de cada feição. A linha de base segue a altura do sensor. O deslocamento vertical é o valor menos a referência, dividido pelas unidades do campo por metro. Ajustam-se o intervalo de amostragem e o máximo de perfis. **Adicionar à cena** inicia uma tarefa cancelável no gerenciador de tarefas do QGIS. O sensor, os postes, os perfis e a linha de base podem ser exibidos separadamente na árvore.

   ![Cortinas empilhadas do TMI e postes](../assets/integrated_3d/interpret-flight-profiles-pt.png)

   *Figura 78. Perfis de TMI e postes na prévia do TerraWorkbench. A vista 3D nativa é exibida ao vivo no QGIS.*

6. **Cortar o terreno.** Em **Interpretar → Corte do terreno…**, escolhe-se uma caixa exclusiva para o terreno ou um plano vertical norte–sul, leste–oeste ou por dois pontos XY. O plano mantém o lado esquerdo ao olhar do primeiro ponto em direção ao segundo. **Inverter corte do terreno** troca o lado preservado. **Restaurar terreno** retira o corte. Mantêm-se a geometria da inversão, as configurações da caixa geral e a opacidade das camadas.

   ![Corte do terreno para expor a inversão](../assets/integrated_3d/interpret-terrain-cut-pt.png)

   *Figura 79. Corte do terreno na prévia do TerraWorkbench. A vista 3D nativa é exibida ao vivo no QGIS.*

## MDE do levantamento e controle Copernicus

1. Em **Adicionar → MDE do levantamento e controle Copernicus…**, seleciona-se uma camada de pontos ou linhas ou um banco de levantamentos. Confirmam-se os campos em metros: GPS menos alcance radar ou laser, DTM do contratante ou cota de estação terrestre. Um atributo de linha se aplica a todos os seus vértices. Para alturas variáveis, usam-se pontos com identificador de linha e ordem.

2. Declara-se a referência vertical. Copernicus GLO-30 usa EGM2008. Ao selecionar **Elipsoide WGS 84**, o assistente verifica se o PROJ encontra a grade local. Com a grade disponível, o PROJ transforma EPSG:4979 para o SRC composto EPSG:4326 + EPSG:3855. Se estiver ausente, confirma-se o download cancelável de 80,6 MB no diretório de usuário do PROJ. Sem conexão, informa-se uma ondulação local conhecida N, com H = h − N. A conversão exige uma dessas duas fontes.

   ![Assistente com a grade EGM2008 local detectada](../assets/integrated_3d/grid-detected-pt.png)

   *Figura 80. Grade EGM2008 local detectada para alturas elipsoidais declaradas.*

   ![Confirmação de download da grade EGM2008](../assets/integrated_3d/grid-offer-pt.png)

   *Figura 81. Tamanho e destino antes do download.*

   Obtém-se o recorte com **Obter MDE da área…**. Ajustam-se tamanho da célula, máscara de distância e filtro local de picos. O IDW interpola as cotas válidas.

   ![Radar sintético e ondulação geoidal conhecida de 28 m.](../assets/integrated_3d/survey-dem-wizard-pt.png)

   *Figura 82. Radar sintético e ondulação geoidal conhecida de 28 m.*

3. O mapa representa MDE do levantamento menos Copernicus. O relatório salvo com os GeoTIFFs apresenta média, mediana, desvio padrão, P5, P95, cobertura e picos descartados. Um deslocamento quase constante exige verificar datum e calibração. Diferenças locais positivas em floresta podem refletir o dossel. Conferem-se vegetação e registros de voo. Água e encostas íngremes podem gerar ruído no radar. A combinação opcional exige ao menos 80% de cobertura, dez células comparáveis e ambos os percentis dentro da tolerância. O MDE derivado combina o levantamento perto das linhas com Copernicus entre elas.

   ![Mapa de diferenças no QGIS. Vermelho indica cotas maiores no MDE do levantamento.](../assets/integrated_3d/survey-dem-difference-pt.png)

   *Figura 83. Mapa de diferenças no QGIS. Vermelho indica cotas maiores no MDE do levantamento.*

   ![Relatório com estatísticas sintéticas, um pico descartado e sinal do dossel.](../assets/integrated_3d/survey-dem-report-pt.png)

   *Figura 84. Relatório com estatísticas sintéticas, um pico descartado e sinal do dossel.*

4. Em **Somente sensor: altura livre**, subtrai-se a superfície Copernicus da altura GPS convertida para EGM2008. O CSV contém clearance_m. Para um banco, publica-se um canal alinhado às linhas da tabela. A cor dos segmentos usa a menor altura livre nas extremidades. O relatório indica os mínimos e os trechos amostrados abaixo do limite. A altura livre refere-se à superfície Copernicus nas estações observadas e não substitui a verificação operacional de segurança de voo.

   ![Relatório de altura livre com um trecho abaixo de 50 m.](../assets/integrated_3d/survey-dem-clearance-pt.png)

   *Figura 85. Relatório de altura livre com um trecho abaixo de 50 m.*

## Formatos e limites de visualização

- O assistente também aceita volumes GOCAD Voxet, NetCDF 3D e NPZ de inversão. VTK requer um leitor compatível. Geosoft Voxel usa o ambiente GX da Seequent. Mantém-se o binário junto ao cabeçalho Voxet. Entre as malhas, aceitam-se TSurf e, com meshio, PLY e STL.
- Podem-se importar pontos e linhas vetoriais com Z, nuvens LAS/LAZ via PDAL e tabelas CSV/TXT de blocos com X, Y, Z, DX, DY, DZ e valor. O recorte de uma nuvem exige um provedor com filtros por coordenadas.
- A suscetibilidade em cgs é multiplicada por 4π para conversão em SI. Distinguem-se densidade absoluta e contraste de densidade.
- Os limites normais são 32 camadas e 60.000 triângulos por camada. **Vista → Limites avançados** permite duplicá-los. O modo seguro admite 12 camadas e 12.000 triângulos por camada. Quando o assistente avisa sobre um volume grande, pode-se aceitar a exibição com menos detalhe ou cancelar a importação.
- Os registros da sessão ficam na pasta terraworkbench/scene3d do perfil QGIS. Antes de abrir uma prévia do Qgis2threejs, fecham-se as vistas 3D do QGIS.

[Solução de problemas · As camadas 3D não aparecem](troubleshooting.md#as-camadas-3d-não-aparecem)
