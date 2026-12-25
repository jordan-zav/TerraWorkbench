"""Project persistence and QGIS-native interchange for integrated 3D scenes."""

import json
import re
from dataclasses import asdict

from qgis.core import QgsProject, QgsVector3D, QgsVectorLayer, QgsWkbTypes
from qgis.PyQt.QtXml import QDomDocument

TAG = "terraWorkbenchIntegratedScene"
VERSION = 1
MODEL_PARTS = frozenset(("isosurfaces", "voxels", "vectors", "section", "blocks"))
DRILLHOLE_NAME = re.compile(r"\b(openlog|geoscience|drillholes?|boreholes?|downhole|collars?)\b", re.I)
OPENLOG_TRACE = re.compile(r"^(?:planned )?trace\s*-\s*\[", re.I)
NON_ASSAY_FIELD = re.compile(
    r"(?:^|_)(?:id|fid|hole|bhid|depth|from|to|length|x|y|z|easting|northing|elevation|azimuth|dip)(?:_|$)", re.I
)


def drillhole_color_fields(layer):
    """Propose a numeric assay field while keeping trace/collar records uniform."""
    if re.search(r"\b(?:trace|traces|collars?|trazas?)\b", layer.name(), re.I):
        return []
    fields = [field.name() for field in layer.fields()
              if field.isNumeric() and not NON_ASSAY_FIELD.search(field.name())]
    return sorted(fields, key=lambda name: not bool(re.search(r"grade|assay|ley|teor", name, re.I)))


def drillhole_layers(project):
    """Recognize plugin-marked layers and conventional drillhole Z layer names."""
    root = project.layerTreeRoot()
    for node in root.findLayers():
        layer = node.layer()
        if (not isinstance(layer, QgsVectorLayer) or not layer.isValid()
                or layer.customProperty("TerraWorkbench/scene3D", False)
                or not QgsWkbTypes.hasZ(layer.wkbType())
                or layer.geometryType() not in (QgsWkbTypes.GeometryType.PointGeometry, QgsWkbTypes.GeometryType.LineGeometry)):
            continue
        markers = [layer.providerType(), layer.name()]
        groups = []
        parent = node.parent()
        while parent is not None:
            groups.append(parent.name())
            parent = parent.parent()
        if (any("openlog" in key.casefold() or "geoscience" in key.casefold()
                for key in layer.customPropertyKeys())
                or any(DRILLHOLE_NAME.search(name.replace("_", " ").replace("-", " ")) for name in markers + groups)
                or OPENLOG_TRACE.match(layer.name())
                or (layer.name().casefold() in {"trace", "planned trace"}
                    and any(name.casefold() in {"effective", "planned"} for name in groups))
                or re.search(r"(?:openlog|geoscience)", layer.providerType(), re.I)):
            yield layer


def keep_native_view_document(project, document):
    """Keep the shared Qt DOM alive while the views manager owns its children."""
    project._tw_native_view_document = QDomDocument(document)


def detach_native_views(project, document):
    """Move out each view without leaving sibling links to discarded nodes.

    QGIS 3.44's manager moves its original elements in writeXml. Qt 5 can
    leave a next-sibling pointer behind when a parent dies. A later QGIS
    save then follows that pointer into unrelated or recursive project XML.
    """
    container = project.viewsManager().writeXml(document)
    views = []
    while not (view := container.firstChild()).isNull():
        container.removeChild(view)
        views.append(view.toElement())
    # Releasing the previous DOM is safe once the manager's views are detached.
    project._tw_native_view_document = QDomDocument(document) if views else None
    return views


def project_exaggerations(project, exclude=""):
    """Offer values from named native views without changing their settings."""
    from qgis._3d import Qgs3DMapSettings
    result = {}
    for view in detach_native_views(project, QDomDocument()):
        name = view.attribute("name")
        if name == exclude or name.startswith("TerraWorkbench-"):
            continue
        settings = view.firstChildElement("qgis3d")
        if settings.isNull():
            continue
        from qgis.core import QgsReadWriteContext
        config = Qgs3DMapSettings()
        config.readXml(settings, QgsReadWriteContext())
        value = config.terrainVerticalScale()
        if .1 <= value <= 20 and value != 1:
            result[name] = value
    return result


def pack_record(record, resolver):
    packed = {key: value for key, value in record.items()
              if key not in ("export_surfaces", "context", "color_state", "drape_state", "path")}
    packed["path"] = resolver.writePath(record["path"])
    if placement := record.get("map_placement"):
        if terrain := placement.get("terrain"):
            packed["map_placement"] = dict(placement, terrain=dict(terrain, path=resolver.writePath(terrain["path"])))
    for key in ("color_state", "drape_state"):
        packed[key] = asdict(record[key]) if record.get(key) is not None else None
    packed["context"] = {key: [*value[:3], asdict(value[3])]
                         for key, value in record.get("context", {}).items()}
    return packed


def unpack_record(packed, resolver):
    from ..terraworkbench_core.inversion_viewer import ColorState

    record = dict(packed, path=resolver.readPath(packed["path"]))
    if placement := packed.get("map_placement"):
        if terrain := placement.get("terrain"):
            record["map_placement"] = dict(placement, terrain=dict(terrain, path=resolver.readPath(terrain["path"])))
    record["units"] = record["units"].replace("g/cm3", "g/cm³")
    for key in ("color_state", "drape_state"):
        record[key] = ColorState(**packed[key]) if packed.get(key) is not None else None
    record["context"] = {key: (*value[:3], ColorState(**value[3]))
                         for key, value in packed.get("context", {}).items()}
    return record


def camera_state(canvas):
    from .inversion_scene import camera_controller

    controller = camera_controller(canvas)
    pose = controller.cameraPose()
    center = controller.lookingAtMapPoint()
    return [[center.x(), center.y(), center.z()], pose.distanceFromCenterPoint(),
            pose.pitchAngle(), pose.headingAngle()]


def restore_camera(canvas, state):
    from .inversion_scene import camera_controller

    center, distance, pitch, heading = state
    camera_controller(canvas).setLookingAtMapPoint(QgsVector3D(*center), distance, pitch, heading)


def write_scene_state(document, state):
    element = document.createElement(TAG)
    element.setAttribute("version", str(VERSION))
    element.appendChild(document.createTextNode(json.dumps(state, ensure_ascii=False, allow_nan=False)))
    document.documentElement().appendChild(element)


def rebase_closed_scene(state, resolver):
    """The closed view keeps absolute paths until the next project write."""
    entries = []
    for item in state["entries"]:
        record = dict(item["record"], path=resolver.writePath(item["record"]["path"]))
        if item.get("asset"):
            entries.append(dict(item, record=record, source=resolver.writePath(item["source"])))
            continue
        entries.append(dict(item, record=record,
                            source=resolver.writePath(item["source"]) if item["source"] else "",
                            manifest=resolver.writePath(item["manifest"]) if item["manifest"] else ""))
    return dict(state, entries=entries)


def read_scene_state(document):
    element = document.documentElement().firstChildElement(TAG)
    if element.isNull():
        return None
    if element.attribute("version") != str(VERSION):
        raise ValueError(element.attribute("version"))
    return json.loads(element.text())


def active_scene(iface):
    from qgis.PyQt import sip

    scene = getattr(iface.mainWindow(), "tw_integrated_scene", None)
    if scene is not None and not sip.isdeleted(scene) and scene.alive and not sip.isdeleted(scene.canvas):
        return scene
    return None


def project_group():
    from ..ui.i18n import text

    root = QgsProject.instance().layerTreeRoot()
    group = next((node for node in root.findGroups()
                  if node.customProperty("TerraWorkbench/integratedScene", False)), None)
    if group is None:
        group = root.addGroup(text("Integrated 3D scene layers", "Capas de la escena 3D integrada",
                                   "Camadas da cena 3D integrada"))
        group.setCustomProperty("TerraWorkbench/integratedScene", True)
    return group
