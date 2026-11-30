# Gravimetria conectada no QGIS

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Baixe o [CSV sintético](../../../sample_data/synthetic/gravity_workflow.csv) e o [MDE](../../../sample_data/synthetic/gravity_dem.tif). Os exemplos CC0 usam 56 leituras simuladas, um SRC projetado local e uma base conhecida. As capturas usam QGIS 3.44.12. Se o levantamento já tiver gravidade absoluta corrigida, comece a redução na gravidade normal. Ao final há um exemplo público pequeno.

Abra **Raster → TerraWorkbench → Bancos de levantamento**, crie um projeto e escolha **Banco de dados → Importar → Texto, CSV, XYZ ou TSV**. Depois, abra **Ferramentas → Trabalho conectado do levantamento**. Marque a caixa de revisão e selecione **OK** em cada formulário. Em seguida, selecione **Executar cadeia revisada**. As capturas usam etapas nomeadas. Em um trabalho novo, escolha o resultado correspondente na lista de etapas anteriores, que pode mostrar IDs como step1. O trabalho registra versões imutáveis dos canais e adiciona as grades como camadas do QGIS.

## 1. Importar o CSV

![Importar o CSV](../images/gravity-pt-import.png)

| Campo | Valor |
| --- | --- |
| Formato delimitado; ponto decimal | Vírgula, cabeçalho 1, dados a partir da linha 2 |
| Geometria | x, y, line; EPSG:32631 |
| Unidades | gravity_mgal e tide_mgal em mGal; altitudes em m; time em s |

![Resultado · Importar o CSV](../images/gravity-pt-import-result.png)

**Tudo certo se** A tabela tem 56 linhas, com 54 amostras móveis e duas repetições de base.

**Se observar isto, confira** Se aparecer uma única coluna, confira a vírgula. Se o mapa estiver deslocado, confira X/Y e o SRC.

## 2. Corrigir leitura, deriva, maré e Eötvös

![Corrigir leitura, deriva, maré e Eötvös](../images/gravity-pt-record.png)

| Campo | Valor |
| --- | --- |
| Leitura e maré | gravity_mgal; tide_mgal |
| Tempo e máscara de base | time (s); base_repeat |
| Modelo de deriva e gravidade de base | Repetições em base fixa; 978020 mGal |
| Sinal Eötvös e geometria | Somar termo; x, y, line |

![Resultado · Corrigir leitura, deriva, maré e Eötvös](../images/gravity-pt-record-result.png)

**Tudo certo se** As duas leituras de base ficam em 978020 mGal. A deriva vai de 0,0 a 1,2 mGal, a maré de 0,10 a 0,16 mGal e Eötvös chega a 374,37 mGal.

**Se observar isto, confira** Se houver linhas vazias, confira a cobertura de base e a ordem temporal por linha. Use o sinal do equipamento. Forneça a maré como termo a subtrair e desative Eötvös em levantamentos estacionários.

## 3. Calcular a gravidade normal

![Calcular a gravidade normal](../images/gravity-pt-normal.png)

| Campo | Valor |
| --- | --- |
| X/Y do levantamento | x e y; EPSG:32631 |
| Referência | GRS80 à altitude elipsoidal zero |

![Resultado · Calcular a gravidade normal](../images/gravity-pt-normal-result.png)

**Tudo certo se** Há 56 valores próximos de 978033,97 mGal.

**Se observar isto, confira** Se faltarem valores ou houver grande diferença, confira o SRC e os eixos.

## 4. Calcular a anomalia ar livre

![Calcular a anomalia ar livre](../images/gravity-pt-faa.png)

| Campo | Valor |
| --- | --- |
| Gravidade absoluta e normal | Resultados do gravímetro corrigido e GRS80 |
| Altitude e datum | observation_height; nível médio do mar |
| Gradiente | 0,3086 mGal/m |

![Resultado · Calcular a anomalia ar livre](../images/gravity-pt-faa-result.png)

**Tudo certo se** A anomalia abrange 21,04–26,45 mGal. O termo de altitude abrange 37,34–55,24 mGal.

**Se observar isto, confira** Se a etapa rejeitar a gravidade absoluta, veja se a entrada é relativa. Vincule-a primeiro a uma base absoluta. Use a altitude do sensor no datum declarado.

## 5. Verificar uma densidade de teste

![Verificar uma densidade de teste](../images/gravity-pt-density.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height |
| Incerteza gravimétrica | 1 mGal |

![Resultado · Verificar uma densidade de teste](../images/gravity-pt-density-result.png)

**Tudo certo se** O trabalho mostra 2011,8 ± 304,1 kg/m³ e publica 56 resíduos. As reduções usam 2450 kg/m³, que é a densidade da placa sintética.

**Se observar isto, confira** Se a estimativa for instável, use uma faixa maior de altitudes e confira os desníveis entre linhas e a geologia correlacionada com o relevo. O ajuste Parasnis inclui intercepto e informa incerteza condicional.

![Resumo do trabalho](../images/gravity-pt-chain-result.png)

## 6. Calcular Bouguer simples

![Calcular Bouguer simples](../images/gravity-pt-simple.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height em m |
| Densidades da rocha e da água | 2450 e 1040 kg/m³ |
| Datum vertical | Nível médio do mar |

![Resultado · Calcular Bouguer simples](../images/gravity-pt-simple-result.png)

**Tudo certo se** O termo de placa abrange 12,33–16,85 mGal e a anomalia 6,56–11,05 mGal.

**Se observar isto, confira** Se o termo de placa for muito pequeno, confira a densidade em kg/m³. Use a altitude do terreno para a placa.

## 7. Calcular Bouguer completa terrestre com um MDE

![Calcular Bouguer completa terrestre com um MDE](../images/gravity-pt-complete.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height; observation_height; x e y |
| MDE e datum vertical | gravity_dem.tif, banda 1; nível médio do mar |
| Densidade da rocha/água | 2450 / 1040 kg/m³ |
| Tolerância de altitude e altura mínima | 10 m / 0,1 m |

![Resultado · Calcular Bouguer completa terrestre com um MDE](../images/gravity-pt-complete-result.png)

**Tudo certo se** O terreno contribui com 3,40–6,05 mGal, Bullard B com 0,16–0,21 mGal e Bouguer completa abrange 10,29–15,77 mGal.

**Se observar isto, confira** Se faltar cobertura, confira o MDE orientado ao norte, com o mesmo SRC em metros e datum vertical, sem NoData. Use até 10000 células e confira quanto terreno ao redor o raster representa.

## 8. Nivelar com controles revisados

![Nivelar com controles revisados](../images/gravity-pt-level.png)

| Campo | Valor |
| --- | --- |
| Observação | Resultado de Bouguer completa |
| Geometria e controles | x, y, line; control_mask |
| Sigma de atípicos e peso entre vizinhos | 4,5 e 0 |

![Resultado · Nivelar com controles revisados](../images/gravity-pt-level-result.png)

**Tudo certo se** Em nove cruzamentos, o RMS cai de cerca de 2,00 mGal para menos de 0,01 mGal. As 54 linhas móveis recebem correções relativas.

**Se observar isto, confira** Se o trabalho indicar falta de cruzamentos, confira a máscara de linhas de controle e as interseções reais. Leituras isoladas da base ficam sem nivelamento.

## 9. Interpolar a anomalia nivelada

![Interpolar a anomalia nivelada](../images/gravity-pt-grid.png)

| Campo | Valor |
| --- | --- |
| Observação e geometria | Resultado nivelado; x, y |
| Método | IDW, 8 vizinhos |
| Célula e raio | 25 m / 60 m |

![Resultado · Interpolar a anomalia nivelada](../images/gravity-pt-grid-result.png)

**Tudo certo se** A grade usa 54 observações em mGal, com pixels de 25 m e áreas vazias fora do suporte.

**Se observar isto, confira** Se quase tudo ficar vazio ou preenchido, compare as linhas válidas, a célula e o raio com o espaçamento das linhas.

## 10. Micronivelar faixas direcionais

![Micronivelar faixas direcionais](../images/gravity-pt-micro.png)

| Campo | Valor |
| --- | --- |
| Observação e suporte | Observações niveladas e grade IDW |
| Azimute da grade | 90° |
| Comprimentos de onda transversal / longitudinal | 75 m / 250 m |

![Resultado · Micronivelar faixas direcionais](../images/gravity-pt-micro-result.png)

**Tudo certo se** A componente removida tem magnitude inferior a 0,06 mGal nas linhas do levantamento.

**Se observar isto, confira** Se aparecerem anomalias coerentes na componente removida, confira o azimute e os comprimentos de onda. Revise a componente antes de usar esta etapa opcional em linhas aéreas ou marinhas.

## 11. Extrair o regional gaussiano

![Extrair o regional gaussiano](../images/gravity-pt-filter.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto / comprimento de onda de corte | Regional — Passa-baixas gaussiano / 200 m |

![Resultado · Extrair o regional gaussiano](../images/gravity-pt-filter-result.png)

**Tudo certo se** O regional amostrado nas linhas do levantamento abrange cerca de 11,44–13,72 mGal.

**Se observar isto, confira** Se a grade perder quase toda a variação espacial, compare o comprimento de onda com a extensão e a resolução.

## 12. Extrair o residual gravimétrico

![Extrair o residual gravimétrico](../images/gravity-pt-residual.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto e altura | Residual — Campo menos continuação ascendente / 50 m |

![Resultado · Extrair o residual gravimétrico](../images/gravity-pt-residual-result.png)

**Tudo certo se** O residual amostrado abrange cerca de −0,79 a 1,65 mGal.

**Se observar isto, confira** Se precisar reconstruir a entrada com duas saídas, use a grade de continuação à mesma altura. Este residual subtrai a continuação ascendente.

## 13. Continuar para cima

![Continuar para cima](../images/gravity-pt-continuation.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto e altura | UC — Continuação ascendente / 50 m |

![Resultado · Continuar para cima](../images/gravity-pt-continuation-result.png)

**Tudo certo se** O campo continuado amostrado abrange cerca de 12,04–13,22 mGal.

**Se observar isto, confira** Se o resultado quase não mudar, compare a altura com a célula de 25 m e o comprimento de onda da anomalia.

## 14. Calcular a primeira derivada vertical

![Calcular a primeira derivada vertical](../images/gravity-pt-derivative.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto | 1VD — Primeira derivada vertical |

![Resultado · Calcular a primeira derivada vertical](../images/gravity-pt-derivative-result.png)

**Tudo certo se** A derivada amostrada abrange cerca de −0,111 a 0,069 mGal/m, com a mesma geometria de grade.

**Se observar isto, confira** Se as bordas dominarem, revise o suporte, as lacunas e o ruído de onda curta antes de interpretar a derivada.

## Continuar na Pilha de filtros

Selecione a grade de anomalia publicada como entrada raster da **Pilha de filtros**. Escolha um filtro gravimétrico, confira seu comprimento de onda ou altura em metros e inspecione o resultado antes de salvar. Para obter regional, residual, continuação e derivada da mesma grade em uma receita, selecione explicitamente a mesma grade de apoio em cada produto.

## Exemplo público com gravidade absoluta

Use [Gravidade terrestre da África Austral v1](../../datasets/southern_africa_gravity.md). A fonte fornece longitude, latitude, altitude sobre o nível do mar e gravidade absoluta. Declare a interpretação das coordenadas de origem e reprojete para um SRC métrico adequado antes de interpolar. No recorte documentado de 620 linhas usa-se EPSG:32735, gravidade normal, ar livre, Bouguer simples e uma grade IDW de 5000 m. O CSV publicado não tem relógio do instrumento, maré e séries de base. Aplique as reduções apoiadas pelos metadados.
