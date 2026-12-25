# 2. Instalación, dependencias y entorno

[English](../en/02_installation.md) · [Español](../es/02_instalacion.md) · [Português](../pt/02_instalacao.md)

La primera instalación de dependencias puede tardar unos 10 minutos, según la conexión y las cachés disponibles.

## Elegir el punto de entrada

El plugin QGIS y la distribución independiente del Core son distribuciones separadas. La versión del plugin está en metadata.txt; la del paquete Python, en pyproject.toml. No asumir que sus números deben coincidir. La compatibilidad declarada por QGIS tampoco sustituye la verificación del Python que ejecuta un motor opcional.

El Core declara Python 3.10 o posterior y requiere NumPy y SciPy. Los extras de inversión, eléctrico y EM se declaran para Python 3.11 o posterior, con SimPEG 0.25, discretize 0.12 y choclo 0.3 en los rangos indicados por el proyecto. Revisar siempre el [contrato de instalación](../../../pyproject.toml) antes de fijar un entorno.

## Instalación independiente

Instala desde PyPI en un entorno Python aislado. Desde un clon del repositorio, usa python -m pip install .

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,coordinates,geomagnetism]"

Para inversión se usa el extra inversion en un Python compatible. Estos comandos explican el mecanismo de instalación; no se deben ejecutar sobre el Python de QGIS para intentar reparar indiscriminadamente sus bibliotecas nativas.

| Necesidad | Dependencia o extra |
| --- | --- |
| Catálogo y canales Parquet | storage: PyArrow |
| Transformación horizontal | coordinates: PyProj |
| Campo principal IGRF | geomagnetism: ppigrf |
| Prismas y fuentes equivalentes | prisms: Harmonica y su entorno compatible |
| Inversión potencial | inversion: SimPEG, discretize, choclo |
| Tablas históricas | tables: pandas |
| Registros LAS | borehole: lasio |
| Rasgos de imagen y wavelets | structure, archaeology según la operación |
| Raster y exportación geoespacial | GDAL o rasterio, según el adaptador |

La declaración del extra no significa que todos sus motores se importen al iniciar. Los motores opcionales se cargan cuando se usan. Registrar versiones efectivamente instaladas, no solo el rango de requisitos.

## Instalación del plugin

Obtener un ZIP validado con scripts/package_plugin.py y cargarlo con el mecanismo de instalación desde ZIP de QGIS. Comprobar que el proveedor TerraWorkbench aparece en Processing y que la versión coincide con metadata.txt. Una carpeta de código copiada a mano puede ocultar dependencias ausentes o una instalación anterior todavía activa.

Los adaptadores de GRD, GeoTIFF, FileGDB y capas requieren un runtime nativo compatible. El acceso opcional a una GeoDatabase Geosoft usa su puente de lectura/exportación, no constituye el motor numérico del Core. Una GeoDatabase Geosoft y una Esri FileGDB no son el mismo formato.

### Primer inicio y dependencias

1. Si faltan paquetes requeridos, el gestor de dependencias se abre cuando QGIS carga el complemento. Revisar la lista, aceptar la instalación y esperar el resultado.
2. Si falta SciPy, solo está disponible el gestor de dependencias, también desde **Ráster → TerraWorkbench → Dependencias…**. El complemento completo se inicia en la misma sesión cuando SciPy queda instalado. Reiniciar QGIS después de instalar los demás paquetes.
3. La instalación necesita pip en el Python de QGIS. El gestor avisa si falta antes de escribir en el perfil. En ese caso, usar una distribución de QGIS que incluya pip.

### QGIS 3.44 y QGIS 4

El complemento admite QGIS 3.44 a 4.99 y se comprobó en Windows con 3.44.12 y 4.4.1. Cada versión principal tiene sus propios perfiles, por lo que el complemento y sus dependencias se instalan por separado en cada una. En la compilación OSGeo4W probada de QGIS 4.4.1, el paquete PyArrow 25.0.1 de PyPI falló junto a las bibliotecas Arrow 26.0.1 incluidas en QGIS. Las bases de levantamientos funcionaron con PyArrow 26.0.1 de PyPI y de OSGeo4W. El gestor de dependencias solicita PyArrow 26 solo cuando QGIS incluye NumPy 2 o posterior.

### Instalación desde una copia local en Windows

Ejecuta <code>scripts/install_update_open_qgis.bat --check</code> para comprobar la detección de QGIS. Luego ejecuta <code>scripts/install_update_open_qgis.bat</code> para instalar o actualizar el perfil activo de la versión de QGIS detectada (3 o 4). Añade <code>--no-launch</code> para evitar que se abra QGIS. Configura <code>QGIS_ROOT</code> si la detección elige otra instalación.

Para preparar un ZIP desde el código, ejecuta <code>python scripts/package_plugin.py</code> o la alternativa interactiva de Windows <code>scripts/build_dist.bat</code>. El empaquetador valida el código y guarda el ZIP en dist con la versión de metadata.txt. Las pruebas del complemento completo se realizaron en Windows. La [validación de inversión](../../validation/reports/inversion3d_extensions.md) documenta las pruebas de ese componente en Linux mediante CI.

## Avisos de actualización

1. Al iniciar QGIS, TerraWorkbench consulta la última versión estable publicada en GitHub en segundo plano. La consulta se realiza una vez por sesión. Si la conexión falla, el resultado queda en el Registro de mensajes de QGIS.
2. Cuando hay una versión nueva, se muestran ambas versiones y las notas del lanzamiento. **Actualizar** abre el Administrador de complementos filtrado en TerraWorkbench si el catálogo de QGIS asocia la instalación a un repositorio. **Ver release en GitHub** abre la página del lanzamiento en los demás casos. La instalación se confirma por separado. **Recordar después** permite volver a ver el aviso en otra sesión y **No avisar de esta versión** lo omite hasta que se publique otra.

   ![Aviso de TerraWorkbench con las notas de una versión simulada](../assets/es/update-notice-es.png)

   *Aviso de TerraWorkbench con un lanzamiento simulado y acceso al Administrador de complementos.*

3. Para desactivar la consulta al iniciar, se abre **Configuración… → General** en el panel de flujo, se desmarca **Buscar actualizaciones de TerraWorkbench al iniciar** y se guardan los cambios. **Ayuda → TerraWorkbench → Buscar actualizaciones** sigue disponible y usa el resultado de la sesión si ya se realizó una consulta.

   ![Panel de flujo de TerraWorkbench con un filtro seleccionado](../assets/es/workflow-highlight-es.png)

   *Acceso a Configuración desde el panel de flujo de trabajo.*

   ![Preferencia de búsqueda de actualizaciones en la pestaña General](../assets/es/update-settings-es.png)

   *Preferencia de consulta automática en la pestaña General.*

4. Al abrir una herramienta de sondajes, TerraWorkbench revisa el catálogo que QGIS ya cargó. Si ofrece una actualización de OpenLog o Geoscience, se muestran las versiones. **Notas de la versión** presenta el historial cuando el catálogo lo incluye, y **Actualizar** abre el Administrador filtrado en el complemento correspondiente.

   ![Notas de una actualización simulada de OpenLog en la importación de sondajes](../assets/es/update-openlog-es.png)

   *Notas de una actualización simulada de OpenLog desde la importación de sondajes.*

## Diagnóstico mínimo

Verificar el ejecutable Python real, importar únicamente el módulo necesario, consultar su firma y ejecutar un ejemplo sintético pequeño. Si falla una biblioteca nativa, conservar el mensaje original y el inventario de versiones. Evitar instalar paquetes repetidamente sin identificar qué Python recibió la instalación.

En equipos con recursos compartidos, separar cachés reutilizables de temporales por ejecución y evitar dos procesos escribiendo el mismo workspace. La memoria de una matriz no representa el consumo total del programa.

Detalles en [Core científico](../../guides/technical/scientific_core.md), [dependencias](../../../requirements/base.txt) y [licencias de terceros](../../legal/THIRD_PARTY_LICENSES.md).

## Desinstalación completa

Primero abre el gestor de dependencias de TerraWorkbench y pulsa **Eliminar dependencias y preferencias**. Revisa la carpeta exacta del perfil activo, el número de archivos, los bytes totales y las claves; después confirma. Reinicia QGIS como se indica; si el complemento sigue instalado, pedirá reinstalar las dependencias. Para desinstalar completamente, elimina TerraWorkbench desde **Administrar e instalar complementos** de QGIS después de la limpieza.

Alternativa manual: cierra QGIS y elimina únicamente <code>PERFIL_ACTIVO/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, usando el perfil que informa QGIS, incluida una raíz de perfiles personalizada. Elimina solo las claves bajo <code>TerraWorkbench/</code> de la configuración QSettings de ese perfil: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion y surveyWorkspace. Revisa cualquier clave adicional del mismo espacio. Conserva otros perfiles, versiones de Python y complementos. La acción automática rechaza enlaces y uniones; nunca borra al ejecutar unload ni al desactivar el complemento. En Windows, las DLL cargadas pueden impedir el borrado; deja de usar el complemento, reinicia QGIS y aplica la alternativa manual si hace falta.

## Contrato operativo

El gestor realiza diagnóstico funcional, además de descubrir nombres de paquetes. Instala solo dependencias ausentes y rechaza sustituir binarios del anfitrión. Tras instalar se reinicia QGIS y se repite el diagnóstico; un pip exitoso no demuestra disponibilidad funcional. NumPy, SciPy, Qt y GDAL de QGIS deben seguir siendo compatibles. La ausencia de un motor opcional permite usar las demás herramientas.


## Paquete instalado, API estable y línea de comandos

La distribución terraworkbench instala el import terraworkbench_core y las entradas equivalentes terraworkbench y python -m terraworkbench_core. No instala QGIS, Qt ni el plugin. Los comandos instalan desde PyPI; desde una copia del repositorio se usa python -m pip install . en un entorno aislado. Requiere Python >=3.10, NumPy >=1.23,<3 y SciPy >=1.12,<2. SciPy 1.8 no está soportado. SimPEG y MIRAGE exigen Python >=3.11; en 3.10 los marcadores excluyen los motores, sin habilitar inversión.

[Extras por capacidad](25_api_workflows.md)

---

[Índice](README.md) · [Anterior](01_inicio.md) · [Siguiente](03_coordenadas.md)

## Referencias de dependencias

- [Requisitos del plugin](../../../requirements/README.md)
- [Aviso de QPIP integrado](../../../embedded_qpip/NOTICE.md)
