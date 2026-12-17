# 31. Lineamentos com o motor MIRAGE instalado

[← README](README.md)

[English](../en/31_lineaments.md) · [Español](../es/31_lineamientos.md) · [Português](../pt/31_lineamentos.md)

## Finalidade e limites

O TerraWorkbench prepara uma grade métrica e chama a API pública do MIRAGE 1.4.1 instalado separadamente. O motor mantém seu próprio repositório. Nenhuma rota identifica a origem geológica de uma feição. As curvas detectadas podem refletir contrastes de aquisição, processamento, superfície ou subsolo; a interpretação exige evidências independentes.

## Instalação

Abra o administrador de dependências e selecione Dependência MIRAGE. Instala a versão fixa MIRAGE 1.4.1 do PyPI (mirage-geo==1.4.1), conforme requirements/lineaments.txt. A ausência ou incompatibilidade do motor gera um diagnóstico traduzido; as demais ferramentas do TerraWorkbench continuam disponíveis. Wavelets e inferência neural exigem os extras opcionais wavelets e nn do MIRAGE. Os modelos são externos, selecionados explicitamente e verificados por SHA-256. Importar o complemento ou abrir este painel não baixa arquivos.

O administrador também oferece Instalar ONNX Runtime opcional (CPU). Instala somente a biblioteca de inferência de requirements/lineaments-nn.txt, nunca pesos; selecione separadamente um manifesto externo de modelo verificado.

A opção geomática padrão agora é o perfil de validação sintética do motor MIRAGE instalado. Seu método, limiar e escalas físicas vêm da calibração congelada e constam na proveniência. Rede neural mantém um limiar inicial de 0,5; use o limiar validado do modelo externo selecionado. No Processing, deixar vazio o limiar opcional usa esse padrão da rota. São valores iniciais, não probabilidades geológicas calibradas; selecione limiares por validação para a grade e o modelo utilizados.

## Fluxo de trabalho

Abra Lineamentos MIRAGE pelo menu Raster. Selecione um raster completo com SRC projetado em metros e pixels quadrados orientados ao norte. Escolha uma preparação opcional: original, redução ao polo, Ângulo Tilt, THDR ou derivadas; essas operações pertencem ao núcleo do TerraWorkbench. Para RTP informe a inclinação e a declinação do campo conforme a convenção do levantamento; a remanência não é inferida. Escolha Geomática ou Rede neural e depois um método. Revise as escalas físicas recomendadas, o limiar de resposta e o comprimento mínimo da curva. As recomendações não escolhem uma interpretação geológica nem substituem a análise de sensibilidade.

## Prévia e execução

Prévia em uma janela calcula a janela central de até 192 por 192 células nativas. Preserva o tamanho da célula e atualiza a origem; não representa um resultado regional nem uma previsão de toda a grade reamostrada. As curvas aparecem em vermelho sobre a resposta normalizada. Extrair e carregar executa uma tarefa QGIS, grava um GeoPackage e um GeoTIFF de resposta novos e os carrega no QGIS. Cancelar é cooperativo; destinos existentes são recusados. O processamento completo é limitado a 16 milhões de células e não funciona fora da memória. O Processing expõe mirage_extract, mirage_worming, mirage_wavelets e mirage_anisotropy no provedor TerraWorkbench.

## Métodos e saídas

A rota geomática oferece cristas históricas do ângulo Tilt do MIRAGE, cristas do gradiente horizontal, worming em alturas de continuação escolhidas pelo usuário, wavelets gaussianas derivativas multiescala e anisotropia local pelo tensor de estrutura. A altura do worming não é uma profundidade inferida da fonte. A camada lineaments do GeoPackage contém route, method, length, azimuth, strength, scale e height, com valores nulos quando não aplicáveis. Worming adiciona a camada de pontos worms com altura e amplitude original do gradiente por vértice. A anisotropia produz duas bandas raster: azimute tangente e coerência; sua camada de linhas fica vazia por definição. A rota neural exige um manifesto ONNX externo e executa somente ONNX Runtime em CPU; suas curvas usam as mesmas funções de conexão e vetorização da rota geomática. A saída neural permanece experimental até contar com evidências do banco e de validação externa.

## Proveniência e evidências

O JSON de proveniência adjacente registra a versão do MIRAGE, o commit de construção, o indicador de fonte modificada, hashes do código numérico, preparação e parâmetros. Se a fonte estava modificada, revise os hashes em vez de considerar que o commit identifica sozinho a construção exata. O banco físico usa cenas sintéticas de prismas disjuntas, tolerância de posição em células, precisão, recall, erro médio de posição, erro de azimute, continuidade e tempo. As curvas de treinamento e validação ficam separadas das métricas do teste reservado. Pesos pré-treinados com fotografias não demonstram precisão geofísica. Uma comparação sintética não demonstra validade de campo.

## Implementação

O adaptador fino é terraworkbench_core/lineaments.py. Delega toda extração, recomendação e prévia ao MIRAGE. Os parâmetros Processing e a coordenação de tarefas pertencem ao hospedeiro. O ZIP do complemento TerraWorkbench não inclui código MIRAGE nem pesos. Fontes e licenças: https://github.com/jordan-zav/MIRAGE e https://github.com/xavysp/TEED .

![MIRAGE](../assets/pt/lineamientos.png)

## Perfis científicos e evidência ampliada

Selecione Perfil validado em sintéticos para usar a calibração instalada. Neste perfil, alturas e escalas wavelet derivam do tamanho de célula; os campos separados de escala correspondem aos métodos escolhidos explicitamente. Padrões anteriores de arrays restaura THDR com limiar 0,2. As cristas do ângulo Tilt históricas continuam disponíveis separadamente. Nenhuma opção de arrays declara paridade com arquivos v1.2: o próprio MIRAGE oferece o perfil intacto legacy-v120 pela API de arquivos, CLI e plugin QGIS.

Wavelets agora reflete o suporte completo do filtro antes de recortar e normalizar; a supressão de cristas também exige curvatura negativa. Isso evita bordas artificiais do preenchimento com zeros e flancos convexos sem alterar coordenadas de mapa. A comparação científica usa 3000 cenas físicas disjuntas e três sementes TEED, seleção apenas em validação e intervalos pareados com margem para erro de posição. O banco público mede cobertura de falhas publicadas a 250/500/1000 m, densidade de detecções sem falha próxima e concordância axial de azimute. São medidas de concordância cartográfica, não precisão geológica nem prova de que toda falha tenha borda magnética. As três regiões australianas compartilham compilação nacional e não representam provedores independentes.

## Contrato operacional 1.2.0

MIRAGE exige Python >=3.11. O plugin fixa mirage-geo==1.4.1 (import mirage); pip install mirage é outro nome. Exige NumPy >=1.26,<3, SciPy >=1.11,<2, scikit-image >=0.22,<0.27, Shapely >=2,<3 e PyProj >=3.6,<4. TerraWorkbench eleva SciPy para >=1.12. io/gui opcionais exigem Rasterio >=1.3,<2, GeoPandas >=0.14,<2 e Fiona >=1.9,<2; gui também Pillow >=10,<14. wavelets usa PyWavelets >=1.6,<2; nn usa ONNX Runtime >=1.18,<2, CPU neste plugin. Não se instalam pesos. A instalação em perfil limpo deve passar diagnóstico funcional após reinício, sem substituir binários incompatíveis do anfitrião.

A prévia trabalha numa janela de células nativas; a execução completa recusa mais de 16 milhões de células. Staging e journal complete/failed/cancelled governam a validade do conjunto. Após fechamento abrupto, a recuperação é explícita: preserva-se o journal, revisa-se seu estado e recupera-se antes de aceitar o conjunto. Transação multiarquivo não garante atomicidade do sistema de arquivos. Worms são geometrias XY com altura por nível, sem cadeias LineStringZ conectadas nem profundidade geológica inferida.
