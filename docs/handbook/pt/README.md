# Base de conhecimento do TerraWorkbench

[English](../en/README.md) · [Español](../es/README.md) · [Português](README.md)

Base de conhecimento técnico para construir um ambiente aberto e reprodutível de
magnetometria, gravimetria, radiometria gama, processamento espectral, controle de
levantamentos, modelagem direta e inversão no QGIS e no núcleo Python.

A base distingue quatro aspectos:

1. **Fundamentação científica** com fórmulas, convenções, hipóteses e limitações.
2. **Cobertura atual** com os recursos que o TerraWorkbench implementa e testa.
3. **Referências de software** com código aberto para estudo e comparação.
4. **Lacunas** com recursos candidatos que exigem projeto, validação e testes.

<a id="navegación"></a>

## Navegação

O [manual completo em português](../../manuals/pt/README.md) apresenta desde o início os
contratos, procedimentos e limites do código disponível, com exemplos sintéticos
executáveis, imagens e referência de API gerada a partir do código-fonte.
O manual tem [edições em inglês, espanhol e português](../../manuals/README.md), com
31 capítulos em cada idioma e um leitor na interface gráfica. Essas edições
complementam as fichas resumidas do manual prático, que têm fonte e exportador próprios.

A [validação da recuperação de voxels](../../validation/reports/voxel_recovery_validation.md)
distingue ajuste aos dados, precisão numérica e recuperação de corpos. Documenta
limites por célula, hipóteses espaciais e testes com geometrias reservadas. O ajuste
aos dados pode ser compatível com mais de uma configuração geológica.

A leitura pode começar pelo manual prático trilíngue, com 15 capítulos e 34 fichas
técnicas equivalentes, equações compartilhadas e links para fontes primárias. A
interface gráfica inclui busca e seletor de capítulos. O manual abrange importação
de GRD, canais, SRC, perfis, interpolação, filtros, magnetometria, gravimetria,
radiometria, interpretação de fontes, inversão, métodos elétricos e
eletromagnéticos, georradar, sísmica e perfis de poço em formato LAS.

- [Manual prático em português](handbook.md)
- [Manual práctico en español](../es/handbook.md)
- [Practical handbook in English](../en/handbook.md)

A [fonte da aba Fundamentos](../../../ui/knowledge_content.py) também alimenta as
três edições portáteis por meio de [export_handbook.py](../../../scripts/export_handbook.py).
Consulte o [mapa de cobertura](../roadmap_cobertura.md) para conhecer o alcance dos
casos públicos de gravimetria e radiometria. Os guias de [Carson Sink](../../guides/pt/carson_sink_gravity.md)
e de [Hydraulic e Tellus A9](../../guides/pt/hydraulic_radiometry.md) mostram os
procedimentos com dados de campo. Os índices de [cadernos Python](../../../notebooks/README.pt.md)
e de [exemplos de API](../../../examples/manual/api/README.pt.md) reúnem os
procedimentos executáveis sem QGIS e oferecem navegação em três idiomas.

Os documentos históricos abaixo são preservados na íntegra. Seu nível de
detalhe varia entre idiomas. O manual prático é a referência comum sincronizada.
A referência técnica original das APIs é identificada como material em inglês e
pode ser aberta quando necessário. Identificadores, nomes de canais, chaves JSON
e mensagens originais de bibliotecas mantêm a grafia de origem.

| Documento | Finalidade |
| --- | --- |
| [Referencia de campos potenciales — Español](../es/potential_fields_reference.md) | Referência científica sobre MAG, GRAV, FFT, preparação e inversão 3D |
| [Potential-field reference — English](../en/potential_fields_reference.md) | Referência em inglês sobre os mesmos domínios científicos do TerraWorkbench |
| [Referência de campos potenciais — Português](potential_fields_reference.md) | Referência científica em português sobre os mesmos domínios do TerraWorkbench |
| [Repositórios de referência](../repositorios_referencia.md) | Projetos abertos classificados por função, licença e forma segura de uso |
| [Mapa de cobertura e lacunas](../roadmap_cobertura.md) | Recursos disponíveis, lacunas e ordem de ampliação |
| [Registro histórico de software](../sources.json) | Inventário histórico cujas datas registram consultas anteriores sobre licenças |
| [Fontes do manual](../handbook_sources.json) | Relações entre fichas e fontes geradas a partir do conteúdo da interface |
| [Auditoria de sobreposições](../../validation/reports/processing_overlap_audit.md) | Interfaces compartilhadas, diferenças entre métodos e limites da revisão |
| [Validação numérica e capacidade](../../validation/reports/numerical_capacity_validation.md) | Comparações independentes, bancos de oito milhões de linhas e recuperação após interrupções |
| [Validação de inversões](../../validation/reports/inversion_validation.md) | Casos sintéticos, predição independente, convenções de gravidade e limites de recuperação |
| [Comparação pública de referência para inversões](../../validation/reports/public_inversion_benchmark.md) | Conjunto de dados externo versionado, reprodução de referência e diferenças entre motores |
| [Comparação de processamento com dados públicos](../../validation/reports/public_processing_benchmark.md) | Gravimetria, magnetometria, terreno, interpolação, radiometria e espectros, com fontes, hashes, erros e limites |
| [Convergência e resolução](../../validation/reports/inversion_convergence_resolution.md) | Solucionador interno, sensibilidade a parâmetros e ambiguidade de geometrias profundas |
| [Validação de outros métodos de inversão](../../validation/reports/inversion_methods_validation.md) | MVI, controles direcionais e ajustes elétricos, FDEM e SP com geometria fixa |
| [IP dispersiva e MVI com restrições](../../reference/methods/dispersive_ip_mvi.md) | Cole-Cole espectral e temporal, pulsos, janelas, inversão espacial linearizada e controles vetoriais da MVI |
| [IP com histórico de corrente](../../reference/methods/ip_current_history.md) | Pulsos com sinal, memória de polarização, normalização primária e ajuste temporal por zonas |
| [Modelagem e inversão de IP empilhada](../../reference/methods/ip_stacking.md) | Seleção de intervalos sem corrente, pesos e convenções explícitas de empilhamento |

<a id="regla-de-evidencia"></a>

## Critérios de evidência

Os estados de evidência são registrados separadamente para implementar no núcleo,
testar com dados sintéticos, comparar com referência independente, integrar ao
QGIS e validar em campo. Uma API implementada pode ter apenas testes sintéticos.
A presença de um formulário na interface documenta apenas a existência do controle.

Para considerar uma ferramenta validada para um uso específico, exija:

- fórmula e convenção de sinais documentadas;
- unidades, SRC, direção vertical e azimute definidos;
- parâmetros físicos separados dos parâmetros numéricos;
- teste sintético com resposta esperada;
- comparação com pelo menos uma implementação ou publicação independente;
- teste no QGIS com saída que possa ser reaberta;
- avisos sobre instabilidade, bordas, NoData e não unicidade;
- dependência e licença declaradas, quando aplicável.

Um recurso planejado ainda depende de validação. A equivalência numérica precisa
de comprovação quantitativa.

Cada ficha apresenta suas fontes de contexto. A verificação das equações locais
exige evidências específicas. A cota adaptativa, as propriedades de camada finita
e os atributos estruturais requerem testes e derivações próprios. As fontes do
capítulo servem de leitura geral.

<a id="convenciones-mínimas-compartidas"></a>

## Convenções mínimas compartilhadas

Cada entrada futura deve declarar:

- **domínio** espacial, FFT, misto, correção física ou inversão;
- **entrada** em pontos, linhas, raster regular, MDE, topografia ou modelo 3D;
- **saída e unidades**, como nT, nT/m, mGal, kg/m³ ou SI;
- **eixos** leste, norte e vertical positiva para cima ou para baixo;
- **azimute**, com origem e sentido da rotação;
- **altura** geométrica ou elipsoidal, ortométrica ou sobre o terreno;
- **campo magnético**, com data, IGRF, inclinação, declinação e remanência;
- **estabilidade**, com preenchimento, remoção de tendência, extensão da grade, atenuação nas bordas, ganho e tratamento de bordas;
- **incerteza**, com sensibilidade a ruído, discretização, regularização e modelo inicial.

<a id="flujo-para-incorporar-una-referencia"></a>

## Fluxo para incorporar uma referência

1. Registre a URL canônica, a licença e a data em sources.json.
2. Leia a documentação, os testes e a publicação antes de avaliar o reaproveitamento do código.
3. Anote diferenças de eixos, unidades, transformada e normalização da FFT.
4. Projete um caso sintético pequeno e reprodutível.
5. Implemente por meio de um algoritmo QGIS com parâmetros explícitos.
6. Compare resultados e tolerâncias e guarde a evidência de validação.
7. Atualize a matriz de cobertura e o manual para o usuário.

<a id="procedencia"></a>

## Procedência

A [ampliação da inversão 3D](../../validation/reports/inversion3d_extensions.md) documenta
armazenamento e operadores de sensibilidade, artefatos conjuntos, unidades de MVI
e diagnósticos lineares escaláveis com limites científicos explícitos.

A [ampliação 2D](../../validation/reports/2d_extensions.md) documenta os contratos de
reconstrução calibrada de radônio, gravidade por polígonos e geoestatística,
com convenções, incerteza, referências e validação reprodutível.

A referência científica inicial veio de materiais de trabalho do projeto. Os
arquivos desta pasta são cópias versionadas e devem evoluir com o código.
Verifique afirmações sobre software externo nos repositórios ou na documentação
oficial e trate os textos anexos exclusivamente como material de referência.
