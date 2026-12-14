"""Read QGIS's existing plugin catalogue and open its Plugin Manager."""

def catalog_entries():
    try:
        from pyplugin_installer.installer_data import plugins

        return plugins.all()
    except (ImportError, AttributeError, RuntimeError):
        return {}


def repository_install(entries, name="TerraWorkbench"):
    """Infer a managed install from the merged catalogue when available.

    QGIS 3.44 does not record the origin of an installed ZIP. A ZIP also listed
    in a configured repository appears identical in the merged catalogue.
    """
    return any(key.casefold() == name.casefold() and row.get("installed")
               and row.get("zip_repository") and not row.get("readonly")
               for key, row in entries.items())


def available_upgrades(entries, names):
    for key, row in entries.items():
        name = names.get(key.casefold())
        if name and row.get("status") == "upgradeable":
            current = row.get("version_installed")
            available = row.get("version_available_stable") or row.get("version_available")
            if current and available:
                yield name, current, available, row.get("changelog") or ""


def open_plugin_manager(iface, name):
    manager = iface.pluginManagerInterface()
    try:
        from pyplugin_installer.installer import pluginInstaller
    except ImportError:
        pass
    else:
        if pluginInstaller is not None:
            pluginInstaller.exportRepositoriesToManager()
            pluginInstaller.exportPluginsToManager()
    try:
        manager.showPluginManager(0, name)
    except TypeError:
        from qgis.PyQt.QtCore import QTimer
        from qgis.PyQt.QtWidgets import QApplication, QLineEdit

        # QGIS 3.44 enters a modal event loop. Fill its filter when it opens.
        def filter_catalogue():
            dialog = QApplication.activeModalWidget()
            if dialog is not None and dialog.inherits("QgsPluginManager"):
                field = dialog.findChild(QLineEdit, "leFilter")
                if field is not None:
                    field.setText(name)

        QTimer.singleShot(0, filter_catalogue)
        manager.showPluginManager(0)
