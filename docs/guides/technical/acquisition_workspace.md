# Contrato de adquisicion y continuidad del levantamiento

## G04

La importacion conserva los canales originales. El catalogo asocia roles a
identificadores de canal, que sobreviven al cambio de nombre. Vuelo, linea,
indicador de control y sensor son roles distintos. Los roles de altura
identifican AGL, elipsoidal y ortometrica por separado. Solo se convierte un
datum vertical cuando se dispone del modelo de referencia correspondiente.

Una fecha de observacion debe declararse por separado del reloj. La escala de
tiempo y las unidades del reloj deben registrarse de forma explicita antes de
normalizarlo. Una normalizacion futura debe producir un canal derivado con
procedencia y preservar el reloj original. La vista previa y la importacion
comparten el analizador y los marcadores nulos configurados por el usuario.

## G01

SurveyStore conserva la referencia a la base y las versiones de sus canales.
El puente a QGIS debe abrir capas con identificadores de fila persistentes y
aplicar la seleccion por fecha sin partir el archivo fuente. Las recetas y los
algoritmos Processing mantienen sus identificadores y entradas existentes.
Los trabajos nuevos deben resolver versiones y roles al iniciar, y publicar
canales alineados por fila o registrar capas e inversiones con sus entradas,
parametros y version. Ante un fallo se conserva la version previa.
