# Profundidade de fontes e inversão

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

No QGIS com Python 3.11 ou posterior, abra o gerenciador de dependências do TerraWorkbench, instale os pacotes base ausentes e escolha **Instalar inversão 3D opcional**. Reinicie o QGIS e verifique se SimPEG, discretize e choclo estão disponíveis antes de executar o trabalho conectado.

Partir de observações com suporte ou de uma grade em um SRC projetado em metros. Euler, SPI e Werner são estimadores alternativos; a inversão é outra rota de modelagem.

Para uma verificação com o raster incluído synthetic_magnetic_anomaly.tif, informar uma cota de observação de 0 m. Manter os limites de 0 e 5 000 m e os demais valores padrão. Cada método produz uma camada de pontos com profundidade em metros.

1. Abrir Profundidade de fontes por Euler em TerraWorkbench > Interpretação de profundidades na Caixa de ferramentas de processamento. Escolher Raster de entrada e definir Cota de observação (m), limites, janela e índice estrutural; conferir o SRC projetado em metros.

   ![1. Profundidade de fontes e inversão](../../manuals/assets/pt/release120-euler.png)

2. Para comparar um modelo local de fonte 2D, abrir Profundidade de fontes por SPI de perfis. Conferir Direção do perfil e Modelo de fonte SPI; comparar agrupamentos estáveis com Euler.

   ![2. Profundidade de fontes e inversão](../images/pt-depth-spi.png)

3. Com perfis ordenados, abrir Profundidade de fontes por Werner. Conferir Tamanho da janela (amostras), Passo da janela (amostras) e Direção do perfil. Conferir Resíduo relativo máximo e Número de condição máximo. Executar cada método e consultar as rejeições em Log.

   ![3. Profundidade de fontes e inversão](../images/pt-depth-werner.png)

4. Para obter um modelo 3D regularizado, abrir Ferramentas > Trabalho conectado do levantamento…. Selecionar Inverter e registrar modelo na lista de operações e clicar em Adicionar etapa…. Conferir Modelo, células, incerteza e máximo de células ativas antes de executar a cadeia revisada.

   ![4. Profundidade de fontes e inversão](../images/pt-step-inversion.png)

5. Carregar o resultado revisado em Visualizador de inversões e clicar em Ver em 3D. Em Representação, escolher Centros de voxels. Clicar novamente em Ver em 3D para abrir a cena. Ajustar Percentil do limiar nos controles da cena. Conferir unidades, limites de cor e posição da seção.

   ![5. Profundidade de fontes e inversão](../../manuals/assets/pt/inversion_3d.png)

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)
