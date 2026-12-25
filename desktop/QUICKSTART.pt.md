# Início rápido do Desktop

[English](QUICKSTART.md) · [Español](QUICKSTART.es.md) · [Português](QUICKSTART.pt.md) · [Instalação](INSTALL.pt.md) · [Desktop](README.md)

Use a aplicação Qt6 independente, sem QGIS. Este percurso curto usa apenas os dados sintéticos CC0 incluídos; verifica o comportamento da interface, não a exatidão geológica. Aguarde alguns segundos para a importação e a renderização em segundo plano.

## 1. Instalar o par local compatível e iniciar

Use Python 3.10 ou posterior e os wheels Core e Desktop construídos juntos a partir deste checkout. Coloque o par verificado em local-dist dentro da pasta de trabalho. Use o par local compilado a partir deste checkout para a validação. São compilações locais de desenvolvimento, não uma nova publicação.

~~~powershell
python -m venv desktop-env
.\desktop-env\Scripts\Activate.ps1
python -m pip install "./local-dist/terraworkbench-1.7.0-py3-none-any.whl" "./local-dist/terraworkbench_desktop-1.7.0-py3-none-any.whl[io]"
python -m pip check
terraworkbench-desktop --check
terraworkbench-desktop --lang pt --theme dark
~~~

Este percurso precisa do extra io. pip pode precisar de acesso às dependências; para trabalhar sem conexão reutilize um ambiente Desktop existente ou forneça um repositório local completo de wheels de dependências com --no-index --find-links. Os dois wheels da aplicação não contêm Qt nem todas as dependências. Em POSIX ative com source desktop-env/bin/activate. Consulte a [instalação](INSTALL.pt.md) para construir o par e adicionar motores opcionais.

## 2. Carregar os exemplos CC0

Escolha **Ajuda e Dados CC0 → Carregar dados de exemplo incluídos** (também na barra de ferramentas). Não fica em Arquivo. Cria ou reabre o espaço gravável CC0-synthetic no diretório local de dados da aplicação, importa cinco levantamentos CSV e abre seis rasters. O caminho aparece abaixo da árvore; depois use **Arquivo → Abrir espaço…** para reabrir essa pasta. Os dados originais permanecem intactos. Ao repetir a carga, o aplicativo reutiliza os levantamentos de mesmo nome.

![Menu real de exemplos em português](images/quickstart/pt-examples-menu.png)

O levantamento selecionado synthetic_survey_points tem 2304 linhas. Suas coordenadas e rasters usam EPSG:32718, WGS 84 / UTM zona 18S. Outros levantamentos CC0 declaram seu próprio CRS, incluindo EPSG:32631; não os combine supondo um datum ou zona comum. O rodapé do mapa pode indicar Datum não declarado: verifique o CRS completo no [manifesto CC0](../sample_data/synthetic/manifest.json).

Para uma importação independente, escolha primeiro **Arquivo → Novo espaço…** em uma pasta vazia gravável e depois **Levantamento → Importar observações…**. Confira separador, cabeçalho, papéis dos canais e CRS completo antes de aceitar. A importação não fica em Arquivo. Este percurso não precisa de importação adicional.

## 3. Ler o mapa e as camadas

Use **Vista → Camadas / Espaço de trabalho / Perfis** se faltar um painel; arraste seus divisores para ler nomes e linhas. Em Camadas, deixe marcados synthetic_magnetic_anomaly e synthetic_survey_points e desmarque os demais rasters. Selecione synthetic_magnetic_anomaly para inspecionar a rampa viridis, o estiramento P2–P98 e a opacidade. As caixas controlam a visibilidade; arrastar entradas muda a ordem de desenho. Clique com o botão direito no mapa e escolha **Ajustar extensão** para enquadrar os dados visíveis.

A carga incluída já envia synthetic_survey_points ao mapa e aos perfis. Para restaurá-lo, selecione esse levantamento na aba **Levantamentos** e use suas ações de contexto **Enviar ao Mapa** e **Ver em Perfis**. Selecione magnetic_nt em **Canal A** e deixe **Comparar A/B** desmarcado.

![Raster magnético sintético, camadas e perfil](images/quickstart/pt-map-layers.png)

Menus, controles, cabeçalhos e mensagens da GUI seguem --lang en/es/pt. Use Idioma para mudar ao vivo: o levantamento, canais, eixos e linha vinculada da tabela permanecem selecionados. Arquivos, identificadores de canais, unidades e dados científicos são preservados. Os diálogos padrão do Qt usam as traduções do Qt instalado quando disponíveis; diálogos nativos do sistema e diagnósticos dos motores podem seguir seu próprio idioma.

## 4. Vincular uma amostra entre tabela, perfil e mapa

Abra a aba **Tabela** do espaço de trabalho e selecione a célula magnetic_nt da linha visível **25** de synthetic_survey_points. O mapa centraliza e marca a amostra; o perfil muda para a linha **L002** e mostra um cursor amarelo. Sua leitura é **Linha 25 | A -9.454802**. As coordenadas da tabela são **452450, 8649750**. É a linha fonte 24 contando a partir de zero; na GUI use o número visível. O identificador do canal indica nT, embora a leitura do perfil importado não mostre sufixo de unidade.

Clique com o botão direito no mapa e escolha novamente **Ajustar extensão** para mostrar toda a anomalia mantendo a marca. Selecionar um ponto no mapa ou percorrer o perfil também atualiza o cursor vinculado; um clique no mapa ou uma seleção no perfil atualiza a linha da tabela.

![Linha 25 vinculada na tabela, mapa e perfil](images/quickstart/pt-linked-selection.png)

## 5. Exportar o mapa visível

Clique com o botão direito dentro do mapa e escolha **Exportar vista PNG**. No diálogo selecione um destino gravável como magnetic-map.png e confirme. Exporta o mapa visível, a legenda e a marca selecionada com o dobro das dimensões do canvas. Abra o PNG salvo e confira a anomalia sintética e a legenda. É uma imagem da vista, sem contrato de georreferenciamento GeoTIFF, e exclui os painéis de tabela e perfil. Oculte camadas desnecessárias e ajuste a extensão antes de exportar.

![Ação real de exportação do mapa em português](images/quickstart/pt-export-menu.png)

## 6. Abrir o editor de grafos

Em **Levantamento → Grafo de processos Core…**, abre-se o editor de receitas do Core. O editor permite carregar um exemplo, conectar saídas de uma operação às entradas de outra, validar o grafo e salvar a receita JSON. Para executar a receita, indica-se a pasta de saída e, quando necessário, o arquivo NPZ de entrada. Os resultados de uma etapa concluída podem ser consultados no editor.

A ação **Grafo de fluxo…** do mesmo menu mostra a linhagem registrada do banco selecionado. O seletor de canais restringe a consulta a um canal e conserva as operações e os produtos relacionados. O [manual de API e fluxos](../docs/manuals/pt/25_api_fluxos.md#grafos-de-fluxos-e-linhagem-da-área-de-trabalho) detalha os dois tipos de grafo e os comandos da CLI.

As figuras foram capturadas de widgets Qt reais com QT_QPA_PLATFORM=offscreen e o código-fonte revisado deste checkout e as dependências Desktop existentes. A captura confirmou a linha fonte vinculada e gravou/reabriu o PNG pelo manipulador de menu existente. Não certifica interação manual, renderização GPU nem interpretação científica.
