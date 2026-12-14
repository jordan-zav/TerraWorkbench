"""Search the bundled practical handbook in English, Spanish and Portuguese."""

import unicodedata
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QFormLayout, QLineEdit, QListWidget, QSplitter, QTextBrowser, QVBoxLayout

from ._bridge import choices, repository_file, translated
from ..engine.i18n import translator

LANGUAGES = (("en", "English"), ("es", "Español"), ("pt", "Português"))


def searchable(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char))


class KnowledgeBaseDialog(QDialog):
    def __init__(self, parent=None, *, language=None):
        super().__init__(parent)
        self.resize(960, 620)
        layout = QVBoxLayout(self)
        fields = QFormLayout()
        layout.addLayout(fields)
        self.language = choices(fields, "EN / ES / PT", LANGUAGES, language or translator.language)
        self.query = QLineEdit()
        fields.addRow(self.query)
        split = QSplitter()
        layout.addWidget(split, 1)
        self.results = QListWidget()
        self.page = QTextBrowser()
        self.page.setOpenLinks(False)
        self.page.anchorClicked.connect(self.open_link)
        split.addWidget(self.results)
        split.addWidget(self.page)
        split.setStretchFactor(1, 3)
        self.language.currentIndexChanged.connect(self.refresh)
        self.query.textChanged.connect(self.search)
        self.results.currentRowChanged.connect(self.show_chapter)
        translator.language_changed.connect(self.set_language)
        self.refresh()

    def set_language(self, language):
        self.language.setCurrentIndex(self.language.findData(language))

    def refresh(self):
        language = self.language.currentData()
        self.setWindowTitle(translated(language, "Knowledge base", "Base de conocimiento", "Base de conhecimento"))
        self.query.setPlaceholderText(translated(language, "Search the handbook", "Buscar en el manual", "Buscar no manual"))
        source = repository_file(f"docs/handbook/{language}/handbook.md")
        self.chapters = []
        if source:
            text = source.read_text(encoding="utf-8")
            for index, section in enumerate(text.split("\n## ")):
                heading = section.split("\n", 1)[0].lstrip("# ")
                self.chapters.append((heading, section if index == 0 else "## " + section, searchable(section), source))
        guide = repository_file(f"docs/guides/{language}/inversion_transect.md")
        if guide:
            body = guide.read_text(encoding="utf-8")
            self.chapters.append((body.splitlines()[0].lstrip("# "), body, searchable(body), guide))
        if not self.chapters:
            self.results.clear()
            self.page.setPlainText(translated(language, "The bundled handbook is unavailable.",
                                              "El manual incluido no está disponible.",
                                              "O manual incluído está indisponível."))
            return
        self.search()

    def search(self):
        words = searchable(self.query.text()).split()
        self.matches = [(title, body, source) for title, body, index, source in self.chapters
                        if all(word in index for word in words)]
        self.results.clear()
        self.results.addItems([title for title, _, _ in self.matches])
        if self.matches:
            self.results.setCurrentRow(0)
        else:
            language = self.language.currentData()
            self.page.setPlainText(translated(language, "No matching chapters.", "Sin capítulos coincidentes.",
                                              "Nenhum capítulo encontrado."))

    def show_chapter(self, row):
        if row >= 0:
            _, body, source = self.matches[row]
            self.show_document(body, source)

    def show_document(self, body, source):
        document = self.page.document()
        document.setBaseUrl(QUrl.fromLocalFile(str(source)))
        document.setMarkdown(body)

    def open_link(self, link):
        target = self.page.document().baseUrl().resolved(link)
        if link.isRelative() and not link.path() and link.hasFragment():
            self.page.scrollToAnchor(link.fragment())
            return
        if target.isLocalFile():
            path = Path(target.toLocalFile())
            if path.suffix.lower() == ".md" and path.is_file():
                self.show_document(path.read_text(encoding="utf-8"), path)
                return
        QDesktopServices.openUrl(target)
