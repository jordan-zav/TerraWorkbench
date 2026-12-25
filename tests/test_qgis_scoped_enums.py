"""Keep the migrated enum aliases out of code shipped in the plugin ZIP."""

import ast
from pathlib import Path

from scripts.package_plugin import package_files


# Former flat aliases used by the plugin and common Processing/WKB aliases.
# Keep explicit names so methods, constructors and scoped enum types are allowed.
_FLAT_ENUMS = {
    "QComboBox": "AdjustToContents AdjustToMinimumContentsLengthWithIcon",
    "QDialog": "Accepted Rejected",
    "QDialogButtonBox": "AcceptRole ActionRole Cancel Close No Ok Yes",
    "QDoubleValidator": "ScientificNotation StandardNotation",
    "QEvent": "Close DragEnter DragMove Drop FontChange KeyPress MouseButtonPress MouseButtonRelease Resize StyleChange",
    "QEventLoop": "ExcludeUserInputEvents",
    "QFontDatabase": "FixedFont",
    "QFormLayout": "AllNonFixedFieldsGrow FieldRole SpanningRole WrapLongRows",
    "QHeaderView": "ResizeToContents Stretch",
    "QIODevice": "ReadOnly WriteOnly",
    "QImage": "Format_Grayscale8 Format_RGB32 Format_ARGB32",
    "QLocale": "FloatingPointShortest OmitGroupSeparator RejectGroupSeparator",
    "QMessageBox": "AcceptRole Cancel Close No Ok Question RejectRole Warning Yes",
    "QNetworkReply": "NoError",
    "QNetworkRequest": (
        "AlwaysNetwork AuthenticationReuseAttribute CacheLoadControlAttribute CacheSaveControlAttribute "
        "CookieLoadControlAttribute CookieSaveControlAttribute HttpStatusCodeAttribute LowPriority "
        "Manual ManualRedirectPolicy RedirectPolicyAttribute"
    ),
    "QPainter": "Antialiasing SmoothPixmapTransform TextAntialiasing",
    "QPalette": "Base Text",
    "QScrollArea": "NoFrame",
    "QSettings": "IniFormat NoError UserScope",
    "QSizePolicy": "Expanding Ignored Minimum Preferred",
    "QTableWidget": "NoEditTriggers NoSelection",
    "QTextCursor": "Document KeepAnchor",
    "QTextDocument": "ImageResource",
    "QTextFormat": "ImageAltText UserProperty",
    "QTextOption": "WrapAtWordBoundaryOrAnywhere",
    "QUrl": "FullyEncoded StrictMode",
    "Qgis": "Critical Info Success Warning",
    "QgsColorRampShader": "Discrete Interpolated",
    "QgsFeatureSink": "FastInsert",
    "QgsLayoutExporter": "Success",
    "QgsLayoutItemPage": "Landscape Portrait",
    "QgsLegendStyle": "Group Subgroup SymbolLabel Title",
    "QgsMapLayerProxyModel": "PolygonLayer RasterLayer",
    "QgsMapToolIdentify": "TopDownStopAtFirst",
    "QgsPalLayerSettings": "OrderedPositionsAroundPoint",
    "QgsProcessing": "TypeMapLayer TypeRaster TypeVector TypeVectorAnyGeometry TypeVectorLine TypeVectorPoint TypeVectorPolygon",
    "QgsProcessingAlgorithm": "FlagDeprecated FlagHideFromModeler FlagHideFromToolbox FlagNoThreading",
    "QgsProcessingParameterDefinition": "FlagAdvanced FlagHidden FlagOptional",
    "QgsProcessingParameterField": "Numeric",
    "QgsProcessingParameterFile": "Folder",
    "QgsProcessingParameterNumber": "Double Integer",
    "QgsRasterBandStats": "All",
    "QgsRasterLayer": "Removable",
    "QgsUnitTypes": "DistanceMeters",
    "QgsVectorFileWriter": "NoError",
    "QgsVertexMarker": "ICON_CROSS",
    "QgsWkbTypes": (
        "LineGeometry MultiLineString MultiPoint MultiPolygon NoGeometry NullGeometry Point PointGeometry "
        "Polygon PolygonGeometry Unknown UnknownGeometry"
    ),
    "Qt": (
        "AlignCenter AlignHCenter AlignLeft AlignRight AlignTop AlignVCenter ArrowCursor Checked CrossCursor "
        "DashLine DisplayRole EditRole ElideRight Horizontal IntersectClip ItemIsEditable KeepAspectRatio "
        "Key_Escape LeftButton NoBrush NoModifier NoPen PlainText RightButton RightDockWidgetArea "
        "ScrollBarAlwaysOff SmoothTransformation TextWordWrap Unchecked UserRole Vertical WA_DeleteOnClose WindowModal"
    ),
}
_FLAT_ENUMS = {owner: frozenset(members.split()) for owner, members in _FLAT_ENUMS.items()}


def _qt_or_qgis(path):
    return path.startswith(("qgis.", "PyQt5.", "PyQt6."))


def _flat_accesses(source):
    tree = ast.parse(source)
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            for item in node.names:
                path = f"{node.module}.{item.name}"
                if _qt_or_qgis(path):
                    aliases[item.asname or item.name] = path
        elif isinstance(node, ast.Import):
            for item in node.names:
                base = item.name if item.asname else item.name.split(".")[0]
                if _qt_or_qgis(item.name):
                    aliases[item.asname or base] = base

    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute):
            continue
        attributes = [node.attr]
        root = node.value
        while isinstance(root, ast.Attribute):
            attributes.append(root.attr)
            root = root.value
        if not isinstance(root, ast.Name):
            continue
        path = ".".join((aliases.get(root.id, root.id), *reversed(attributes)))
        owner = attributes[1] if len(attributes) > 1 else aliases.get(root.id, root.id).rsplit(".", 1)[-1]
        if _qt_or_qgis(path) and node.attr in _FLAT_ENUMS.get(owner, ()):
            yield node.lineno, f"{owner}.{node.attr}"


def test_flat_enum_guard_recognizes_aliases_and_qualified_imports():
    source = (
        "from qgis.PyQt.QtCore import Qt as QT\n"
        "from qgis.core import QgsProcessing as Processing, Qgis\n"
        "import qgis.core as core\n"
        "import qgis.PyQt.QtWidgets\n"
        "QT.Checked\n"
        "Processing.TypeVectorPoint\n"
        "core.QgsWkbTypes.PointGeometry\n"
        "qgis.PyQt.QtWidgets.QMessageBox.Yes\n"
        "Qgis.GeometryType.Point\n"
        "QT.CheckState.Checked\n"
        "core.QgsWkbTypes.geometryType\n"
    )
    assert list(_flat_accesses(source)) == [
        (5, "Qt.Checked"),
        (6, "QgsProcessing.TypeVectorPoint"),
        (7, "QgsWkbTypes.PointGeometry"),
        (8, "QMessageBox.Yes"),
    ]


def test_packaged_python_uses_scoped_enums():
    root = Path(__file__).resolve().parents[1]
    findings = [
        f"{path.relative_to(root)}:{line}: {name}"
        for path in package_files()
        if path.suffix == ".py"
        for line, name in _flat_accesses(path.read_text(encoding="utf-8-sig"))
    ]
    assert not findings, "\n".join(findings)
