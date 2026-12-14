"""Show links and availability for external QGIS drillhole tools."""

from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QWidget

from ..qgis_plugin.plugin_catalog import available_upgrades, catalog_entries
from ..qgis_plugin.plugin_catalog import open_plugin_manager as _open_plugin_manager
from .i18n import text
from .update_dialog import show_catalogue_release, update_label, version_label


DRILLHOLE_PLUGINS = {"openlog": "OpenLog", "geoscience": "Geoscience"}


def plugin_states(api=None):
    if api is None:
        from qgis import utils as api
    api.updateAvailablePlugins()
    installed = set(api.available_plugins)
    return {name: ("active" if api.isPluginLoaded(key) else "installed" if key in installed else "missing")
            for key, name in DRILLHOLE_PLUGINS.items()}


def add_update_notices(layout, parent, iface):
    """Expose catalogue updates only while using drillhole integrations."""
    for name, current, available, notes in available_upgrades(catalog_entries(), DRILLHOLE_PLUGINS):
        row = QWidget(parent)
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        label = QLabel(version_label(name, current, available), row)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        box.addWidget(label, 1)
        if notes.strip():
            details = QPushButton(text("Release notes", "Notas de la versión", "Notas da versão"), row)
            details.clicked.connect(lambda checked=False, n=name, c=current, a=available, log=notes:
                                    show_catalogue_release(iface, parent, n, c, a, log))
            box.addWidget(details)
        update = QPushButton(update_label(), row)
        update.clicked.connect(lambda checked=False, n=name: _open_plugin_manager(iface, n))
        box.addWidget(update)
        layout.addWidget(row)


def add_plugin_information(form, parent, iface):
    descriptions = {
        "OpenLog": text(
            "Drillhole visualisation and management · GPL-2.0 or later · Optional paid Premium features",
            "Visualización y gestión de sondajes · GPL-2.0 o posterior · Funciones de pago opcionales",
            "Visualização e gestão de sondagens · GPL-2.0 ou posterior · Recursos Premium opcionais por assinatura"),
        "Geoscience": text(
            "Open-source tools for drillhole desurveying and 2D sections · GPL-3.0",
            "Cálculo de trayectorias de sondaje y secciones 2D · GPL-3.0",
            "Ferramentas livres para cálculo de trajetórias (desurvey) e seções 2D · GPL-3.0"),
    }
    statuses = {
        "active": text("Active", "Activo", "Ativo"),
        "installed": text("Installed, inactive", "Instalado, inactivo", "Instalado, inativo"),
        "missing": text("Not installed", "Sin instalar", "Não instalado"),
    }
    websites = {
        "OpenLog": ("https://apeiron.technology/openlog/",
                    text("OpenLog website", "Sitio web de OpenLog", "Site do OpenLog")),
        "Geoscience": ("https://plugins.qgis.org/plugins/geoscience/",
                       text("Geoscience on QGIS", "Geoscience en QGIS", "Geoscience no QGIS")),
    }
    manager_label = text("Open QGIS Plugin Manager", "Abrir el Administrador de complementos de QGIS",
                         "Abrir o Gerenciador de Complementos do QGIS")
    states = plugin_states()
    for name in DRILLHOLE_PLUGINS.values():
        group = QGroupBox(f"{name} · {statuses[states[name]]}", parent)
        card = QFormLayout(group)
        label = QLabel(descriptions[name], group)
        label.setWordWrap(True)
        card.addRow(label)
        url, caption = websites[name]
        website = QPushButton(caption, parent)
        website.clicked.connect(lambda checked=False, target=url: QDesktopServices.openUrl(QUrl(target)))
        manager = QPushButton(manager_label, parent)
        manager.clicked.connect(lambda checked=False, plugin=name: _open_plugin_manager(iface, plugin))
        card.addRow(website, manager)
        form.addRow(group)
    add_update_notices(form, parent, iface)
