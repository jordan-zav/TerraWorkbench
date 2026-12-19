# Magnetometria aérea andina em baixa latitude

[English](../en/altiplano_low_latitude.md) · [Español](../es/altiplano_low_latitude.md) · [Português](altiplano_low_latitude.md)

Do bloco NOAA NCEI G01285, 0530-004, a uma prancha no QGIS. O canal corrigido MAG_TOTCOR contém 132 682 observações de 12 e 15 de julho de 1991.

A linhagem deste roteiro é exportada no QGIS com **Exportar diagrama…**. A figura mostra as etapas do processamento.

![Linhagem do Altiplano de MAG_TOTCOR até a grade, RTE e derivadas](../images/pt-lineage-altiplano.svg)

## 1. Preparar e importar

Obtenha o ZIP na [ficha do levantamento](../../datasets/pt/noaa_bolivian_altiplano.md). Execute **python scripts/prepare_altiplano.py --archive bolivian_altiplano.zip --output 0530-004.csv**. Em **Bases de levantamentos → Importar texto / Parquet…**, atribua LON a Longitude, LAT a Latitude, LINEID a Linha e DATE a Data. Mantenha TIME em HHMMSS com fuso horário não declarado, ALT_BAROM / ALT_RADAR em m e ambos os campos magnéticos em nT.

![Configuração de importação no QGIS](../images/altiplano-pt-import.png)

Defina **PSAD56 geográficas (EPSG:4248)** para LON e LAT. Em **Propriedades do projeto → SRC**, defina WGS 84 / UTM 19S (EPSG:32719) e selecione **PSAD56 to WGS 84 (2) + UTM zone 19S**, sem substituição automática. A operação EPSG:1202 transforma primeiro para WGS 84 (EPSG:4326). O formulário de grade herda a operação do projeto. O ponto de verificação (−69,34°, −17,27°) resulta em E 463675,82 m, N 8090144,47 m. [Configuração do QGIS](https://docs.qgis.org/3.44/en/docs/user_manual/working_with_projections/working_with_projections.html)

A NOAA não declara o datum. Subtrair a altura de radar da altitude barométrica e comparar com GLO-30 reduz a dispersão robusta centrada de 44,4 m com WGS 84 direto para 30,2 m com PSAD56. O ajuste livre resulta em E −200 m e N −420 m. Por sentido de voo, N −480 e −300 m sugerem possível atraso do radar. O teste sustenta PSAD56 e deixa suas operações indistinguíveis. Usa-se EPSG:1202 pela área de uso na Bolívia e exatidão nominal de 19 m.

![Dispersão robusta e deslocamentos do ajuste com radar e GLO-30](../images/altiplano-pt-datum.png)

Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. [Copernicus DEM GLO-30](https://doi.org/10.5270/ESA-c5d3d65)

## 2. Verificar nivelamento, rumo e defasagem

O FMT descreve um residual com IGRF removido. MAG_TOTCOR − MAG_TOTOBS coincide com −F do IGRF-14 mais 24 828,25 nT, com RMS de 0,48 nT. Em 298 cruzamentos o RMS passa de 0,32 nT no canal observado a 0,20 nT no corrigido. Conserve o canal fornecido sem novas correções. [Perfil de verificação](../images/altiplano-channel.png)

| Verificação nas linhas de produção | Resultado |
| --- | --- |
| Salto entre linhas | Desvio padrão de 0,49 nT das medianas por linha, em relação à interpolação entre as vizinhas |
| Viés por sentido | Medianas de +0,02 nT tanto para 30° quanto para 210° |
| Deslocamento longitudinal por sentido | −12,5 ± 14,3 m para 30° e +12,5 ± 19,7 m para 210°, 31 trios alternados por sentido |

O passo longitudinal mediano de 24,5 m limita a resolução do diagnóstico.

## 3. Gerar a grade no QGIS e validar

Em **Criar grade do canal** de MAG_TOTCOR, selecione **Interpolação bidirecional de linhas de voo** com **Spline cúbica natural**. As 86 linhas de produção têm azimute de grade de 30° e dois espaçamentos centrais, 504 e 998 m.

| Parâmetro | Valor |
| --- | --- |
| SRC e extensão, E mín., E máx., N mín., N máx. | EPSG:32719 · 431000, 495250, 8066250, 8114250 m |
| Célula e subdivisões de trabalho | 125 m e 4, equivalentes a 31,25 m na interpolação interna |
| Azimute e tendência na geração da grade | 30°, remoção e reposição de tendência desativadas |
| Mascaramento e lacunas máximas | 1100 m até o dado, 100 m ao longo e 2300 m entre linhas |
| Excluir linhas de controle | 7010,7020,7030,7040,7050,7060,7070,7080 |

![Parâmetros da grade cúbica natural](../images/altiplano-pt-grid.png)

NoData preserva lacunas sem suporte. A célula de 125 m não define a resolução transversal. A tabela compara RMS em nT no suporte comum, com divisão em 700 m. O PCHIP usa azimute estimado e uma subdivisão.

| Interpolador | Controles 500 m | Controles 1000 m | Sintético 500 m | Sintético 1000 m |
| --- | ---: | ---: | ---: | ---: |
| Curvatura mínima, tensão 0 | 1,33 | 5,68 | 0,30 | 6,53 |
| PCHIP | 1,22 | 6,02 | 0,55 | 8,20 |
| Cúbica natural | 1,06 | 4,94 | 0,19 | 5,42 |

## 4. O que o espaçamento entre linhas permite

| Zona | Mediana do radar | Espaçamento/altura mediano | ≤ 1 | > 2 | Energia da derivada abaixo de 2 × espaçamento |
| --- | ---: | ---: | ---: | ---: | ---: |
| 500 m · leste | 1178 m | 0,43 | 99 % | 0,04 % | 9,8 % |
| 1000 m · oeste | 1006 m | 1,00 | 50 % | 3,6 % | 29,9 % |

O TXT original fornece 132 682 alturas válidas. ALT_RADAR está vazio no MAG88T. Usa-se a maior lacuna vizinha por linha. No corredor magnético a mediana é 760 m e 87 % das amostras ocidentais superam 1. A energia longitudinal é relativa aos comprimentos de onda menores que 8 km. A extrapolação transversal supõe espectros semelhantes.

[Reid (1980, tabela 2)](https://doi.org/10.1190/1.1441102) propõe espaçamentos de até 2 vezes a altura sobre as fontes para campo total e 1 para gradientes. O radar mede altura sobre o terreno e serve de aproximação para fontes rasas. Prevalece o teste mais restritivo.

![Razão espaçamento/altura nas linhas de voo e corredor magnético delimitado](../images/altiplano-pt-spacing.png)

Na zona de 500 m, um setor do corredor sobre terreno alto (aprox. E 459–464 km, N 8078–8084 km) também supera 1 e coincide com as contas restantes. Ali, as derivadas, a TGA e o Ângulo Tilt exigem a mesma cautela que a oeste.

Ao retirar linhas alternadas da zona de 500 m, a cúbica e o PCHIP ficam praticamente empatados. Em 85 706 amostras comuns, os RMS do campo para cúbica, PCHIP e curvatura mínima são 4,66, 4,67 e 4,70 nT (cerca de 12 % do sinal). Os erros do gradiente longitudinal são 46,9 %, 45,9 % e 47,5 %.

Ao repetir o teste na zona de 1000 m, o erro RMS da primeira derivada diante da grade completa cai de 50–51 % no nível de voo para 23–24 % com continuação ascendente de 500 m e 12–13 % com 1000 m. As continuações preservam 43 % e 25 % do RMS original da derivada. Exigiu-se erro de até 20 % nas duas partições e a preservação de pelo menos metade do RMS original. Nenhuma altura testada atende aos dois critérios. A zona oeste omite as derivadas e mostra campo e RTE sem continuação. No leste, também se mostram a primeira derivada vertical, a Amplitude do gradiente total (TGA) e o Ângulo Tilt mascarado.

## 5. De onde vêm as contas

Quando o espaçamento é grande em relação à largura de uma feição oblíqua, as linhas a cruzam em pontos isolados. A interpolação desses pontos produz contas. A curvatura mínima as acentua e a cúbica as reduz. O empate no teste limita a melhora atribuível ao interpolador. O sintético sem erros de nivelamento reproduz as contas. O micronivelamento e os filtros direcionais não recuperam os detalhes entre linhas.

![Primeira derivada do sintético acima e dados reais iluminados a 120° abaixo, com divergências em laranja](../images/altiplano-pt-origin.png)

A 30° distinguem-se os corredores de anomalias. A 120° destacam-se os máximos encadeados no centro-sul (E 455–464 km, N 8079–8087 km). Em laranja, 3045 células diferem da curvatura mínima mais que o RMS de controle da cúbica em sua zona (1,06 ou 4,94 nT). Elas ficam fora da interpretação de detalhe.

![Curvatura mínima e cúbica com iluminação a 30° e 120°](../images/altiplano-pt-qc.png)

## 6. Calcular e revisar os mapas

No **Fluxo de trabalho TerraWorkbench**, crie ramos a partir de MAG_TOTCOR. Use tendência plana (1), preenchimento refletido de 75 %, transição de 100 % e restauração desativada para **RTE** e **primeira derivada vertical**. Na RTE, use campo manual, I −7,96°, D geográfica −2,10° e magnetização induzida. Para a derivada, selecione ordem 1 e sinal positivo para cima. Entre margens de 50 % e 75 %, a mudança P95 no interior é 8,94 nT na RTE. A RTP com ganho 8 muda 54,72 nT e fica fora da interpretação.

Em MAG_TOTCOR, abra **Amplitude do gradiente total, TGA** e **Ângulo Tilt** em ramos independentes. Nos dois produtos selecione **Extensão por vizinho com transição**, tendência plana (1), extensão de 75% por lado e transição de 6000 m. Defina 4500 m de exclusão de borda para reproduzir o interior dos mapas. O QGIS preserva as células NoData e registra a cobertura. Para o Ângulo Tilt, use diferenças centrais em X/Y, vertical positiva para baixo e Butterworth 0. Neste bloco, as derivadas FFT duplicam a textura de colunas a oeste (2,9° contra 1,4°).

![Ângulo Tilt com extensão por vizinho, diferenças centrais e exclusão de borda](../images/altiplano-pt-tilt-rte-settings.png)

Para reproduzir a figura, mantenha somente a zona de linhas de voo a 500 m na TGA, no Ângulo Tilt e na primeira derivada vertical. Rasterize o polígono da zona na grade MAG_TOTCOR e aplique a máscara na calculadora raster. Para a primeira derivada vertical, use também a cobertura válida da TGA para reproduzir a exclusão de borda. Na revisão de outro levantamento, registre a zona e a cobertura utilizadas.

Mascara-se o Ângulo Tilt onde TGA ≤ 0,00157 nT/m (RMS dos cruzamentos de 0,196 nT dividido por 125 m). A escala de ruído carece de significado probabilístico. Persiste textura fina onde o gradiente é fraco.

![Campo e RTE nas duas zonas. Primeira derivada vertical, TGA e Ângulo Tilt na zona de 500 m](../images/altiplano-pt-filters.png)

No dipolo induzido a 1 km, o ângulo sobre a fonte é −74,4° no residual e −90,0° na RTE. Nos dados reais, o sinal e o cruzamento por zero exigem corroboração. [Perfil do dipolo](../images/altiplano-pt-dipole.png)

## 7. Exportar a prancha

Em **Exportar prancha geofísica**, selecione residual-interior.tif, banda 1 e o título **Altiplano 0530-004 · Campo residual**. O arquivo contém MAG_TOTCOR sem o plano e sem a borda de 4500 m. Obtém-se com **python scripts/capture_altiplano.py --prepare-grid MAG_TOTCOR.tif --rte-grid rte.tif --survey-csv 0530-004.csv --work trabalho --output fft** no Python do QGIS. A prancha usa UTM 19S, norte de grade e nT.

![Formulário de exportação no QGIS](../images/altiplano-pt-export.png)

![Prancha final do campo residual com norte de grade e escala](../images/altiplano-pt-sheet.png)

[Métricas](../images/altiplano-metrics.json) · [Procedência](../images/altiplano-provenance.json)
