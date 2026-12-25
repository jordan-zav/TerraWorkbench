# Perfis GRAV–MAG 2D com corpos editáveis

[English](../en/potential_forward.md) · [Español](../es/potential_forward.md)

## Escopo e hipóteses

Construa uma seção de corpos poligonais e compare respostas independentes de gravidade e magnetismo com observações do perfil. É modelagem direta, sem interpretação automática ou inversão. Os corpos têm contrastes uniformes de densidade e susceptibilidade e extensão infinita perpendicular à seção. Corpos sobrepostos somam seus contrastes. Não inclui remanência, desmagnetização, extensão lateral finita nem correção topográfica.

## Acesso e edição

No QGIS: Raster → TerraWorkbench → Modelo de perfil GRAV–MAG 2D. No Desktop: Levantamento → Modelo de perfil GRAV–MAG 2D. Ambos usam o mesmo editor público e o Core independente. O painel Perfis também oferece o botão GRAV–MAG 2D: seleciona-se uma linha e associam-se explicitamente canais, unidades e datum vertical. O perfil deve aproximar uma seção reta. A distância é acumulada; o azimute deve corresponder ao sentido positivo do perfil.

![Editor do modelo de perfil no QGIS com um corpo sintético](../images/potential-forward-qgis-pt.png)

A associação aceita unidades declaradas m, mGal e nT. A seleção é independente para elevação dos receptores, topografia opcional, anomalia de gravidade e anomalia magnética. Plano z=0 é uma escolha explícita. As observações magnéticas devem ser anomalias em relação a um fundo adequado; importar campo total bruto não remove o campo principal.

Na tabela superior, seleciona-se o corpo e editam-se densidade em kg/m³ e susceptibilidade SI. Os vértices x/z são editados na tabela inferior. Os botões adicionam ou removem linhas e corpos. A prévia atualiza após 250 ms. Cruzamentos, contatos não adjacentes, vértices repetidos, área zero, sobreposição de arestas adjacentes e receptores dentro ou sobre corpos são rejeitados. Uma edição inválida remove a prévia e desativa a exportação; é preciso corrigir as células para continuar. Polígonos côncavos e ambas as orientações são aceitos.

## Eixos, campo e unidades

- x segue o azimute do perfil, horário a partir do norte verdadeiro; z aponta para cima. Coordenadas cartesianas locais em metros com referência vertical comum explícita. Nenhuma transformação de CRS ou datum é inferida.
- Contraste de densidade em kg/m³. Gravidade positiva para baixo em mGal.
- D é declinação positiva para leste, em graus; I é inclinação positiva para baixo entre −90° e +90°. B₀ é a magnitude positiva do campo em nT.
- Magnetização induzida paralela ao campo: M = Δχ B₀ / μ₀. Para azimute A, a direção projetada na seção é f = [cos(I) cos(D−A), −sin(I)]. A componente ao longo da direção infinita não produz anomalia externa nesta hipótese.
- A saída magnética é a anomalia linear f·B em nT, positiva no sentido do campo principal. Não é a diferença exata de módulos vetoriais. Use contrastes e anomalias suficientemente pequenos; a desmagnetização é omitida.

O operador integra o núcleo dipolar de linha infinita Δχ B₀/(2π) × [2 rrᵀ/r⁴ − identidade/r²] na área do corpo e projeta com f em ambos os lados. A implementação avalia integrais exatas de logaritmo e ângulo nas arestas. Gravidade reutiliza polygon_gravity_2d. Quadratura adaptativa independente sobre a área e um cilindro infinito analítico verificam escalas, sinais e orientação. Isso valida respostas de corpos ideais, sem demonstrar unicidade geológica.

## Importação e repetição

O CSV exige x_m e z_up_m. Pode incluir observed_gravity_mgal e observed_magnetic_nt, finitos e alinhados. Não há interpolação de ausentes nem inferência de coordenadas. Receitas aceitam topography_xz_m como contexto visual. Elevações dos receptores entram em ambos os operadores; a topografia não aplica correção automática. Modele relevo com corpos quando apropriado.

Cada método possui eixo vertical e unidade próprios: previsto azul, observado âmbar e resíduo observado menos previsto rosa. A seção usa escala métrica igual; pontos âmbar são receptores e a linha verde é a topografia.

Exportar execução exige diretório novo. Grava recipe.json, bodies.json, curves.csv e provenance.json com hashes de parâmetros e fontes Core. Destinos existentes são recusados. Reabra recipe.json para repetir. Equivalente sem interface:

~~~python
import json
from terraworkbench_core.api import forward_profile, export_forward_profile
recipe = json.load(open("recipe.json", encoding="utf-8"))
result = forward_profile(recipe)
export_forward_profile(recipe, "nova-execucao")
~~~

Na CLI, o arquivo de parâmetros contém uma chave recipe cujo valor seja a receita completa:

~~~text
mkdir results
terraworkbench run parameters.json --operation potential.profile_forward --output results
~~~

## Roteiro: editar um corpo e repetir a execução

1. No editor, abre-se com **Abrir receita** o arquivo [walkthrough-profile.json](../assets/potential_structure/walkthrough-profile.json). O perfil sintético tem 101 receptores com elevações variáveis. As observações foram geradas com deslocamentos fixos de +0,05 mGal e −2 nT em relação às previsões iniciais. Os resíduos em rosa são pequenos e as curvas azul e âmbar se sobrepõem.

   ![Desktop antes de editar o corpo sintético](../images/potential-forward-desktop-pt.png)

2. Na tabela de corpos, altera-se Δρ de 500 para 1000 kg/m³ e Δχ de 0.02 para 0.04 SI. São mantidos os vértices, o campo magnético, as elevações dos receptores e as observações da receita. Após a atualização da prévia, cada previsão azul será o dobro do valor inicial em cada receptor. Os resíduos em rosa mudam. A escala vertical é recalculada entre as vistas. As curvas exportadas permitem comparar valores no mesmo x.

   ![Desktop após editar densidade e suscetibilidade no mesmo perfil](../assets/potential_structure/walkthrough-forward-edited-pt.png)

3. Em **Exportar execução**, informa-se e confirma-se um diretório novo. O recipe.json exportado é aberto com **Abrir receita** em outro editor. Os dois contrastes editados e as duas previsões devem ser recuperados com as mesmas observações. Em curves.csv, comparam-se as colunas observadas com as de outra exportação da receita inicial. A comparação também inclui as previsões antes e depois e verifica se o resíduo é a diferença entre o observado e o previsto.

## Validação e limites

A captura é sintética, com alturas variáveis dos receptores, topografia e deslocamentos observados conhecidos. A reprodução usa scripts/check_potential_forward_ui.py, argumento desktop ou qgis e diretório novo, com QT_QPA_PLATFORM=offscreen. Testes: tests/test_potential_forward.py e tests/test_2d_expansion.py. Limites: 128 corpos, 1024 vértices por corpo e dois milhões de interações receptor-aresta para magnetismo. A prévia é síncrona dentro desse orçamento. Não se afirma revisão manual do Desktop.

Esta feature não habilita gradiometria medida. O [inventário de evidências](../../validation/measured_gradiometry_inventory.md) identifica catálogos públicos, mas os metadados e amostras acessíveis não estabeleceram um contrato completo e reproduzível de componentes medidas durante esta tarefa. Derivadas de grades nunca são apresentadas como tensores medidos.

[Solução de problemas · A inversão ajusta pouco ou demais](troubleshooting.md#a-inversão-ajusta-pouco-ou-demais)
