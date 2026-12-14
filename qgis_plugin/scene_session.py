"""Profile-local diagnostics and recovery for the integrated scene."""

from datetime import datetime, timezone
import faulthandler
import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile

from qgis.core import Qgis, QgsApplication, QgsProject
from qgis.PyQt.QtCore import QT_VERSION_STR


def _profile_directory():
    return Path(QgsApplication.qgisSettingsDirPath()) / "terraworkbench" / "scene3d"


def _project_key():
    name = QgsProject.instance().fileName()
    return hashlib.sha256(os.path.normcase(name or "<untitled>").encode()).hexdigest()[:20]


def _atomic_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=path.stem + "-", suffix=".tmp", delete=False) as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False)
    Path(stream.name).replace(path)


def _graphics_adapters():
    if platform.system() != "Windows":
        return []
    import winreg

    path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    result = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                with winreg.OpenKey(root, winreg.EnumKey(root, index)) as adapter:
                    try:
                        result.append({key: winreg.QueryValueEx(adapter, key)[0]
                                       for key in ("DriverDesc", "DriverVersion")})
                    except OSError:
                        continue
    except OSError:
        pass
    return result


class SceneSession:
    def __init__(self):
        self.root = _profile_directory()
        self.root.mkdir(parents=True, exist_ok=True)
        self.log_path = self.root / "session.log"
        self.fault_path = self.root / "faults.log"
        self.fault_stream = None
        self.markers = set()

    @staticmethod
    def recovery():
        path = _profile_directory() / f"{_project_key()}.json"
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) and value.get("active") and value.get("pid") != os.getpid() else None

    def begin(self, state=None, *, safe=False):
        if not faulthandler.is_enabled():
            self.fault_stream = self.fault_path.open("a", encoding="utf-8", buffering=1)
            self.fault_stream.write(f"3D session PID {os.getpid()}\n")
            faulthandler.enable(file=self.fault_stream, all_threads=True)
        recovery = self.recovery()
        self.checkpoint(state if state is not None or recovery is None else recovery.get("scene"))
        self.log("open", safe=safe, qgis=Qgis.QGIS_VERSION, qt=QT_VERSION_STR, platform=platform.platform(),
                 qt_platform=QgsApplication.platformName(), qt_opengl=os.environ.get("QT_OPENGL", "default"),
                 adapters=_graphics_adapters())

    def checkpoint(self, state):
        marker = self.root / f"{_project_key()}.json"
        _atomic_json(marker, {"active": True, "pid": os.getpid(), "scene": state})
        self.markers.add(marker)

    def log(self, operation, **details):
        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "pid": os.getpid(),
                                     "operation": operation, **details}, ensure_ascii=False) + "\n")

    def report(self):
        return "\n".join(path.read_text(encoding="utf-8", errors="replace")[-16000:]
                         for path in (self.log_path, self.fault_path) if path.is_file())

    def finish(self):
        for marker in self.markers:
            try:
                value = json.loads(marker.read_text(encoding="utf-8"))
                if value.get("pid") == os.getpid():
                    _atomic_json(marker, {**value, "active": False})
            except (OSError, ValueError):
                continue
        try:
            self.log("close")
        finally:
            if self.fault_stream is not None:
                faulthandler.disable()
                self.fault_stream.close()
                self.fault_stream = None
