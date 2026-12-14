"""Localised plugin update notices with inert release notes."""

from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QTextCursor, QTextDocument
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QLabel, QTextBrowser, QVBoxLayout

from ..qgis_plugin.plugin_catalog import catalog_entries, open_plugin_manager, repository_install
from .i18n import text


class ReleaseNotes(QTextBrowser):
    def __init__(self, notes, parent=None):
        super().__init__(parent)
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._open_link)
        if notes.strip():
            features = QTextDocument.MarkdownFeature
            flags = getattr(QTextDocument, "MarkdownFeatures", features)
            self.document().setMarkdown(notes, flags(features.MarkdownDialectGitHub | features.MarkdownNoHTML))
            self.moveCursor(QTextCursor.MoveOperation.Start)
        else:
            self.setPlainText(text("No release notes available.", "No hay notas de la versión.",
                                   "Não há notas da versão."))

    def loadResource(self, resource_type, url):
        # QTextDocument must never fetch remote images or read local resources.
        return None

    @staticmethod
    def _open_link(url):
        if url.isValid() and url.scheme() in {"https", "http"} and url.host() and not url.userInfo():
            QDesktopServices.openUrl(url)


def version_label(name, current, available):
    return text("{name} {current} → {available} available", "{name} {current} → {available} disponible",
                "{name} {current} → {available} disponível").format(
                    name=name, current=current, available=available)


def update_label():
    return text("Update", "Actualizar", "Atualizar")


def _dialog(parent, name, current, available, notes):
    dialog = QDialog(parent)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle(text("{name} update", "Actualización de {name}",
                               "Atualização do {name}").format(name=name))
    dialog.resize(690, 400)
    layout = QVBoxLayout(dialog)
    heading = QLabel(version_label(name, current, available))
    heading.setTextFormat(Qt.TextFormat.PlainText)
    heading.setWordWrap(True)
    layout.addWidget(heading)
    layout.addWidget(ReleaseNotes(notes, dialog), 1)
    buttons = QDialogButtonBox(dialog)
    layout.addWidget(buttons)
    return dialog, buttons


def _action(dialog, buttons, caption, callback, *, primary=False):
    roles = QDialogButtonBox.ButtonRole
    button = buttons.addButton(caption, roles.AcceptRole if primary else roles.ActionRole)

    def clicked():
        dialog.close()
        callback()

    button.clicked.connect(clicked)


def show_release(iface, current, release, skip):
    name = "TerraWorkbench"
    dialog, buttons = _dialog(iface.mainWindow(), name, current, release.version, release.notes)
    if repository_install(catalog_entries()):
        _action(dialog, buttons, update_label(), lambda: open_plugin_manager(iface, name), primary=True)
    else:
        _action(dialog, buttons, text("View release on GitHub", "Ver release en GitHub", "Ver versão no GitHub"),
                lambda: QDesktopServices.openUrl(QUrl(release.url)), primary=True)
    _action(dialog, buttons, text("Do not notify for this version", "No avisar de esta versión",
                                  "Não avisar sobre esta versão"), lambda: skip(release.version))
    buttons.addButton(text("Remind me later", "Recordar después", "Lembrar mais tarde"),
                      QDialogButtonBox.ButtonRole.RejectRole)
    buttons.rejected.connect(dialog.reject)
    dialog.show()
    return dialog


def show_catalogue_release(iface, parent, name, current, available, notes):
    dialog, buttons = _dialog(parent, name, current, available, notes)
    _action(dialog, buttons, update_label(), lambda: open_plugin_manager(iface, name), primary=True)
    buttons.addButton(text("Close", "Cerrar", "Fechar"), QDialogButtonBox.ButtonRole.RejectRole)
    buttons.rejected.connect(dialog.reject)
    dialog.open()
    return dialog
