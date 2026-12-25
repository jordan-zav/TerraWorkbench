"""TerraWorkbench-scoped dependency management using embedded QPIP UI pieces."""

from __future__ import annotations

from dataclasses import dataclass
import importlib
import importlib.util
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import site
import sys
import tempfile

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version
from qgis.core import Qgis, QgsApplication, QgsMessageLog

from ..ui.i18n import text
from qgis.PyQt.QtWidgets import QMessageBox

from .diagnostics import diagnose, safe_resolved_pins
from .install_progress import PipInstallProgressDialog


LOG_TAG = "TerraWorkbench dependencies"
INVERSION_MINIMUM_PYTHON = (3, 11)


@dataclass(frozen=True)
class RequirementStatus:
    """Installed state of one direct TerraWorkbench requirement."""

    requirement: Requirement
    installed_version: str | None
    satisfied: bool
    diagnostic: object = None

    @property
    def state(self):
        if self.diagnostic and self.diagnostic.state == "import_error":
            return "Import error: " + self.diagnostic.cause + "; " + self.diagnostic.action
        if self.installed_version is None:
            return "Missing"
        if self.satisfied:
            return "Installed"
        return f"Version conflict ({self.installed_version})"


def requirements_path():
    """Return the canonical requirements file shipped with TerraWorkbench."""
    return Path(__file__).resolve().parents[1] / "requirements/base.txt"


def inversion_requirements_path():
    """Return the optional 3D-inversion requirements shipped with the plugin."""
    return Path(__file__).resolve().parents[1] / "requirements/inversion.txt"


def inversion_supported():
    """Whether this QGIS Python can install the pinned SimPEG stack."""
    return sys.version_info >= INVERSION_MINIMUM_PYTHON


def dependency_directory():
    """Return TerraWorkbench's isolated, version-specific dependency directory."""
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}"
    return (
        _active_profile_root()
        / "python"
        / "dependencies"
        / "TerraWorkbench"
        / python_version
    )


def _active_profile_root():
    """Resolve one active profile without leaking packages across profiles."""
    active = QgsApplication.qgisSettingsDirPath()
    if not active:
        raise RuntimeError("The active QGIS profile is unavailable")
    # qgisSettingsDirPath is authoritative also when --profiles-path uses an
    # arbitrary directory name. Never substitute APPDATA or lastProfile.
    return Path(active).resolve()


def activate_dependency_path():
    """Expose managed packages without overriding QGIS' own Python runtime."""
    if not QgsApplication.qgisSettingsDirPath():
        # Host-free imports may occur before QgsApplication is constructed.
        # Do not guess a profile or create any directory at that stage.
        return None
    target = dependency_directory()
    if target.is_dir():
        site.addsitedir(str(target))
        if str(target) not in sys.path:
            # Host-first ordering avoids replacing QGIS' compiled NumPy/SciPy stack
            # for every plugin in the process. A conflicting host dependency is
            # reported instead of being silently shadowed.
            sys.path.append(str(target))
        bin_path = target / "bin"
        path_entries = os.environ.get("PATH", "").split(os.pathsep)
        if str(bin_path) not in path_entries:
            os.environ["PATH"] = str(bin_path) + os.pathsep + os.environ.get(
                "PATH", ""
            )
        importlib.invalidate_caches()
    return target


def _match_host_numpy(requirement):
    """Avoid PyArrow 26 on NumPy 1: it needs NumPy 2 but its metadata omits it."""
    if requirement.name.casefold() == "pyarrow":
        try:
            host_numpy = Version(metadata.version("numpy"))
        except metadata.PackageNotFoundError:
            return requirement
        if host_numpy < Version("2"):
            requirement.specifier &= SpecifierSet("<26")
    return requirement


def read_requirements(include_inversion=False):
    """Parse core requirements and, only when requested, the optional 3D stack."""
    environment = default_environment()
    requirements = []
    paths = [requirements_path()]
    if include_inversion and inversion_supported():
        paths.append(inversion_requirements_path())
    for path in paths:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", "-")):
                continue
            requirement = Requirement(line)
            if requirement.marker and not requirement.marker.evaluate(environment):
                continue
            requirements.append(_match_host_numpy(requirement))
    return tuple(requirements)


def dependency_status(include_inversion=False):
    """Return version-aware status for direct TerraWorkbench requirements."""
    activate_dependency_path()
    status = []
    for requirement in read_requirements(include_inversion=include_inversion):
        try:
            distribution = metadata.distribution(requirement.name)
            version = distribution.version
            satisfied = (
                not requirement.specifier
                or requirement.specifier.contains(version, prereleases=True)
            )
        except metadata.PackageNotFoundError:
            version = None
            satisfied = False
        diagnostic = diagnose(requirement) if satisfied else None
        if diagnostic and diagnostic.state != "ready":
            satisfied = False
        status.append(RequirementStatus(requirement, version, satisfied, diagnostic))
    return tuple(status)


def python_command():
    """Match QPIP's safe Python executable discovery on QGIS installations."""
    if (Path(sys.prefix) / "conda-meta").exists():
        return "python"
    base_paths = [Path(sys.prefix), Path(sys.executable).parent]
    names = (
        ("python.exe", "python3.exe")
        if platform.system() == "Windows"
        else ("python", "python3")
    )
    for base_path in base_paths:
        for name in names:
            candidate = base_path / name
            if candidate.is_file():
                return str(candidate)
    return sys.executable


# Kept for compatibility with the existing focused smoke test.
_python_command = python_command


def _log(message):
    QgsMessageLog.logMessage(str(message), LOG_TAG, level=Qgis.MessageLevel.Info)


def install_requirements(
    parent=None, force_all=False, include_inversion=False, inversion_only=False
):
    """Install missing/conflicting or all direct requirements after user approval."""
    if inversion_only and not inversion_supported():
        QMessageBox.warning(
            parent,
            text("TerraWorkbench dependencies", "Dependencias de TerraWorkbench"),
            text(
                "3D inversion requires QGIS with Python 3.11 or newer.",
                "La inversión 3D requiere QGIS con Python 3.11 o posterior.",
            ),
        )
        return False
    status = dependency_status(include_inversion=include_inversion or inversion_only)
    inversion_names = {
        requirement.name.casefold()
        for requirement in read_requirements(include_inversion=True)
    } - {
        requirement.name.casefold() for requirement in read_requirements()
    }
    selected = [
        str(item.requirement)
        for item in status
        # The separate GDB preparation flow handles its runtime and terms.
        if item.requirement.name.casefold() != "geosoft"
        and (not inversion_only or item.requirement.name.casefold() in inversion_names)
        and (force_all or not item.satisfied)
    ]
    if not selected:
        QMessageBox.information(
            parent,
            text("TerraWorkbench dependencies", "Dependencias de TerraWorkbench"),
            text("All compatible TerraWorkbench dependency files are satisfied.", "Todos los archivos de dependencias compatibles de TerraWorkbench están satisfechos."),
        )
        return True

    if importlib.util.find_spec("pip") is None:
        QMessageBox.warning(
            parent,
            text(
                "TerraWorkbench dependencies",
                "Dependencias de TerraWorkbench",
                "Dependências do TerraWorkbench",
            ),
            text(
                "This QGIS Python installation is missing pip. Use a QGIS distribution "
                "that includes pip or ask your administrator to enable pip for QGIS Python.",
                "A esta instalación de Python de QGIS le falta pip. Usa una distribución "
                "de QGIS que incluya pip o pide a tu administrador que lo habilite en Python de QGIS.",
                "Falta pip nesta instalação do Python do QGIS. Use uma distribuição "
                "do QGIS que inclua pip ou peça ao administrador para habilitá-lo no Python do QGIS.",
            ),
        )
        return False

    answer = QMessageBox.question(
        parent,
        text("Install TerraWorkbench dependencies?", "¿Instalar las dependencias de TerraWorkbench?"),
        text("TerraWorkbench will install the selected open-source Python packages inside the active QGIS user profile. QGIS program files and other plugins will not be modified. Continue?", "TerraWorkbench instalará los paquetes Python de código abierto seleccionados dentro del perfil activo de QGIS. No se modificarán los archivos del programa QGIS ni otros complementos. ¿Continuar?"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if answer != QMessageBox.StandardButton.Yes:
        return False

    target = dependency_directory()
    target.mkdir(parents=True, exist_ok=True)
    # Resolve against the host and active profile before using --target. Pip's
    # target mode otherwise reinstalls satisfied transitives, including DLLs
    # already loaded by the functional dependency diagnostics on Windows.
    if not force_all:
        try:
            with tempfile.TemporaryDirectory(prefix="tw-dependency-plan-") as temporary:
                report = Path(temporary) / "report.json"
                command = [python_command(), "-um", "pip", "install", *selected,
                           "--dry-run", "--report", str(report),
                           "--disable-pip-version-check"]
                # Harmonica also uses choclo. Keep its initial resolution
                # compatible with a later opt-in installation of inversion;
                # a constraint does not install the optional stack itself.
                if inversion_supported():
                    command.extend(["--constraint", str(inversion_requirements_path())])
                dialog = PipInstallProgressDialog(
                    command, selected,
                    text("Resolving TerraWorkbench dependencies", "Resolviendo dependencias de TerraWorkbench"),
                    log_callback=_log, parent=parent, python_paths=tuple(sys.path),
                )
                code, cancelled, output = dialog.execute()
                if cancelled or code:
                    if not cancelled:
                        QMessageBox.warning(parent, text("Dependency installation failed", "Falló la instalación de dependencias"), output)
                    return False
                selected = safe_resolved_pins(json.loads(report.read_text(encoding="utf-8")))
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.warning(parent, text("Dependency installation failed", "Falló la instalación de dependencias"), str(error))
            return False
    command = [
        python_command(),
        "-um",
        "pip",
        "install",
        *selected,
        "--target",
        str(target),
        "--upgrade",
        "--upgrade-strategy",
        "only-if-needed",
        "--disable-pip-version-check",
        "--progress-bar",
        "raw",
    ]
    if not force_all:
        command.append("--no-deps")
        if not selected:
            return True
    dialog = PipInstallProgressDialog(
        command,
        selected,
        text("Installing TerraWorkbench scientific dependencies", "Instalando dependencias científicas de TerraWorkbench"),
        log_callback=_log,
        parent=parent,
        python_paths=tuple(sys.path),
    )
    return_code, cancelled, output = dialog.execute()
    if return_code == 0:
        activate_dependency_path()
        QMessageBox.information(
            parent,
            text("TerraWorkbench dependencies installed", "Dependencias de TerraWorkbench instaladas"),
            text("Installation completed. Restart QGIS before running scientific algorithms so every compiled package is loaded from the new profile.", "Instalación completada. Reinicie QGIS antes de ejecutar algoritmos científicos para que cada paquete compilado se cargue desde el nuevo perfil."),
        )
        return True
    if not cancelled:
        message = QMessageBox(
            QMessageBox.Icon.Warning,
            text("Dependency installation failed", "Falló la instalación de dependencias"),
            text("TerraWorkbench could not install all selected dependencies.", "TerraWorkbench no pudo instalar todas las dependencias seleccionadas."),
            parent=parent,
        )
        message.setDetailedText(output)
        message.exec()
    return False
