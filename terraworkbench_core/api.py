"""Supported public facade for TerraWorkbench 1.x.

Exports are lazy aliases, preserving implementation signatures, types, docstrings
and exceptions. Inspect ``__all__`` for the supported surface. New optional
parameters may be added in minor versions; removal or incompatible changes need
a major version and a DeprecationWarning in at least one prior minor release.
Implementation modules and private identifiers have no such guarantee.

SurveyStore.append_file adds observations to an existing workspace database.
Arrays use NumPy array-like inputs; workspace paths accept pathlib.Path or str.
Units belong to individual contracts: metres/seconds, nT, mGal, SI susceptibility,
density contrast g/cm3, and angles in degrees unless explicitly named otherwise.
No CRS, datum, calibration acceptance or geological recovery is inferred.

ValueError/TypeError: invalid data or parameters. ImportError: optional engine.
OSError: I/O. InterruptedError: cancellation. RuntimeError: execution/solver
failure. Existing more specific subclasses are preserved, including
MirageUnavailable. Callers should catch these categories, not message strings.
"""
from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "polygon_magnetic_2d": ("potential_forward", "polygon_magnetic_2d"),
    "forward_profile": ("potential_forward", "forward_profile"),
    "export_forward_profile": ("potential_forward", "export_forward_profile"),
    "SurveyStore": ("survey_store", "SurveyStore"),
    "ColumnSpec": ("survey_text_import", "ColumnSpec"),
    "TextImportOptions": ("survey_text_import", "TextImportOptions"),
    "inspect_text": ("text_import", "inspect_text"),
    "MapChannels": ("survey_map", "MapChannels"),
    "magnetic_line_corrections": ("survey_corrections", "magnetic_line_corrections"),
    "fit_heading": ("survey_calibration", "fit_heading"),
    "fit_lag": ("survey_calibration", "fit_lag"),
    "save_calibration": ("survey_calibration", "save_calibration"),
    "load_calibration": ("survey_calibration", "load_calibration"),
    "fit_compensation": ("survey_compensation", "fit_compensation"),
    "fit_compensation_from_lines": ("production_compensation", "fit_compensation_from_lines"),
    "base_station_levels": ("base_station_levels", "base_station_levels"),
    "despike_sensor": ("sensor_despike", "despike_sensor"),
    "suggest_declared_crs": ("survey_header_advice", "suggest_declared_crs"),
    "normalize_sensor_layout": ("survey_compensation", "normalize_sensor_layout"),
    "sensor_gradient": ("survey_compensation", "sensor_gradient"),
    "clean_crosshatch_levels": ("crossovers", "clean_crosshatch_levels"),
    "microlevel_grid": ("microlevel", "microlevel_grid"),
    "directional_stripe_ratio": ("microlevel", "directional_stripe_ratio"),
    "suggest_microlevel_controls": ("microlevel", "suggest_microlevel_controls"),
    "limit_profile_correction": ("microlevel", "limit_profile_correction"),
    "limit_grid_correction": ("microlevel", "limit_grid_correction"),
    "MinimumCurvatureGridder": ("gridding_methods", "MinimumCurvatureGridder"),
    "DistanceGridder": ("gridding_methods", "DistanceGridder"),
    "BidirectionalGridder": ("gridding_methods", "BidirectionalGridder"),
    "SincGridder": ("gridding_methods", "SincGridder"),
    "apply_proposals": ("filter_recipes", "apply_proposals"),
    "connect_worms": ("worms", "connect_worms"),
    "robust_depth_grid": ("depth_robustness", "robust_depth_grid"),
    "euler_profile": ("source_depth", "euler_profile"),
    "werner_profile": ("source_depth", "werner_profile"),
    "spi_profile": ("source_depth", "spi_profile"),
    "run_inversion_workflow": ("inversion", "run_inversion_workflow"),
    "InversionModel": ("inversion_viewer", "InversionModel"),
    "Section": ("inversion_viewer", "Section"),
    "load_inversion_result": ("inversion_viewer", "load_inversion_result"),
    "inversion_review": ("inversion_viewer", "inversion_review"),
    "display_statistics": ("inversion_viewer", "display_statistics"),
    "default_thresholds": ("inversion_viewer", "default_thresholds"),
    "display_thresholds": ("inversion_viewer", "display_thresholds"),
    "section_coordinates": ("inversion_viewer", "section_coordinates"),
    "section_distance": ("inversion_viewer", "section_distance"),
    "section_table": ("inversion_viewer", "section_table"),
    "section_quads": ("inversion_viewer", "section_quads"),
    "fit_diagnostics": ("inversion_viewer", "fit_diagnostics"),
    "load_fit_diagnostics": ("inversion_viewer", "load_fit_diagnostics"),
    "transect_fit": ("inversion_viewer", "transect_fit"),
    "compare_transect": ("inversion_viewer", "compare_transect"),
    "recorded_support": ("inversion_viewer", "recorded_support"),
    "save_transect_support": ("inversion_viewer", "save_transect_support"),
    "require_metric_crs": ("inversion_viewer", "require_metric_crs"),
    "property_color_limits": ("inversion_viewer", "property_color_limits"),
    "extract_lineaments": ("lineaments", "extract"),
    "MirageUnavailable": ("lineaments", "MirageUnavailable"),
    "create_survey_job": ("survey_jobs", "create_survey_job"),
    "validate_survey_job": ("survey_jobs", "validate_survey_job"),
    "run_survey_job": ("survey_jobs", "run_survey_job"),
    "read_channels": ("survey_jobs", "read_channels"),
    "prepare_channel_step": ("survey_recipes", "prepare_channel_step"),
    "list_operations": ("operations", "list_operations"),
    "operation_info": ("operations", "operation_info"),
    "run_operation": ("operations", "run_operation"),
    "run_core_job": ("operation_jobs", "run_core_job"),
    "load_core_job": ("operation_jobs", "load_core_job"),
    "validate_core_workflow": ("operation_workflows", "validate_core_workflow"),
    "run_core_workflow": ("operation_workflows", "run_core_workflow"),
    "operation_signature_ports": ("workflow_graph", "operation_signature_ports"),
    "recipe_to_workflow_graph": ("workflow_graph", "recipe_to_workflow_graph"),
    "workflow_graph_to_recipe": ("workflow_graph", "workflow_graph_to_recipe"),
    "inspect_workflow_run": ("workflow_graph", "inspect_workflow_run"),
    "export_workflow_report": ("workflow_report", "export_workflow_report"),
    "run_workflow_sweep": ("workflow_report", "run_workflow_sweep"),
    "build_workspace_lineage_graph": ("provenance", "build_workspace_lineage_graph"),
    "recipe_to_workflow_svg": ("lineage_diagram", "recipe_to_workflow_svg"),
    "lineage_graph_to_svg": ("lineage_diagram", "lineage_graph_to_svg"),
    "filter_workspace_lineage_graph": ("provenance", "filter_workspace_lineage_graph"),
    "list_color_ramps": ("color_ramps", "list_color_ramps"),
    "load_georamp_recipe": ("color_ramps", "load_georamp_recipe"),
    "apply_color_ramp": ("color_ramps", "apply_color_ramp"),
    "render_magnetogram": ("rendering", "render_magnetogram"),
    "render_stacked_profiles": ("rendering", "render_stacked_profiles"),
    "render_map": ("rendering", "render_map"),
}
__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    """Resolve a supported alias without eagerly loading optional engines."""
    if name not in _EXPORTS:
        raise AttributeError(f"{__name__!r} has no attribute {name!r}")
    module, attribute = _EXPORTS[name]
    value = getattr(import_module("." + module, __package__), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
