"""One asynchronous TerraWorkbench release check per QGIS session."""

from qgis.core import Qgis, QgsMessageLog, QgsNetworkAccessManager, QgsSettings
from qgis.PyQt.QtCore import QObject, QTimer, QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from .metadata_utils import plugin_version
from .update_release import MAX_BYTES, parse_release, release_outcome


AUTO_CHECK = "TerraWorkbench/checkForUpdates"
SKIPPED_VERSION = "TerraWorkbench/skippedUpdateVersion"
API = "https://api.github.com/repos/jordan-zav/TerraWorkbench/releases/latest"
TIMEOUT_MS = 4000


class UpdateCheck(QObject):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface = iface
        self.window = iface.mainWindow()
        self.settings = QgsSettings()
        self.reply = None
        self.dialog = None
        self.manual = False
        self.startup = QTimer(self, singleShot=True)
        self.startup.timeout.connect(self.check)
        self.deadline = QTimer(self, singleShot=True)
        self.deadline.timeout.connect(self._abort)

    def schedule(self):
        self.startup.start(1500)

    def check(self, manual=False):
        if not manual and not self.settings.value(AUTO_CHECK, True, type=bool):
            return
        if self.reply is not None:
            self.manual |= manual
            return
        # The main window survives disabling/re-enabling the Python plugin.
        if hasattr(self.window, "tw_update_result"):
            if manual:
                self._present(self.window.tw_update_result, manual=True)
            return
        self.window.tw_update_result = None
        self.manual = manual
        request = QNetworkRequest(QUrl(API))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", b"TerraWorkbench-QGIS")
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        self.reply = QgsNetworkAccessManager.instance().get(request)
        self.reply.setReadBufferSize(MAX_BYTES + 1)
        self.reply.readyRead.connect(self._limit_response)
        self.reply.finished.connect(self._finished)
        self.deadline.start(TIMEOUT_MS)

    def _limit_response(self):
        if self.reply.bytesAvailable() > MAX_BYTES:
            self._abort()

    def _abort(self):
        if self.reply is not None:
            self.reply.abort()

    def _finished(self):
        self.deadline.stop()
        reply, self.reply = self.reply, None
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                raise ValueError("Network error, timeout or rate limit")
            release = parse_release(status, bytes(reply.readAll()))
            self.window.tw_update_result = release
            self._present(release, manual=self.manual)
        except ValueError:
            self._log_unavailable()
        finally:
            reply.deleteLater()

    @staticmethod
    def _log_unavailable():
        from ..ui.i18n import text

        QgsMessageLog.logMessage(text(
            "Update check unavailable.", "No se pudo comprobar si hay actualizaciones.",
            "Não foi possível verificar se há atualizações."), "TerraWorkbench", Qgis.MessageLevel.Info)

    def _present(self, release, *, manual):
        from ..ui.i18n import text
        from ..ui.update_dialog import show_release

        current = plugin_version()
        skipped = self.settings.value(SKIPPED_VERSION, "", type=str)
        outcome = release_outcome(release, current, skipped, manual=manual)
        if outcome == "current":
            self.iface.messageBar().pushMessage("TerraWorkbench", text(
                "You already have the latest version.", "Ya tiene la última versión.",
                "Você já tem a versão mais recente."), Qgis.MessageLevel.Info, 5)
        if outcome == "update":
            if self.dialog is None:
                self.dialog = show_release(self.iface, current, release, self._skip)
                self.dialog.finished.connect(self._dialog_closed)
            else:
                self.dialog.raise_()

    def _skip(self, version):
        self.settings.setValue(SKIPPED_VERSION, version.split("+", 1)[0])

    def _dialog_closed(self):
        self.dialog = None

    def close(self):
        self.startup.stop()
        self.deadline.stop()
        if self.reply is not None:
            reply, self.reply = self.reply, None
            reply.finished.disconnect(self._finished)
            reply.readyRead.disconnect(self._limit_response)
            reply.abort()
            reply.deleteLater()
        if self.dialog is not None:
            self.dialog.close()
        self.deleteLater()
