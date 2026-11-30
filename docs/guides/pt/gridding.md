# Criar uma grade de um canal

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

Partir de observações revisadas em um SRC projetado em metros. As etapas 2–4 comparam métodos alternativos; deve ser executado o adequado ao levantamento.

1. Selecionar um canal numérico e clicar em Gerar grade do canal selecionado…. Conferir o banco ativo e as unidades do canal antes de abrir o formulário.

   ![1. Criar uma grade de um canal](../images/pt-workspace.png)

2. Escolher Ponderação pela distância inversa (IDW) em Método de interpolação. Conferir SRC de saída projetado, Tamanho de célula (0 = automático), vizinhos, potência e um raio de busca finito.

   ![2. Criar uma grade de um canal](../images/pt-grid-idw.png)

3. Para testar curvatura mínima, selecionar Curvatura mínima (solver multinível). Configurar Tolerância (unidades do canal) e Máximo de iterações; conferir a convergência em Log após clicar em Executar.

   ![3. Criar uma grade de um canal](../images/pt-grid-curvature.png)

4. Com linhas aproximadamente paralelas, escolher Interpolação bidirecional de linhas de voo. Conferir Campo identificador de linha de voo e excluir controles antes de definir os limites de lacunas.

   ![4. Criar uma grade de um canal](../images/pt-grid-bidirectional.png)

5. Escolher um GeoTIFF de saída durável e clicar em Executar para o método selecionado. Conferir a nova camada em Camadas e compará-la com perfis, limites e áreas sem suporte.

   ![5. Criar uma grade de um canal](../images/grid-result-pt.png)

A imagem mostra magnetic_nt de synthetic_survey_points.csv em EPSG:32718. Foi aplicado IDW com célula de 100 m e raio de busca de 450 m.

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)
