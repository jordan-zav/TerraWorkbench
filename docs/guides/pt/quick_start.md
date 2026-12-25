# Importar um levantamento e visualizar linhas

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

## Baixe os dados e comece

Para acompanhar o exemplo de campo, abra [Thwaites 2019/20 no British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), acesse **Access Data → Get Data** e baixe **Thwaites_mag_final_2019.csv**. No QGIS, crie um projeto de levantamento no TerraWorkbench e abra o CSV em **Importar texto / Parquet**. O [capítulo de importação](../../manuals/pt/04_importacao.md) explica o relógio GPS e os valores nulos.

## Exemplo com linhas de voo

Partir de um CSV com coordenadas, unidades e SRC conhecidos. As capturas usam um levantamento BAS; devem ser usados os metadados da própria fonte.

1. Abrir Raster > TerraWorkbench > TerraWorkbench — Bancos de levantamentos… e escolher Novo projeto… ou Abrir projeto…. Conferir o caminho da pasta de trabalho.

   ![1. Importar um levantamento e visualizar linhas](../images/pt-workspace.png)

2. Clicar em Importar texto / Parquet… e selecionar o CSV de origem. Conferir Codificação, Separador, Linha de cabeçalho (0 = nenhuma) e SRC do levantamento (opcional) com os metadados.

   ![2. Importar um levantamento e visualizar linhas](../images/pt-import-format.png)

3. Abrir Canais e atribuir Tipo, Função e Unidade às colunas. Conferir X/Y, voo, data, tempo e altura; preservar como texto os zeros iniciais significativos.

   ![3. Importar um levantamento e visualizar linhas](../images/pt-import-roles.png)

4. Clicar em Atualizar prévia e abrir Prévia interpretada. Conferir valores e nulos antes de clicar em Importar com esta configuração.

   ![4. Importar um levantamento e visualizar linhas](../images/pt-import-preview.png)

5. Escolher Banco > Coordenadas e SRC…. Conferir X, Y e SRC de origem antes de OK; atribuir o SRC identifica as coordenadas sem transformá-las.

   ![5. Importar um levantamento e visualizar linhas](../images/pt-coordinates.png)

6. Abrir Linha > Escolher linha… e selecionar uma linha. Abrir Perfis e clicar em Desenhar perfil. Conferir lacunas e amostras válidas; salvar o projeto QGIS mantendo a pasta de trabalho disponível.

   ![6. Importar um levantamento e visualizar linhas](../images/pt-profile.png)

## Confirmar as unidades e o SRC do projeto

Abra **Canais** e use **Sugerir canais** se o CSV não tiver metadados de unidade. O importador sugere unidades somente para nomes reconhecidos e preserva as que você já definiu. Confira as sugestões com o registro da aquisição. Um nome genérico como **value** pode ficar sem unidade.

| Campo | Valor a conferir |
| --- | --- |
| Leste, norte e alturas | m em um levantamento métrico. Diferencie altura acima do terreno, elipsoidal e ortométrica. |
| Tempo decorrido numérico | s se o equipamento exportar segundos. Verifique a origem e se a contagem reinicia diariamente. |
| Campo magnético e gravidade | nT e mGal, respectivamente, quando confirmados pela fonte. |
| Contagens e concentrações gama | cps para taxas de contagem, % para K e ppm para eTh e eU após a calibração. |
| SRC do levantamento e do projeto QGIS | Atribua o SRC real da fonte, com datum, fuso e hemisfério. Defina explicitamente no QGIS um SRC projetado métrico adequado. O exemplo sintético usa EPSG:32631. |

![Importador de texto com sugestões de unidade e SRC projetado da fonte](../images/quickstart-130-pt-units.png)

Confira os valores nulos e a posição de algumas observações conhecidas. Alterar o SRC do projeto muda a visualização do mapa. Atribuir o SRC da fonte preserva os valores das coordenadas. Transforme as coordenadas quando precisar reprojetar os valores.

## Mapear voos e estações terrestres

Em um voo, atribua o canal real de **Linha** e preserve a ordem de tempo ou fiducial. Confira as linhas de voo e de controle com o plano de aquisição. Quando não há canal de linha ou os cabeçalhos de estação ou circuito indicam aquisição terrestre, o mapa mostra pontos e, quando há área, a envoltória convexa. Os circuitos terrestres agrupam leituras para controle de qualidade sem desenhar zigue-zagues entre estações.

Abra **Propriedades do levantamento** e confira o número de observações de estação. Compare os identificadores distintos de estação e circuito da tabela com o registro de campo. As repetições podem aumentar o número de linhas da tabela sem aumentar o número de estações. A envoltória abrange lacunas entre pontos. Inspecione as observações antes de delimitar o suporte da grade.

![Propriedades do levantamento ao lado dos pontos e da envoltória convexa](../images/quickstart-130-pt-stations.png)

## Anexar outro dia ou bloco

Selecione o banco de destino e escolha **Banco > Anexar à base atual…**. Confira nomes, tipos e unidades com o esquema atual, inclusive X/Y e linha ou circuito. Converta tempos, coordenadas ou unidades na origem se forem diferentes. A anexação valida o esquema e publica a nova contagem de linhas junto com as novas versões dos canais. Canais ausentes recebem nulos tipados apenas quando você autoriza explicitamente. Confira a contagem e a junção entre dias antes de gerar produtos das novas versões.

![Anexar à base atual no menu Banco](../images/quickstart-130-pt-append.png)

## Comparar canais intercalados no painel acoplável

Abra **Perfis**, escolha uma linha e selecione dois canais. Neste exemplo o K é medido a 1 Hz e a altura a 10 Hz. As amostras válidas de K aparecem como pontos nas posições originais, e a série densa de altura forma um traçado contínuo. Ao mover o cursor sobre uma amostra de K, você pode localizar a linha de origem e consultar as leituras correspondentes. Preserve como nulas as linhas sem observação durante a importação.

| Escala A/B | Quando usar |
| --- | --- |
| **Eixo compartilhado** | Compare magnitudes absolutas de canais com unidades e faixas compatíveis. |
| **Eixo duplo A esq. / B dir.** | Compare sincronia e forma com escalas próprias, como K (%) e altura (m). Leia cada curva em seu próprio eixo. |
| **Centrado** | Compare desvios em relação ao centro de cada série. Consulte o canal original antes de informar magnitudes. |

![K e altura intercalados na comparação com eixo duplo](../images/quickstart-130-pt-profiles.png)

Continue com [bancos, linhas e canais](database_channels.md), [interpolação em grade](gridding.md) ou [fluxos sem QGIS](headless_python_cli.md).

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

[Solução de problemas · A importação mostra uma única coluna](troubleshooting.md#a-importação-mostra-uma-única-coluna)
