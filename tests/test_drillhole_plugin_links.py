"""Exercise the two notice actions without starting QGIS or a browser."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def notice(monkeypatch):
    opened = Mock()
    schedule = SimpleNamespace(singleShot=lambda delay, callback: callback())

    class Button:
        def __init__(self, label, parent):
            self.label = label
            self.clicked = SimpleNamespace(connect=self.connect)

        def connect(self, callback):
            self.click = lambda: callback(False)

    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtCore",
                        SimpleNamespace(QUrl=lambda value: value, Qt=Mock(), QTimer=schedule))
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtGui",
                        SimpleNamespace(QDesktopServices=SimpleNamespace(openUrl=opened)))
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtWidgets",
                        SimpleNamespace(
                            QApplication=SimpleNamespace(activeModalWidget=lambda: None), QLineEdit=Mock(),
                            QHBoxLayout=Mock(), QWidget=Mock(),
                            QLabel=Mock(), QPushButton=Button,
                            QGroupBox=lambda title, parent: SimpleNamespace(title=title, form=Mock()),
                            QFormLayout=lambda group: group.form,
                        ))
    root = Path(__file__).resolve().parents[1]
    package = ModuleType("tw_notice_test")
    package.__path__ = [str(root)]
    package.__spec__ = importlib.util.spec_from_loader(package.__name__, loader=None, is_package=True)
    monkeypatch.setitem(sys.modules, package.__name__, package)
    monkeypatch.setitem(sys.modules, "tw_notice_test.ui.i18n", SimpleNamespace(text=Mock()))
    monkeypatch.setitem(sys.modules, "tw_notice_test.ui.update_dialog", SimpleNamespace(
        show_catalogue_release=Mock(), update_label=Mock(), version_label=Mock()))
    spec = importlib.util.spec_from_file_location("tw_notice_test.ui.drillhole_plugins", root / "ui/drillhole_plugins.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "catalog_entries", lambda: {})
    return module, opened


@pytest.mark.parametrize(("locale", "openlog", "geoscience", "manager"), [
    ("en", "OpenLog website", "Geoscience on QGIS", "Open QGIS Plugin Manager"),
    ("es", "Sitio web de OpenLog", "Geoscience en QGIS", "Abrir el Administrador de complementos de QGIS"),
    ("pt", "Site do OpenLog", "Geoscience no QGIS", "Abrir o Gerenciador de Complementos do QGIS"),
])
def test_notice_opens_external_pages_and_qgis_manager(notice, monkeypatch, locale, openlog, geoscience, manager):
    module, opened = notice
    monkeypatch.setattr(module, "text", lambda en, es, pt: {"en": en, "es": es, "pt": pt}[locale])
    monkeypatch.setattr(module, "plugin_states", lambda: {"OpenLog": "missing", "Geoscience": "active"})
    form = Mock()
    iface = Mock()
    module.add_plugin_information(form, None, iface)

    openlog_group, geoscience_group = [call.args[0] for call in form.addRow.call_args_list]
    assert openlog_group.title.startswith("OpenLog · ")
    assert geoscience_group.title.startswith("Geoscience · ")
    openlog_site, openlog_manager = openlog_group.form.addRow.call_args.args
    geoscience_site, geoscience_manager = geoscience_group.form.addRow.call_args.args
    assert (openlog_site.label, geoscience_site.label) == (openlog, geoscience)
    assert openlog_manager.label == geoscience_manager.label == manager
    openlog_site.click()
    geoscience_site.click()
    assert [call.args[0] for call in opened.call_args_list] == [
        "https://apeiron.technology/openlog/",
        "https://plugins.qgis.org/plugins/geoscience/",
    ]
    iface.pluginManagerInterface.assert_not_called()
    openlog_manager.click()
    geoscience_manager.click()
    calls = iface.pluginManagerInterface.return_value.showPluginManager.call_args_list
    assert [call.args for call in calls] == [(0, "OpenLog"), (0, "Geoscience")]


def test_older_qgis_fills_the_plugin_manager_filter(notice, monkeypatch):
    module, _ = notice
    field = Mock()
    dialog = SimpleNamespace(inherits=lambda name: name == "QgsPluginManager", findChild=lambda *_: field)
    qt = sys.modules["qgis.PyQt.QtWidgets"]
    monkeypatch.setattr(qt.QApplication, "activeModalWidget", lambda: dialog)
    calls = []
    manager = SimpleNamespace(showPluginManager=calls.append)
    module._open_plugin_manager(SimpleNamespace(pluginManagerInterface=lambda: manager), "OpenLog")
    assert calls == [0]
    field.setText.assert_called_once_with("OpenLog")
