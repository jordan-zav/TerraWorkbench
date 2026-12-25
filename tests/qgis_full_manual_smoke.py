"""Read all locales, local links and packaged figures without desktop control."""
# The worktree package must be bound before importing its host-facing modules.
# ruff: noqa: E402

import os
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

try:
    from tests.manual_network_fixture import raw_docs_base
except ModuleNotFoundError:
    from manual_network_fixture import raw_docs_base

SOURCE = Path(__file__).resolve().parents[1]
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'TerraWorkbench', ROOT/'__init__.py', submodule_search_locations=[str(ROOT)]
)
package = importlib.util.module_from_spec(spec)
sys.modules['TerraWorkbench'] = package
spec.loader.exec_module(package)

from qgis.PyQt.QtCore import QIODevice, QSettings, QCoreApplication, QTimer, QUrl
from qgis.PyQt.QtGui import QFont, QFontDatabase, QImage, QTextDocument
from qgis.PyQt.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from qgis.PyQt.QtTest import QTest
from qgis.core import QgsApplication, QgsNetworkAccessManager, Qgis
from TerraWorkbench.ui import full_manual
from TerraWorkbench.ui.full_manual import FullManualWidget
from TerraWorkbench.ui.i18n import set_language, language
from TerraWorkbench.ui._paths import PLUGIN_ROOT, PUBLIC_DOCS_BASE_URL
from TerraWorkbench.ui.manual_images import profile_image_cache
from TerraWorkbench.ui.settings_dialog import SettingsDialog


class SimulatedReply(QNetworkReply):
    def __init__(self, request, data, parent):
        super().__init__(parent)
        self.setRequest(request)
        self.setUrl(request.url())
        self.data = data
        self.open(QIODevice.OpenModeFlag.ReadOnly | QIODevice.OpenModeFlag.Unbuffered)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.deliver)
        self.timer.start(25)

    def deliver(self):
        if self.data:
            self.setAttribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute, 200)
            self.readyRead.emit()
        else:
            self.setError(QNetworkReply.NetworkError.HostNotFoundError, "Simulated offline")
        self.setFinished(True)
        self.finished.emit()

    def abort(self):
        if not self.isFinished():
            self.timer.stop()
            self.setError(QNetworkReply.NetworkError.OperationCanceledError, "Canceled")
            self.setFinished(True)
            self.finished.emit()

    def bytesAvailable(self):
        return len(self.data) + super().bytesAvailable()

    def readData(self, size):
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


class SimulatedNetwork(QNetworkAccessManager):
    def __init__(self):
        super().__init__()
        self.responses = {}
        self.requests = []

    def get(self, request):
        url = request.url().toString()
        self.requests.append(QNetworkRequest(request))
        return SimulatedReply(request, self.responses.get(url, b""), self)

    def check_requests(self, base_url):
        # Assert from the Python smoke, where failures can report normally.
        manual_settings = (
            QNetworkRequest.Attribute.CookieLoadControlAttribute,
            QNetworkRequest.Attribute.CookieSaveControlAttribute,
            QNetworkRequest.Attribute.AuthenticationReuseAttribute,
        )
        for request in self.requests:
            url = request.url().toString()
            assert url.startswith(base_url), (url, base_url)
            assert request.attribute(QNetworkRequest.Attribute.RedirectPolicyAttribute) == QNetworkRequest.RedirectPolicy.ManualRedirectPolicy
            for setting in manual_settings:
                assert request.attribute(setting) == QNetworkRequest.LoadControl.Manual


def check_packaged_document_navigation(reader):
    manual = ROOT / "docs/manuals"
    documents = {path for locale in ("en", "es", "pt") for path in (manual / locale).glob("*.md")}
    links = {}
    for path in sorted(documents):
        reader.load_document(path)
        targets = set()
        block = reader.browser.document().begin()
        while block.isValid():
            fragment = block.begin()
            while not fragment.atEnd():
                fmt = fragment.fragment().charFormat()
                if fmt.isAnchor():
                    url = QUrl.fromLocalFile(str(path)).resolved(QUrl(fmt.anchorHref()))
                    if url.isLocalFile():
                        target = Path(url.toLocalFile()).resolve()
                        if target in documents:
                            targets.add(target)
                fragment += 1
            block = block.next()
        links[path] = targets

    for locale in ("en", "es", "pt"):
        pending = [ROOT / "docs" / "manuals" / locale / "README.md"]
        reached = set()
        while pending:
            path = pending.pop()
            if path not in reached:
                reached.add(path)
                pending.extend(links[path] - reached)
        assert reached == documents, (locale, sorted(documents - reached))
    print(f"All {len(documents)} packaged Markdown files are reachable from each locale")


def main():
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
    folder = Path(tempfile.mkdtemp(prefix="tw_manual_")).resolve()
    profile = folder / "qgis"
    profile.mkdir()
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = str(profile)
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(folder))
    QCoreApplication.setOrganizationName("TerraWorkbenchManualTest")
    QCoreApplication.setApplicationName("Offscreen")
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    if len(sys.argv) > 1:
        assert Qgis.QGIS_VERSION_INT == 34412, Qgis.QGIS_VERSION
        print("QGIS:", Qgis.QGIS_VERSION, "| profile:", QgsApplication.qgisSettingsDirPath())
        assert Path(QgsApplication.qgisSettingsDirPath()).resolve().is_relative_to(folder)
    if os.name == "nt" and "WINDIR" in os.environ:
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    network = SimulatedNetwork()
    with patch.object(QgsNetworkAccessManager, "instance", return_value=network):
        check_reader(app, folder, network)
    app.exitQgis()


def check_reader(app, folder, network):
    set_language("es")
    reader = FullManualWidget()
    assert reader.chapter_combo.count() == 31
    for locale in ("en", "pt", "es"):
        reader.retranslate(locale)
        for chapter in reader.chapters:
            reader.set_chapter_id(chapter["file"][:2])
            assert reader.current_path.parent.name == locale
            assert reader.current_path.name == chapter.get("localized_files", {}).get(locale, chapter["file"])
            assert reader.browser.toPlainText().strip()
        reader.set_chapter_id("01")
        for width in (800, 950, 1400):
            reader.resize(width, 1000)
            reader.show()
            app.processEvents()
            assert reader.width() == width
            assert reader.browser.horizontalScrollBar().maximum() == 0
            reader.grab().save(str(folder / f"manual-{locale}-{width}.png"))
        assert language() == "es", "Reader must not mutate global preferences"
    reader.set_chapter_id("01")
    reader.open_link(QUrl("../pt/01_inicio.md"))
    assert reader.locale == "pt" and reader.current_chapter == "01"
    reader.set_chapter_id("28")
    assert reader.chapter_combo.currentData() == "28"
    reader.open_link(QUrl("README.md"))
    reader.open_link(QUrl("../en/README.md"))
    assert reader.locale_combo.currentData() == "en"
    assert reader.current_path.name == "README.md"
    reader.open_link(QUrl("../pt/fuentes.md"))
    assert reader.locale_combo.currentData() == "pt"
    assert reader.current_path.name == "fontes.md"
    reader.open_link(QUrl("../../manual_es/README.md"))
    assert reader.current_path == ROOT / "docs/manuals/es/README.md"
    assert reader.locale == "es"
    reader.open_link(QUrl("../en/29_lineamientos.md"))
    assert reader.locale == "en"
    assert reader.current_path.name == "31_lineaments.md"
    assert reader.chapter_combo.currentData() == "31"
    reader.open_link(QUrl("../pt/29_lineamentos.md"))
    assert reader.current_path.name == "31_lineamentos.md"
    assert reader.locale == "pt"
    reader.open_link(QUrl("../en/31_lineaments.md"))
    reader.open_link(QUrl("29_visor_inversiones.md"))
    assert reader.current_path.name == "29_inversion_viewer.md"
    assert reader.chapter_combo.currentData() == "29"
    assert language() == "es"
    before = reader.current_path
    reader.open_link(QUrl("../../../../../../missing.md"))
    assert reader.current_path == before
    try:
        reader.load_document(folder / "outside.md")
    except ValueError:
        pass
    else:
        raise AssertionError("Reader accepted document outside package")
    assert PLUGIN_ROOT == ROOT
    if len(sys.argv) > 1:
        check_packaged_guides(reader, network, folder)
    else:
        reader.load_document(PLUGIN_ROOT / "docs/reference/api/pt.md")
        assert "Referência de API" in reader.browser.toPlainText()
        assert "Assinaturas, operações e docstrings em inglês" in reader.browser.toPlainText()
        reader.load_document(PLUGIN_ROOT / "docs/reference/api/en.md")
        assert "adaptive_terrain" in reader.browser.toPlainText()
    check_packaged_document_navigation(reader)
    reader.close()
    app.processEvents()
    del reader
    print(
        "Full manual: 93 chapter reads, language links, API links and settings isolation passed"
    )


def drain(browser):
    for _ in range(500):
        if not (browser._pending or browser._requests or browser._fit_timer.isActive()):
            return
        QTest.qWait(10)
    raise AssertionError("Image queue did not settle")


def check_packaged_guides(reader, network, folder):
    source_guides = SOURCE / "docs/guides"
    packaged_guides = ROOT / "docs/guides"
    expected = sorted(p.relative_to(source_guides) for p in source_guides.rglob("*.md"))
    assert len(expected) > 40
    assert sorted(p.relative_to(packaged_guides) for p in packaged_guides.rglob("*.md")) == expected
    assert (packaged_guides / "assets/transect/example/A/viewer_manifest.json").is_file()
    assert (packaged_guides / "assets/potential_structure/walkthrough-lines.json").is_file()
    assert not any(p.suffix.lower() in {".png", ".jpg", ".jpeg"} for p in (ROOT / "docs").rglob("*"))
    reader.hide()
    with patch.object(full_manual.QDesktopServices, "openUrl") as opened:
        for relative in expected:
            reader.load_document(packaged_guides / relative)
            assert reader.current_path == packaged_guides / relative
            assert reader.browser.toPlainText().strip(), relative
        reader.load_document(ROOT / "docs/manuals/_meta/coverage.json")
        assert json.loads(reader.browser.toPlainText())
        opened.assert_not_called()
    with patch.object(full_manual.QDesktopServices, "openUrl") as opened:
        reader.load_document(ROOT / "docs/manuals/en/README.md")
        old_catalogue = "../../reference/catalogues/qgis_en.md"
        reader.open_link(QUrl(old_catalogue))
        assert opened.call_args.args[0].toString() == PUBLIC_DOCS_BASE_URL + "docs/reference/catalogues/en/qgis.md"
    print(f"All {len(expected)} Markdown guides opened from the ZIP")

    browser = reader.browser
    reader.retranslate("en")
    reader.set_chapter_id("27")
    guide = "../../guides/en/gravity_workflow.md"
    assert guide in browser.toHtml()
    assert "offline" in reader.note.text()
    image = "guides/images/gravity-en-import.png"
    manual_image = "manuals/assets/en/release120-gravity.png"
    raw = raw_docs_base(PUBLIC_DOCS_BASE_URL)
    for relative in (image, manual_image):
        assert not (ROOT / "docs" / relative).exists()
        network.responses[raw + relative] = (SOURCE / "docs" / relative).read_bytes()

    reader.resize(1000, 900)
    reader.show()
    with patch.object(full_manual.QDesktopServices, "openUrl") as opened:
        browser.anchorClicked.emit(QUrl(guide))
        opened.assert_not_called()
    assert reader.current_path == packaged_guides / "en/gravity_workflow.md"
    assert "Import the CSV · View online" in browser.toPlainText()
    drain(browser)
    network.check_requests(raw)
    assert_inline_image(browser, raw + image)
    capture = Path(os.environ.get("TW_MANUAL_CAPTURE_DIR", folder))
    assert reader.grab().save(str(capture / "guia-imagen-en-linea.png"))

    network.responses.clear()
    before = len(network.requests)
    reader.set_chapter_id("27")
    reader.open_link(QUrl(guide))
    drain(browser)
    assert_inline_image(browser, raw + image)
    assert all(request.url().toString() != raw + image for request in network.requests[before:])
    assert profile_image_cache().path.is_relative_to(folder)
    settings = SettingsDialog()
    settings.clear_manual_cache.click()
    assert profile_image_cache().get(raw + image) is None
    assert settings.manual_cache_note.text()
    settings.close()

    reader.set_chapter_id("27")
    reader.open_link(QUrl(guide))
    drain(browser)
    assert "Import the CSV · View online" in browser.toPlainText()
    anchors = [
        fragment.charFormat() for fragment in browser._fragments()
        if fragment.charFormat().anchorHref() == raw + image
    ]
    assert anchors and anchors[0].background().color().isValid()
    # Packaged SVG diagrams stay visible offline. Only online figures become cards.
    images = [fragment.charFormat().toImageFormat().name() for fragment in browser._fragments()
              if fragment.charFormat().isImageFormat()]
    assert all(name.lower().endswith(".svg") for name in images), images
    assert reader.grab().save(str(capture / "guia-sin-conexion.png"))
    with patch.object(full_manual.QDesktopServices, "openUrl") as opened:
        browser.anchorClicked.emit(QUrl(anchors[0].anchorHref()))
        assert opened.call_args.args[0].toString() == raw + image
    network.responses[raw + manual_image] = (SOURCE / "docs" / manual_image).read_bytes()
    reader.set_chapter_id("11")
    drain(browser)
    assert_inline_image(browser, raw + manual_image)

    before = len(network.requests)
    browser.set_document(reader.current_path, "![External](https://example.invalid/remote.png)",
                         reader.public_files, reader.locale)
    drain(browser)
    assert browser.toPlainText().strip() == "External"
    assert len(network.requests) == before
    network.check_requests(raw)
    print("Simulated network, inline guide and manual figures, cache hit, settings clear and offline card passed")


def assert_inline_image(browser, url):
    resources = [
        QUrl(fragment.charFormat().toImageFormat().name()) for fragment in browser._fragments()
        if fragment.charFormat().isImageFormat()
    ]
    resource = QUrl("tw-manual-image:" + url)
    assert resource in resources, (resource, resources)
    image = browser.document().resource(QTextDocument.ResourceType.ImageResource, resource)
    assert isinstance(image, QImage) and not image.isNull()


if __name__ == "__main__":
    main()
