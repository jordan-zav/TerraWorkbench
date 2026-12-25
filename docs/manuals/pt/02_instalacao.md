# 2. Instalação, dependências e ambiente

[English](../en/02_installation.md) · [Español](../es/02_instalacion.md) · [Português](../pt/02_instalacao.md)

A primeira instalação de dependências pode levar cerca de 10 minutos, conforme a conexão e os caches disponíveis.

## Escolher o ponto de entrada

O plugin QGIS e a distribuição independente do Core são distribuições separadas. A versão do plugin está em metadata.txt; a do pacote Python, em pyproject.toml. Os números não precisam coincidir. A compatibilidade declarada pelo QGIS não substitui verificar qual Python executa um motor opcional.

O Core declara Python 3.10 ou posterior e exige NumPy e SciPy. Os extras de inversão, métodos elétricos e EM são declarados para Python 3.11 ou posterior, com SimPEG 0.25, discretize 0.12 e choclo 0.3 nos intervalos definidos pelo projeto. Consultar o [contrato de instalação](../../../pyproject.toml) antes de fixar um ambiente.

## Instalação independente

Instale a partir do PyPI em um ambiente Python isolado. Em um clone do repositório, use python -m pip install .

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,coordinates,geomagnetism]"

Para inversão, usar o extra inversion com Python compatível. Os comandos explicam a instalação; não devem ser aplicados indiscriminadamente ao Python do QGIS para tentar reparar bibliotecas nativas.

| Necessidade | Dependência ou extra |
| --- | --- |
| Catálogo e canais Parquet | storage: PyArrow |
| Transformação horizontal | coordinates: PyProj |
| Campo principal IGRF | geomagnetism: ppigrf |
| Prismas e fontes equivalentes | prisms: Harmonica e ambiente compatível |
| Inversão de campos potenciais | inversion: SimPEG, discretize, choclo |
| API histórica de tabelas | tables: pandas |
| Perfis LAS de poço | borehole: lasio |
| Feições de imagem e wavelets | structure, archaeology conforme a operação |
| Raster e exportação geoespacial | GDAL ou rasterio, conforme o adaptador |

Declarar um extra não significa importar todos os motores ao iniciar. Motores opcionais são carregados quando utilizados. Registrar versões efetivamente instaladas, não apenas intervalos de requisitos.

## Instalação do plugin

Obter um ZIP validado por scripts/package_plugin.py e instalá-lo pelo mecanismo de instalação a partir de ZIP do QGIS. Conferir a presença do provedor TerraWorkbench em Processing e a versão em metadata.txt. Uma pasta copiada manualmente pode ocultar dependências ausentes ou uma instalação antiga ainda ativa.

Adaptadores de GRD, GeoTIFF, FileGDB e camadas precisam de um ambiente nativo compatível. O acesso opcional à GeoDatabase Geosoft usa uma ponte de leitura/exportação; ela não é o motor numérico do Core. GeoDatabase Geosoft e Esri FileGDB são formatos distintos.

### Primeira inicialização e dependências

1. Se faltarem pacotes necessários, o gerenciador de dependências é aberto quando o QGIS carrega o complemento. Conferir a lista, aceitar a instalação e aguardar o resultado.
2. Se faltar o SciPy, apenas o gerenciador de dependências fica disponível, também em **Raster → TerraWorkbench → Dependências…**. O complemento completo é iniciado na mesma sessão quando o SciPy é instalado. Reiniciar o QGIS após instalar os demais pacotes.
3. A instalação precisa do pip no Python do QGIS. O gerenciador avisa se ele estiver ausente antes de gravar no perfil. Nesse caso, usar uma distribuição do QGIS que inclua o pip.

### QGIS 3.44 e QGIS 4

O complemento aceita QGIS 3.44 a 4.99 e foi verificado no Windows com 3.44.12 e 4.4.1. Cada versão principal mantém seus próprios perfis; por isso, o complemento e suas dependências são instalados separadamente em cada uma. Na compilação OSGeo4W testada do QGIS 4.4.1, o pacote PyArrow 25.0.1 do PyPI falhou junto às bibliotecas Arrow 26.0.1 incluídas no QGIS. Os bancos de levantamentos funcionaram com o PyArrow 26.0.1 do PyPI e do OSGeo4W. O gerenciador de dependências solicita o PyArrow 26 somente quando o QGIS inclui o NumPy 2 ou posterior.

### Instalação a partir de uma cópia local no Windows

Execute <code>scripts/install_update_open_qgis.bat --check</code> para verificar a detecção do QGIS. Em seguida, execute <code>scripts/install_update_open_qgis.bat</code> para instalar ou atualizar o perfil ativo da versão do QGIS detectada (3 ou 4). Adicione <code>--no-launch</code> para evitar a abertura do QGIS. Defina <code>QGIS_ROOT</code> se a detecção selecionar outra instalação.

Para gerar um ZIP a partir do código-fonte, execute <code>python scripts/package_plugin.py</code> ou use a alternativa interativa do Windows <code>scripts/build_dist.bat</code>. O empacotador valida o código e salva o ZIP em dist com a versão de metadata.txt. O complemento completo foi testado no Windows. A [validação da inversão](../../validation/reports/inversion3d_extensions.md) registra os testes desse componente no Linux via CI.

## Avisos de atualização

1. Ao iniciar o QGIS, o TerraWorkbench consulta em segundo plano a versão estável mais recente publicada no GitHub. A consulta é realizada uma vez por sessão. Falhas de conexão são registradas no registro de mensagens do QGIS.
2. Quando há uma nova versão, o aviso exibe as duas versões e as notas de lançamento. **Atualizar** abre o Gerenciador de Complementos filtrado pelo TerraWorkbench quando o catálogo do QGIS associa a instalação a um repositório. **Ver versão no GitHub** abre a página de lançamento nos demais casos. A instalação é confirmada separadamente. **Lembrar mais tarde** permite que o aviso apareça em outra sessão e **Não avisar sobre esta versão** oculta o aviso até a publicação de outra versão.

   ![Aviso do TerraWorkbench com notas de uma versão simulada](../assets/pt/update-notice-pt.png)

   *Aviso do TerraWorkbench com uma versão simulada e um link para o GitHub.*

3. Para desativar a consulta na inicialização, abre-se **Configurações… → Geral** no painel de fluxo, desmarca-se **Verificar atualizações do TerraWorkbench ao iniciar** e salvam-se as alterações. **Ajuda → TerraWorkbench → Verificar atualizações** continua disponível e usa o resultado de uma consulta já realizada na sessão.

   ![Painel de fluxo do TerraWorkbench com um filtro selecionado](../assets/pt/workflow-highlight-pt.png)

   *Acesso às Configurações pelo painel de fluxo de trabalho.*

   ![Preferência de verificação de atualizações na aba Geral](../assets/pt/update-settings-pt.png)

   *Preferência de verificação automática na aba Geral.*

4. Ao abrir uma ferramenta de sondagem, o TerraWorkbench lê o catálogo que o QGIS já carregou. Se houver uma atualização do OpenLog ou do Geoscience, as versões instalada e disponível são exibidas. **Notas da versão** apresenta o histórico quando o catálogo o fornece, e **Atualizar** abre o Gerenciador filtrado pelo complemento correspondente.

   ![Notas de uma atualização simulada do OpenLog na importação de sondagens](../assets/pt/update-openlog-pt.png)

   *Notas de uma atualização simulada do OpenLog, abertas pela importação de sondagens.*

## Diagnóstico mínimo

Verificar o executável Python real, importar somente o módulo necessário, consultar a assinatura e executar um exemplo controlado pequeno. Em falhas nativas, preservar a mensagem original e o inventário de versões. Evitar instalações repetidas sem identificar qual interpretador recebeu os pacotes.

Em máquinas com recursos compartilhados, separar caches reutilizáveis de temporários por execução e evitar escritores simultâneos no mesmo workspace. A memória de uma matriz não representa o consumo total do processo.

Detalhes: [Core científico](../../guides/technical/scientific_core.md), [dependências](../../../requirements/base.txt) e [licenças de terceiros](../../legal/THIRD_PARTY_LICENSES.md).

## Desinstalação completa

Primeiro abra o gestor de dependências do TerraWorkbench e pressione **Remover dependências e preferências**. Confira a pasta exata do perfil ativo, o número de arquivos, o total de bytes e as chaves; depois confirme. Reinicie o QGIS conforme indicado; se o plugin continuar instalado, solicitará reinstalar as dependências. Para desinstalar completamente, remova o TerraWorkbench pelo **Gerenciar e Instalar Complementos** do QGIS após a limpeza.

Alternativa manual: feche o QGIS e remova somente <code>PERFIL_ATIVO/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, usando o perfil informado pelo QGIS, inclusive com raiz de perfis personalizada. Remova somente as chaves sob <code>TerraWorkbench/</code> da configuração QSettings desse perfil: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion e surveyWorkspace. Confira outras chaves do mesmo espaço. Preserve outros perfis, versões do Python e plugins. A ação automática recusa links e junções; nunca apaga ao executar unload ou desativar o plugin. DLLs carregadas podem impedir a remoção no Windows; pare de usar o plugin, reinicie o QGIS e use a alternativa manual se necessário.

## Contrato operacional

O gestor realiza diagnóstico funcional além da descoberta de nomes de pacotes. Instala somente dependências ausentes e recusa substituir binários do anfitrião. Após instalar reinicia-se QGIS e repete-se o diagnóstico; pip bem-sucedido não demonstra disponibilidade funcional. NumPy, SciPy, Qt e GDAL do QGIS devem permanecer compatíveis. A ausência de motor opcional permite usar outras ferramentas.


## Pacote instalado, API estável e linha de comando

A distribuição terraworkbench instala o import terraworkbench_core e as entradas equivalentes terraworkbench e python -m terraworkbench_core. Não instala QGIS, Qt nem plugin. Os comandos instalam a partir do PyPI; numa cópia do repositório usa-se python -m pip install . em ambiente isolado. Exige Python >=3.10, NumPy >=1.23,<3 e SciPy >=1.12,<2. SciPy 1.8 não é suportado. SimPEG e MIRAGE exigem Python >=3.11; em 3.10 os marcadores excluem motores, sem habilitar inversão.

[Extras por capacidade](25_api_fluxos.md)

---

[Índice](README.md) · [Anterior](01_inicio.md) · [Próximo](03_coordenadas.md)

## Referências de dependências

- [Requisitos do plugin](../../../requirements/README.md)
- [Aviso do QPIP integrado](../../../embedded_qpip/NOTICE.md)
