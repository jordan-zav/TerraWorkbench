"""Local, language-aware chapter reader; usable directly through offscreen API."""

from collections import deque
import json
from pathlib import Path

from qgis.PyQt.QtCore import QTimer, QUrl
from qgis.PyQt.QtGui import (
    QDesktopServices, QImage, QImageReader, QTextCharFormat, QTextCursor,
    QTextDocument, QTextFormat, QTextImageFormat, QTextOption,
)
from qgis.PyQt.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QTextBrowser,
    QSizePolicy,
)

from ._paths import (
    IMAGE_SUFFIXES, PLUGIN_ROOT, public_document_url, public_inline_image_url,
)
from .i18n import language
from .manual_image_network import ManualImageRequest, decode_image
from .manual_images import figure_placeholder, profile_image_cache

INTERNET_NOTICE = {
    "en": "Manual and guide text works offline. Figures load from the public repository or the local cache.",
    "es": "El texto del manual y las guías funciona sin conexión. Las figuras se cargan del repositorio público o de la caché local.",
    "pt": "O texto do manual e dos guias funciona off-line. As figuras são carregadas do repositório público ou do cache local.",
}
FIGURE_URL = QTextFormat.Property.UserProperty + 1
FIGURE_CAPTION = QTextFormat.Property.UserProperty + 2
MAX_REQUESTS = 4


def _image_path(url):
    if url.isLocalFile() and not url.host():
        path = Path(url.toLocalFile()).resolve()
        if PLUGIN_ROOT in path.parents and path.suffix.lower() in IMAGE_SUFFIXES:
            return path
    return None


class ResponsiveManualBrowser(QTextBrowser):
    """Fit images to the viewport; use a legible vertical architecture on narrow screens."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cache = profile_image_cache()
        self._pending = deque()
        self._requests = {}
        self._pump_timer = QTimer(self)
        self._pump_timer.setSingleShot(True)
        self._pump_timer.timeout.connect(self._pump_images)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self.fit_images)

    def loadResource(self, kind, url):
        if kind == QTextDocument.ResourceType.ImageResource:
            path = _image_path(url)
            if path is None or not path.is_file():
                return None
        return super().loadResource(kind, url)

    def _fragments(self):
        block = self.document().begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid():
                    yield fragment
                iterator += 1
            block = block.next()

    def _selection(self, position, length):
        cursor = QTextCursor(self.document())
        cursor.setPosition(position)
        cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
        return cursor

    def set_document(self, path, content, manifest, locale):
        self._pending.clear()
        active = list(self._requests.values())
        self._requests.clear()
        for transfer in active:
            transfer.cancel()
        self.document().setBaseUrl(QUrl.fromLocalFile(str(path.parent) + "/"))
        if path.suffix.lower() != ".md":
            self.setPlainText(content)
            return
        self.setMarkdown(content)
        placeholders = []
        downloads = {}
        for fragment in self._fragments():
            fmt = fragment.charFormat()
            if not fmt.isImageFormat():
                continue
            url = self.document().baseUrl().resolved(QUrl(fmt.toImageFormat().name()))
            image_path = _image_path(url)
            if image_path is not None and image_path.is_file():
                continue
            target = inline_url = None
            if image_path is not None:
                relative = image_path.relative_to(PLUGIN_ROOT).as_posix()
                target = public_document_url(relative, manifest) if relative in manifest else None
                inline_url = public_inline_image_url(relative, manifest)
            filename = url.fileName() or fmt.toImageFormat().name()
            caption = fmt.stringProperty(QTextFormat.Property.ImageAltText).strip() or filename
            label, target = figure_placeholder(caption, filename, target, locale)
            placeholders.append((fragment.position(), fragment.length(), caption, label, target, inline_url))
            if inline_url:
                downloads[inline_url] = None
        for position, length, caption, label, target, inline_url in reversed(placeholders):
            fmt = QTextCharFormat()
            fmt.setBackground(self.palette().midlight())
            if target:
                fmt.setAnchor(True)
                fmt.setAnchorHref(target)
                fmt.setForeground(self.palette().link())
                fmt.setFontUnderline(True)
            if inline_url:
                fmt.setProperty(FIGURE_URL, inline_url)
                fmt.setProperty(FIGURE_CAPTION, caption)
            self._selection(position, length).insertText(f"\u00a0 {label} \u00a0", fmt)
        self._pending.extend(downloads)
        self.fit_images()
        self._schedule_images()

    def _schedule_images(self):
        if self.isVisible() and self._pending and len(self._requests) < MAX_REQUESTS:
            self._pump_timer.start(0)

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_images()

    def _pump_images(self):
        if not self.isVisible():
            return
        for _ in range(min(MAX_REQUESTS - len(self._requests), len(self._pending))):
            url = self._pending.popleft()
            image = decode_image(self._cache.get(url))
            if image.isNull():
                transfer = ManualImageRequest(url, self)
                self._requests[url] = transfer
                transfer.completed.connect(self._image_received)
            else:
                self._insert_image(url, image)
        self._schedule_images()

    def _image_received(self, url, data):
        if self._requests.get(url) is not self.sender():
            return
        del self._requests[url]
        image = decode_image(data)
        if not image.isNull():
            self._cache.put(url, data)
            self._insert_image(url, image)
        self._schedule_images()

    def _insert_image(self, url, image):
        resource = QUrl("tw-manual-image:" + url)
        self.document().addResource(QTextDocument.ResourceType.ImageResource, resource, image)
        replacements = [
            (fragment.position(), fragment.length(), fragment.charFormat().stringProperty(FIGURE_CAPTION))
            for fragment in self._fragments()
            if fragment.charFormat().stringProperty(FIGURE_URL) == url
        ]
        for position, length, caption in reversed(replacements):
            fmt = QTextImageFormat()
            fmt.setName(resource.toString())
            fmt.setProperty(QTextFormat.Property.ImageAltText, caption)
            self._selection(position, length).insertImage(fmt)
        self._fit_timer.start(0)

    def fit_images(self):
        if getattr(self, "_fitting_images", False):
            return
        self._fitting_images = True
        try:
            document = self.document()
            available = max(100, self.viewport().width() - 2 * document.documentMargin() - 4)
            block = document.begin()
            while block.isValid():
                iterator = block.begin()
                while not iterator.atEnd():
                    fragment = iterator.fragment()
                    if fragment.isValid() and fragment.charFormat().isImageFormat():
                        image = fragment.charFormat().toImageFormat()
                        url = document.baseUrl().resolved(QUrl(image.name()))
                        path = _image_path(url)
                        size = self._image_size(document, url, path, available, image)
                        if size is not None and not size.isEmpty():
                            width = min(size.width(), available)
                            image.setWidth(width)
                            image.setHeight(width * size.height() / size.width())
                            if fragment.charFormat() != image:
                                self._selection(fragment.position(), fragment.length()).setCharFormat(image)
                    iterator += 1
                block = block.next()
            document.setTextWidth(self.viewport().width())
        finally:
            self._fitting_images = False

    @staticmethod
    def _image_size(document, url, path, available, image):
        if url.scheme() == "tw-manual-image":
            cached = document.resource(QTextDocument.ResourceType.ImageResource, url)
            return cached.size() if isinstance(cached, QImage) else None
        if path is None:
            return None
        if path.name in ("arquitectura.svg", "arquitectura_compacta.svg"):
            variant = "arquitectura_compacta.svg" if available < 1120 else "arquitectura.svg"
            path = path.with_name(variant)
        image.setName(QUrl.fromLocalFile(str(path)).toString())
        return QImageReader(str(path)).size()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_images()


class FullManualWidget(QWidget):
    """Read all 31 chapters without changing user preferences or launching apps."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_chapter = "01"
        self.locale = language()
        self.current_path = None
        self.public_files = frozenset(
            (PLUGIN_ROOT / "public_manifest.txt").read_text(encoding="utf-8").splitlines()
        )
        self.chapters = json.loads(
            (PLUGIN_ROOT / "docs/manuals/_meta/coverage.json").read_text(
                encoding="utf-8"
            )
        )
        self.path_migrations = json.loads(
            (PLUGIN_ROOT / "docs/path_migrations.json").read_text(encoding="utf-8")
        )
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.title = QLabel()
        self.locale_combo = QComboBox()
        for label, key in (("English", "en"), ("Español", "es"), ("Português", "pt")):
            self.locale_combo.addItem(label, key)
        self.chapter_combo = QComboBox()
        self.chapter_combo.setMinimumContentsLength(12)
        self.chapter_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.chapter_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        controls.addWidget(self.title)
        controls.addWidget(self.locale_combo)
        controls.addWidget(self.chapter_combo, 1)
        layout.addLayout(controls)
        self.browser = ResponsiveManualBrowser()
        option = self.browser.document().defaultTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.browser.document().setDefaultTextOption(option)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(self.open_link)
        layout.addWidget(self.browser, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.locale_combo.currentIndexChanged.connect(self._language_selected)
        self.chapter_combo.currentIndexChanged.connect(self._chapter_selected)
        self.retranslate(self.locale)

    def retranslate(self, locale=None):
        self.locale = locale or language()
        self.title.setText(
            {"en": "Complete manual", "es": "Manual completo", "pt": "Manual completo"}[
                self.locale
            ]
        )
        self.note.setText(INTERNET_NOTICE[self.locale])
        self.locale_combo.blockSignals(True)
        self.locale_combo.setCurrentIndex(self.locale_combo.findData(self.locale))
        self.locale_combo.blockSignals(False)
        self.chapter_combo.blockSignals(True)
        self.chapter_combo.clear()
        for chapter in self.chapters:
            key = chapter["file"][:2]
            self.chapter_combo.addItem(
                key + " · " + chapter["titles"][self.locale], key
            )
        self.chapter_combo.setCurrentIndex(
            self.chapter_combo.findData(self.current_chapter)
        )
        self.chapter_combo.blockSignals(False)
        self.set_chapter_id(self.current_chapter)

    def _language_selected(self, *_):
        self.retranslate(self.locale_combo.currentData())

    def _chapter_selected(self, *_):
        key = self.chapter_combo.currentData()
        if key:
            self.set_chapter_id(key)

    def set_chapter_id(self, chapter_id):
        chapter = next(
            (c for c in self.chapters if c["file"].startswith(str(chapter_id) + "_")),
            None,
        )
        if chapter is None:
            raise ValueError("Unknown manual chapter ID")
        self.current_chapter = str(chapter_id)
        self.chapter_combo.blockSignals(True)
        self.chapter_combo.setCurrentIndex(
            self.chapter_combo.findData(self.current_chapter)
        )
        self.chapter_combo.blockSignals(False)
        filename = chapter.get("localized_files", {}).get(self.locale, chapter["file"])
        self.load_document(PLUGIN_ROOT / "docs/manuals" / self.locale / filename)

    def load_document(self, path):
        path = Path(path).resolve()
        if PLUGIN_ROOT not in path.parents:
            raise ValueError("Document outside package or above the reader byte budget")
        if not path.is_file():
            self._open_public(path)
            return
        if path.stat().st_size > 2 * 1024**2:
            raise ValueError("Document outside package or above the reader byte budget")
        self.current_path = path
        text = path.read_text(encoding="utf-8")
        self.browser.set_document(path, text, self.public_files, self.locale)

    def _local_target(self, url):
        resolved = QUrl.fromLocalFile(str(self.current_path)).resolved(url)
        if not resolved.isLocalFile() or resolved.host():
            return None
        path = Path(resolved.toLocalFile()).resolve()
        if PLUGIN_ROOT not in path.parents:
            return None
        if not path.is_file():
            migrated = self.path_migrations.get(path.relative_to(PLUGIN_ROOT).as_posix())
            if migrated in self.public_files:
                destination = (PLUGIN_ROOT / migrated).resolve()
                if PLUGIN_ROOT in destination.parents:
                    return destination
        return path

    def _open_public(self, path, original=None):
        target = public_document_url(path.relative_to(PLUGIN_ROOT).as_posix(), self.public_files)
        if target is not None:
            url = QUrl(target)
            if original is not None and original.hasQuery():
                url.setQuery(original.query(QUrl.ComponentFormattingOption.FullyEncoded), QUrl.ParsingMode.StrictMode)
            if original is not None and original.hasFragment():
                url.setFragment(original.fragment(QUrl.ComponentFormattingOption.FullyEncoded), QUrl.ParsingMode.StrictMode)
            QDesktopServices.openUrl(url)

    def open_link(self, url):
        if url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)
            return
        if url.fragment() and not url.path():
            self.browser.scrollToAnchor(url.fragment())
            return
        if self.current_path is None:
            return
        path = self._local_target(url)
        if path is None:
            return
        if not path.is_file():
            self._open_public(path, url)
            return
        if path.suffix.lower() not in (".md", ".txt", ".py", ".json", ".csv"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        # Follow manual language links locally, without altering global settings.
        if (
            path.parent.name in ("en", "es", "pt")
            and path.parent.parent.name == "manuals"
        ):
            self.locale = path.parent.name
            is_chapter = any(
                chapter.get("localized_files", {}).get(self.locale, chapter["file"]) == path.name
                for chapter in self.chapters
            )
            if is_chapter:
                self.current_chapter = path.name[:2]
            self.retranslate(self.locale)
            if is_chapter:
                if url.fragment():
                    self.browser.scrollToAnchor(url.fragment())
                return
        self.load_document(path)
        if url.fragment():
            self.browser.scrollToAnchor(url.fragment())
