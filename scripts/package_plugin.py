"""Validate and package TerraWorkbench for the official QGIS repository."""

from __future__ import annotations

import argparse
import ast
import configparser
import re
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "TerraWorkbench"
METADATA_PATH = ROOT / "metadata.txt"
DIST_DIR = ROOT / "dist"
MAX_PACKAGE_BYTES = 25 * 1024 * 1024
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?\Z")

REQUIRED_METADATA = (
    "name",
    "qgisMinimumVersion",
    "description",
    "about",
    "version",
    "author",
    "email",
    "repository",
)

PLUGIN_FILES = (
    "docs/validation/measured_gradiometry_inventory.md",
    "docs/guides/assets/potential_structure/walkthrough-lines.json",
    "docs/guides/assets/potential_structure/walkthrough-werner.tif",
    "docs/guides/assets/potential_structure/walkthrough-profile.json",
    "terraworkbench_core/potential_forward.py",
    "ui/potential_forward_editor.py",
    "algorithms/potential_structure.py",
    "terraworkbench_core/worms.py",
    "terraworkbench_core/depth_robustness.py",
    "terraworkbench_core/survey_properties.py",
    "ui/survey_properties_dialog.py",
    "terraworkbench_core/database_operations.py",
    "ui/database_structure_dialog.py",

    "terraworkbench_core/magmap_filters.py",
    "qgis_plugin/catalog_recipes.py",
    "terraworkbench_core/line_operations.py",
    "ui/database_tools_dialog.py",
    "scripts/run_notebooks.py",
    "scripts/prepare_kemess.py",
    "scripts/prepare_hydraulic_radiometry.py",
    "scripts/prepare_altiplano.py",
    "scripts/analyze_altiplano.py",
    "scripts/altiplano_qgis_products.py",
    "scripts/capture_altiplano.py",
    "scripts/verify_altiplano_products.py",
    "terraworkbench_core/channel_operations.py",
    "ui/channel_operation_dialog.py",
    "ui/channel_histogram_dialog.py",
    "ui/inversion_3d.py",
    "ui/integrated_scene.py",
    "ui/scene_view_tools.py",
    "ui/scene_animation.py",
    "ui/scene_drop_dialog.py",
    "ui/scene_dem_dialog.py",
    "ui/scene_element_style.py",
    "ui/scene_layer_elevation.py",
    "ui/scene_map_dialog.py",
    "ui/scene_map_edit.py",
    "ui/scene_map_style.py",
    "ui/scene_panel_actions.py",
    "ui/scene_portable_export.py",
    "ui/scene_point_export.py",
    "ui/scene_flight.py",
    "ui/scene_interpretation.py",
    "ui/scene_terrain_cut.py",
    "ui/survey_dem_dialog.py",
    "ui/survey_dem_report.py",
    "ui/grid_check_panel.py",
    "ui/grid_check_inputs.py",
    "ui/grid_check_lines.py",
    "ui/grid_check_line_form.py",
    "ui/survey_advice_panel.py",
    "ui/terrain_quality.py",
    "assets/runtime/scene_viewer.html",
    "ui/inversion_3d_context.py",
    "ui/inversion_3d_export.py",
    "ui/drillhole_plugins.py",
    "ui/update_dialog.py",
    "qgis_plugin/plugin_catalog.py",
    "qgis_plugin/update_check.py",
    "qgis_plugin/update_release.py",
    "qgis_plugin/inversion_scene.py",
    "qgis_plugin/integrated_scene_project.py",
    "qgis_plugin/inversion_scene_image.py",
    "qgis_plugin/inversion_cartography.py",
    "qgis_plugin/scene_context.py",
    "qgis_plugin/scene_flight.py",
    "qgis_plugin/scene_identify.py",
    "qgis_plugin/survey_dem.py",
    "qgis_plugin/survey_dem_raster.py",
    "qgis_plugin/survey_dem_source.py",
    "qgis_plugin/scene_clip_box.py",
    "qgis_plugin/scene_native_render.py",
    "qgis_plugin/scene_tubes.py",
    "ui/scene_image_dialog.py",
    "terraworkbench_core/scene_tubes.py",
    "terraworkbench_core/scene_levels.py",
    "terraworkbench_core/scene_depth.py",
    "qgis_plugin/scene_levels.py",
    "qgis_plugin/scene_depth.py",
    "qgis_plugin/scene_compare.py",
    "qgis_plugin/scene_script.py",
    "ui/scene_levels.py",
    "ui/scene_depth.py",
    "ui/scene_compare.py",
    "qgis_plugin/scene_drop_import.py",
    "qgis_plugin/scene_dem.py",
    "qgis_plugin/scene_drop_gx.py",
    "qgis_plugin/external_process.py",
    "qgis_plugin/scene_faults.py",
    "qgis_plugin/scene_planar.py",
    "qgis_plugin/scene_point_export.py",
    "qgis_plugin/scene_texture.py",
    "qgis_plugin/scene_element_style.py",
    "qgis_plugin/scene_layer_elevation.py",
    "qgis_plugin/scene_map_drape.py",
    "qgis_plugin/scene_map_render.py",
    "qgis_plugin/scene_raster_kind.py",
    "qgis_plugin/scene_raster_style.py",
    "qgis_plugin/scene_vector_z.py",
    "qgis_plugin/scene_point_scale.py",
    "qgis_plugin/scene_render_queue.py",
    "qgis_plugin/scene_session.py",
    "terraworkbench_core/inversion_scene.py",
    "terraworkbench_core/inversion_cartography.py",
    "terraworkbench_core/scene_drop_detect.py",
    "terraworkbench_core/scene_drop_read.py",
    "terraworkbench_core/scene_export.py",
    "terraworkbench_core/scene_interpretation.py",
    "terraworkbench_core/scene_raster_style.py",
    "terraworkbench_core/survey_dem.py",
    "terraworkbench_core/grid_check_files.py",
    "terraworkbench_core/grid_compare.py",
    "terraworkbench_core/grid_check_stats.py",
    "terraworkbench_core/grid_review.py",
    "terraworkbench_core/grid_review_figure.py",
    "terraworkbench_core/prepared_gradient.py",
    "terraworkbench_core/grid_lattice.py",
    "terraworkbench_core/grid_line_check.py",
    "terraworkbench_core/survey_spacing_advice.py",
    "terraworkbench_core/survey_datum_advice.py",
    "terraworkbench_core/survey_elevation_file.py",
    "terraworkbench_core/survey_advice_cli.py",
    "terraworkbench_core/flight_direction_advice.py",
    "terraworkbench_core/inversion_sections.py",
    "ui/inversion_scene_sections.py",
    "ui/inversion_section_sheet.py",
    "algorithms/directional_dwt.py",
    "embedded_qpip/diagnostics.py",
    "qgis_plugin/output_transaction.py",
    "qgis_plugin/survey_qc.py",
    "terraworkbench_core/host_helpers.py",
    "ui/host_errors.py",
    "ui/quantities.py",
    "terraworkbench_core/api.py",
    "terraworkbench_core/lineage_diagram.py",
    "terraworkbench_core/api.pyi",
    "terraworkbench_core/workflow_graph.py",
    "terraworkbench_core/workflow_report.py",
    "terraworkbench_core/color_ramps.py",
    "terraworkbench_core/geophysical_presets.py",
    "terraworkbench_core/rendering.py",
    "terraworkbench_core/geodesy_diagram.py",
    "terraworkbench_core/cli.py",
    "terraworkbench_core/__main__.py",
    "terraworkbench_core/py.typed",

    "algorithms/survey_job.py",
    "qgis_plugin/survey_selection.py",
    "ui/survey_job_dialog.py",
    "ui/survey_job_guide.py",
    "ui/survey_job_guide_inputs.py",
    "ui/survey_job_templates.py",
    "ui/survey_job_radiometry.py",
    "ui/survey_calibration_dialog.py",
    "ui/survey_level_dialog.py",
    "ui/survey_compensation_dialog.py",
    "qgis_plugin/survey_compensation_layers.py",
    "terraworkbench_core/survey_compensation.py",
    "terraworkbench_core/base_station_levels.py",
    "terraworkbench_core/production_compensation.py",
    "terraworkbench_core/sensor_despike.py",
    "terraworkbench_core/survey_header_advice.py",
    "terraworkbench_core/survey_jobs.py",
    "terraworkbench_core/survey_calibration.py",
    "terraworkbench_core/survey_job_products.py",
    "terraworkbench_core/variable_leveling.py",
    "terraworkbench_core/crossover_advice.py",
    "terraworkbench_core/microlevel_advice.py",
    "terraworkbench_core/tilt_noise_advice.py",
    "ui/survey_advice_text.py",
    "terraworkbench_core/survey_job_gravity.py",
    "terraworkbench_core/gravity_tide.py",
    "terraworkbench_core/survey_job_radiometry.py",
    "ui/inversion_viewer.py",
    "ui/inversion_transect.py",
    "ui/inversion_review.py",
    "ui/inversion_weight.py",
    "ui/numeric_widgets.py",
    "qgis_plugin/inversion_layers.py",
    "qgis_plugin/inversion_viewer_service.py",
    "qgis_plugin/campaign_layout.py",
    "terraworkbench_core/lineaments.py",
    "qgis_plugin/lineaments.py",
    "algorithms/lineaments.py",
    "ui/lineaments_dialog.py",
    "ui/lineament_text.py",
    "requirements/lineaments.txt",
    "requirements/lineaments-nn.txt",
    "qgis_plugin/gx_runtime_check.py",
    "qgis_plugin/grid_drop.py",
    "qgis_plugin/geosoft_grid.py",
    "assets/runtime/SHA256SUMS",
    "assets/runtime/SHA512SUMS",
    "compat/__init__.py",
    "compat/redirects.py",
    "qgis_plugin/__init__.py",
    "ui/__init__.py",
    "ui/_paths.py",
    "ui/live_preview.py",
    "qgis_plugin/georamp.py",
    "qgis_plugin/quick_plot_options.py",
    "__init__.py",
    "metadata.txt",
    "qgis_plugin/metadata_utils.py",
    "qgis_plugin/delimited_text.py",
    "ui/i18n.py",
    "ui/tool_reference_data.json",
    "ui/knowledge_content.py",
    "ui/knowledge_methods.py",
    "ui/core_presentation.py",
    "ui/core_parameter_schema.py",
    "ui/core_field_editor.py",
    "ui/npz_inspector.py",
    "ui/evidence_api.py",
    "ui/filter_search.py",
    "ui/full_manual.py",
    "ui/manual_images.py",
    "ui/manual_image_network.py",
    "ui/parameter_json.py",
    "qgis_plugin/qgis_compat.py",
    "qgis_plugin/crs_utils.py",
    "qgis_plugin/plugin.py",
    "qgis_plugin/provider.py",
    "qgis_plugin/raster_io.py",
    "qgis_plugin/processing_history.py",
    "qgis_plugin/hillshade.py",
    "compat/spectral.py",
    "compat/line_processing.py",
    "qgis_plugin/microlevel.py",
    "compat/basic_processing.py",
    "compat/gridding_methods.py",
    "compat/survey_store.py",
    "compat/magnetic_pipeline.py",
    "compat/survey_grid_pipeline.py",
    "compat/survey_correction_pipeline.py",
    "compat/channel_filters.py",
    "ui/channel_filter_dialog.py",
    "ui/channel_pipeline_dialog.py",
    "ui/workflow_lineage_dialog.py",
    "compat/text_import.py",
    "ui/text_import_dialog.py",
    "ui/survey_coordinates_dialog.py",
    "ui/survey_gridding_dialog.py",
    "ui/channel_gridding_dialog.py",
    "ui/survey_workspace_dialog.py",
    "ui/survey_sheet.py",
    "ui/survey_profile_widget.py",
    "terraworkbench_core/survey_profile_edits.py",
    "ui/profile_canvas.py",
    "ui/survey_profile_dock.py",
    "qgis_plugin/profile_map_tool.py",
    "ui/process_centre.py",
    "ui/core_job_dialog.py",
    "ui/core_workflow_dialog.py",
    "ui/core_workflow_graph_dialog.py",
    "ui/core_graph_exports.py",
    "ui/core_graph_snapshot.py",
    "ui/core_graph_sources.py",
    "ui/core_parameter_form.py",
    "ui/depth_grid_parameter_form.py",
    "ui/raster_stage_review.py",
    "ui/task_history_widget.py",
    "ui/processing_history_dialog.py",
    "compat/inversion_core.py",
    "compat/gravity_corrections.py",
    "compat/isostasy.py",
    "compat/radiometry.py",
    "compat/survey_corrections.py",
    "compat/preprocessing.py",
    "qgis_plugin/bootstrap.py",
    "qgis_plugin/dependencies.py",
    "ui/dependency_dialog.py",
    "ui/settings_dialog.py",
    "ui/workflow_dock.py",
    "ui/quick_plot.py",
    "ui/hillshade.py",
    "qgis_plugin/data_import.py",
    "qgis_plugin/geosoft_runtime.py",
    "qgis_plugin/geosoft_bridge.py",
    "qgis_plugin/gdb_archive_gx.py",
    "qgis_plugin/gx_runtime_setup.py",
    "terraworkbench_core/gdb_archive.py",
    "scripts/convert_gdb_archive.py",
    "assets/branding/README.md",
    "assets/branding/terraworkbench-logo.png",
    "assets/branding/terraworkbench-icon.png",
    "LICENSE",
    "requirements/base.txt",
    "requirements/inversion.txt",
    "docs/legal/THIRD_PARTY_LICENSES.md",
)

RUNTIME_DOC_FILES = (
    *(f"docs/datasets/{locale}/noaa_bolivian_altiplano.md" for locale in ("en", "es", "pt")),
    "docs/handbook/es/potential_fields_reference.md",
    "docs/handbook/en/potential_fields_reference.md",
    "docs/handbook/pt/potential_fields_reference.md",
    "examples/grid_checks/grid-compare.json",
    "examples/grid_checks/grid-lines.json",
    "examples/grid_checks/grid-review.json",
    "docs/manuals/README.md",
    "docs/manuals/_meta/coverage.json",
    "docs/path_migrations.json",
    "docs/published_paths_v1.3.1.json",
    *(
        f"docs/guides/images/{locale}-lineage-{tutorial}.svg"
        for locale in ("en", "es", "pt")
        for tutorial in ("kemess", "altiplano", "hydraulic", "carson")
    ),
    *(
        f"docs/guides/images/{locale}-workflow-{method}.svg"
        for locale in ("en", "es", "pt")
        for method in ("overview", "magnetic", "gravity", "radiometry")
    ),
)


EMBEDDED_QPIP_FILES = (
    "embedded_qpip/__init__.py",
    "embedded_qpip/manager.py",
    "embedded_qpip/install_progress.py",
    "embedded_qpip/pip_progress.py",
    "embedded_qpip/NOTICE.md",
    "embedded_qpip/LICENSE.qpip",
)

SAMPLE_FILES = (
    "sample_data/workflows/gravity_layer.json",
    "sample_data/workflows/magnetic_profile_chain.json",
    "sample_data/workflows/magnetic_raster_phase.json",
    "sample_data/workflows/variogram_kriging_chain.json",
    "sample_data/README.md",
    "sample_data/synthetic/manifest.json",
    "sample_data/synthetic/gravity_workflow.csv",
    "sample_data/synthetic/gravity_tide.csv",
    "sample_data/synthetic/gravity_multibase.csv",
    "sample_data/synthetic/radiometry_workflow.csv",
    "sample_data/synthetic/gravity_dem.tif",
    "sample_data/synthetic/gravity_coastal.csv",
    "sample_data/synthetic/gravity_coastal_dem.tif",
    "sample_data/synthetic/synthetic_magnetic_anomaly.tif",
    "sample_data/synthetic/synthetic_gravity_anomaly.tif",
    "sample_data/synthetic/synthetic_dem.tif",
    "sample_data/synthetic/synthetic_potassium.tif",
    "sample_data/synthetic/synthetic_equivalent_uranium.tif",
    "sample_data/synthetic/synthetic_equivalent_thorium.tif",
    "sample_data/synthetic/synthetic_survey_points.csv",
)


def load_metadata() -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None)
    with METADATA_PATH.open(encoding="utf-8") as metadata_file:
        parser.read_file(metadata_file)
    return parser


def current_version() -> str:
    parser = load_metadata()
    if "general" not in parser:
        return ""
    return parser["general"].get("version", "").strip()


def update_version(version: str) -> None:
    content = METADATA_PATH.read_text(encoding="utf-8")
    updated, replacements = re.subn(
        r"(?im)^version=.*$",
        f"version={version}",
        content,
        count=1,
    )
    if replacements != 1:
        raise RuntimeError("metadata.txt must contain exactly one version field")
    with METADATA_PATH.open("w", encoding="utf-8", newline="\n") as metadata_file:
        metadata_file.write(updated)
    replacements = (
        (
            ROOT / "README.md",
            (
                (r"Version [0-9A-Za-z.+-]+", f"Version {version}"),
                (r"version-[0-9A-Za-z.+-]+-2563eb", f"version-{version}-2563eb"),
                (
                    r"(?m)^Version \*\*[0-9A-Za-z.+-]+\*\*(?= is the )",
                    f"Version **{version}**",
                ),
            ),
        ),
        (
            ROOT / "docs" / "handbook" / "es" / "potential_fields_reference.md",
            (
                (
                    r"Versión del plugin \(v[0-9A-Za-z.+-]+\)",
                    f"Versión del plugin (v{version})",
                ),
            ),
        ),
    )
    for path, patterns in replacements:
        value = path.read_text(encoding="utf-8")
        for pattern, replacement in patterns:
            value, count = re.subn(pattern, replacement, value, count=1)
            if count != 1:
                raise RuntimeError(
                    f"Could not synchronize version marker in {path.relative_to(ROOT)}"
                )
        path.write_text(value, encoding="utf-8", newline="\n")


def runtime_document(relative: str) -> bool:
    """Keep only the integrated text, offline diagrams, and required notices."""
    path = PurePosixPath(relative)
    return (
        relative in RUNTIME_DOC_FILES
        or relative == "docs/legal/THIRD_PARTY_LICENSES.md"
        or path.parent.as_posix() in ("docs/manuals/en", "docs/manuals/es", "docs/manuals/pt")
        and path.suffix == ".md"
        or path.parts[:3] == ("docs", "manuals", "assets") and path.suffix == ".svg"
        or path.parts[:2] == ("docs", "guides")
        and path.suffix in (".md", ".txt")
        or path.parts[:4] == ("docs", "guides", "assets", "transect")
        and path.suffix in (".npz", ".json")
    )


def package_files(*, include_doc_images: bool = True) -> list[Path]:
    # The public source manifest is authoritative, including in a private checkout.
    try:
        from scripts.public_files import read_manifest
    except ModuleNotFoundError:
        from public_files import read_manifest

    included = []
    for relative in read_manifest(ROOT):
        if relative.startswith("docs/"):
            suffix = PurePosixPath(relative).suffix.lower()
            if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
                continue
            if not include_doc_images and suffix in {
                ".svg", ".svgz", ".tif", ".tiff", ".bmp", ".avif", ".ico",
            }:
                continue
        if (relative in PLUGIN_FILES or relative in SAMPLE_FILES
                or relative.startswith(("algorithms/", "terraworkbench_core/", "compat/",
                                        "qgis_plugin/", "ui/", "embedded_qpip/", "assets/",
                                        "requirements/"))
                or runtime_document(relative)
                or relative == "public_manifest.txt"):
            included.append(ROOT / relative)
    return included


def validate_source() -> list[str]:
    errors: list[str] = []
    try:
        metadata = load_metadata()
    except (OSError, configparser.Error) as error:
        return [f"metadata.txt could not be read: {error}"]

    if "general" not in metadata:
        return ["metadata.txt is missing the [general] section"]

    general = metadata["general"]
    for key in REQUIRED_METADATA:
        if not general.get(key, "").strip():
            errors.append(f"metadata.txt is missing required field: {key}")

    version = general.get("version", "").strip()
    if version and VERSION_PATTERN.fullmatch(version) is None:
        errors.append(f"invalid semantic version: {version}")
    if "GeoRamp" in general.get("plugin_dependencies", ""):
        errors.append(
            "GeoRamp must remain optional; do not declare it in plugin_dependencies"
        )
    if "requirements/base.txt" not in general.get("about", ""):
        errors.append(
            "about must explain the external requirements/base.txt dependency"
        )
    if general.get("qgisMinimumVersion", "").strip() != "3.44":
        errors.append("qgisMinimumVersion must be 3.44")
    if general.get("qgisMaximumVersion", "").strip() != "4.99":
        errors.append("qgisMaximumVersion must be 4.99")
    if "supportsQt6" in general:
        errors.append("supportsQt6 is obsolete; use qgisMaximumVersion")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if (
        f"Version {version}" not in readme
        or f"version-{version}-2563eb" not in readme
        or not any(
            f"Version **{version}** is the {status}" in readme
            for status in ("current release", "local release candidate")
        )
    ):
        errors.append("README version markers do not match metadata.txt")
    if not general.get("changelog", "").lstrip().startswith(version):
        errors.append("metadata changelog must start with the current version")

    for source in package_files():
        if not source.is_file():
            errors.append(
                f"required package file is missing: {source.relative_to(ROOT)}"
            )
        elif source.suffix == ".py":
            try:
                ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            except (OSError, SyntaxError, UnicodeError) as error:
                errors.append(
                    f"invalid Python source {source.relative_to(ROOT)}: {error}"
                )

    errors.extend(missing_internal_imports())
    return errors


def missing_internal_imports() -> list[str]:
    """Report relative imports that point at plugin modules left out of the ZIP.

    PLUGIN_FILES alone does not decide the archive contents; public_manifest.txt
    does. A module listed in one but not the other installs a plugin that fails
    in classFactory, so check every packaged module's relative imports.
    """
    packaged = {source.relative_to(ROOT).as_posix() for source in package_files()}
    errors = [
        f"PLUGIN_FILES entry is not packaged (add it to public_manifest.txt): {name}"
        for name in PLUGIN_FILES
        if name not in packaged
    ]
    for relative in sorted(packaged):
        if not relative.endswith(".py"):
            continue
        try:
            tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeError):
            continue
        package = PurePosixPath(relative).parent
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or not node.level:
                continue
            base = package
            for _ in range(node.level - 1):
                base = base.parent
            targets = (
                [node.module.split(".")]
                if node.module
                else [[alias.name] for alias in node.names]
            )
            for parts in targets:
                target = base.joinpath(*parts)
                if str(target) == ".":
                    continue
                candidates = (f"{target}.py", f"{target}/__init__.py")
                if not any(candidate in packaged for candidate in candidates):
                    if node.module is None and (base / "__init__.py").as_posix() in packaged:
                        continue
                    errors.append(
                        f"{relative} imports {target.as_posix().replace('/', '.')}, "
                        "which is not packaged (add it to public_manifest.txt)"
                    )
    return errors


def validate_archive(
    archive: Path, expected_version: str, *, include_doc_images: bool = True,
) -> list[str]:
    try:
        from scripts.public_files import content_findings, forbidden_path, read_manifest
    except ModuleNotFoundError:
        from public_files import content_findings, forbidden_path, read_manifest

    errors: list[str] = []
    manifest = set(read_manifest(ROOT))
    expected_entries = {
        str(PurePosixPath(PLUGIN_ID) / source.relative_to(ROOT).as_posix())
        for source in package_files(include_doc_images=include_doc_images)
    }
    with ZipFile(archive) as bundle:
        entries = set(bundle.namelist())
        if len(entries) != len(bundle.namelist()):
            errors.append("archive contains duplicate entries")
        for entry in entries:
            relative = entry.removeprefix(PLUGIN_ID + "/")
            if relative not in manifest or forbidden_path(relative):
                errors.append("archive entry is outside public manifest: " + entry)
            errors.extend(content_findings(entry, bundle.read(entry)))
        if entries != expected_entries:
            missing = sorted(expected_entries - entries)
            unexpected = sorted(entries - expected_entries)
            if missing:
                errors.append(f"archive is missing files: {', '.join(missing)}")
            if unexpected:
                errors.append(
                    f"archive contains unexpected files: {', '.join(unexpected)}"
                )

        metadata_entry = f"{PLUGIN_ID}/metadata.txt"
        packaged_parser = configparser.ConfigParser(interpolation=None)
        packaged_parser.read_string(bundle.read(metadata_entry).decode("utf-8"))
        packaged_version = packaged_parser["general"].get("version", "").strip()
        if packaged_version != expected_version:
            errors.append(
                f"archive metadata version {packaged_version!r} does not match {expected_version!r}"
            )

    if archive.stat().st_size > MAX_PACKAGE_BYTES:
        errors.append("archive exceeds the official QGIS 25 MB package limit")
    return errors


def build_archive(
    output_dir: Path | None = None, *, include_doc_images: bool = True,
) -> Path:
    version = current_version()
    output_dir = DIST_DIR if output_dir is None else output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / f"{PLUGIN_ID}-{version}.zip"
    if archive.exists():
        archive.unlink()

    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for source in package_files(include_doc_images=include_doc_images):
            archive_name = (
                PurePosixPath(PLUGIN_ID) / source.relative_to(ROOT).as_posix()
            )
            bundle.write(source, str(archive_name))
    return archive


def fail(errors: list[str]) -> None:
    print("\nERROR: release validation failed:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interactive", action="store_true", help="prompt for version")
    parser.add_argument("--version", help="set the package version non-interactively")
    parser.add_argument("--output-dir", type=Path, help="write the ZIP to this directory")
    parser.add_argument(
        "--no-doc-images",
        action="store_true",
        help="omit all documentation images, including SVG diagrams and guide TIFF files",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="validate source without creating an archive",
    )
    args = parser.parse_args()

    version = args.version.strip() if args.version else current_version()
    if args.interactive:
        entered = input(f"Version [{version}]: ").strip()
        if entered:
            version = entered
    if VERSION_PATTERN.fullmatch(version) is None:
        fail([f"invalid semantic version: {version!r}"])
    if version != current_version():
        update_version(version)

    errors = validate_source()
    if errors:
        fail(errors)
    print(f"OK: source and metadata validated for TerraWorkbench {version}.")

    if args.check_only:
        return

    include_doc_images = not args.no_doc_images
    archive = build_archive(args.output_dir, include_doc_images=include_doc_images)
    errors = validate_archive(archive, version, include_doc_images=include_doc_images)
    if errors:
        archive.unlink(missing_ok=True)
        fail(errors)
    print(f"OK: {archive} ({archive.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
