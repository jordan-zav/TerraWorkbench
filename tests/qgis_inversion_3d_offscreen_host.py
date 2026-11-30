"""Real QgsApplication/Qt3D offscreen; GUI and scene shutdown stay on main thread."""

import os
import runpy
from pathlib import Path
from qgis.core import QgsApplication, QgsProject
from qgis.gui import QgsMapCanvas, QgsMessageBar
from qgis.PyQt.QtWidgets import QMainWindow, QWidget
from qgis.PyQt.QtCore import QCoreApplication, QEvent
from qgis.PyQt import sip
import qgis.utils

S = Path(os.environ["TW_LIFECYCLE_DIR"])
app = QgsApplication([], True, str(S / "profiles/isolated"))
app.initQgis()
app.setQuitOnLastWindowClosed(False)


class Host:
    def __init__(self):
        self.window = QMainWindow()
        self.canvas = QgsMapCanvas(self.window)
        self.bar = QgsMessageBar(self.window)
        self.views = {}
        self.window.closeEvent = lambda event: app.quit()

    def mainWindow(self):
        return self.window

    def mapCanvas(self):
        return self.canvas

    def messageBar(self):
        return self.bar

    def addDockWidget(self, area, dock):
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):
        self.window.removeDockWidget(dock)

    def addPluginToRasterMenu(self, *args):
        pass

    def removePluginRasterMenu(self, *args):
        pass

    def addToolBarIcon(self, *args):
        pass

    def removeToolBarIcon(self, *args):
        pass

    def createNewMapCanvas3D(self, name):
        from qgis._3d import Qgs3DMapCanvas, Qgs3DMapSettings, Qgs3D

        Qgs3D.initialize()
        canvas = Qgs3DMapCanvas()
        settings = Qgs3DMapSettings()
        settings.setTransformContext(QgsProject.instance().transformContext())
        # QGIS 3.44 excludes this public C++ method from SIP. Call the exact
        # host API through its x64 export for the isolated offscreen test host.
        import ctypes

        library = ctypes.CDLL("qgis_3d.dll")
        configure = getattr(
            library, "?setMapSettings@Qgs3DMapCanvas@@QEAAXPEAVQgs3DMapSettings@@@Z"
        )
        configure.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        configure.restype = None
        sip.transferto(settings, canvas)
        configure(sip.unwrapinstance(canvas), sip.unwrapinstance(settings))
        container = QWidget.createWindowContainer(canvas, self.window)
        container.resize(640, 480)
        container.show()
        self.views[name] = (canvas, container)
        return canvas

    def closeMapCanvas3D(self, name):
        entry = self.views.pop(name, None)
        if entry:
            canvas, container = entry
            container.close()
            container.deleteLater()

    def newProject(self, *args):
        for name in list(self.views):
            self.closeMapCanvas3D(name)
        QgsProject.instance().clear()


qgis.utils.iface = Host()
qgis.utils.iface.window.show()
runpy.run_path(str(Path(os.environ["TW_LIFECYCLE_SCRIPT"])), run_name="__main__")
app.exec()
QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
assert not qgis.utils.iface.views
QgsProject.instance().clear()
app.exitQgis()
print("OFFSCREEN_NORMAL_EXIT", flush=True)
