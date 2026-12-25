"""Start TerraWorkbench on a QGIS Python that still lacks SciPy.

The Processing provider needs SciPy at import time. QGIS builds without it must
still reach the dependency manager, so this module only imports host packages.
"""

import importlib.util

from qgis.core import Qgis, QgsMessageLog
from qgis.PyQt.QtCore import Qt

from ..embedded_qpip import activate_dependency_path
from ..ui.i18n import text
from .qgis_compat import QAction

MENU = "TerraWorkbench"


def startup_ready():
    """Expose managed packages and report whether the full plugin can load."""
    activate_dependency_path()
    try:
        return importlib.util.find_spec("scipy") is not None
    except (ImportError, ValueError):
        return False


def missing_message():
    return text(
        "TerraWorkbench needs SciPy to start. Install it from Raster > TerraWorkbench > Dependencies.",
        "TerraWorkbench necesita SciPy para iniciar. Instálelo desde Ráster > TerraWorkbench > Dependencias.",
        "O TerraWorkbench precisa do SciPy para iniciar. Instale-o em Raster > TerraWorkbench > Dependências.",
    )


class DependencyBootstrapPlugin:
    """Offer the dependency manager, then hand over to the full plugin."""

    def __init__(self, iface):
        self.iface = iface
        self.plugin = None
        self.action = None

    def __getattr__(self, name):
        # Callers that reach the plugin through qgis.utils.plugins see the real one.
        plugin = self.__dict__.get("plugin")
        if plugin is None:
            raise AttributeError(name)
        return getattr(plugin, name)

    def initProcessing(self):
        """Register algorithms when possible; qgis_process has no dialog to offer."""
        if self.plugin is None and startup_ready():
            self.plugin = self._full_plugin()
        if self.plugin is not None:
            self.plugin.initProcessing()
        else:
            QgsMessageLog.logMessage(missing_message(), MENU, Qgis.MessageLevel.Warning)

    def initGui(self):
        self.action = QAction(
            text("Dependencies…", "Dependencias…", "Dependências…"), self.iface.mainWindow())
        # Queued: the handover deletes this action, which must not be emitting.
        self.action.triggered.connect(self.open_dependencies, Qt.ConnectionType.QueuedConnection)
        self.iface.addPluginToRasterMenu(MENU, self.action)
        self.open_dependencies()

    def open_dependencies(self):
        """Show the manager and start the full plugin once SciPy is available."""
        from ..ui.dependency_dialog import open_dependency_dialog

        if self.plugin is not None or self.action is None:
            return
        open_dependency_dialog(self.iface.mainWindow())
        # The plugin may have been unloaded while the dialog was open.
        if self.plugin is not None or self.action is None:
            return
        if not startup_ready():
            self.iface.messageBar().pushMessage(
                MENU, missing_message(), level=Qgis.MessageLevel.Warning, duration=0)
            return
        plugin = self._full_plugin()
        self._remove_action()
        self.plugin = plugin
        plugin.initGui()

    def unload(self):
        self._remove_action()
        if self.plugin is not None:
            plugin, self.plugin = self.plugin, None
            plugin.unload()

    def _full_plugin(self):
        from .plugin import TerraWorkbenchPlugin

        return TerraWorkbenchPlugin(self.iface)

    def _remove_action(self):
        if self.action is not None:
            self.iface.removePluginRasterMenu(MENU, self.action)
            self.action.deleteLater()
            self.action = None
