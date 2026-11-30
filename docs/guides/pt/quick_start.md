# Importar um levantamento e visualizar linhas

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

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

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)
