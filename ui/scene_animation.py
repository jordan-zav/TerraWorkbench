"""Export queued PNG frames from camera poses and optionally encode an MP4."""

import os
from pathlib import Path
from shutil import which
from uuid import uuid4

from qgis.PyQt.QtCore import QObject, QProcess, Qt
from qgis.PyQt.QtWidgets import QFileDialog, QInputDialog, QProgressDialog

from ..qgis_plugin.integrated_scene_project import camera_state
from ..qgis_plugin.inversion_scene import capture_scene_image
from .i18n import text


def ffmpeg_executable():
    executable = which("ffmpeg")
    if executable is not None or os.name != "nt":
        return executable
    # Some QGIS launchers replace the inherited PATH with their own bins.
    import winreg

    folders = []
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(hive, key) as environment:
                value, _ = winreg.QueryValueEx(environment, "Path")
        except OSError:
            continue
        folders.append(os.path.expandvars(value))
    return which("ffmpeg", path=os.pathsep.join(folders)) if folders else None


def camera_frames(poses, count, *, orbit=False):
    if orbit:
        center, distance, pitch, heading = poses[0]
        return [(center, distance, pitch, heading + i * 360 / count) for i in range(count)]
    frames = []
    for start, end in zip(poses[:-1], poses[1:]):
        for i in range(count):
            t = i / count
            center = [a + (b - a) * t for a, b in zip(start[0], end[0])]
            distance = start[1] * (end[1] / start[1]) ** t
            pitch = start[2] + (end[2] - start[2]) * t
            heading = start[3] + ((end[3] - start[3] + 180) % 360 - 180) * t
            frames.append((center, distance, pitch, heading))
    return [*frames, poses[-1]]


class AnimationExport(QObject):
    def __init__(self, scene, directory, frames, encoder=None):
        super().__init__(scene)
        self.scene, self.directory, self.frames, self.encoder = scene, Path(directory), frames, encoder
        self.index = 0
        self.progress = QProgressDialog(text("Rendering animation", "Generando fotogramas", "Renderizando animação"),
                                        text("Cancel", "Cancelar", "Cancelar"), 0, len(frames), scene)
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.setAutoClose(False)
        self.progress.setAutoReset(False)
        self.progress.setValue(0)
        self.progress.show()
        scene.defer("animation frame", self.advance)

    def advance(self):
        if self.progress.wasCanceled():
            self.finish()
            return
        try:
            capture_scene_image(self.scene.canvas, self.directory / f"frame-{self.index:04d}.png",
                                size=(960, 640), view=self.frames[self.index])
        except (OSError, RuntimeError, ValueError) as error:
            self.finish(str(error))
            return
        self.index += 1
        self.progress.setValue(self.index)
        if self.index < len(self.frames):
            self.scene.render_queue.submit("animation frame", self.advance)
        elif self.encoder:
            self.encode()
        else:
            self.finish()

    def encode(self):
        process = QProcess(self)
        process.setWorkingDirectory(str(self.directory))
        process.finished.connect(self.encoded)
        process.errorOccurred.connect(self.encoding_error)
        self.progress.canceled.connect(process.kill)
        process.start(self.encoder, ["-nostdin", "-framerate", "12", "-i", "frame-%04d.png",
                                     "-c:v", "libx264", "-pix_fmt", "yuv420p", "-n", "scene.mp4"])

    def encoding_error(self, _error):
        self.finish(text("MP4 encoding failed.", "Falló la codificación MP4.", "A codificação MP4 falhou."))

    def encoded(self, code, _status):
        if code == 0:
            self.finish()
        else:
            self.encoding_error(code)

    def finish(self, error=None):
        if self.scene.animation is not self:
            return
        self.progress.close()
        self.progress.deleteLater()
        self.scene.animation = None
        self.scene.render_error(f"{error} · {self.directory}" if error else str(self.directory))
        self.deleteLater()


def choose_animation(scene):
    if scene.animation is not None:
        return
    title = text("Export animation", "Exportar animación", "Exportar animação")
    orbit_label = text("Orbit", "Órbita", "Órbita")
    tour_label = text("Saved views (in save order)", "Vistas guardadas (en orden de guardado)",
                      "Vistas salvas (na ordem de gravação)")
    saved = list(scene.view_tools.state["views"].values())
    modes = [orbit_label, tour_label] if len(saved) >= 2 else [orbit_label]
    mode, accepted = QInputDialog.getItem(scene, title, title, modes, editable=False)
    if not accepted:
        return
    folder = QFileDialog.getExistingDirectory(scene, title)
    if not folder:
        return
    encoder = ffmpeg_executable()
    if encoder:
        output, accepted = QInputDialog.getItem(scene, title, title, ["PNG", "PNG + MP4"], editable=False)
        if not accepted:
            return
        if output == "PNG":
            encoder = None
    orbit = mode == orbit_label
    poses = [camera_state(scene.canvas)] if orbit else saved[:8]
    frames = camera_frames(poses, 36 if orbit else 12, orbit=orbit)
    directory = Path(folder) / f"scene-{uuid4().hex[:8]}"
    try:
        directory.mkdir()
    except OSError as error:
        scene.render_error(str(error))
        return
    scene.animation = AnimationExport(scene, directory, frames, encoder)
