# Inicio rápido de Desktop

[English](QUICKSTART.md) · [Español](QUICKSTART.es.md) · [Português](QUICKSTART.pt.md) · [Instalación](INSTALL.es.md) · [Desktop](README.md)

Usa la aplicación Qt6 independiente, sin QGIS. Este recorrido breve utiliza solo los datos sintéticos CC0 incluidos; comprueba el comportamiento de la interfaz, no la exactitud geológica. Espera unos segundos para la importación y el renderizado en segundo plano.

## 1. Instalar el par local compatible y arrancar

Usa Python 3.10 o posterior y los wheels Core y Desktop construidos juntos desde este checkout. Coloca el par verificado en local-dist dentro de tu carpeta de trabajo. Usa el par local construido desde este checkout para la prueba. Son compilaciones locales de desarrollo, no una nueva publicación.

~~~powershell
python -m venv desktop-env
.\desktop-env\Scripts\Activate.ps1
python -m pip install "./local-dist/terraworkbench-1.4.3-py3-none-any.whl" "./local-dist/terraworkbench_desktop-1.4.3-py3-none-any.whl[io]"
python -m pip check
terraworkbench-desktop --check
terraworkbench-desktop --lang es --theme dark
~~~

Este recorrido necesita el extra io. pip puede necesitar acceso a dependencias; para trabajar sin conexión reutiliza un entorno Desktop existente o proporciona un repositorio local completo de wheels de dependencias con --no-index --find-links. Los dos wheels de la aplicación no contienen Qt ni todas las dependencias. En POSIX activa con source desktop-env/bin/activate. Consulta [instalación](INSTALL.es.md) para construir el par y añadir motores opcionales.

## 2. Cargar los ejemplos CC0

Elige **Ayuda y Datos CC0 → Cargar datos de ejemplo incluidos** (también en la barra de herramientas). No está en Archivo. Crea o reabre el espacio escribible CC0-synthetic en el directorio local de datos de la aplicación, importa cinco levantamientos CSV y abre seis rásteres. La ruta aparece debajo del árbol; después usa **Archivo → Abrir espacio…** para reabrir esa carpeta. Los originales no se editan. Repetir la carga reutiliza los levantamientos con nombres existentes; no reinicia el espacio.

![Menú real de ejemplos en español](images/quickstart/es-examples-menu.png)

El levantamiento seleccionado synthetic_survey_points tiene 2304 filas. Sus coordenadas y rásteres usan EPSG:32718, WGS 84 / UTM zona 18S. Otros levantamientos CC0 declaran su propio CRS, incluido EPSG:32631; no los combines suponiendo un datum o zona común. El pie del mapa puede indicar Datum sin declarar: verifica el CRS completo en el [manifiesto CC0](../sample_data/synthetic/manifest.json).

Para una importación independiente, elige primero **Archivo → Nuevo espacio…** en una carpeta vacía escribible y luego **Levantamiento → Importar observaciones…**. Revisa separador, cabecera, roles de canales y CRS completo antes de aceptar. La importación no está en Archivo. Este recorrido no necesita una importación adicional.

Al arrastrar archivos a Desktop, la cola admite GRD, bases GDB de Geosoft y archivos abiertos TWArchive. Si GDAL no puede abrir un GRD de Oasis montaj, el lector de Harmonica intenta convertirlo a un GeoTIFF temporal. La conversión conserva el archivo original.

## 3. Leer el mapa y las capas

Usa **Vista → Capas / Espacio de trabajo / Perfiles** si falta un panel; arrastra sus divisores para leer nombres y filas. En Capas, deja marcados synthetic_magnetic_anomaly y synthetic_survey_points y desmarca los demás rásteres. Selecciona synthetic_magnetic_anomaly para inspeccionar la rampa viridis, el estiramiento P2–P98 y la opacidad. Las casillas controlan la visibilidad; arrastrar entradas cambia el orden de dibujo. Haz clic derecho en el mapa y elige **Ajustar extensión** para encuadrar los datos visibles.

La carga incluida ya envía synthetic_survey_points al mapa y los perfiles. Para restaurarlo, selecciona ese levantamiento en la pestaña **Levantamientos** y usa sus acciones contextuales **Enviar al Mapa** y **Ver en Perfiles**. Selecciona magnetic_nt en **Canal A** y deja **Comparar A/B** desmarcado.

![Ráster magnético sintético, capas y perfil](images/quickstart/es-map-layers.png)

Los menús, controles, encabezados y mensajes de la GUI siguen --lang en/es/pt. Usa Idioma para cambiar en vivo: se conservan el levantamiento, canales, ejes y fila de tabla enlazada seleccionados. Se preservan los archivos, identificadores de canales, unidades y datos científicos. Los cuadros estándar de Qt usan las traducciones del Qt instalado cuando están disponibles; los cuadros nativos del sistema y los diagnósticos de motores pueden usar su propio idioma.

Con una base seleccionada, **Levantamiento → Grafo de flujo…** muestra el historial registrado de operaciones y versiones de canales. **Levantamiento → Grafo de procesos Core…** abre el editor de recetas JSON para conectar puertos, validar dependencias y ejecutar los pasos del núcleo.

## 4. Enlazar una muestra entre tabla, perfil y mapa

Abre la pestaña **Tabla** del espacio de trabajo y selecciona la celda magnetic_nt de la fila visible **25** de synthetic_survey_points. El mapa se centra y marca la muestra; el perfil cambia a la línea **L002** y muestra un cursor amarillo. Su lectura es **Fila 25 | A -9.454802**. Las coordenadas de la tabla son **452450, 8649750**. Es la fila fuente 24 contando desde cero; en la GUI usa el número visible. El identificador del canal indica nT, aunque la lectura del perfil importado no muestra sufijo de unidad.

Haz clic derecho en el mapa y elige de nuevo **Ajustar extensión** para mostrar toda la anomalía conservando la marca. Seleccionar un punto del mapa o recorrer el perfil también actualiza el cursor enlazado; un clic en el mapa o una selección en el perfil actualiza la fila de la tabla.

![Fila 25 enlazada en tabla, mapa y perfil](images/quickstart/es-linked-selection.png)

## 5. Exportar el mapa visible

Haz clic derecho dentro del mapa y elige **Exportar vista PNG**. En el diálogo selecciona un destino escribible como magnetic-map.png y confirma. Exporta el mapa visible, la leyenda y la marca seleccionada al doble de las dimensiones del lienzo. Abre el PNG guardado y comprueba que se ven la anomalía sintética y la leyenda. Es una imagen de la vista, sin contrato de georreferenciación GeoTIFF, y excluye los paneles de tabla y perfil. Oculta capas innecesarias y ajusta la extensión antes de exportar.

![Acción real de exportación del mapa](images/quickstart/es-export-menu.png)

Las figuras se capturaron de widgets Qt reales con QT_QPA_PLATFORM=offscreen y el código fuente revisado de este checkout y las dependencias Desktop existentes. La captura confirmó la fila fuente enlazada y escribió/reabrió el PNG mediante el manejador de menú existente. No certifica interacción manual, renderizado GPU ni interpretación científica.
