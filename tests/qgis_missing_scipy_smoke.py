"""A QGIS Python without SciPy must reach the dependency manager and recover."""

import importlib.abc
import os
from pathlib import Path
import sys
from unittest.mock import patch

from qgis.PyQt.QtWidgets import QMainWindow, QMenu
from qgis.core import QgsApplication
from qgis.gui import QgsMessageBar

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
assert "scipy" not in sys.modules


class WithoutSciPy(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] == "scipy":
            raise ModuleNotFoundError("No module named 'scipy'", name="scipy")
        return None


class Interface:
    def __init__(self):
        self.window = QMainWindow()
        self.bar = QgsMessageBar(self.window)
        self.menu = QMenu(self.window)

    def mainWindow(self):
        return self.window

    def messageBar(self):
        return self.bar

    def addPluginToRasterMenu(self, name, action):
        self.menu.addAction(action)

    def removePluginRasterMenu(self, name, action):
        self.menu.removeAction(action)


def main():
    app = QgsApplication([], True)
    app.initQgis()
    from TerraWorkbench import classFactory
    from TerraWorkbench.ui import dependency_dialog

    iface = Interface()
    blocker = WithoutSciPy()
    opened = []
    full = []
    sys.meta_path.insert(0, blocker)

    def cancel(parent=None, **_options):
        opened.append(parent)

    def install(parent=None, **_options):
        opened.append(parent)
        sys.meta_path.remove(blocker)

    class FullPlugin:
        def __init__(self, host):
            full.append(self)
            self.host, self.calls, self.provider = host, [], "ready"

        def initGui(self):
            self.calls.append("initGui")

        def unload(self):
            self.calls.append("unload")

    plugin = classFactory(iface)
    assert type(plugin).__name__ == "DependencyBootstrapPlugin"
    plugin.initProcessing()
    with patch.object(dependency_dialog, "open_dependency_dialog", cancel):
        plugin.initGui()
    assert opened == [iface.window] and plugin.plugin is None
    assert len(iface.menu.actions()) == 1 and iface.bar.currentItem() is not None
    print("PASS: without SciPy the dependency manager opens and stays in the menu")

    with patch.object(dependency_dialog, "open_dependency_dialog", install):
        iface.menu.actions()[0].trigger()
        assert len(opened) == 1, "handover must not run inside the action's own signal"
        import TerraWorkbench.qgis_plugin.bootstrap as bootstrap
        with patch.object(bootstrap.DependencyBootstrapPlugin, "_full_plugin",
                          lambda self: FullPlugin(self.iface)):
            app.processEvents()
    assert len(opened) == 2 and full[0].calls == ["initGui"]
    assert plugin.provider == "ready" and not iface.menu.actions()
    plugin.unload()
    assert full[0].calls == ["initGui", "unload"]
    print("PASS: installing SciPy starts the full plugin in the same session")

    real = classFactory(iface)
    assert type(real).__name__ == "TerraWorkbenchPlugin"
    print("PASS: with SciPy the factory returns the full plugin directly")
    print("QGIS_MISSING_SCIPY_SMOKE_OK", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
