"""Compact action menus for the integrated scene panel."""

from pathlib import Path

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QApplication, QDialog, QFileDialog, QHBoxLayout, QMenu, QPushButton

from .host_errors import host_error
from .i18n import text
from .scene_compare import SceneCompareDialog, compare_title, comparison as render_comparison
from .scene_dem_dialog import dem_title, obtain_dem
from .scene_depth import choose_depth, depth_title
from .scene_flight import choose_flight, flight_title
from .scene_interpretation import SceneInterpretation, tools
from .scene_layer_elevation import SceneLayerElevationDialog, elevation_title
from .scene_map_dialog import map_title
from .scene_terrain_cut import edit_terrain_cut, reverse_terrain_cut, set_terrain_cut, terrain_title
from .survey_dem_dialog import open_survey_dem, survey_dem_title


def add_scene_actions(layout, scene):
    def menu_button(row, label, tooltip):
        button = QPushButton(label)
        button.setToolTip(tooltip)
        menu = QMenu(button)
        menu.setToolTipsVisible(True)
        button.setMenu(menu)
        row.addWidget(button)
        return menu

    def action(menu, caption, callback):
        command = menu.addAction(caption, callback)
        command.setToolTip(caption)
        return command

    row = QHBoxLayout()
    add = menu_button(row, text("Add", "Agregar", "Adicionar"),
                      text("Add files, maps or fault ribbons", "Agregar archivos, mapas o cintas de falla",
                           "Adicionar arquivos, mapas ou faixas de falha"))
    action(add, text("Import files…", "Importar archivos…", "Importar arquivos…"), scene.choose_files)
    action(add, map_title(), scene.view_tools.place_map)
    dem = action(add, dem_title(), lambda: obtain_dem(scene, scene))
    survey_dem = action(add, survey_dem_title(), lambda: open_survey_dem(scene.iface, scene))
    action(add, text("Create fault ribbon…", "Crear cinta de falla…", "Criar faixa de falha…"),
           scene.view_tools.create_fault)
    row.addWidget(scene.view_tools)
    style = menu_button(row, text("Style", "Estilo", "Estilo"),
                        text("Style or elevate a layer", "Editar el estilo o la elevación de una capa",
                             "Editar o estilo ou a elevação de uma camada"))
    action(style, text("Selected element…", "Elemento seleccionado…", "Elemento selecionado…"), scene.edit_style)
    action(style, elevation_title(), lambda: SceneLayerElevationDialog(scene).exec())

    def toggle_labels(visible):
        scene.options.setdefault(("frame", "cage_labels"), {})["visible"] = visible
        scene.refresh_layers()

    labels = action(style, text("Show axis labels", "Mostrar etiquetas de ejes", "Mostrar rótulos dos eixos"),
                    toggle_labels)
    labels.setCheckable(True)
    style.aboutToShow.connect(lambda: labels.setChecked(
        scene.options.get(("frame", "cage_labels"), {}).get("visible", True)))

    interpret = menu_button(row, text("Interpret", "Interpretar", "Interpretar"),
                            text("Scene interpretation tools", "Herramientas de interpretación",
                                 "Ferramentas de interpretação"))
    export = menu_button(row, text("Export", "Exportar", "Exportar"),
                         text("Export the scene", "Exportar la escena", "Exportar a cena"))
    preview = action(export, text("Export image (PNG)…", "Exportar imagen (PNG)…", "Exportar imagem (PNG)…"),
                     lambda: export_preview(scene))
    comparison = action(export, compare_title(), lambda: export_comparison(scene))
    animation = action(export, text("Export animation…", "Exportar animación…", "Exportar animação…"),
                       scene.view_tools.animate)
    action(export, text("Copy 3D diagnostics", "Copiar diagnóstico 3D", "Copiar diagnóstico 3D"), scene.copy_diagnostics)
    export.addSeparator()
    web_caption = text("Export web scene (HTML)…", "Exportar escena web (HTML)…", "Exportar cena web (HTML)…")
    gltf_caption = text("Export glTF (.glb)…", "Exportar glTF (.glb)…", "Exportar glTF (.glb)…")
    web = action(export, web_caption, lambda: export_portable(scene, "html", web_caption))
    gltf = action(export, gltf_caption, lambda: export_portable(scene, "glb", gltf_caption))
    from .scene_point_export import point_export_title, start_point_export

    cloud = action(export, point_export_title(), lambda: start_point_export(scene))
    layout.addLayout(row)
    scene.interpretation = SceneInterpretation(scene, layout)
    action(interpret, text("Open preview…", "Abrir vista previa…", "Abrir prévia…"), scene.interpretation.open_preview)
    for mode, label in tools().items():
        action(interpret, label, lambda checked=False, key=mode: scene.interpretation.start(key))
    stop = action(interpret, text("Finish picking", "Terminar consulta", "Encerrar consulta"),
                  lambda: scene.interpretation.start())
    interpret.addSeparator()
    action(interpret, depth_title(), lambda: choose_depth(scene))
    action(interpret, flight_title(), lambda: choose_flight(scene))
    action(interpret, terrain_title() + "…", lambda: edit_terrain_cut(scene))
    reverse = action(interpret, text("Reverse terrain cut", "Invertir corte del terreno", "Inverter corte do terreno"),
                     lambda: reverse_terrain_cut(scene))
    clear = action(interpret, text("Restore terrain", "Restaurar terreno", "Restaurar terreno"),
                   lambda: set_terrain_cut(scene, None))

    def update_actions():
        populated = bool(scene.entries)
        for command in (*add.actions()[1:], preview, comparison, animation, web, gltf, cloud):
            command.setEnabled(populated or command in (dem, survey_dem))

    add.aboutToShow.connect(update_actions)
    export.aboutToShow.connect(update_actions)

    def update_interpretation():
        for command in interpret.actions():
            command.setEnabled(bool(scene.entries))
        cut = scene.view_tools.state.get("terrain_cut") or {}
        reverse.setEnabled(bool(cut.get("plane")))
        clear.setEnabled(bool(cut))
        stop.setEnabled(scene.interpretation.mode is not None)

    interpret.aboutToShow.connect(update_interpretation)


def export_portable(scene, extension, caption):
    from .scene_portable_export import start_portable_export

    start_portable_export(scene, extension, caption)


def export_preview(scene):
    from ..qgis_plugin.inversion_scene import capture_scene_image

    export_image(scene, "image", {}, lambda path, options: capture_scene_image(scene.canvas, path, **options))


def export_comparison(scene):
    from ..qgis_plugin.inversion_scene_image import save_png

    dialog = SceneCompareDialog(scene)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        export_image(scene, "comparison", {"width": 24., "height": 14.}, lambda path, options: save_png(
            render_comparison(scene, dialog.panels(), **options), path))
    dialog.deleteLater()


def export_image(scene, name, defaults, save):
    """Ask for the size and the file, and keep the options with the scene."""
    from .scene_image_dialog import SceneImageDialog, image_arguments

    dialog = SceneImageDialog(scene, defaults | (scene.view_tools.state.get(name) or {}))
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    options = dialog.options()
    dialog.deleteLater()
    if not accepted:
        return
    filename, _ = QFileDialog.getSaveFileName(scene, text("Export image", "Exportar imagen", "Exportar imagem"),
                                              "", "PNG (*.png)")
    if not filename:
        return
    scene.view_tools.state[name] = options
    path = Path(filename)
    path = path if path.suffix.lower() == ".png" else path.with_suffix(".png")
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        save(path, image_arguments(options))
    except (ValueError, OSError, RuntimeError, MemoryError) as error:
        scene.render_error(host_error(error))
    finally:
        QApplication.restoreOverrideCursor()
