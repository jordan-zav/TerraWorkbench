"""The first-run dependency manager must load before defusedxml is installed."""

import importlib.abc
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import Mock
from unittest.mock import patch

from qgis.core import QgsApplication, QgsProcessingException

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class MissingXMLDependency(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "defusedxml" or fullname.startswith("defusedxml."):
            raise ModuleNotFoundError("Simulated clean QGIS without defusedxml")
        return None


def check_language_and_layout(app):
    from qgis.PyQt.QtCore import QPoint, QRect, QSettings
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import QPushButton, QStyle, QStyleOptionButton

    from TerraWorkbench.embedded_qpip import dependency_directory
    from TerraWorkbench.ui import i18n
    from TerraWorkbench.ui.dependency_dialog import DependencyDialog
    from TerraWorkbench.ui.workflow_dock import FilterStackDock

    if os.name == "nt":
        for filename in ("arial.ttf", "arialbd.ttf"):
            font = Path(os.environ["WINDIR"]) / "Fonts" / filename
            assert QFontDatabase.addApplicationFont(str(font)) >= 0
    app.setFont(QFont("Arial", 10))
    settings = QSettings()
    legacy = "TerraWorkbench/language"
    settings.setValue(legacy, "es")
    settings.remove(i18n.LANGUAGE_KEY)
    with patch.object(QgsApplication, "locale", return_value="en_US") as qgis_locale, patch.object(
        i18n, "QLocale"
    ) as system_locale:
        system_locale.system.return_value.name.return_value = "es_PE"
        assert i18n.language_preference() == i18n.AUTOMATIC_LANGUAGE
        assert i18n.language() == "en"
        system_locale.system.assert_not_called()
        i18n.set_language("pt")
        assert i18n.language() == "pt"

        dock = FilterStackDock()
        preferences = dock.settings_dialog
        emitted = []
        dock.languageChanged.connect(lambda: emitted.append(i18n.language()))
        preferences.load()
        assert preferences.language_combo.currentData() == "pt"
        preferences.restore_defaults()
        assert preferences.language_combo.currentData() == i18n.AUTOMATIC_LANGUAGE
        preferences.save()
        assert emitted == ["en"] and i18n.language() == "en"
        qgis_locale.return_value = "es_ES"
        assert i18n.language() == "es"
        qgis_locale.return_value = "de_DE"
        assert i18n.language() == "en"
        qgis_locale.return_value = ""
        assert i18n.language() == "es"
        dock.disconnect_project()
        dock.close()
        dock.deleteLater()
        app.processEvents()

    capture_dir = os.environ.get("TW_DEPENDENCY_CAPTURES")
    if capture_dir:
        Path(capture_dir).mkdir(parents=True, exist_ok=True)
    for locale in ("en", "es", "pt"):
        i18n.set_language(locale)
        dialog = DependencyDialog()
        dialog.show()
        app.processEvents()
        assert dialog.width() == 760
        # Offscreen backends expose different screen heights. Exercise the
        # complete layout at its intended 760 × 580 size on either backend.
        dialog.resize(760, 580)
        app.processEvents()
        assert dialog.location.isReadOnly()
        assert dialog.location.toPlainText() == dialog.location.toolTip() == str(dependency_directory())
        button_rectangles = []
        for button in dialog.findChildren(QPushButton):
            if not button.isVisibleTo(dialog):
                continue
            option = QStyleOptionButton()
            option.initFrom(button)
            option.text = button.text()
            area = button.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, button)
            assert area.width() >= button.fontMetrics().horizontalAdvance(button.text()), (
                locale, button.text(), area.width()
            )
            rectangle = QRect(button.mapTo(dialog, QPoint()), button.size())
            assert dialog.rect().contains(rectangle), (locale, button.text(), rectangle)
            assert not any(rectangle.intersects(other) for other in button_rectangles), (
                locale, button.text(), rectangle
            )
            button_rectangles.append(rectangle)
        if capture_dir:
            dialog.resize(900, 640)
            app.processEvents()
            assert dialog.grab().save(str(Path(capture_dir) / f"dependencies-{locale}.png"))
        dialog.close()
        dialog.deleteLater()
        app.processEvents()
    print("PASS: QGIS locale, legacy preference, hot retranslation and button widths in en/es/pt")


def main():
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False)
    app.initQgis()
    check_language_and_layout(app)
    check_dependency_python()
    check_missing_pip()
    check_pyarrow_matches_host_numpy()
    check_core_install_excludes_geosoft()
    blocker = MissingXMLDependency()
    saved = {key: sys.modules.pop(key) for key in list(sys.modules)
             if key == "defusedxml" or key.startswith("defusedxml.")}
    sys.meta_path.insert(0, blocker)
    try:
        from TerraWorkbench import classFactory
        from TerraWorkbench.qgis_plugin.data_import import read_sidecar_metadata
        from TerraWorkbench.embedded_qpip.manager import dependency_directory, RequirementStatus
        from TerraWorkbench.ui.dependency_dialog import _status_html
        from TerraWorkbench.ui.i18n import set_language, text
        from packaging.requirements import Requirement
        from qgis.PyQt.QtWidgets import QTextBrowser
        from types import SimpleNamespace
        from qgis.PyQt.QtWidgets import QMainWindow

        window = QMainWindow()
        plugin = classFactory(SimpleNamespace(mainWindow=lambda: window))
        assert plugin.provider is None
        with tempfile.TemporaryDirectory(prefix="tw_bootstrap_") as folder:
            source = Path(folder) / "survey.grd"
            assert read_sidecar_metadata(source) == {}
            Path(str(source) + ".xml").write_text("<metadata/>", encoding="utf-8")
            try:
                read_sidecar_metadata(source)
            except QgsProcessingException as error:
                assert "dependency manager" in str(error)
            else:
                raise AssertionError("XML metadata must require the safe parser")
            appdata = Path(folder) / "appdata"
            (appdata / "QGIS/QGIS3/profiles/default").mkdir(parents=True)
            custom = Path(folder) / "custom/profiles/clean"
            custom.mkdir(parents=True)
            with patch.dict(os.environ, {"APPDATA": str(appdata)}), patch.object(
                QgsApplication, "qgisSettingsDirPath", return_value=str(custom)
            ):
                version = f"{sys.version_info.major}.{sys.version_info.minor}"
                assert dependency_directory() == custom / f"python/dependencies/TerraWorkbench/{version}"
            browser = QTextBrowser()
            status = RequirementStatus(Requirement("harmonica>=0.7,<0.8"), None, False)
            for locale, label in (("en", "Missing"), ("es", "Falta"), ("pt", "Ausente")):
                set_language(locale)
                browser.setHtml("<table>" + _status_html([status]) + "</table>")
                assert "<0.8" in browser.toPlainText(), browser.toPlainText()
                assert label in browser.toPlainText(), browser.toPlainText()
            browser.close()
            set_language("pt")
            for suffix in ("added to the map", "written to disk"):
                message = text(f"Completed 2 filter(s). The final result was {suffix}.", "")
                assert "The final result" not in message, message
                assert "O resultado final" in message, message
        print("PASS: plugin factory loads without defusedxml; XML requires safe dependency setup")
        print("PASS: custom-profile dependency isolation and translated complete requirement ranges")
    finally:
        sys.meta_path.remove(blocker)
        sys.modules.update(saved)
        app.exitQgis()


def check_dependency_python():
    from TerraWorkbench.embedded_qpip import manager

    profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    isolated = Path(os.environ["QGIS_CUSTOM_CONFIG_PATH"]).resolve()
    assert profile.is_relative_to(isolated), profile
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert manager.dependency_directory() == profile / "python/dependencies/TerraWorkbench" / version
    result = subprocess.run(
        [manager.python_command(), "-c", "import sys; print(sys.version.split()[0])"],
        check=True, capture_output=True, text=True, timeout=15,
    )
    assert result.stdout.strip() == sys.version.split()[0]
    print(f"PASS: isolated profile and executable for Python {version}")


def check_missing_pip():
    from packaging.requirements import Requirement
    from TerraWorkbench.embedded_qpip import manager
    from TerraWorkbench.ui.i18n import set_language

    status = manager.RequirementStatus(Requirement("harmonica>=0.7,<0.8"), None, False)
    with (
        patch.object(manager, "dependency_status", return_value=(status,)),
        patch.object(manager, "QMessageBox") as prompt,
        patch.object(manager.importlib.util, "find_spec", return_value=None) as find_spec,
        patch.object(manager, "PipInstallProgressDialog") as progress,
        patch.object(manager, "dependency_directory") as dependency_directory,
    ):
        for language, message in (
            ("en", "This QGIS Python installation is missing pip."),
            ("es", "A esta instalación de Python de QGIS le falta pip."),
            ("pt", "Falta pip nesta instalação do Python do QGIS."),
        ):
            set_language(language)
            assert not manager.install_requirements()
            find_spec.assert_called_with("pip")
            assert prompt.warning.call_args.args[2].startswith(message)
        assert prompt.warning.call_count == 3
        prompt.question.assert_not_called()
        dependency_directory.assert_not_called()
        progress.assert_not_called()
    print("PASS: missing pip message in en/es/pt before profile writes or child processes")


def check_pyarrow_matches_host_numpy():
    from TerraWorkbench.embedded_qpip import manager

    def accepts(numpy_version):
        with patch.object(manager.metadata, "version", return_value=numpy_version):
            requirement = next(item for item in manager.read_requirements() if item.name == "pyarrow")
        return requirement.specifier.contains("25.0.1"), requirement.specifier.contains("26.0.1")

    assert accepts("1.26.4") == (True, False)
    assert accepts("2.5.5") == (True, True)
    print("PASS: PyArrow 26 is requested only with NumPy 2 or later")


def check_core_install_excludes_geosoft():
    from packaging.requirements import Requirement
    from TerraWorkbench.embedded_qpip import manager

    statuses = tuple(
        manager.RequirementStatus(Requirement(requirement), None, False)
        for requirement in ("harmonica>=0.7,<0.8", "geosoft>=2024.2,<2025")
    )
    for force_all in (False, True):
        progress = Mock()
        progress.return_value.execute.return_value = (1, True, "")
        with (
            patch.object(manager, "dependency_status", return_value=statuses),
            patch.object(manager.importlib.util, "find_spec", return_value=object()),
            patch.object(manager, "QMessageBox") as prompt,
            patch.object(manager, "PipInstallProgressDialog", progress),
            tempfile.TemporaryDirectory() as target,
            patch.object(manager, "dependency_directory", return_value=Path(target)),
        ):
            prompt.question.return_value = prompt.StandardButton.Yes
            assert not manager.install_requirements(force_all=force_all)
        progress.assert_called_once()
        assert progress.call_args.args[1] == ["harmonica<0.8,>=0.7"]
    print("PASS: core installation and reinstall leave Geosoft to the GDB flow")


if __name__ == "__main__":
    main()
