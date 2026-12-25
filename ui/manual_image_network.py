"""Bounded asynchronous downloads through the QGIS network manager."""

from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QImage, QImageReader
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest
from qgis.core import QgsNetworkAccessManager

from .manual_images import MAX_IMAGE_BYTES

REQUEST_TIMEOUT_MS = 8000
MAX_IMAGE_PIXELS = 16_000_000
MAX_DISPLAY_EDGE = 1600


def decode_image(data):
    if not data or len(data) > MAX_IMAGE_BYTES:
        return QImage()
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    if reader.format() not in (b"png", b"jpeg"):
        return QImage()
    size = reader.size()
    if size.isEmpty() or size.width() * size.height() > MAX_IMAGE_PIXELS:
        return QImage()
    edge = max(size.width(), size.height())
    if edge > MAX_DISPLAY_EDGE:
        reader.setScaledSize(size * (MAX_DISPLAY_EDGE / edge))
    return reader.read()


class ManualImageRequest(QObject):
    """Fetch one allowlisted URL supplied by the figure resolver."""

    completed = pyqtSignal(str, bytes)

    def __init__(self, url, parent):
        super().__init__(parent)
        self.url = url
        self.data = bytearray()
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute, QNetworkRequest.CacheLoadControl.AlwaysNetwork)
        request.setAttribute(QNetworkRequest.Attribute.CacheSaveControlAttribute, False)
        for attribute in (
            QNetworkRequest.Attribute.CookieLoadControlAttribute,
            QNetworkRequest.Attribute.CookieSaveControlAttribute,
            QNetworkRequest.Attribute.AuthenticationReuseAttribute,
        ):
            request.setAttribute(attribute, QNetworkRequest.LoadControl.Manual)
        request.setRawHeader(b"Accept", b"image/png, image/jpeg")
        request.setPriority(QNetworkRequest.Priority.LowPriority)
        self.reply = QgsNetworkAccessManager.instance().get(request)
        self.reply.setParent(self)
        self.reply.setReadBufferSize(64 * 1024)
        self.reply.readyRead.connect(self._read)
        self.reply.finished.connect(self._finish)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        if self.reply.isFinished():
            self.timeout.timeout.connect(self._finish)
            self.timeout.start(0)
        else:
            self.timeout.timeout.connect(self.reply.abort)
            self.timeout.start(REQUEST_TIMEOUT_MS)

    def cancel(self):
        self.reply.abort()

    def _read(self):
        self.data.extend(self.reply.read(MAX_IMAGE_BYTES + 1 - len(self.data)))
        if len(self.data) > MAX_IMAGE_BYTES:
            self.reply.abort()

    def _finish(self):
        self.timeout.stop()
        success = (
            self.reply.error() == QNetworkReply.NetworkError.NoError
            and self.reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) == 200
            and len(self.data) <= MAX_IMAGE_BYTES
        )
        data = b""
        if success:
            self.data.extend(self.reply.read(MAX_IMAGE_BYTES + 1 - len(self.data)))
            if len(self.data) <= MAX_IMAGE_BYTES:
                data = bytes(self.data)
        self.completed.emit(self.url, data)
        self.deleteLater()
