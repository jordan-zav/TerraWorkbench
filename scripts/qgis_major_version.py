"""Print the QGIS major version for Windows batch tooling."""

from qgis.core import Qgis


print(Qgis.QGIS_VERSION_INT // 10000)
