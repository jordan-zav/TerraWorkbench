# 14. Atributos estruturais e profundidade de fontes

[English](../en/14_structure_depth.md) · [Español](../es/14_estructura_profundidad.md) · [Português](../pt/14_estrutura_profundidade.md)

## Produtos matemáticos e interpretação

Gradientes, fase, textura e orientações ajudam a explorar contrastes. Uma borda calculada não é automaticamente falha, contato litológico ou corpo mineralizado. Registrar escala, filtro anterior e máscara distingue a interpretação do produto numérico que a motivou.

structural_attributes contém fase monogênica multiescala, textura local e entropia de orientações. Comprimentos de onda, largura de banda, limiar de ruído, intervalo de valores e origem dos bins afetam o resultado. A entropia axial reconhece que direções separadas por 180° podem representar o mesmo eixo. Textura de amostragem ou voo também pode gerar orientação dominante.

lineament_geometry converte esqueletos booleanos em caminhos. Máscara, espaçamento em metros e origem do primeiro pixel são explícitos. Ramificações, ciclos e extremidades não devem ser suavizados ou unidos sem registrar nova operação. Comprimentos dependem da representação de pixels e da conectividade.

## Euler

A equação de homogeneidade relaciona derivadas do campo, posição de fonte, fundo e índice estrutural. Uma forma habitual é:

    (x − x0) Tx + (y − y0) Ty + (z − z0) Tz = N (B − T)

Índice N, janela, derivadas, coordenadas e fundo precisam ser compatíveis. Uma nuvem de soluções pode refletir ruído, fontes misturadas ou mau condicionamento. euler_window, euler_grid e euler_profile não justificam aceitar tudo apenas porque o ajuste linear terminou.

## Werner e SPI

werner_profile e spi_profile dependem de hipóteses de fonte e geometria do perfil. Revisar modelo, janela, amostragem, altura e bordas. Profundidade obtida para contato difere em interpretação daquela de uma fonte cilíndrica. APIs de grade e perfil não compartilham automaticamente todas as hipóteses.

## Procedimento de interpretação

1. Definir a pergunta geológica e um modelo de fonte plausível.
2. Preparar campo com correções e unidades conhecidas.
3. Comparar escalas/janelas sem escolher apenas o resultado mais atraente.
4. Rejeitar suporte, intervalo ou condicionamento inadequados segundo critérios prévios.
5. Comparar dados independentes, terreno, cartografia e trajetórias.
6. Exportar catálogo de soluções e parâmetros, além da figura escolhida.

Ver [profundidade de fontes](../../reference/methods/source_depth.md), [atributos estruturais](../../reference/methods/structural_attributes.md) e suas referências específicas. Catálogos de profundidade são soluções de modelo, não observações diretas do embasamento.

## Implementação relacionada

[source_depth](../../../terraworkbench_core/source_depth.py), [structural_attributes](../../../terraworkbench_core/structural_attributes.py), [lineament_geometry](../../../terraworkbench_core/lineament_geometry.py)

## Unidades e referências comuns

| Grandeza | Unidade e referência |
| --- | --- |
| X/Y, célula, separação | m; CRS projetado declarado explicitamente |
| Z e altura | m; elevação absoluta positiva para cima, datum vertical declarado; AGL exige terreno compatível |
| Tempo | s; referência GPS/UTC/POSIX declarada e normalização explícita; sem offset presumido |
| Campo / gradiente magnético | nT / nT/m |
| Gravidade / contraste de densidade de inversão | mGal / g/cm3; campos nomeados kg/m3 mantêm kg/m3 |
| Suscetibilidade / MVI | suscetibilidade efetiva SI; campos explícitos _a_m em A/m não são intercambiáveis |
| Direção | Graus, salvo indicação explícita de radianos. O azimute de quadrícula é horário a partir do norte de quadrícula. A direção geográfica e o rumo da plataforma referem-se ao norte verdadeiro, com conversão explícita pela convergência meridiana. |
| Residual / lag | observado menos previsto; lag positivo toma input(t + lag); falta de suporte permanece null |

Cabeçalhos históricos são preservados; aliases e sidecars de colunas indicam unidades. CRS, offset temporal e datum vertical não são inferidos de magnitudes plausíveis. A profundidade do modelo refere-se ao topo da malha, não ao terreno variável.

![Formulário de profundidade por Euler com o raster magnético sintético, o índice estrutural e os controles da janela.](../assets/pt/release120-euler.png)

![Localização das soluções de Euler aceitas sobre a anomalia magnética sintética no QGIS.](../assets/pt/release120-euler-map.png)

---

[Índice](README.md) · [Anterior](13_radiometria.md) · [Próximo](15_inversao_potenciais.md)
