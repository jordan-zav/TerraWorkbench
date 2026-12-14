"""Exercise the real installer commands inside a new isolated QGIS profile.

The test records the real progress dialogs, resolver and installation commands.
Run again with --verify in a fresh process to check restart availability.
"""
# ruff: noqa: E402
from qgis_smoke_fixtures import qgis_smoke_application

import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import importlib.util
import sys
import time

from qgis.core import QgsApplication, Qgis
from qgis.PyQt.QtWidgets import QMessageBox

S = Path(os.environ["TW_SESSION"]) / "mirage-clean"
S.mkdir(exist_ok=True)
def main():
    app = QgsApplication([], True, str(S / "profile"))
    with qgis_smoke_application(app):
        status = exercise()
    print(status, flush=True)


def exercise():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    plugin = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = plugin
    spec.loader.exec_module(plugin)
    assert Qgis.QGIS_VERSION.startswith("3.44.12")
    assert str(Path(os.environ["TW_SESSION"]).resolve()).lower() in QgsApplication.qgisSettingsDirPath().lower()
    from TerraWorkbench.embedded_qpip.manager import activate_dependency_path, dependency_directory
    from TerraWorkbench.embedded_qpip import manager
    from TerraWorkbench.embedded_qpip.diagnostics import diagnose, MIRAGE_REQUIREMENTS
    from TerraWorkbench.qgis_plugin.lineaments import engine

    activate_dependency_path()
    if "--verify" in sys.argv:
        module = engine()
        assert module.__version__ == "1.4.1"
        import mirage.engine
        import onnxruntime
        import pywt

        assert "CPUExecutionProvider" in onnxruntime.get_available_providers()
        print("OPTIONAL_BACKENDS", onnxruntime.__version__, pywt.__version__)
        record = {"restart_ok": True, "engine": mirage.engine.__file__, "target": str(dependency_directory())}
        (S / "restart.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return "MIRAGE_CLEAN_RESTART_OK"
    else:
        try:
            metadata.distribution("mirage-geo")
        except metadata.PackageNotFoundError:
            pass
        else:
            raise AssertionError("This profile test must start without MIRAGE on sys.path")
        installed_before = {dist.metadata["Name"].lower() for dist in metadata.distributions()}
        before = [diagnose(req).__dict__ for req in MIRAGE_REQUIREMENTS]
        native = {}
        for name in ("numpy", "scipy", "pyproj", "shapely"):
            module = __import__(name)
            path = Path(module.__file__)
            native[name] = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        from TerraWorkbench.ui import dependency_dialog as host
        messages, commands = [], []
        QMessageBox.information = lambda *args, **kwargs: messages.append([str(a) for a in args[1:]])
        QMessageBox.warning = lambda *args, **kwargs: messages.append([str(a) for a in args[1:]])
        class AuditedProgress(host.PipInstallProgressDialog):
            def execute(self):
                command = self.args
                commands.append(command)
                print("INSTALL_COMMAND", command, flush=True)
                start = time.monotonic()
                result = super().execute()
                log = S / f"pip-{len(commands)}.log"
                log.write_text(result[2], encoding="utf-8")
                print("INSTALL_RESULT", result[0], time.monotonic() - start, log, flush=True)
                if "--report" in command and result[0] == 0:
                    report_path = Path(command[command.index("--report") + 1])
                    (S / f"resolver-{len(commands)}.json").write_bytes(report_path.read_bytes())
                return result

        host.PipInstallProgressDialog = AuditedProgress
        manager.PipInstallProgressDialog = AuditedProgress
        QMessageBox.question = lambda *args, **kwargs: QMessageBox.StandardButton.Yes
        # Wavelets are provided by the plugin's base stack rather than by MIRAGE's
        # engine or ONNX extras. Some QGIS hosts have no native PyWavelets package.
        if not any(item.satisfied for item in manager.dependency_status()
                   if item.requirement.name.casefold() == "pywavelets"):
            assert manager.install_requirements(), messages
        dialog = host.DependencyDialog()
        start = time.monotonic()
        dialog.install_mirage()
        mirage_seconds = time.monotonic() - start
        mirage_bytes = sum(path.stat().st_size for path in dependency_directory().rglob("*") if path.is_file())
        start = time.monotonic()
        dialog.install_mirage_nn()
        nn_seconds = time.monotonic() - start
        from onnxruntime import get_available_providers

        assert "CPUExecutionProvider" in get_available_providers(), messages
        installed_after = {
            dist.metadata["Name"].lower()
            for dist in metadata.distributions(path=[str(dependency_directory())])
        }
        profile_packages = installed_after - installed_before
        assert {"mirage-geo", "onnxruntime"} <= profile_packages
        for command in commands:
            if "--target" in command:
                assert "--no-deps" in command, command
        assert not list(dependency_directory().glob("numpy*")), "Optional ONNX installer duplicated host NumPy"
        print("INSTALL_TIMING", mirage_seconds, nn_seconds, "MIRAGE_PROFILE_BYTES", mirage_bytes)
        print("PROFILE_PACKAGES", sorted(installed_after))
        after = [diagnose(req).__dict__ for req in MIRAGE_REQUIREMENTS]
        for name, info in native.items():
            assert hashlib.sha256(Path(info["path"]).read_bytes()).hexdigest() == info["sha256"]
        success = all(item["state"] == "ready" for item in after)
        report = dict(before=before, after=after, commands=commands, messages=messages,
                      host_native_unchanged=True, native=native, success=success,
                      target=str(dependency_directory()))
        (S / "installation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        assert success, report
        assert engine().__version__ == "1.4.1"
        return "MIRAGE_CLEAN_INSTALL_OK"



if __name__ == "__main__":
    main()
