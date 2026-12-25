"""Real QgsApplication/Qt3D offscreen; GUI and scene shutdown stay on main thread."""

import faulthandler
import os
import runpy
from pathlib import Path
from qgis.core import QgsApplication, QgsProject
from qgis.gui import QgsMapCanvas, QgsMessageBar
from qgis.PyQt.QtWidgets import QMainWindow, QWidget
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QObject, Qt, pyqtSignal
from qgis.PyQt.QtGui import QSurfaceFormat
from qgis.PyQt import sip
import qgis.utils

S = Path(os.environ["TW_LIFECYCLE_DIR"])
faulthandler.enable()
if os.name == "nt":
    # Qt 6 ships no fonts for the offscreen platform; QGIS 4 draws 3D axis labels
    # and Qt3D dereferences the null raw font when none is available.
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
surface = QSurfaceFormat()
surface.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
surface.setVersion(4, 3)
surface.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
surface.setDepthBufferSize(24)
surface.setStencilBufferSize(8)
surface.setSamples(4)
QSurfaceFormat.setDefaultFormat(surface)
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QgsApplication([], True, os.environ.get("TW_SCENE_PROFILE", str(S / "profiles/isolated")))
app.initQgis()
app.setQuitOnLastWindowClosed(False)


class Host(QObject):
    currentLayerChanged = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.window = QMainWindow()
        self.window.resize(1250, 900)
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

    def activeLayer(self):
        return self.canvas.currentLayer()

    def addDockWidget(self, area, dock):
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):
        self.window.removeDockWidget(dock)

    def addPluginToRasterMenu(self, *args):
        pass

    def removePluginRasterMenu(self, *args):
        pass

    def addCustomActionForLayerType(self, *args):
        pass

    def removeCustomActionForLayerType(self, *args):
        pass

    def registerCustomDropHandler(self, *args):
        pass

    def unregisterCustomDropHandler(self, *args):
        pass

    def addToolBarIcon(self, *args):
        pass

    def removeToolBarIcon(self, *args):
        pass

    def createNewMapCanvas3D(self, name, settings=None):
        from qgis._3d import Qgs3DMapCanvas, Qgs3DMapSettings, Qgs3D

        Qgs3D.initialize()
        canvas = Qgs3DMapCanvas()
        if settings is None:
            settings = Qgs3DMapSettings()
            project = QgsProject.instance()
            settings.setCrs(project.crs())
            settings.setTransformContext(project.transformContext())
            settings.setTerrainRenderingEnabled(False)
        else:
            canvas.resize(780, 650)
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
        if os.environ.get("TW_SCENE_TRANSPARENT") == "1":
            canvas.setFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput)
            canvas.setOpacity(0.)
            canvas.resize(780, 650)
            canvas.show()
            container = canvas
        else:
            container = QWidget.createWindowContainer(canvas, self.window)
            container.resize(780, 650)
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
if screen_name := os.environ.get("TW_SCENE_VIRTUAL_DISPLAY"):
    screens = {screen.name(): screen for screen in app.screens()}
    if screen_name not in screens or screens[screen_name] is app.primaryScreen():
        raise RuntimeError(f"Expected an active secondary virtual display {screen_name!r}; "
                           f"Qt reports {list(screens)}")
    qgis.utils.iface.window.move(screens[screen_name].availableGeometry().topLeft())
elif os.environ.get("TW_SCENE_OFF_DESKTOP") == "1":
    qgis.utils.iface.window.move(-20000, -20000)
qgis.utils.iface.window.show()
runpy.run_path(str(Path(os.environ["TW_LIFECYCLE_SCRIPT"])), run_name="__main__")
code = app.exec()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
assert not qgis.utils.iface.views
QgsProject.instance().clear()
app.exitQgis()
print("OFFSCREEN_NORMAL_EXIT", flush=True)
raise SystemExit(code)
