# 8. Filtros espaciais, máscaras e mosaicos

[English](../en/08_spatial_filters.md) · [Español](../es/08_filtros_espaciales.md) · [Português](../pt/08_filtros_espaciais.md)

## Busca na pilha de filtros

Abra o seletor e digite um nome, alias, abreviação, grupo ou domínio. A busca ignora maiúsculas e acentos e aceita palavras no idioma ativo e em inglês. ASIG encontra o filtro TGA / AS para grades magnéticas e gravimétricas. A caixa de ferramentas do Processing do QGIS também indexa esses termos. [Aliases de filtros em EN, ES e PT](../../guides/pt/tool_reference.md#aliases-de-busca-de-filtros).

Os produtos da pilha leem a unidade da banda selecionada. Em grades projetadas em metros, os produtos de campo mantêm nT ou mGal, as primeiras derivadas usam nT/m ou mGal/m e 2VD usa nT/m² ou mGal/m². Tilt, TDX e theta saem em graus. Sem uma unidade do campo, o arquivo indica unidade de entrada (input unit), com o denominador de comprimento da derivada quando aplicável.

## Nomes das camadas

Ao escolher um arquivo de saída, a camada usa o nome do arquivo sem a extensão. Uma grade temporária mostra o canal, o tamanho de célula e a unidade, por exemplo **Grade MAG 25 m**. Os seletores do projeto refletem as camadas adicionadas, removidas e renomeadas.

A pilha usa o nome vigente ao aplicar o filtro, por exemplo **MAG_final > TDR**. Ao encadear resultados que ainda têm nomes automáticos, a pilha mantém o nome base e mostra todos os operadores em ordem, por exemplo **MAG_final > RTP > 1VD > TDR**. Ao renomear um resultado, o novo nome passa a ser a base. A camada e a receita guardam todos os operadores e seus parâmetros.

## Espaço e frequência

Um filtro espacial opera em vizinhanças; um filtro FFT aplica transferência espectral. Alguns filtros lineares possuem representações relacionadas em ambos os domínios, mas a mediana é não linear e não tem uma transferência Fourier única. A mediana circular 2D difere da mediana de um canal 1D.

smooth_nine_point oferece a suavização binomial do TerraWorkbench. A API opcional smooth_least_squares_9x9 foi removida na versão 1.1.0 e sempre lança NotImplementedError; migre explicitamente para smooth_nine_point ou circular_median. São filtros diferentes, sem equivalência numérica declarada. circular_median usa suporte circular e tamanho conforme a API ou formulário. automatic_gain_control altera contraste local: a imagem realçada não preserva necessariamente a amplitude original para estimar propriedades físicas.

O seletor agrupa a convolução binomial de nove pontos e a mediana circular em Suavização espacial. O AGC usa uma janela quadrada de RMS local em Estatística local e ganho. A interpolação sinc de Lanczos opera no domínio espacial. A remoção de picos radiométricos permanece em espectrometria de raios gama e usa uma janela de mediana e MAD.

## Procedimento recomendado

1. Revisar resolução, orientação e máscara.
2. Escolher raio/janela coerente com amostragem e objetivo.
3. Salvar nova saída e receita, sem substituir a entrada.
4. Calcular diferenças entrada–saída e comparar estatísticas em suporte comum.
5. Examinar bordas e anomalias estreitas mesmo que a imagem pareça mais limpa.

O tratamento de vizinhos ausentes pertence a cada operação. Não preencher NoData com zero antes da mediana sem documentar. Ao comparar produtos, evitar que máscaras diferentes mudem silenciosamente quais observações entram no RMS.

## Filtragem direcional e wavelets

grid_tools fornece filtros direcionais, mosaicos e filtragem wavelet direcional. Registrar azimute, escalas, família wavelet, extensão de bordas e ganhos. Filtrar textura de voo não identifica ruído automaticamente: a geologia pode ter a mesma orientação.

O mosaico deve resolver explicitamente sobreposição, precedência, lattice, SRC e ausências. Não combinar amplitudes incompatíveis como observações equivalentes. Uma emenda suave pode ocultar diferença de datum.

## Revisão da saída

Medir intervalo, média, dispersão, fração finita e amplitude retirada. Comparar perfis cruzando feições em várias orientações. Se o filtro altera unidades ou normaliza amplitudes, informar nos canais e legendas. Separar imagens de exploração do sinal usado em modelagem.

Para parâmetros exatos, consultar a [referência de API](../../reference/api/pt.md), o [catálogo do provedor](../../reference/catalogues/pt/qgis.md) e os [cuidados do manual prático](../../handbook/pt/handbook.md).

## Implementação relacionada

[basic_processing](../../../terraworkbench_core/basic_processing.py), [grid_tools](../../../terraworkbench_core/grid_tools.py)

![Formulário de suavização binomial de nove pontos com uma passagem sobre a anomalia magnética sintética.](../assets/pt/release120-spatial.png)

![Anomalia magnética sintética suavizada no mapa do QGIS.](../assets/shared/release120-spatial-map.png)

---

[Índice](README.md) · [Anterior](07_nivelamento_interpolacao.md) · [Próximo](09_fft_espectros.md)
