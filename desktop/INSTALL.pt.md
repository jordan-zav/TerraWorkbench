# Instalação do Desktop

[English](INSTALL.md) · [Español](INSTALL.es.md) · [Português](INSTALL.pt.md) · [Índice Desktop](README.md)

Esta compilação local requer Python >=3.10 e funciona sem QGIS.
Use Python >=3.11 para inversão e lineamentos opcionais.
Instale os dois wheels 1.7.0 compilados a partir da mesma revisão.
Por enquanto, use os arquivos locais da compilação ou da entrega de testes.

Na raiz do repositório:

~~~sh
python -m pip install build
python -m build --wheel --outdir local-dist .
python -m build --outdir local-dist desktop
python -m venv desktop-env
~~~

Ative desktop-env (PowerShell: .\desktop-env\Scripts\Activate.ps1; POSIX:
source desktop-env/bin/activate) e instale os wheels locais:

~~~sh
python -m pip install --find-links local-dist terraworkbench==1.7.0 "terraworkbench-desktop[io]==1.7.0"
python -m pip check
terraworkbench-desktop --check
tw-desktop --version
terraworkbench-desktop --lang pt --theme dark
~~~

A entrega supervisionada contém os dois wheels verificados. Passe explicitamente
o caminho do wheel Core ao pip se existir outra fonte da mesma versão. Use
--force-reinstall para substituir outra compilação local com o mesmo número.
Estes comandos não anunciam uma publicação no PyPI.

| Extra | Função |
| --- | --- |
| Base | Interface Qt, NumPy, SciPy, scikit-image e Core; motores opcionais podem estar ausentes |
| io | Rasterio, PyArrow, PyProj e Shapely para rasters e espaços de levantamentos |
| physics | Extras Core de armazenamento, tabelas, coordenadas, mapas, Harmonica, geomagnetismo, inversão, lineamentos e exportação |
| 3d | PyVista e PyVistaQt |
| all | io, physics e 3d; não solicita o extra GDAL nativo |

Adicione capacidades com o extra correspondente e o mesmo diretório de wheels,
por exemplo terraworkbench-desktop[all]==1.7.0. --check verifica a disponibilidade
dos módulos; não executa os motores científicos. Ambos os comandos e python -m
terraworkbench_desktop aceitam --help, --version, --check, --lang en/es/pt,
--theme dark/light, --workspace CAMINHO e --raster CAMINHO.

Ajuda abre o manual prático incluído, com busca e seleção EN/ES/PT. Ajuda e Dados CC0 →
Carregar dados de exemplo incluídos importa os CSV sintéticos CC0 em um espaço gravável e mostra
os rasters incluídos. Instale io para esta ação e escolha um espaço novo para
uma execução independente. Não é necessário manter o checkout após a instalação.
A função terraworkbench_desktop.resources.repository_file localiza os recursos,
como docs/handbook/pt/handbook.md e sample_data/synthetic/manifest.json.

Para verificações sem tela defina QT_QPA_PLATFORM=offscreen antes de iniciar Python.
O lançamento normal permanece no laço Qt até fechar a janela. As verificações
offscreen não validam interação manual nem renderização GPU em outros sistemas.
O ZIP QGIS é independente e exclui Desktop e suas dependências Qt6.

Levantamento → Importar observações… abre o assistente depois de abrir ou criar um espaço. Siga o [início rápido do Desktop](QUICKSTART.pt.md) para o mapa CC0, a seleção vinculada, a exportação PNG e o editor de grafos.
