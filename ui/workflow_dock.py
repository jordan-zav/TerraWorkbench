"""Dockable filter-stack workflow for TerraWorkbench."""

from __future__ import annotations

from dataclasses import dataclass, field
import html
import json
import hashlib
import inspect
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
import re

import numpy as np

from qgis.PyQt.QtCore import (
    QPoint,
    QPointF,
    QProcess,
    QProcessEnvironment,
    QRectF,
    QSize,
    QTimer,
    Qt,
    QUrl,
    QUrlQuery,
    pyqtSignal,
)
from qgis.PyQt.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
)
from qgis.PyQt.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QInputDialog,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QMenu,
    QPushButton,
    QProgressDialog,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from qgis.core import (
    QgsApplication,
    QgsLayerTreeLayer,
    QgsProcessing,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProcessingMultiStepFeedback,
    QgsProcessingParameterEnum,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameterExtent,
    QgsProcessingUtils,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsSettings,
    QgsVectorLayer,
)

from ._paths import PLUGIN_ROOT, potential_fields_reference_path
from .hillshade import HillshadeActions
from ..qgis_plugin.qgis_compat import (
    PROCESSING_NUMBER_INTEGER,
    processing_parameter_is_optional,
    qt_enum,
)
from ..qgis_plugin.raster_io import (
    raster_window,
    read_raster,
    restore_raster_order,
    spectral_context,
    to_regular_data_array,
    write_geotiff,
)
from ..qgis_plugin.crs_utils import require_metre_projected_crs
from .knowledge_content import CHAPTERS, LANGUAGES, chapter_text
from ..compat.spectral import (
    apply_spectrum,
    apply_transfer,
    finish_fft_grid,
    frequency_grid,
    prepare_fft_grid,
    radial_power_spectrum,
)
from ..qgis_plugin.data_import import (
    copy_imported_raster,
    import_layer_path,
    import_working_directory,
    is_temporary_import,
    mark_temporary_import,
    new_import_directory,
    project_work_directory,
    recent_work_directories,
    remember_work_directory,
    save_temporary_imports,
    temporary_import_root,
    write_project_work_directory,
    import_survey_grid,
    list_raster_subdatasets,
    list_vector_layers,
)
from ..qgis_plugin.hillshade import EFFECT
from ..embedded_qpip import dependency_directory
from ..qgis_plugin.geosoft_runtime import find_geosoft_runtime
from .processing_labels import (
    filter_result_name, layer_filter_lineage, short_operator_name, store_filter_lineage,
)
from .filter_search import filter_search_index, matches_filter, search_words
from .i18n import language, text, translate
from .settings_dialog import (
    KEY_ADD_RESULT,
    KEY_BAND,
    KEY_CONFIRM_CLEAR,
    KEY_INSPECTOR,
    KEY_KEEP,
    KEY_LOCAL_DATA,
    KEY_OUTPUT,
    KEY_TOOLTIPS,
    SettingsDialog,
)


PLUGIN_PREFIX = "terraworkbench:"
PIPELINE_FORMAT_VERSION = 1
_FIXED_PARAMETERS = {"INPUT", "BAND", "OUTPUT", "NOISE_REVIEW"}
_SEARCH_TEXT_ROLE = int(qt_enum(Qt, "ItemDataRole", "UserRole")) + 1
BRAND_ICON_PATH = PLUGIN_ROOT / "assets" / "branding" / "terraworkbench-icon.png"
STACK_DERIVED = "TerraWorkbench/filterStackDerived"
_MAGNETIC_RTP = PLUGIN_PREFIX + "reduction_to_pole_igrf"
_DERIVATIVE_FILTERS = frozenset({
    "first_vertical_derivative", "second_vertical_derivative", "total_horizontal_derivative",
    "tilt", "total_gradient_amplitude", "horizontal_tilt", "theta_angle",
    "directional_horizontal_gradient",
    "mag_dx", "mag_dy", "mag_dz", "mag_dz2", "mag_thdr", "mag_tilt", "mag_as",
    "mag_tdx", "mag_theta", "mag_directional_horizontal_gradient",
    "grav_dx", "grav_dy", "grav_dz", "grav_dz2", "grav_thdr", "grav_tga", "grav_tilt",
    "derivative_easting", "derivative_northing", "derivative_upward",
    "fft_derivative_easting", "fft_derivative_northing", "fft_derivative_upward",
    "fft_directional_derivative",
})

_KNOWLEDGE_REPOSITORIES = (
    (
        "Campos potenciales y filtros",
        (
            (
                "Harmonica",
                "https://github.com/fatiando/harmonica",
                "Procesamiento, modelado, fuentes equivalentes, Euler y lectura GRD.",
            ),
            (
                "Verde",
                "https://github.com/fatiando/verde",
                "Gridding, tendencias y validación espacial.",
            ),
            (
                "Boule",
                "https://github.com/fatiando/boule",
                "Elipsoides y gravedad normal.",
            ),
            (
                "Choclo",
                "https://github.com/fatiando/choclo",
                "Kernels rápidos de gravedad y magnetismo.",
            ),
            (
                "GMT",
                "https://github.com/GenericMappingTools/gmt",
                "Procesamiento maduro de grillas y filtros FFT.",
            ),
            (
                "xrft",
                "https://github.com/xgcm/xrft",
                "FFT con dimensiones y coordenadas xarray.",
            ),
        ),
    ),
    (
        "Suites geofísicas y QGIS",
        (
            (
                "PyGMI",
                "https://github.com/Patrick-Cole/pygmi",
                "Suite abierta de magnetismo, gravedad, raster y modelado.",
            ),
            (
                "SGTool",
                "https://github.com/swaxi/SGTool",
                "Plugin QGIS/ArcGIS para cálculos de campos potenciales.",
            ),
            (
                "GRD_Loader",
                "https://github.com/Loop3D/grd_loader",
                "Plugin QGIS de Mark Jessell para cargar grillas GRD de Oasis montaj.",
            ),
            (
                "QGIS",
                "https://github.com/qgis/QGIS",
                "Código del host, Processing, tareas y raster providers.",
            ),
        ),
    ),
    (
        "Inversión y modelos 3D",
        (
            (
                "SimPEG",
                "https://github.com/simpeg/simpeg",
                "GRAV, MAG, MVI, regularización e inversión conjunta.",
            ),
            (
                "discretize",
                "https://github.com/simpeg/discretize",
                "TensorMesh, TreeMesh y operadores.",
            ),
            (
                "geoana",
                "https://github.com/simpeg/geoana",
                "Soluciones analíticas para pruebas sintéticas.",
            ),
            (
                "pyGIMLi",
                "https://github.com/gimli-org/pyGIMLi",
                "Modelado e inversión restringida y conjunta.",
            ),
            (
                "Euler inversion",
                "https://github.com/compgeolab/euler-inversion",
                "Investigación reproducible de localización de fuentes.",
            ),
            (
                "GemPy",
                "https://github.com/gempy-project/gempy",
                "Modelado geológico implícito y estocástico.",
            ),
            (
                "LoopStructural",
                "https://github.com/Loop3D/LoopStructural",
                "Modelado estructural implícito.",
            ),
        ),
    ),
    (
        "Campo principal y formatos",
        (
            (
                "ppigrf",
                "https://github.com/IAGA-VMOD/ppigrf",
                "IGRF-14 puro en Python.",
            ),
            (
                "GDAL",
                "https://github.com/OSGeo/gdal",
                "Formatos raster/vector y metadatos.",
            ),
            (
                "Rasterio",
                "https://github.com/rasterio/rasterio",
                "Lectura, escritura y validación raster sobre GDAL.",
            ),
            (
                "awesome-open-geoscience",
                "https://github.com/softwareunderground/awesome-open-geoscience",
                "Catálogo comunitario para descubrir proyectos abiertos.",
            ),
        ),
    ),
    (
        "Radiometría gamma",
        (
            (
                "IAEA radioelement guidelines",
                "https://www-pub.iaea.org/MTCD/publications/PDF/te_1363_web/PDF/Contents.pdf",
                "Normas de adquisición, calibración, procesamiento, incertidumbre y cartografía radiométrica.",
            ),
            (
                "Geoscience Australia Radiometrics",
                "https://www.ga.gov.au/scientific-topics/disciplines/geophysics/radiometrics",
                "Productos oficiales K, eU, eTh, dosis y composiciones ternarias.",
            ),
        ),
    ),
)

_REPOSITORY_DESCRIPTIONS_EN = {
    "Harmonica": "Processing, modelling, equivalent sources, Euler and GRD reading.",
    "Verde": "Gridding, trends and spatial validation.",
    "Boule": "Reference ellipsoids and normal gravity.",
    "Choclo": "Fast gravity and magnetic kernels.",
    "GMT": "Mature grid processing and FFT filters.",
    "xrft": "FFT with labelled xarray dimensions and coordinates.",
    "PyGMI": "Open magnetic, gravity, raster and modelling suite.",
    "SGTool": "QGIS/ArcGIS plugin for potential-field calculations.",
    "GRD_Loader": "Mark Jessell's QGIS plugin for loading Oasis montaj GRD grids.",
    "QGIS": "Host application, Processing framework, tasks and raster providers.",
    "SimPEG": "Gravity, magnetic, MVI, regularization and joint inversion.",
    "discretize": "TensorMesh, TreeMesh and numerical operators.",
    "geoana": "Analytical solutions for synthetic validation.",
    "pyGIMLi": "Constrained and joint modelling and inversion.",
    "Euler inversion": "Reproducible source-location research.",
    "GemPy": "Implicit and stochastic geological modelling.",
    "LoopStructural": "Implicit structural modelling.",
    "ppigrf": "Pure-Python IGRF-14 implementation.",
    "GDAL": "Raster/vector formats and metadata.",
    "Rasterio": "Raster reading, writing and validation on GDAL.",
    "awesome-open-geoscience": "Community catalogue of open geoscience projects.",
    "IAEA radioelement guidelines": "Acquisition, calibration, processing, uncertainty and radiometric-mapping guidance.",
    "Geoscience Australia Radiometrics": "Official K, eU, eTh, dose and ternary radiometric products.",
}


@dataclass
class PipelineStep:
    """A serializable Processing algorithm invocation."""

    algorithm_id: str
    parameters: dict[str, int | float | None] = field(default_factory=dict)

    def to_dict(self):
        return {
            "algorithm": self.algorithm_id,
            "parameters": dict(self.parameters),
        }

    @classmethod
    def from_dict(cls, value):
        algorithm_id = str(value.get("algorithm", ""))
        parameters = value.get("parameters", {})
        if not algorithm_id.startswith(PLUGIN_PREFIX) or not isinstance(
            parameters, dict
        ):
            raise ValueError("Invalid TerraWorkbench pipeline step")
        if _FIXED_PARAMETERS.intersection(parameters):
            raise ValueError("Pipeline steps cannot override input, band or output")
        return cls(algorithm_id, saved_filter_parameters(algorithm_id, parameters))


def saved_filter_parameters(algorithm_id, parameters):
    """Preserve the historical default in old recipes that omitted the angle."""
    restored = dict(parameters)
    if algorithm_id in {PLUGIN_PREFIX + "tilt", PLUGIN_PREFIX + "mag_tilt"}:
        restored.setdefault("VERTICAL_POSITIVE", 0)
    if algorithm_id == PLUGIN_PREFIX + "reduction_to_pole":
        restored.setdefault("INCLINATION", -20.0)
    elif algorithm_id.removeprefix(PLUGIN_PREFIX) in {
        "reduction_to_pole_igrf", "reduction_to_equator",
        "field_direction_transform", "magnetic_pseudogravity",
    } and restored.get("FIELD_MODE") == 0:
        restored.setdefault("INCLINATION", -15.0)
    return restored


def available_algorithms():
    """Return registered TerraWorkbench algorithms in display order."""
    algorithms = [
        algorithm
        for algorithm in QgsApplication.processingRegistry().algorithms()
        if algorithm.id().startswith(PLUGIN_PREFIX)
        and not hasattr(algorithm, "legacy_id")
        and isinstance(
            algorithm.parameterDefinition("INPUT"), QgsProcessingParameterRasterLayer
        )
        and all(
            parameter.name() in _FIXED_PARAMETERS
            or isinstance(parameter, QgsProcessingParameterNumber)
            or (algorithm.name() in {"tilt", "total_gradient_amplitude"}
                and isinstance(parameter, QgsProcessingParameterEnum))
            for parameter in algorithm.parameterDefinitions()
        )
    ]
    preferred_rtp = next((item for item in algorithms if item.id() == _MAGNETIC_RTP), None)
    if preferred_rtp is None:
        return sorted(algorithms, key=lambda algorithm: (algorithm.group(), algorithm.displayName()))

    def display_order(algorithm):
        if algorithm.id() == _MAGNETIC_RTP:
            return preferred_rtp.group(), 0, algorithm.displayName()
        if algorithm.name() == "reduction_to_pole":
            return preferred_rtp.group(), 1, algorithm.displayName()
        return algorithm.group(), 1, algorithm.displayName()

    return sorted(algorithms, key=display_order)


def algorithm_defaults(algorithm, *, diagnostics=False):
    """Return editable defaults for a filter and optionally its diagnostics."""
    defaults = {}
    for parameter in algorithm.parameterDefinitions():
        if parameter.name() in _FIXED_PARAMETERS:
            continue
        if algorithm.name() == "tilt" and not diagnostics and parameter.name() in {"NOISE_SCALE", "CROSSOVER_RMS"}:
            continue
        if not isinstance(parameter, (QgsProcessingParameterNumber, QgsProcessingParameterEnum)):
            raise ValueError(
                f"Unsupported pipeline parameter {parameter.name()} in {algorithm.id()}"
            )
        defaults[parameter.name()] = parameter.defaultValue()
    return defaults


@dataclass
class HistoryRecipe:
    steps: list[PipelineStep]
    skipped: list[str]
    source: str
    band: int
    extent: str


def history_recipe(value, registry=None):
    """Project recorded serial filters onto the Filter Stack's recipe format."""
    from ..qgis_plugin.processing_history import parameter_value

    registry = registry if registry is not None else QgsApplication.processingRegistry()
    steps, skipped = [], []
    source, previous_output, extent, band = "", "", "", 1
    for item in value["steps"]:
        if item["kind"] != "filter":
            outputs = item.get("outputs", [])
            inputs = item.get("inputs", []) if item["kind"] == "external" else []
            if outputs or inputs:
                previous_output = (outputs or inputs)[0].get("name", "")
            continue
        tool = item.get("tool", "")
        algorithm = registry.algorithmById(tool) if tool.startswith(PLUGIN_PREFIX) else None
        if (
            algorithm is None
            or re.match(r"^p\d+/", item["id"])
            or item.get("state") == "failed"
            or not isinstance(algorithm.parameterDefinition("INPUT"), QgsProcessingParameterRasterLayer)
        ):
            skipped.append(tool or item["title"])
            continue
        try:
            defaults = algorithm_defaults(algorithm)
        except ValueError:
            skipped.append(tool)
            continue
        raw = {key: parameter_value(param)[0] for key, param in item["parameters"].items()}
        if not steps:
            inputs = item.get("inputs", [])
            source = raw.get("INPUT") or (inputs[0].get("name", "") if inputs else previous_output)
            recorded_band = raw.get("BAND")
            if isinstance(recorded_band, int) and not isinstance(recorded_band, bool) and recorded_band >= 1:
                band = recorded_band
        parameters = {key: raw[key] for key in defaults if key in raw}
        steps.append(PipelineStep(algorithm.id(), saved_filter_parameters(tool, parameters)))
        if raw.get("combined_fft") and isinstance(raw.get("extent"), str):
            corners = raw["extent"].replace(":", ",").split(",")
            if len(corners) == 4:
                xmin, ymin, xmax, ymax = (corner.strip() for corner in corners)
                extent = f"{xmin}, {xmax}, {ymin}, {ymax}"
    return HistoryRecipe(steps, list(dict.fromkeys(skipped)), source, band, extent)


def algorithm_domain(algorithm):
    """Return the declared numerical domain shown to geophysical users."""
    return getattr(algorithm, "processing_domain", "GRID / UNSPECIFIED")


def _is_derivative(step):
    return step.algorithm_id.removeprefix(PLUGIN_PREFIX) in _DERIVATIVE_FILTERS


def _safe_output_stem(index, algorithm):
    name = algorithm.name()
    name = {"mag_as": "mag_tga", "mag_tilt": "mag_tilt_angle",
            "grav_tilt": "grav_tilt_angle", "tilt": "tilt_angle"}.get(name, name)
    stem = re.sub(r"[^0-9A-Za-z_-]+", "_", name).strip("_")
    return f"{index:02d}_{stem or 'result'}"


def run_filter_stack(
    input_raster, band, steps, *, context=None, feedback=None, output_directory=None,
    keep_intermediate=False, final_extent=None,
):
    """Run a recorded filter stack through the existing numerical entry points."""
    from ..qgis_plugin.processing_history import raster_source, recording

    source = raster_source(input_raster, context)
    with recording(
        "filter", "Filter stack", "terraworkbench:filter_stack",
        {"band": band, "operators": [step.algorithm_id for step in steps]},
        [source] if source else [], folder=output_directory or QgsProcessingUtils.tempFolder(),
        feedback=feedback or QgsProcessingFeedback(),
    ) as (_, recorded):
        if source:
            recorded.pushInfo("Source: " + source)
        return _run_filter_stack(
            input_raster, band, steps, context=context, feedback=recorded,
            output_directory=output_directory, keep_intermediate=keep_intermediate,
            final_extent=final_extent,
        )


def _run_filter_stack(
    input_raster,
    band,
    steps,
    *,
    context=None,
    feedback=None,
    output_directory=None,
    keep_intermediate=False,
    final_extent=None,
):
    """Run a stack, combining compatible FFT operators into one forward FFT."""
    if not steps:
        raise QgsProcessingException("Add at least one filter to the stack.")

    import processing

    context = context or QgsProcessingContext()
    if context.project() is None:
        context.setProject(QgsProject.instance())
    base_feedback = feedback or QgsProcessingFeedback()
    multi_feedback = QgsProcessingMultiStepFeedback(len(steps), base_feedback)
    output_path = Path(output_directory) if output_directory else None
    if output_path is not None:
        output_path.mkdir(parents=True, exist_ok=True)

    from ..algorithms.spectral_filters import SpectralFilterBase
    from ..algorithms.magnetic_filters import TiltAlgorithm

    spectral_algorithms = [
        QgsApplication.processingRegistry().algorithmById(step.algorithm_id)
        for step in steps
    ]
    terminal_tilt = (
        isinstance(spectral_algorithms[-1], TiltAlgorithm)
        and spectral_algorithms[-1].uses_prepared_grid(steps[-1].parameters, context)
    )
    transfer_algorithms = spectral_algorithms[:-1] if terminal_tilt else spectral_algorithms
    if all(
        isinstance(algorithm, SpectralFilterBase) and getattr(algorithm, "supports_combined_fft", True)
        for algorithm in transfer_algorithms
    ):
        preprocessing = [
            algorithm.preprocessing_values(step.parameters, context)
            for algorithm, step in zip(transfer_algorithms, steps)
        ]
        if all(values[:3] == preprocessing[0][:3] for values in preprocessing[1:]):
            if terminal_tilt:
                first = preprocessing[0][:3] if preprocessing else (0, 25., 100.)
                preprocessing.append((*first, False))
            return _run_combined_spectral_stack(
                input_raster,
                band,
                steps,
                spectral_algorithms,
                preprocessing,
                context,
                base_feedback,
                output_path,
                keep_intermediate,
                final_extent=final_extent,
                terminal_tilt=terminal_tilt,
            )
    if final_extent is not None:
        raise QgsProcessingException(text(
            "A final extent requires spectral filters with the same FFT preprocessing. Tilt with FFT or central X/Y derivatives can be the last filter.",
            "La extensión final requiere filtros espectrales con la misma preparación FFT. Tilt con derivadas X/Y FFT o centrales puede ser el último filtro.",
            "A extensão final requer filtros espectrais com a mesma preparação FFT. Tilt com derivadas X/Y FFT ou centrais pode ser o último filtro."))

    current_input = input_raster
    outputs = []
    last_index = len(steps)
    for index, step in enumerate(steps, start=1):
        if multi_feedback.isCanceled():
            raise QgsProcessingException("Filter stack was canceled.")
        algorithm = QgsApplication.processingRegistry().algorithmById(step.algorithm_id)
        if algorithm is None or not step.algorithm_id.startswith(PLUGIN_PREFIX):
            raise QgsProcessingException(
                f"Algorithm is not available: {step.algorithm_id}"
            )

        multi_feedback.setCurrentStep(index - 1)
        parameters = {
            **step.parameters,
            "INPUT": current_input,
            "BAND": int(band),
        }
        if algorithm.name() == "rtp_tilt":
            parameters.setdefault("TILT", QgsProcessing.TEMPORARY_OUTPUT)
        persist = output_path is not None and (keep_intermediate or index == last_index)
        if persist:
            parameters["OUTPUT"] = str(
                output_path / f"{_safe_output_stem(index, algorithm)}.tif"
            )
        else:
            parameters["OUTPUT"] = QgsProcessing.TEMPORARY_OUTPUT

        result = processing.run(
            step.algorithm_id,
            parameters,
            context=context,
            feedback=multi_feedback,
            is_child_algorithm=True,
        )
        current_input = result["OUTPUT"]
        outputs.append(current_input)

    return current_input, outputs


def _run_combined_spectral_stack(
    input_raster,
    band,
    steps,
    algorithms,
    preprocessing,
    context,
    feedback,
    output_path,
    keep_intermediate,
    temporary_prefix=None,
    *,
    final_extent=None,
    terminal_tilt=False,
):
    """Apply compatible Fourier operators to one prepared forward transform."""
    source_layer = (
        input_raster
        if isinstance(input_raster, QgsRasterLayer)
        else QgsRasterLayer(str(input_raster), "FFT stack input")
    )
    if not source_layer.isValid():
        raise QgsProcessingException("The FFT stack input raster is not valid.")
    from ..qgis_plugin.processing_history import copy_logs, parent_history, recording

    source_grid = read_raster(source_layer, int(band))
    history = [] if temporary_prefix else [source_grid.provenance or parent_history(source_grid.source_path)]
    grid, crop = source_grid, (slice(0, source_grid.values.shape[0]), slice(0, source_grid.values.shape[1]))
    if final_extent is not None:
        try:
            require_metre_projected_crs(source_grid.projection, "Spectral final extent")
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        grid, crop = spectral_context(source_grid, final_extent, feedback)
    elif terminal_tilt and source_layer.crs().isGeographic():
        raise QgsProcessingException("Tilt requires a projected CRS.")
    orientation = to_regular_data_array(grid, fill_missing=not terminal_tilt, allow_missing=True)
    data = orientation.data
    spacing_northing = abs(grid.geotransform[5])
    spacing_easting = abs(grid.geotransform[1])
    detrend, padding, taper, _restore = preprocessing[0]
    try:
        prepared, fft_state = prepare_fft_grid(data.values, detrend, padding, taper)
    except ValueError as error:
        raise QgsProcessingException(str(error)) from error
    frequencies = frequency_grid(
        prepared.shape, spacing_northing, spacing_easting
    )
    transformed = np.fft.fft2(prepared)
    combined = np.ones(prepared.shape, dtype=np.complex128)
    source_values = restore_raster_order(data.values, orientation) if terminal_tilt else grid.values
    outputs = []
    last_index = len(steps)
    feedback.pushInfo(
        "Combined FFT stack: one detrend/padding stage and one forward transform; "
        f"{last_index} transfer operators."
    )
    padded = prepared
    if terminal_tilt:
        grid.metadata = dict(grid.metadata,
                             TW_NODATA="Nearest-filled FFT workspace only; original mask restored")
    final_grid = raster_window(grid, *crop)
    for index, (step, algorithm, settings) in enumerate(
        zip(steps, algorithms, preprocessing), start=1
    ):
        if feedback.isCanceled():
            raise QgsProcessingException("Filter stack was canceled.")
        if terminal_tilt and index == last_index:
            padded = algorithm.calculate_prepared(
                padded, frequencies, spacing_northing, spacing_easting, step.parameters, context
            )
            stage_grid = algorithm.result_grid(final_grid, step.parameters, context)
            stage_grid.metadata["TW_TILT_UNITS"] = "degrees"
        else:
            algorithm.prepare(source_grid, step.parameters, context, feedback)
            response = algorithm.transfer(*frequencies, step.parameters, context)
            if not np.isfinite(response).all():
                raise QgsProcessingException(f"Non-finite FFT response: {algorithm.displayName()}")
            combined *= response
            padded = apply_spectrum(transformed, combined)
            stage_grid = final_grid
        filtered = finish_fft_grid(padded, fft_state, restore_trend=settings[3])
        unadjusted = restore_raster_order(filtered, orientation)
        values = algorithm.finalize_values(unadjusted, source_values, step.parameters, context)
        source_values = unadjusted
        persist = output_path is not None and (keep_intermediate or index == last_index)
        if persist:
            destination = output_path / f"{_safe_output_stem(index, algorithm)}.tif"
        elif temporary_prefix:
            destination = temporary_prefix + f"-{index}.tif"
        else:
            destination = Path(
                QgsProcessingUtils.generateTempFilename(
                    f"{_safe_output_stem(index, algorithm)}.tif"
                )
            )
        description = f"Combined FFT stack through {algorithm.displayName()}"
        unit = stage_grid.unit if terminal_tilt else None
        if temporary_prefix:
            write_geotiff(str(destination), values[crop], stage_grid, description, float("nan"), unit=unit)
        else:
            source = outputs[-1] if outputs else source_grid.source_path
            parameters = {**step.parameters, "INPUT": source, "BAND": int(band), "combined_fft": True}
            if final_extent is not None:
                parameters["extent"] = final_extent.toString()
            previous = history[0]["product"]["name"] if index > 1 else source_layer.name()
            name = previous + " > " + short_operator_name(algorithm.displayName())
            with recording("filter", algorithm.displayName(), step.algorithm_id, parameters) as (stage, _):
                if index == 1 and stage.run.path is not None:
                    copy_logs(source, stage.run.path.parent.parent / Path(destination).name, history[0])
                write_geotiff(str(destination), values[crop], stage_grid, description, float("nan"),
                              unit=unit, history_operation=stage, history_parents=history, product_name=name)
                history = [stage.result]
        outputs.append(str(destination))
        feedback.setProgress(100.0 * index / last_index)
    return outputs[-1], outputs


class SpectrumPlot(QWidget):
    """Small dependency-free Qt plot for radial power spectra."""

    def __init__(self, frequencies, original, filtered=None, parent=None):
        super().__init__(parent)
        self.frequencies = np.asarray(frequencies, dtype=float)
        self.original = np.asarray(original, dtype=float)
        self.filtered = None if filtered is None else np.asarray(filtered, dtype=float)
        self.setMinimumSize(560, 300)

    def _curve(self, painter, rectangle, values, color, lower, upper):
        logged = np.log10(np.maximum(values, np.finfo(float).tiny))
        span = max(upper - lower, np.finfo(float).eps)
        points = []
        for index, value in enumerate(logged):
            x = rectangle.left() + rectangle.width() * index / max(len(logged) - 1, 1)
            y = rectangle.bottom() - rectangle.height() * (value - lower) / span
            points.append(QPointF(x, y))
        if not points:
            return
        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        painter.setPen(QPen(color, 2.0))
        painter.drawPath(path)

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(qt_enum(QPainter, "RenderHint", "Antialiasing"))
        painter.fillRect(self.rect(), self.palette().base())
        plot = QRectF(
            58.0, 18.0, max(self.width() - 82.0, 10.0), max(self.height() - 68.0, 10.0)
        )
        curves = [self.original]
        if self.filtered is not None:
            curves.append(self.filtered)
        logs = [np.log10(np.maximum(curve, np.finfo(float).tiny)) for curve in curves]
        lower = min(float(np.nanmin(curve)) for curve in logs)
        upper = max(float(np.nanmax(curve)) for curve in logs)
        painter.setPen(QPen(self.palette().mid().color(), 1.0))
        painter.drawRect(plot)
        self._curve(painter, plot, self.original, QColor("#202020"), lower, upper)
        if self.filtered is not None:
            self._curve(painter, plot, self.filtered, QColor("#d32f2f"), lower, upper)
        painter.setPen(self.palette().text().color())
        painter.drawText(8, 20, text("log power", "log potencia"))
        painter.drawText(int(plot.left()), self.height() - 16, "0")
        maximum = float(self.frequencies[-1]) if self.frequencies.size else 0.0
        painter.drawText(
            int(plot.right()) - 125,
            self.height() - 16,
            f"{maximum:.4g} {text('rad/unit', 'rad/unidad')}",
        )
        painter.drawText(
            int(plot.center().x()) - 45,
            self.height() - 16,
            text("wavenumber", "número de onda"),
        )
        painter.setPen(QPen(QColor("#202020"), 2.0))
        painter.drawLine(65, 34, 92, 34)
        painter.setPen(self.palette().text().color())
        painter.drawText(98, 39, text("Input", "Entrada"))
        if self.filtered is not None:
            painter.setPen(QPen(QColor("#d32f2f"), 2.0))
            painter.drawLine(155, 34, 182, 34)
            painter.setPen(self.palette().text().color())
            painter.drawText(188, 39, text("Predicted output", "Salida prevista"))
        painter.end()


class SpectrumDialog(QDialog):
    def __init__(self, frequencies, original, filtered, note, parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            text(
                "TerraWorkbench — Radial spectrum preview",
                "TerraWorkbench — Vista previa del espectro radial",
            )
        )
        layout = QVBoxLayout(self)
        description = QLabel(note)
        description.setWordWrap(True)
        layout.addWidget(description)
        layout.addWidget(SpectrumPlot(frequencies, original, filtered, self), 1)
        buttons = QDialogButtonBox(
            qt_enum(QDialogButtonBox, "StandardButton", "Close"), parent=self
        )
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class KnowledgeBaseDialog(QDialog):
    """User-facing scientific library with trusted, clickable references."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TerraWorkbenchKnowledgeBase")
        self.setWindowFlags(self.windowFlags() | qt_enum(Qt, "WindowType", "Tool"))
        self.setMinimumSize(620, 480)
        self.setMaximumSize(900, 760)
        self.resize(760, 680)

        layout = QVBoxLayout(self)
        self.intro = QLabel()
        self.intro.setWordWrap(True)
        layout.addWidget(self.intro)

        self.tabs = QTabWidget()
        self.repository_browser = QTextBrowser()
        self.repository_browser.setOpenExternalLinks(True)
        self.tabs.addTab(self.repository_browser, "")

        self.reference_browser = QTextBrowser()
        self.reference_browser.setOpenExternalLinks(True)
        self.tabs.addTab(self.reference_browser, "")
        handbook = QWidget()
        handbook_layout = QVBoxLayout(handbook)
        self.chapter_search = QLineEdit()
        self.chapter_picker = QComboBox()
        self.handbook_browser = QTextBrowser()
        self.handbook_browser.setOpenExternalLinks(True)
        handbook_layout.addWidget(self.chapter_search)
        handbook_layout.addWidget(self.chapter_picker)
        handbook_layout.addWidget(self.handbook_browser, 1)
        self.tabs.addTab(handbook, "")
        self.chapter_search.textChanged.connect(self.filter_chapters)
        self.chapter_picker.currentIndexChanged.connect(self.show_chapter)
        from .full_manual import FullManualWidget

        self.full_manual = FullManualWidget()
        self.tabs.addTab(self.full_manual, "")
        layout.addWidget(self.tabs, 1)

        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.hide)
        layout.addWidget(self.close_button)
        self.retranslate()
        self.tabs.setCurrentIndex(2)

    def retranslate(self):
        self.setWindowTitle(
            text(
                "TerraWorkbench — Knowledge Base",
                "TerraWorkbench — Base de conocimiento",
            )
        )
        self.intro.setText(
            text(
                "Geophysical scientific library. Links open trusted official documentation, repositories and tests.",
                "Biblioteca científica geofísica. Los enlaces abren documentación oficial confiable, repositorios y pruebas.",
            )
        )
        self.repository_browser.setHtml(self._repository_html())
        self.tabs.setTabText(0, text("Trusted repositories", "Repositorios confiables"))
        self.tabs.setTabText(
            1, text("MAG / GRAV / RAD reference", "Referencia MAG / GRAV / RAD")
        )
        self.tabs.setTabText(2, text("Practical handbook", "Manual práctico"))
        self.tabs.setTabText(
            3,
            {"en": "Complete manual", "es": "Manual completo", "pt": "Manual completo"}[
                language()
            ],
        )
        self.full_manual.retranslate(language())
        self.chapter_search.setPlaceholderText(
            text("Search handbook…", "Buscar en el manual…")
        )
        self.filter_chapters()
        reference_path = potential_fields_reference_path(language())
        if reference_path.is_file():
            self.reference_browser.setMarkdown(
                reference_path.read_text(encoding="utf-8")
            )
        else:
            self.reference_browser.setPlainText(
                text(
                    "The packaged scientific reference could not be found.",
                    "No se encontró la referencia científica empaquetada.",
                )
            )
        self.note.setText(
            text(
                "References support study and comparison. They do not imply a dependency, commercial-software equivalence or automatic permission to copy code.",
                "Una referencia sirve para estudiar y comparar. No implica dependencia, equivalencia con software comercial ni permiso automático para copiar código.",
            )
        )
        self.close_button.setText(text("Close", "Cerrar"))

    def filter_chapters(self, *_args):
        selected = self.chapter_picker.currentData()
        locale = language()
        query = self.chapter_search.text().casefold().strip()
        index = LANGUAGES.index(locale)
        self.chapter_picker.blockSignals(True)
        self.chapter_picker.clear()
        for chapter in CHAPTERS:
            if not query or query in chapter_text(chapter[0], locale).casefold():
                self.chapter_picker.addItem(chapter[1][index], chapter[0])
        row = self.chapter_picker.findData(selected)
        if row >= 0:
            self.chapter_picker.setCurrentIndex(row)
        self.chapter_picker.blockSignals(False)
        self.show_chapter()

    def show_chapter(self, *_args):
        chapter_id = self.chapter_picker.currentData()
        if chapter_id is None:
            self.handbook_browser.setPlainText(
                text("No matching chapters.", "No hay capítulos coincidentes.")
            )
        else:
            self.handbook_browser.setMarkdown(chapter_text(chapter_id, language()))

    @staticmethod
    def _repository_html():
        sections = [
            f"<h2>{text('Open geophysical reference library', 'Biblioteca abierta de referencia geofísica')}</h2>",
            f"<p>{text('Click a project name to open its canonical repository.', 'Haz clic en el nombre de un proyecto para abrir su repositorio canónico.')}</p>",
        ]
        for title, repositories in _KNOWLEDGE_REPOSITORIES:
            english_title = {
                "Campos potenciales y filtros": "Potential fields and filters",
                "Suites geofísicas y QGIS": "Geophysical suites and QGIS",
                "Inversión y modelos 3D": "Inversion and 3D models",
                "Campo principal y formatos": "Main field and formats",
                "Radiometría gamma": "Gamma-ray spectrometry",
            }[title]
            sections.append(f"<h3>{text(english_title, title)}</h3><ul>")
            for name, url, description in repositories:
                localized_description = text(
                    _REPOSITORY_DESCRIPTIONS_EN.get(name, description), description
                )
                sections.append(
                    f'<li><a href="{url}"><b>{name}</b></a> — {localized_description}</li>'
                )
            sections.append("</ul>")
        return "".join(sections)


class FilterInfoDialog(QDialog):
    """Compact per-filter scientific and numerical explanation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TerraWorkbenchFilterInfo")
        self.algorithm = None
        self.algorithm_id = None
        self.setWindowFlags(self.windowFlags() | qt_enum(Qt, "WindowType", "Tool"))
        self.setMinimumSize(480, 400)
        self.resize(720, 680)
        layout = QVBoxLayout(self)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        layout.addWidget(self.browser, 1)
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.hide)
        layout.addWidget(self.close_button)
        self.retranslate()

    def retranslate(self):
        self.close_button.setText(text("Close", "Cerrar"))
        if self.algorithm is None:
            self.setWindowTitle(
                text(
                    "TerraWorkbench — Filter information",
                    "TerraWorkbench — Información del filtro",
                )
            )
        else:
            current = QgsApplication.processingRegistry().algorithmById(
                self.algorithm_id
            )
            if current is not None:
                self.set_algorithm(current)

    def set_algorithm(self, algorithm):
        """Render QGIS help, parameters and trusted reference links."""
        self.algorithm = algorithm
        self.algorithm_id = algorithm.id()
        domain = translate(algorithm_domain(algorithm))
        try:
            help_text = algorithm.shortHelpString().strip()
        except (AttributeError, RuntimeError):
            help_text = ""
        if not help_text:
            help_text = text(
                "No extended description has been written for this algorithm yet. Review its parameters and the TerraWorkbench scientific reference before interpretation.",
                "Aún no se ha escrito una descripción ampliada para este algoritmo. Revise sus parámetros y la referencia científica de TerraWorkbench antes de interpretarlo.",
            )

        parameter_rows = []
        for parameter in algorithm.parameterDefinitions():
            default = parameter.defaultValue()
            default_text = "—" if default is None else str(default)
            parameter_rows.append(
                "<tr>"
                f"<td><code>{html.escape(parameter.name())}</code></td>"
                f"<td>{html.escape(parameter.description())}</td>"
                f"<td>{html.escape(default_text)}</td>"
                "</tr>"
            )

        implementation_rows = []
        for label, value in getattr(algorithm, "implementation_details", ()):
            implementation_rows.append(
                "<tr>"
                f"<td><b>{html.escape(translate(label))}</b></td>"
                f"<td>{html.escape(translate(value))}</td>"
                "</tr>"
            )

        links = _algorithm_reference_links(algorithm)
        link_items = "".join(
            f'<li><a href="{url}">{html.escape(name)}</a></li>' for name, url in links
        )
        self.setWindowTitle(f"TerraWorkbench — {algorithm.displayName()}")
        self.browser.setHtml(
            f"<h2>{html.escape(algorithm.displayName())}</h2>"
            f"<p><b>{text('Group', 'Grupo')}:</b> {html.escape(algorithm.group())}<br>"
            f"<b>{text('Numerical domain', 'Dominio numérico')}:</b> {html.escape(domain)}<br>"
            f"<b>ID Processing:</b> <code>{html.escape(algorithm.id())}</code></p>"
            f"<h3>{text('Implementation and libraries', 'Implementación y librerías')}</h3>"
            f"<table cellspacing='5'>{''.join(implementation_rows)}</table>"
            f"<p><small>{text('Libraries are shown here for transparency; the domain label describes where the calculation operates, not which package implements it.', 'Las librerías se muestran aquí por transparencia; la etiqueta de dominio indica dónde opera el cálculo, no qué paquete lo implementa.')}</small></p>"
            f"<h3>{text('What it does', 'Qué hace')}</h3><p>{html.escape(translate(help_text))}</p>"
            f"<h3>{text('Parameters', 'Parámetros')}</h3>"
            f"<table cellspacing='4'><tr><th>{text('Name', 'Nombre')}</th><th>{text('Description', 'Descripción')}</th>"
            f"<th>{text('Default', 'Predeterminado')}</th></tr>{''.join(parameter_rows)}</table>"
            f"<h3>{text('Trusted reading', 'Lecturas confiables')}</h3>"
            f"<ul>{link_items}</ul>"
            f"<p><i>{text('Check units, CRS, edge effects, noise and geological assumptions before interpreting the output.', 'Compruebe unidades, SRC, efectos de borde, ruido y supuestos geológicos antes de interpretar la salida.')}</i></p>"
        )


def _algorithm_reference_links(algorithm):
    """Return conservative user-reading links for an algorithm family."""
    searchable = " ".join(
        (algorithm.group(), algorithm.displayName(), algorithm_domain(algorithm))
    ).casefold()
    links = []
    if any(term in searchable for term in ("gravity", "magnetic", "harmonica")):
        links.append(("Harmonica", "https://github.com/fatiando/harmonica"))
    if any(term in searchable for term in ("fft", "spectral", "frequency", "fourier")):
        links.append(
            ("GMT grid FFT reference", "https://github.com/GenericMappingTools/gmt")
        )
    if any(
        term in searchable for term in ("igrf", "field-direction", "pole", "equator")
    ):
        links.append(("ppigrf / IGRF-14", "https://github.com/IAGA-VMOD/ppigrf"))
    if any(term in searchable for term in ("bouguer", "normal gravity", "latitude")):
        links.append(("Boule geodetic reference", "https://github.com/fatiando/boule"))
    if any(term in searchable for term in ("gamma", "radiometr", "dose", "euth")):
        links.extend(
            (
                (
                    "IAEA radioelement-mapping guidelines",
                    "https://www-pub.iaea.org/MTCD/publications/PDF/te_1363_web/PDF/Contents.pdf",
                ),
                (
                    "Geoscience Australia radiometrics",
                    "https://www.ga.gov.au/scientific-topics/disciplines/geophysics/radiometrics",
                ),
            )
        )
    if not links:
        links.append(
            (
                "TerraWorkbench reference ecosystem",
                "https://github.com/fatiando/harmonica",
            )
        )
    return links


class ElidedButton(QPushButton):
    """Keep full scientific labels in the tooltip while rendering explicit ellipsis."""

    def __init__(self, value="", parent=None):
        self.full_text = str(value)
        super().__init__(value, parent)

    def setText(self, value):
        self.full_text = str(value)
        self.setToolTip(self.full_text)
        self.update_elision()

    def update_elision(self):
        width = max(1, self.width() - 24)
        value = "\n".join(
            self.fontMetrics().elidedText(
                line, qt_enum(Qt, "TextElideMode", "ElideRight"), width
            )
            for line in self.full_text.splitlines()
        )
        super().setText(value)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_elision()


class FilterStackDock(QDockWidget):
    """Right-side QGIS panel for composing sequential raster filters."""

    languageChanged = pyqtSignal()
    workspaceRequested = pyqtSignal(str, str)
    dropImportFinished = pyqtSignal()

    def __init__(self, parent=None, *, iface=None):
        from .quick_plot import workflow_title

        super().__init__(workflow_title(), parent)
        self.setObjectName("TerraWorkbenchFilterStackDock")
        self.setMinimumWidth(320)
        self.resize(460, 820)
        self.setWindowIcon(QIcon(str(BRAND_ICON_PATH)))
        self._parameter_editors = {}
        self.last_stages = []
        self._algorithm_labels = {}
        self._warned_work_directories = set()
        self._ignored_temporary_imports = set()
        self.iface = iface
        self.hillshade = HillshadeActions(self, iface)
        self._build_ui()
        from .live_preview import LivePreview
        self.live_preview = LivePreview(self, self.live_preview_layout)
        self.apply_preferences()
        self.retranslate()
        self._connect_project()
        self.refresh_layers()
        self.refresh_algorithms()

    def _build_ui(self):
        body = QWidget(self)
        body.setObjectName("TerraWorkbenchBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.header = QFrame()
        self.header.setObjectName("TerraWorkbenchHeader")
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        self.brand_icon = QLabel()
        self.brand_icon.setObjectName("TerraWorkbenchBrandIcon")
        self.brand_icon.setPixmap(QIcon(str(BRAND_ICON_PATH)).pixmap(QSize(36, 36)))
        self.brand_icon.setFixedSize(40, 40)
        brand_copy = QVBoxLayout()
        brand_copy.setSpacing(1)
        self.brand_title = QLabel("TerraWorkbench")
        self.brand_title.setObjectName("TerraWorkbenchBrandTitle")
        self.brand_subtitle = QLabel("Geophysical workflow builder")
        self.brand_subtitle.setWordWrap(True)
        brand_copy.addWidget(self.brand_title)
        brand_copy.addWidget(self.brand_subtitle)
        header_layout.addWidget(self.brand_icon)
        header_layout.addLayout(brand_copy, 1)
        from .quick_plot import run_quick_plot

        self.quick_plot_button = QPushButton()
        self.quick_plot_button.clicked.connect(lambda: run_quick_plot(self))
        self.quick_plot_button.setEnabled(self.iface is not None)
        header_layout.addWidget(self.quick_plot_button)
        layout.addWidget(self.header)

        self.work_directory_button = QToolButton()
        self.work_directory_menu = QMenu(self.work_directory_button)
        self.work_directory_menu.setToolTipsVisible(True)
        self.work_directory_menu.aboutToShow.connect(self._populate_work_directory_menu)
        self.work_directory_button.setMenu(self.work_directory_menu)
        self.work_directory_button.setPopupMode(
            qt_enum(QToolButton, "ToolButtonPopupMode", "InstantPopup")
        )
        self.quick_tools = QGridLayout()
        self.quick_tools.setColumnStretch(3, 1)
        self._quick_tools_wrapped = None
        self.workspace_button = QToolButton()
        self.workspace_button.setIcon(QgsApplication.getThemeIcon("/mActionOpenTable.svg"))
        self.workspace_button.setToolButtonStyle(
            qt_enum(Qt, "ToolButtonStyle", "ToolButtonTextBesideIcon")
        )
        self.workspace_button.clicked.connect(lambda: self.workspaceRequested.emit("", ""))
        layout.addLayout(self.quick_tools)

        self.source_group = QGroupBox("Input raster")
        self.source_group.setObjectName("TerraWorkbenchSection")
        source_layout = QFormLayout(self.source_group)
        self.layer_combo = QComboBox()
        self.layer_combo.currentIndexChanged.connect(self.hillshade.refresh)
        self.layer_combo.setSizeAdjustPolicy(
            qt_enum(
                QComboBox,
                "SizeAdjustPolicy",
                "AdjustToMinimumContentsLengthWithIcon",
            )
        )
        self.band_spin = QSpinBox()
        self.band_spin.setRange(1, 9999)
        self.band_spin.setValue(1)
        source_layout.addRow("Layer", self.layer_combo)
        source_layout.addRow("Band", self.band_spin)
        self.history_button = QPushButton()
        self.history_button.clicked.connect(self.show_processing_history)
        source_layout.addRow(self.history_button)
        layout.addWidget(self.source_group)

        workflow_heading = QHBoxLayout()
        self.workflow_title = QLabel("FILTER WORKFLOW")
        self.workflow_title.setObjectName("TerraWorkbenchSectionTitle")
        self.step_count = QLabel("0 filters")
        self.step_count.setObjectName("TerraWorkbenchCountBadge")
        workflow_heading.addWidget(self.workflow_title)
        workflow_heading.addStretch(1)
        workflow_heading.addWidget(self.step_count)
        layout.addLayout(workflow_heading)

        add_row = QHBoxLayout()
        self.algorithm_combo = QComboBox()
        self.algorithm_combo.hide()
        self.algorithm_button = ElidedButton("Choose filter…")
        self.algorithm_button.setObjectName("TerraWorkbenchAlgorithmButton")
        self.algorithm_button.setSizePolicy(
            qt_enum(QSizePolicy, "Policy", "Ignored"),
            qt_enum(QSizePolicy, "Policy", "Fixed"),
        )
        self.algorithm_button.setToolTip("Open the filter catalogue")
        self.add_button = QPushButton("Add filter")
        self.add_button.setObjectName("TerraWorkbenchAccentButton")
        add_row.addWidget(self.algorithm_button, 1)
        add_row.addWidget(self.add_button)
        layout.addLayout(add_row)

        self.empty_stack_note = QLabel(
            "No filters yet. Choose a method above, then add it to the workflow."
        )
        self.empty_stack_note.setObjectName("TerraWorkbenchEmptyState")
        self.empty_stack_note.setWordWrap(True)
        self.empty_stack_note.setContentsMargins(4, 2, 4, 2)
        layout.addWidget(self.empty_stack_note)
        self.derivative_warning = QLabel()
        self.derivative_warning.setWordWrap(True)
        self.derivative_warning.setObjectName("TerraWorkbenchEmptyState")
        layout.addWidget(self.derivative_warning)

        self.step_list = QListWidget()
        self.step_list.setObjectName("TerraWorkbenchStepList")
        self.step_list.setAlternatingRowColors(True)
        self.step_list.setDragDropMode(
            qt_enum(QAbstractItemView, "DragDropMode", "InternalMove")
        )
        self.step_list.setDefaultDropAction(qt_enum(Qt, "DropAction", "MoveAction"))
        self.step_list.setDragEnabled(True)
        self.step_list.setAcceptDrops(True)
        self.step_list.setDropIndicatorShown(True)
        layout.addWidget(self.step_list, 1)
        self.empty_stack_space = QWidget()
        layout.addWidget(self.empty_stack_space, 1)

        self.stack_actions_layout = QGridLayout()
        self.move_up_button = QToolButton()
        self.move_up_button.setIcon(
            self.style().standardIcon(qt_enum(QStyle, "StandardPixmap", "SP_ArrowUp"))
        )
        self.move_down_button = QToolButton()
        self.move_down_button.setIcon(
            self.style().standardIcon(qt_enum(QStyle, "StandardPixmap", "SP_ArrowDown"))
        )
        for button in (self.move_up_button, self.move_down_button):
            button.setIconSize(QSize(16, 16))
            button.setToolButtonStyle(
                qt_enum(Qt, "ToolButtonStyle", "ToolButtonTextBesideIcon")
            )
        self.duplicate_button = QPushButton("Duplicate")
        self.remove_button = QPushButton("Remove")
        self.clear_button = QPushButton("Clear")
        self.parameters_button = QPushButton("Parameters")
        self.stack_actions_layout.addWidget(self.move_up_button, 0, 0)
        self.stack_actions_layout.addWidget(self.move_down_button, 0, 1)
        self.stack_actions_layout.addWidget(self.parameters_button, 0, 2)
        self.stack_actions_layout.addWidget(self.duplicate_button, 1, 0)
        self.stack_actions_layout.addWidget(self.remove_button, 1, 1)
        self.stack_actions_layout.addWidget(self.clear_button, 1, 2)
        for column in range(3):
            self.stack_actions_layout.setColumnStretch(column, 1)
        layout.addLayout(self.stack_actions_layout)

        self.inspector = QDialog(self.parentWidget() or self)
        self.inspector.setObjectName("TerraWorkbenchFilterInspector")
        self.inspector.setWindowTitle("TerraWorkbench — Filter inspector")
        self.inspector.setWindowFlags(
            self.inspector.windowFlags() | qt_enum(Qt, "WindowType", "Tool")
        )
        self.inspector.setMinimumWidth(520)
        self.inspector.resize(720, 720)
        inspector_layout = QVBoxLayout(self.inspector)
        self.inspector_tabs = QTabWidget()
        parameter_tab = QWidget()
        parameter_tab_layout = QVBoxLayout(parameter_tab)
        self.parameter_group = QGroupBox("Selected filter parameters")
        self.parameter_form = QFormLayout(self.parameter_group)
        self.parameter_form.setRowWrapPolicy(
            qt_enum(QFormLayout, "RowWrapPolicy", "WrapLongRows")
        )
        self.parameter_form.setVerticalSpacing(12)
        self.empty_parameters = QLabel("Select a filter to edit its parameters.")
        self.parameter_form.addRow(self.empty_parameters)
        parameter_tab_layout.addWidget(self.parameter_group)
        parameter_tab_layout.addStretch(1)
        spectrum_tab = QWidget()
        spectrum_layout = QVBoxLayout(spectrum_tab)
        self.spectrum_note = QLabel(
            "Compare the radial power spectrum of the input with the predicted FFT stack."
        )
        self.spectrum_note.setWordWrap(True)
        spectrum_layout.addWidget(self.spectrum_note)
        self.preview_button = QPushButton("Open spectrum preview…")
        spectrum_layout.addWidget(self.preview_button)
        spectrum_layout.addStretch(1)
        igrf_tab = QWidget()
        igrf_layout = QVBoxLayout(igrf_tab)
        self.igrf_note = QLabel(
            "IGRF mode 1 evaluates IGRF-14 at the raster center, survey date and altitude. "
            "Use mode 0 to enter inclination and declination manually. Positive inclination "
            "is downward; declination is clockwise from geographic North."
        )
        self.igrf_note.setWordWrap(True)
        igrf_layout.addWidget(self.igrf_note)
        igrf_layout.addStretch(1)
        parameter_scroll = QScrollArea()
        parameter_scroll.setWidgetResizable(True)
        parameter_scroll.setWidget(parameter_tab)
        self.inspector_tabs.addTab(parameter_scroll, "Parameters")
        self.inspector_tabs.addTab(spectrum_tab, "Spectrum")
        self.inspector_tabs.addTab(igrf_tab, "IGRF")
        inspector_layout.addWidget(self.inspector_tabs)
        self.close_inspector = QPushButton("Close")
        self.close_inspector.clicked.connect(self.inspector.hide)
        inspector_layout.addWidget(self.close_inspector)
        self.algorithm_picker = QDialog(self.parentWidget() or self)
        self.algorithm_picker.setObjectName("TerraWorkbenchAlgorithmPicker")
        self.algorithm_picker.setWindowTitle("Choose a TerraWorkbench filter")
        self.algorithm_picker.setWindowFlags(
            self.algorithm_picker.windowFlags() | qt_enum(Qt, "WindowType", "Tool")
        )
        self.algorithm_picker.setMinimumWidth(560)
        self.algorithm_picker.resize(840, 700)
        picker_layout = QVBoxLayout(self.algorithm_picker)
        picker_layout.setSpacing(12)
        self.domain_filter = QComboBox()
        for key in ("", "SPACE", "FREQUENCY", "MIXED", "MODEL", "OTHER"):
            self.domain_filter.addItem(key, key)
        self.domain_filter.currentIndexChanged.connect(
            lambda: self.filter_algorithm_picker(self.algorithm_search.text())
        )
        picker_layout.addWidget(self.domain_filter)
        self.domain_note = QLabel(
            "SPATIAL = cells and neighbours; FREQUENCY = 2D Fourier/wavenumber; "
            "MIXED = spatial + frequency; PHYSICAL MODEL = equations constrained "
            "by geophysical parameters. Database describes the input, not a numerical domain."
        )
        self.domain_note.setWordWrap(True)
        picker_layout.addWidget(self.domain_note)
        self.search_label = QLabel()
        picker_layout.addWidget(self.search_label)
        self.algorithm_search = QLineEdit()
        self.algorithm_search.setClearButtonEnabled(True)
        self.search_label.setBuddy(self.algorithm_search)
        picker_layout.addWidget(self.algorithm_search)
        self.algorithm_list = QListWidget()
        self.algorithm_list.setAlternatingRowColors(True)
        self.algorithm_list.setSpacing(4)
        picker_layout.addWidget(self.algorithm_list, 1)
        self.algorithm_search_status = QLabel()
        self.algorithm_search_status.setWordWrap(True)
        picker_layout.addWidget(self.algorithm_search_status)
        picker_buttons = QHBoxLayout()
        picker_buttons.addStretch(1)
        self.close_picker = QPushButton("Close")
        self.close_picker.clicked.connect(self.algorithm_picker.hide)
        picker_buttons.addWidget(self.close_picker)
        picker_layout.addLayout(picker_buttons)

        self.knowledge_base = KnowledgeBaseDialog(self.parentWidget() or self)
        self.filter_info = FilterInfoDialog(self.parentWidget() or self)
        self.settings_dialog = SettingsDialog(self.parentWidget() or self)
        self.settings_dialog.preferencesChanged.connect(self.preferences_changed)

        self.output_group = QGroupBox("Outputs")
        self.output_group.setObjectName("TerraWorkbenchSection")
        output_layout = QGridLayout(self.output_group)
        self.output_directory = QLineEdit()
        self.output_directory.setPlaceholderText(
            "Temporary output (or choose a folder)"
        )
        self.output_browse = QPushButton("Browse…")
        self.keep_intermediate = QCheckBox("Save every intermediate raster")
        self.keep_intermediate.setEnabled(False)
        output_layout.addWidget(self.output_directory, 0, 0)
        output_layout.addWidget(self.output_browse, 0, 1)
        output_layout.addWidget(self.keep_intermediate, 1, 0, 1, 2)
        self.review_stages_button = QPushButton()
        self.review_stages_button.setEnabled(False)
        self.review_stages_button.clicked.connect(self.review_stages)
        output_layout.addWidget(self.review_stages_button, 2, 0, 1, 2)
        self.final_extent_label = QLabel()
        self.final_extent_edit = QLineEdit()
        self.final_extent_edit.setPlaceholderText("E min, E max, N min, N max")
        output_layout.addWidget(self.final_extent_label, 3, 0, 1, 2)
        output_layout.addWidget(self.final_extent_edit, 4, 0, 1, 2)
        layout.addWidget(self.output_group)

        self.file_grid = QGridLayout()
        self.import_button = QPushButton("Import…")
        self.knowledge_button = QPushButton("Knowledge…")
        self.knowledge_button.setToolTip(
            "Open formulas, limitations and trusted open-source repositories"
        )
        self.import_menu = QMenu(self.import_button)
        self.import_grid_action = self.import_menu.addAction(
            "Survey grid file…", self.import_grid
        )
        self.import_gdb_action = self.import_menu.addAction(
            "Esri FileGDB folder…", self.import_filegdb
        )
        self.import_geosoft_action = self.import_menu.addAction(
            "Geosoft GeoDatabase inventory/export…", self.import_geosoft_gdb
        )
        self.open_archive_action = self.import_menu.addAction(
            "Open converted survey archive…", self.import_open_archive
        )
        self.export_geosoft_action = self.import_menu.addAction(
            "Export Geosoft GeoDatabase to folder…",
            lambda: self.import_geosoft_gdb(choose_destination=True),
        )
        self.save_import_action = self.import_menu.addAction(
            "Save as GeoTIFF…", self.save_imported_grid
        )
        self.import_menu.aboutToShow.connect(self._update_import_actions)
        self.example_menu = self.import_menu.addMenu("Bundled sample datasets")
        self.sample_mag_action = self.example_menu.addAction(
            "Synthetic magnetic anomaly (nT)",
            lambda: self.load_sample_raster("synthetic_magnetic_anomaly.tif"),
        )
        self.sample_grav_action = self.example_menu.addAction(
            "Synthetic gravity anomaly (mGal)",
            lambda: self.load_sample_raster("synthetic_gravity_anomaly.tif"),
        )
        self.sample_dem_action = self.example_menu.addAction(
            "Synthetic DEM (m)",
            lambda: self.load_sample_raster("synthetic_dem.tif"),
        )
        self.sample_k_action = self.example_menu.addAction(
            "Synthetic potassium (% K)",
            lambda: self.load_sample_raster("synthetic_potassium.tif"),
        )
        self.sample_u_action = self.example_menu.addAction(
            "Synthetic equivalent uranium (ppm eU)",
            lambda: self.load_sample_raster("synthetic_equivalent_uranium.tif"),
        )
        self.sample_th_action = self.example_menu.addAction(
            "Synthetic equivalent thorium (ppm eTh)",
            lambda: self.load_sample_raster("synthetic_equivalent_thorium.tif"),
        )
        self.sample_points_action = self.example_menu.addAction(
            "Synthetic survey points (CSV)",
            self.load_sample_points,
        )
        self.nrcan_menu = self.example_menu.addMenu("NRCan field reference grids")
        self.nrcan_hydraulic_dem_action = self.nrcan_menu.addAction(
            "Hydraulic — DEM",
            lambda: self.load_bundled_reference_grid(
                "Hydraulic/BC_2004_G_Hydraulic_dem.GRD"
            ),
        )
        self.nrcan_hydraulic_mag_action = self.nrcan_menu.addAction(
            "Hydraulic — residual magnetics",
            lambda: self.load_bundled_reference_grid(
                "Hydraulic/BC_2004_G_Hydraulic_mag_res.GRD"
            ),
        )
        self.refresh_bundled_reference_actions()
        self.example_menu.aboutToShow.connect(self.refresh_bundled_reference_actions)
        self.local_data_menu = self.import_menu.addMenu("Local test datasets")
        self.local_data_menu.aboutToShow.connect(self.refresh_local_data_menu)
        self.refresh_local_data_menu()
        self.import_button.setMenu(self.import_menu)
        self.load_button = QPushButton("Load stack…")
        self.save_button = QPushButton("Save stack…")
        self.run_button = QPushButton("Run stack")
        self.run_button.setObjectName("TerraWorkbenchPrimaryButton")
        # Theme-aware emphasis: QGIS highlight colours in light and dark themes.
        self.run_button.setStyleSheet(
            "#TerraWorkbenchPrimaryButton { background-color: palette(highlight);"
            " color: palette(highlighted-text); border: 1px solid palette(dark);"
            " border-radius: 3px; padding: 4px 10px; }"
            "#TerraWorkbenchPrimaryButton:disabled { background-color: palette(button);"
            " color: palette(mid); }"
        )
        self.step_list.setStyleSheet(
            "#TerraWorkbenchStepList::item:selected { background-color: palette(highlight);"
            " color: palette(highlighted-text); }"
        )
        for widget in (self.brand_title, self.workflow_title, self.run_button):
            font = widget.font()
            font.setBold(True)
            widget.setFont(font)
        self.settings_button = QPushButton("Settings…")
        self.file_grid.addWidget(self.import_button, 0, 0)
        self.file_grid.addWidget(self.knowledge_button, 0, 1)
        self.file_grid.addWidget(self.settings_button, 0, 2)
        self.file_grid.addWidget(self.load_button, 1, 0)
        self.file_grid.addWidget(self.save_button, 1, 1)
        self.file_grid.addWidget(self.run_button, 1, 2)
        for column in range(3):
            self.file_grid.setColumnStretch(column, 1)
        self.live_preview_layout = QVBoxLayout()
        layout.addLayout(self.live_preview_layout)
        layout.addLayout(self.file_grid)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(qt_enum(QFrame, "Shape", "NoFrame"))
        scroll.setWidget(body)
        self.setWidget(scroll)
        self.algorithm_button.clicked.connect(self.show_algorithm_picker)
        self.algorithm_search.textChanged.connect(self.filter_algorithm_picker)
        self.algorithm_list.itemClicked.connect(self.choose_algorithm_item)
        self.add_button.clicked.connect(self.add_step)
        self.step_list.currentRowChanged.connect(self.show_step_parameters)
        self.parameters_button.clicked.connect(
            lambda: self.show_step_parameters(self.step_list.currentRow())
        )
        self.duplicate_button.clicked.connect(self.duplicate_step)
        self.remove_button.clicked.connect(self.remove_step)
        self.clear_button.clicked.connect(self.clear_stack)
        self.move_up_button.clicked.connect(lambda: self.move_step(-1))
        self.move_down_button.clicked.connect(lambda: self.move_step(1))
        self.output_browse.clicked.connect(self.choose_output_directory)
        self.output_directory.textChanged.connect(
            lambda text: self.keep_intermediate.setEnabled(bool(text.strip()))
        )
        self.load_button.clicked.connect(self.load_stack)
        self.save_button.clicked.connect(self.save_stack)
        self.preview_button.clicked.connect(self.preview_spectrum)
        self.knowledge_button.clicked.connect(self.show_knowledge_base)
        self.settings_button.clicked.connect(self.show_settings)
        self.run_button.clicked.connect(self.run_stack)
        self.step_list.model().rowsInserted.connect(self._update_stack_state)
        self.step_list.model().rowsRemoved.connect(self._update_stack_state)
        self.step_list.model().rowsMoved.connect(self._update_stack_state)
        self.step_list.currentRowChanged.connect(self._update_stack_state)
        self.layer_combo.currentIndexChanged.connect(self._update_stack_state)
        self.layer_combo.currentIndexChanged.connect(self._update_import_actions)
        self._update_stack_state()

    def _update_stack_state(self, *_args):
        count = self.step_list.count()
        selected = self.step_list.currentRow()
        self.step_count.setText(
            text(
                "{count} filter" if count == 1 else "{count} filters",
                "{count} filtro" if count == 1 else "{count} filtros",
            ).format(count=count)
        )
        self.empty_stack_note.setVisible(count == 0)
        self.step_list.setVisible(count > 0)
        self.empty_stack_space.setVisible(count == 0)
        has_raster = self.layer_combo.count() > 0
        prerequisites = text(
            "Load a raster using Import or choose one in the layer list.",
            "Carga un ráster con Importar o selecciona uno en la lista de capas.",
            "Carregue um raster com Importar ou selecione um na lista de camadas.",
        ) if not has_raster else text(
            "Choose a filter and add it to the list first.",
            "Primero elige un filtro y añádelo a la lista.",
            "Primeiro escolha um filtro e adicione-o à lista.",
        )
        self.run_button.setToolTip(text(
            "Apply the filters in the order shown.",
            "Aplica los filtros en el orden de la lista.",
            "Aplica os filtros na ordem da lista.",
        ) if count and has_raster else prerequisites)
        self.history_button.setToolTip(text(
            "Open the history of the selected layer.",
            "Abre el historial de la capa seleccionada.",
            "Abre o histórico da camada selecionada.",
        ) if has_raster else prerequisites)
        layer = self._selected_raster()
        derived = bool(layer and layer.customProperty(STACK_DERIVED, False))
        repeated = False
        for step in self.steps():
            if _is_derivative(step):
                repeated |= derived
                derived = True
        self.derivative_warning.setText(text(
            "This stack applies a derivative to a derivative. To make separate products, "
            "select the same RTP output as input for each stack.",
            "Esta pila aplica una derivada sobre otra. Para obtener productos separados, "
            "seleccione la misma salida de RTP como entrada de cada pila.",
            "Esta pilha aplica uma derivada sobre outra. Para obter produtos separados, "
            "selecione a mesma saída de RTP como entrada de cada pilha.",
        ))
        self.derivative_warning.setVisible(repeated)
        self.run_button.setEnabled(count > 0 and self.layer_combo.count() > 0)
        self.history_button.setEnabled(self.layer_combo.count() > 0)
        self.save_button.setEnabled(count > 0)
        self.clear_button.setEnabled(count > 0)
        self.duplicate_button.setEnabled(selected >= 0)
        self.parameters_button.setEnabled(selected >= 0)
        self.remove_button.setEnabled(selected >= 0)
        self.move_up_button.setEnabled(selected > 0)
        self.move_down_button.setEnabled(0 <= selected < count - 1)

    def move_step(self, offset):
        """Move the selected filter one position while preserving its data."""
        row = self.step_list.currentRow()
        target = row + int(offset)
        if row < 0 or target < 0 or target >= self.step_list.count():
            return
        item = self.step_list.takeItem(row)
        self.step_list.insertItem(target, item)
        self.step_list.setCurrentItem(item)

    def apply_preferences(self):
        settings = QgsSettings()
        self.band_spin.setValue(settings.value(KEY_BAND, 1, type=int))
        self.output_directory.setText(settings.value(KEY_OUTPUT, "", type=str))
        self.keep_intermediate.setChecked(settings.value(KEY_KEEP, False, type=bool))
        tooltips = settings.value(KEY_TOOLTIPS, True, type=bool)
        self.algorithm_button.setToolTip(
            text(
                "Open the filter catalogue",
                "Abrir el catálogo de filtros",
            )
            if tooltips
            else ""
        )
        self.knowledge_button.setToolTip(
            text(
                "Open formulas, limitations and trusted open-source repositories",
                "Abrir fórmulas, limitaciones y repositorios abiertos confiables",
            )
            if tooltips
            else ""
        )

    def preferences_changed(self):
        self.apply_preferences()
        provider = QgsApplication.processingRegistry().providerById("terraworkbench")
        if provider is not None:
            provider.refreshAlgorithms()
        self.refresh_algorithms()
        self.retranslate()
        self.languageChanged.emit()

    def retranslate(self):
        from .quick_plot import quick_plot_help, quick_plot_label, workflow_title

        self.setWindowTitle(workflow_title())
        self.quick_plot_button.setText(quick_plot_label())
        self.quick_plot_button.setToolTip(quick_plot_help())
        self.quick_plot_button.setWhatsThis(quick_plot_help())
        if getattr(self, "_survey_notices", None):
            from .survey_workspace_dialog import translate_survey_notices

            translate_survey_notices(self)
        self.brand_subtitle.setText(
            text("Geophysical workflow builder", "Constructor de flujos geofísicos")
        )
        self.workflow_title.setText(text("Filter workflow", "Flujo de filtros", "Fluxo de filtros"))
        self.empty_stack_note.setText(
            text(
                "No filters yet. Choose a method above, then add it to the workflow.",
                "Aún no hay filtros. Elija un método arriba y añádalo al flujo.",
            )
        )
        self.source_group.setTitle(text("Input raster", "Ráster de entrada"))
        source_form = self.source_group.layout()
        source_form.labelForField(self.layer_combo).setText(text("Layer", "Capa"))
        from .processing_history_dialog import history_label

        self.history_button.setText(history_label())
        source_form.labelForField(self.band_spin).setText(text("Band", "Banda"))
        self.algorithm_button.setText(text("Choose filter…", "Elegir filtro…"))
        self.add_button.setText(text("Add filter", "Añadir filtro"))
        self.duplicate_button.setText(text("Duplicate", "Duplicar"))
        self.remove_button.setText(text("Remove", "Eliminar"))
        self.clear_button.setText(text("Clear", "Limpiar"))
        self.move_up_button.setText(text("Up", "Subir"))
        self.move_down_button.setText(text("Down", "Bajar"))
        self.move_up_button.setToolTip(
            text("Move the selected filter up", "Subir el filtro seleccionado")
        )
        self.move_down_button.setToolTip(
            text("Move the selected filter down", "Bajar el filtro seleccionado")
        )
        self.step_list.setToolTip(
            text(
                "Drag filters to change their execution order.",
                "Arrastre los filtros para cambiar su orden de ejecución.",
            )
        )
        self.inspector.setWindowTitle(
            text(
                "TerraWorkbench — Filter inspector",
                "TerraWorkbench — Inspector de filtros",
            )
        )
        self.parameter_group.setTitle(
            text("Selected filter parameters", "Parámetros del filtro seleccionado")
        )
        self.parameters_button.setText(text("Parameters", "Parámetros"))
        self.empty_parameters.setText(
            text(
                "Select a filter to edit its parameters.",
                "Seleccione un filtro para editar sus parámetros.",
            )
        )
        self.spectrum_note.setText(
            text(
                "Compare the radial power spectrum of the input with the predicted FFT stack.",
                "Compare el espectro de potencia radial de la entrada con la pila FFT prevista.",
            )
        )
        self.preview_button.setText(
            text("Open spectrum preview…", "Abrir vista previa del espectro…")
        )
        self.igrf_note.setText(
            text(
                "IGRF mode 1 evaluates IGRF-14 at the raster center, survey date and altitude. Use mode 0 to enter inclination and declination manually. Positive inclination is downward; declination is clockwise from geographic North.",
                "El modo IGRF 1 evalúa IGRF-14 en el centro del ráster, fecha y altitud del levantamiento. Use el modo 0 para ingresar inclinación y declinación manualmente. La inclinación positiva apunta hacia abajo; la declinación es horaria desde el Norte geográfico.",
            )
        )
        self.inspector_tabs.setTabText(0, text("Parameters", "Parámetros"))
        self.inspector_tabs.setTabText(1, text("Spectrum", "Espectro"))
        self.inspector_tabs.setTabText(2, "IGRF")
        self.close_inspector.setText(text("Close", "Cerrar"))
        self.algorithm_picker.setWindowTitle(
            text("Choose a TerraWorkbench filter", "Elegir un filtro de TerraWorkbench")
        )
        self.domain_note.setText(
            text(
                "SPATIAL = cells and neighbours; FREQUENCY = 2D Fourier/wavenumber; MIXED = spatial + frequency; PHYSICAL MODEL = equations constrained by geophysical parameters. Database describes the input, not a numerical domain.",
                "ESPACIAL: celdas y sus vecinas. FRECUENCIA: Fourier 2D y número de onda. MIXTO: combina ambos dominios. MODELO FÍSICO: ecuaciones con parámetros geofísicos. Una base de datos es un tipo de entrada, no un dominio numérico.",
            )
        )
        for index, label in enumerate(
            (
                "All domains",
                "Spatial · 2D grids",
                "Frequency · 2D Fourier",
                "Mixed · space and frequency",
                "Physical models",
                "Other grid operations",
            )
        ):
            self.domain_filter.setItemText(index, translate(label))
        self.search_label.setText(
            text(
                "Search by name, alias, group or domain",
                "Buscar por nombre, alias, grupo o dominio",
                "Buscar por nome, alias, grupo ou domínio",
            )
        )
        self.algorithm_search.setPlaceholderText(
            text("TGA, Tilt angle, upward, Fourier…",
                 "TGA, Ángulo Tilt, ascendente, Fourier…",
                 "TGA, Ângulo Tilt, ascendente, Fourier…")
        )
        self.algorithm_search_status.setText(
            text("No filters match the search.",
                 "Ningún filtro coincide con la búsqueda.",
                 "Nenhum filtro corresponde à busca.")
        )
        self.close_picker.setText(text("Close", "Cerrar"))
        self.output_group.setTitle(text("Outputs", "Salidas"))
        self.output_directory.setPlaceholderText(
            text(
                "Temporary output (or choose a folder)",
                "Salida temporal (o elija una carpeta)",
            )
        )
        self.output_browse.setText(text("Browse…", "Examinar…"))
        from .survey_workspace_dialog import tr

        self.review_stages_button.setText(
            tr(
                "Review last run stages…",
                "Revisar etapas de la última ejecución…",
                "Revisar etapas da última execução…",
            )
        )
        self.keep_intermediate.setText(
            text("Save every intermediate raster", "Guardar cada ráster intermedio")
        )
        self.final_extent_label.setText(text(
            "Spectral final extent (optional, input CRS)",
            "Extensión final espectral (opcional, CRS de entrada)",
            "Extensão final espectral (opcional, SRC de entrada)"))
        self.final_extent_edit.setToolTip(text(
            "Enter four bounds in metres. Up to 10 km of real data around the bounds are used before cropping the outputs.",
            "Introduce cuatro límites en metros. Se usan hasta 10 km de datos reales alrededor antes de recortar las salidas.",
            "Insira quatro limites em metros. São usados até 10 km de dados reais ao redor antes de recortar as saídas."))
        self.import_button.setText(text("Import…", "Importar…"))
        self.knowledge_button.setText(text("Knowledge…", "Conocimiento…"))
        self.load_button.setText(text("Load stack…", "Cargar pila…"))
        self.save_button.setText(text("Save stack…", "Guardar pila…"))
        self.run_button.setText(text("Apply", "Aplicar"))
        self.live_preview.retranslate()
        self.settings_button.setText(text("Settings…", "Configuración…"))
        self.import_grid_action.setText(
            text("Survey grid file…", "Archivo de grilla de levantamiento…")
        )
        self.import_gdb_action.setText(
            text("Esri FileGDB folder…", "Carpeta Esri FileGDB…")
        )
        self.import_geosoft_action.setText(
            text(
                "Geosoft GeoDatabase inventory/export…",
                "Inventario y exportación de GeoDatabase Geosoft…",
            )
        )
        self.export_geosoft_action.setText(text(
            "Export Geosoft GeoDatabase to folder…",
            "Exportar GeoDatabase Geosoft a una carpeta…",
        ))
        self.open_archive_action.setText(text(
            "Open converted survey archive…", "Abrir copia abierta de levantamiento…"
        ))
        self.refresh_work_directory()
        self.hillshade.retranslate()
        self.workspace_button.setText(text("Databases…", "Bases de datos…"))
        self._layout_quick_tools()
        for layer in QgsProject.instance().mapLayers().values():
            if is_temporary_import(layer):
                self._mark_import(layer)
        self.example_menu.setTitle(
            text("Bundled sample datasets", "Datos de ejemplo incluidos")
        )
        self.sample_mag_action.setText(
            text("Synthetic magnetic anomaly (nT)", "Anomalía magnética sintética (nT)")
        )
        self.sample_grav_action.setText(
            text(
                "Synthetic gravity anomaly (mGal)",
                "Anomalía gravimétrica sintética (mGal)",
            )
        )
        self.sample_dem_action.setText(text("Synthetic DEM (m)", "DEM sintético (m)"))
        self.sample_k_action.setText(
            text("Synthetic potassium (% K)", "Potasio sintético (% K)")
        )
        self.sample_u_action.setText(
            text(
                "Synthetic equivalent uranium (ppm eU)",
                "Uranio equivalente sintético (ppm eU)",
            )
        )
        self.sample_th_action.setText(
            text(
                "Synthetic equivalent thorium (ppm eTh)",
                "Torio equivalente sintético (ppm eTh)",
            )
        )
        self.sample_points_action.setText(
            text(
                "Synthetic survey points (CSV)",
                "Puntos sintéticos de levantamiento (CSV)",
            )
        )
        self.nrcan_menu.setTitle(
            text("NRCan field reference grids", "Grillas reales de referencia NRCan")
        )
        self.nrcan_hydraulic_dem_action.setText("Hydraulic — DEM")
        self.nrcan_hydraulic_mag_action.setText(
            text("Hydraulic — residual magnetics", "Hydraulic — magnetometría residual")
        )
        self.local_data_menu.setTitle(
            text("Local test datasets", "Datos locales de prueba")
        )
        self.refresh_local_data_menu()
        self.knowledge_base.retranslate()
        self.filter_info.retranslate()
        self.settings_dialog.retranslate()
        for index in range(self.step_list.count()):
            item = self.step_list.item(index)
            self._set_item_step(item, self._item_step(item))
        if self.step_list.currentRow() >= 0:
            if self.update_current_parameters():
                self.show_step_parameters(self.step_list.currentRow(), reveal=False)
        self._update_stack_state()

    def show_settings(self):
        self.settings_dialog.load()
        self.settings_dialog.retranslate()
        self._show_window_left(self.settings_dialog)

    def clear_stack(self):
        if self.step_list.count() == 0:
            return
        if QgsSettings().value(KEY_CONFIRM_CLEAR, True, type=bool):
            answer = QMessageBox.question(
                self,
                "TerraWorkbench",
                text(
                    "Clear every filter from the current stack?",
                    "¿Eliminar todos los filtros de la pila actual?",
                ),
            )
            if answer != qt_enum(QMessageBox, "StandardButton", "Yes"):
                return
        self.step_list.clear()

    def _connect_project(self):
        project = QgsProject.instance()
        self._project_work_directory = project_work_directory(project)
        project.layersAdded.connect(self.refresh_layers)
        project.layersRemoved.connect(self.refresh_layers)
        project.layerTreeRoot().nameChanged.connect(self._layer_renamed)
        project.writeProject.connect(self.warn_temporary_imports)
        project.readProject.connect(self._work_project_changed)
        project.cleared.connect(self._work_project_changed)

    def disconnect_project(self):
        self.live_preview.enabled.setChecked(False)
        self.live_preview.stop()
        self.hillshade.close()
        if getattr(self, "_survey_notices", None):
            from .survey_workspace_dialog import close_survey_notices

            close_survey_notices(self)
        project = QgsProject.instance()
        for signal in (project.layersAdded, project.layersRemoved):
            try:
                signal.disconnect(self.refresh_layers)
            except (TypeError, RuntimeError):
                pass
        for signal, slot in (
            (project.layerTreeRoot().nameChanged, self._layer_renamed),
            (project.writeProject, self.warn_temporary_imports),
            (project.readProject, self._work_project_changed),
            (project.cleared, self._work_project_changed),
        ):
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.algorithm_picker.close()
        self.inspector.close()
        self.knowledge_base.close()
        self.filter_info.close()
        self.settings_dialog.close()

    def showEvent(self, event):
        self.refresh_work_directory()
        self.refresh_layers()
        self.refresh_algorithms()
        super().showEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "workspace_button"):
            self._layout_quick_tools()

    def _layout_quick_tools(self):
        buttons = (self.work_directory_button, self.hillshade.button, self.workspace_button)
        width = sum(button.sizeHint().width() for button in buttons) + 2 * self.quick_tools.spacing()
        wrapped = width > self.width() - 24
        if wrapped == self._quick_tools_wrapped:
            return
        self._quick_tools_wrapped = wrapped
        for button in buttons:
            self.quick_tools.removeWidget(button)
        align = qt_enum(Qt, "AlignmentFlag", "AlignLeft")
        if wrapped:
            self.quick_tools.addWidget(buttons[0], 0, 0, 1, 3, align)
            self.quick_tools.addWidget(buttons[1], 1, 0, align)
            self.quick_tools.addWidget(buttons[2], 1, 1, align)
        else:
            for column, button in enumerate(buttons):
                self.quick_tools.addWidget(button, 0, column, align)

    def _layer_renamed(self, node, _name=None):
        """Keep the source list in step with names edited after a layer was added."""
        if not isinstance(node, QgsLayerTreeLayer):
            return
        index = self.layer_combo.findData(node.layerId())
        if index >= 0:
            self.layer_combo.setItemText(index, node.name())

    def refresh_layers(self, *_args):
        selected_id = self.layer_combo.currentData()
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        layers = [
            layer
            for layer in QgsProject.instance().mapLayers().values()
            if isinstance(layer, QgsRasterLayer) and layer.isValid() and not layer.customProperty(EFFECT)
            and not layer.customProperty("TerraWorkbench/livePreview")
        ]
        for layer in sorted(layers, key=lambda item: item.name().casefold()):
            self.layer_combo.addItem(layer.name(), layer.id())
        selected_index = self.layer_combo.findData(selected_id)
        if selected_index >= 0:
            self.layer_combo.setCurrentIndex(selected_index)
        self.layer_combo.blockSignals(False)
        self.hillshade.refresh()
        self._update_stack_state()

    def refresh_algorithms(self):
        selected_id = self.algorithm_combo.currentData()
        self.algorithm_combo.clear()
        self.algorithm_list.clear()
        self._algorithm_labels.clear()
        locale = language()
        for algorithm in available_algorithms():
            title = algorithm.displayName()
            if algorithm.id() == _MAGNETIC_RTP:
                title += " · " + text(
                    "Recommended for magnetic data", "Recomendado para datos magnéticos",
                    "Recomendado para dados magnéticos",
                )
            label = f"[{translate(algorithm_domain(algorithm))}] {algorithm.group()} — {title}"
            self._algorithm_labels[algorithm.id()] = label
            self.algorithm_combo.addItem(label, algorithm.id())
            self.algorithm_combo.setItemData(
                self.algorithm_combo.count() - 1,
                label,
                qt_enum(Qt, "ItemDataRole", "ToolTipRole"),
            )
            # The item itself must remain textless because its child row renders
            # the label and information button. Painting both causes duplicated,
            # overlapping text on Windows/QGIS dark themes.
            item = QListWidgetItem()
            item.setData(qt_enum(Qt, "ItemDataRole", "UserRole"), algorithm.id())
            english_domain = algorithm_domain(algorithm)
            indexed_words = filter_search_index(
                algorithm.id(), locale, algorithm.displayName(), algorithm.group(),
                algorithm.raster_group[1], translate(english_domain), english_domain,
            )
            item.setData(_SEARCH_TEXT_ROLE, sorted(indexed_words))
            item.setToolTip(label)
            self.algorithm_list.addItem(item)
            row = QWidget(self.algorithm_list)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(2, 1, 2, 1)
            choose_button = ElidedButton(
                title
                + "\n"
                + translate(algorithm_domain(algorithm))
                + " · "
                + algorithm.group()
            )
            choose_button.setFlat(True)
            choose_button.setStyleSheet("text-align: left; padding: 10px;")
            choose_button.setMinimumHeight(64)
            choose_button.setSizePolicy(
                qt_enum(QSizePolicy, "Policy", "Ignored"),
                qt_enum(QSizePolicy, "Policy", "Fixed"),
            )
            choose_button.setToolTip(label)
            choose_button.clicked.connect(
                lambda _checked=False, algorithm_id=algorithm.id(): (
                    self.choose_algorithm_id(algorithm_id)
                )
            )
            info_button = QToolButton()
            info_button.setText("i")
            info_button.setToolTip(
                translate("Method, parameters and libraries")
                + ": "
                + algorithm.displayName()
            )
            info_button.setFixedWidth(30)
            info_button.clicked.connect(
                lambda _checked=False, algorithm_id=algorithm.id(): (
                    self.show_algorithm_info(algorithm_id)
                )
            )
            row_layout.addWidget(choose_button, 1)
            row_layout.addWidget(info_button)
            item.setSizeHint(row.sizeHint())
            self.algorithm_list.setItemWidget(item, row)
        selected_index = self.algorithm_combo.findData(selected_id)
        if selected_index >= 0:
            self.algorithm_combo.setCurrentIndex(selected_index)
        elif self.algorithm_combo.count():
            self.algorithm_combo.setCurrentIndex(0)
        self._update_algorithm_button()
        self.filter_algorithm_picker(self.algorithm_search.text())

    def _update_algorithm_button(self):
        algorithm_id = self.algorithm_combo.currentData()
        label = self._algorithm_labels.get(algorithm_id, "Choose filter…")
        self.algorithm_button.setText(label)
        self.algorithm_button.setToolTip(label)

    def filter_algorithm_picker(self, query):
        words = search_words(query)
        selected_domain = self.domain_filter.currentData()
        has_match = False
        for index in range(self.algorithm_list.count()):
            item = self.algorithm_list.item(index)
            indexed_words = item.data(_SEARCH_TEXT_ROLE)
            algorithm = self._algorithm(
                item.data(qt_enum(Qt, "ItemDataRole", "UserRole"))
            )
            domain = algorithm_domain(algorithm).upper() if algorithm else ""
            if domain.startswith("MIXED OR FREQUENCY"):
                categories = {"MIXED", "FREQUENCY"}
            else:
                categories = {domain.split(" / ", 1)[0]}
                if "SPATIAL" in categories:
                    categories = {"SPACE"}
                elif "PHYSICAL MODEL" in categories:
                    categories = {"MODEL"}
            matches = (
                (not selected_domain or selected_domain in categories)
                and matches_filter(words, indexed_words)
            )
            item.setHidden(not matches)
            has_match |= matches
        self.algorithm_search_status.setVisible(not has_match)

    def choose_algorithm_item(self, item):
        algorithm_id = item.data(qt_enum(Qt, "ItemDataRole", "UserRole"))
        self.choose_algorithm_id(algorithm_id)

    def choose_algorithm_id(self, algorithm_id):
        """Select an algorithm without confusing the adjacent information button."""
        index = self.algorithm_combo.findData(algorithm_id)
        if index >= 0:
            self.algorithm_combo.setCurrentIndex(index)
            self._update_algorithm_button()
        self.algorithm_picker.hide()

    def show_algorithm_info(self, algorithm_id):
        """Open the per-filter information panel without selecting the filter."""
        algorithm = self._algorithm(algorithm_id)
        if algorithm is None:
            return
        self.filter_info.set_algorithm(algorithm)
        self._show_window_left_of(self.filter_info, self.algorithm_picker)

    def show_algorithm_picker(self):
        self.algorithm_search.clear()
        selected_id = self.algorithm_combo.currentData()
        selected_item = None
        for index in range(self.algorithm_list.count()):
            item = self.algorithm_list.item(index)
            if item.data(qt_enum(Qt, "ItemDataRole", "UserRole")) == selected_id:
                selected_item = item
                break
        if selected_item is not None:
            self.algorithm_list.setCurrentItem(selected_item)
            self.algorithm_list.scrollToItem(selected_item)
        self._show_window_left(self.algorithm_picker, vertical_offset=95)
        self.algorithm_search.setFocus()

    def _algorithm(self, algorithm_id):
        return QgsApplication.processingRegistry().algorithmById(algorithm_id)

    def _item_step(self, item):
        return PipelineStep.from_dict(
            item.data(qt_enum(Qt, "ItemDataRole", "UserRole"))
        )

    def _set_item_step(self, item, step):
        algorithm = self._algorithm(step.algorithm_id)
        label = algorithm.displayName() if algorithm else step.algorithm_id
        if algorithm:
            domain = translate(algorithm_domain(algorithm))
            item.setText(f"{algorithm.group()} — {label}")
            item.setToolTip(f"{domain} | {algorithm.group()} — {label}")
        else:
            item.setText(label)
            item.setToolTip(label)
        item.setData(qt_enum(Qt, "ItemDataRole", "UserRole"), step.to_dict())

    def steps(self):
        return [
            self._item_step(self.step_list.item(index))
            for index in range(self.step_list.count())
        ]

    def add_step(self):
        algorithm_id = self.algorithm_combo.currentData()
        algorithm = self._algorithm(algorithm_id)
        if algorithm is None:
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text("No filter is selected.", "No hay ningún filtro seleccionado."),
            )
            return
        try:
            step = PipelineStep(algorithm_id, algorithm_defaults(algorithm))
        except ValueError as error:
            QMessageBox.warning(self, "TerraWorkbench", str(error))
            return
        item = QListWidgetItem()
        self._set_item_step(item, step)
        self.step_list.addItem(item)
        self.step_list.setCurrentItem(item)
        if QgsSettings().value(KEY_INSPECTOR, True, type=bool):
            self._show_inspector_left()

    def duplicate_step(self):
        item = self.step_list.currentItem()
        if item is None:
            return
        row = self.step_list.currentRow() + 1
        copy_item = QListWidgetItem()
        step = self._item_step(item)
        self._set_item_step(
            copy_item, PipelineStep(step.algorithm_id, dict(step.parameters))
        )
        self.step_list.insertItem(row, copy_item)
        self.step_list.setCurrentItem(copy_item)

    def remove_step(self):
        row = self.step_list.currentRow()
        if row >= 0:
            self.step_list.takeItem(row)

    def _clear_parameter_form(self):
        while self.parameter_form.count():
            item = self.parameter_form.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._parameter_editors.clear()

    def show_step_parameters(self, row, *, reveal=True):
        self._clear_parameter_form()
        if row < 0:
            self.parameter_form.addRow(
                QLabel(
                    text(
                        "Select a filter to edit its parameters.",
                        "Seleccione un filtro para editar sus parámetros.",
                    )
                )
            )
            return
        item = self.step_list.item(row)
        step = self._item_step(item)
        algorithm = self._algorithm(step.algorithm_id)
        if algorithm is None:
            self.parameter_form.addRow(
                QLabel(
                    text(
                        "This filter is not currently available.",
                        "Este filtro no está disponible actualmente.",
                    )
                )
            )
            return

        editable = 0
        for definition in algorithm.parameterDefinitions():
            if definition.name() in _FIXED_PARAMETERS:
                continue
            # Provider refresh deletes its C++ parameter objects. Editors must
            # own copies so switching language cannot invalidate unsaved values.
            parameter = definition.clone()
            value = step.parameters.get(parameter.name())
            if isinstance(parameter, QgsProcessingParameterEnum):
                editor = QComboBox()
                editor.addItems(parameter.options())
                editor.setCurrentIndex(parameter.defaultValue() if value is None else int(value))
                editor.currentIndexChanged.connect(self.update_current_parameters)
                editor.currentIndexChanged.connect(self.live_preview.schedule)
            else:
                optional = processing_parameter_is_optional(parameter)
                if value is None and not optional:
                    # Recipes saved before this parameter existed run with its default.
                    value = parameter.defaultValue()
                editor = QLineEdit("" if value is None else str(value))
                editor.setPlaceholderText(
                    text("Optional", "Opcional")
                    if optional
                    else text("Required", "Obligatorio")
                )
                editor.editingFinished.connect(self.update_current_parameters)
                editor.textChanged.connect(self.live_preview.schedule)
            self._parameter_editors[parameter.name()] = (editor, parameter)
            self.parameter_form.addRow(parameter.description(), editor)
            editable += 1
        if not editable:
            self.parameter_form.addRow(
                QLabel(
                    text(
                        "This filter has no additional parameters.",
                        "Este filtro no tiene parámetros adicionales.",
                    )
                )
            )
        if reveal:
            self._show_inspector_left()

    def _show_inspector_left(self):
        self._show_window_left(self.inspector)

    def show_knowledge_base(self):
        """Show the user-facing scientific library beside the compact dock."""
        self._show_window_left(self.knowledge_base)

    def _show_window_left(self, window, vertical_offset=0):
        self._show_window_left_of(window, self, vertical_offset)

    def _show_window_left_of(self, window, anchor, vertical_offset=0):
        anchor_top_left = anchor.mapToGlobal(QPoint(0, 0))
        screen = QApplication.screenAt(anchor_top_left)
        primary = QApplication.primaryScreen()
        available = (
            screen.availableGeometry() if screen else primary.availableGeometry()
        )
        maximum_height = max(320, available.height() - 32)
        window.resize(window.width(), min(window.height(), maximum_height))
        x = max(available.left(), anchor_top_left.x() - window.width() - 8)
        desired_y = anchor_top_left.y() + vertical_offset
        y = min(
            max(available.top(), desired_y),
            available.bottom() - window.height() + 1,
        )
        window.move(x, y)
        window.show()
        window.raise_()

    def import_grid(self):
        source, _selected_filter = QFileDialog.getOpenFileName(
            self,
            text("Import survey grid", "Importar grilla de levantamiento"),
            "",
            text(
                "Survey grids (*.grd *.GRD *.gxf *.GXF *.tif *.tiff *.asc *.xyz *.csv *.txt *.gdb);;All files (*)",
                "Grillas de levantamiento (*.grd *.GRD *.gxf *.GXF *.tif *.tiff *.asc *.xyz *.csv *.txt *.gdb);;Todos los archivos (*)",
            ),
        )
        if not source:
            return
        if Path(source).suffix.lower() == ".gdb":
            self.import_geosoft_gdb(source)
            return
        self._finish_import(source)

    @staticmethod
    def _sample_path(filename):
        return PLUGIN_ROOT / "sample_data" / "synthetic" / filename

    def load_sample_raster(self, filename):
        """Load a bundled redistributable raster and select it as stack input."""
        source = self._sample_path(filename)
        layer = QgsRasterLayer(str(source), source.stem.replace("_", " ").title())
        if not layer.isValid():
            QMessageBox.critical(
                self,
                text(
                    "TerraWorkbench sample data", "Datos de ejemplo de TerraWorkbench"
                ),
                text(
                    "The bundled sample raster could not be opened:\n{source}",
                    "No se pudo abrir el ráster de ejemplo incluido:\n{source}",
                ).format(source=source),
            )
            return None
        from ..qgis_plugin.georamp import apply_default_ramp
        preset = {
            "synthetic_magnetic_anomaly.tif": "tmi",
            "synthetic_gravity_anomaly.tif": "bouguer",
            "synthetic_dem.tif": "dem",
            "synthetic_potassium.tif": "k",
            "synthetic_equivalent_uranium.tif": "u",
            "synthetic_equivalent_thorium.tif": "th",
        }.get(filename)
        apply_default_ramp(layer, preset=preset)
        QgsProject.instance().addMapLayer(layer)
        self.refresh_layers()
        index = self.layer_combo.findData(layer.id())
        if index >= 0:
            self.layer_combo.setCurrentIndex(index)
        return layer

    def load_sample_points(self):
        """Load bundled survey-like CSV points with their declared projected CRS."""
        source = self._sample_path("synthetic_survey_points.csv")
        uri = (
            f"file:///{source.as_posix()}?delimiter=,&xField=easting&yField=northing"
            "&crs=EPSG:32718&detectTypes=yes"
        )
        layer = QgsVectorLayer(
            uri,
            text("Synthetic Survey Points", "Puntos sintéticos de levantamiento"),
            "delimitedtext",
        )
        if not layer.isValid():
            QMessageBox.critical(
                self,
                text(
                    "TerraWorkbench sample data", "Datos de ejemplo de TerraWorkbench"
                ),
                text(
                    "The bundled survey points could not be opened:\n{source}",
                    "No se pudieron abrir los puntos de levantamiento incluidos:\n{source}",
                ).format(source=source),
            )
            return None
        QgsProject.instance().addMapLayer(layer)
        return layer

    @staticmethod
    def _nrcan_sample_path(relative_path):
        return PLUGIN_ROOT / "sample_data" / "nrcan" / relative_path

    def refresh_bundled_reference_actions(self):
        """Hide optional example actions when their source is not distributed."""
        entries = (
            (self.nrcan_hydraulic_dem_action, "Hydraulic/BC_2004_G_Hydraulic_dem.GRD"),
            (
                self.nrcan_hydraulic_mag_action,
                "Hydraulic/BC_2004_G_Hydraulic_mag_res.GRD",
            ),
        )
        for action, filename in entries:
            available = self._nrcan_sample_path(filename).is_file()
            action.setEnabled(available)
            action.setVisible(available)
        self.nrcan_menu.menuAction().setVisible(any(a.isVisible() for a, _ in entries))

    def load_bundled_reference_grid(self, relative_path):
        """Convert a redistributable NRCan GRD without modifying its source."""
        source = self._nrcan_sample_path(relative_path)
        if not source.is_file():
            QMessageBox.critical(
                self,
                "TerraWorkbench",
                text(
                    "The bundled NRCan grid could not be found:\n{source}",
                    "No se encontró la grilla NRCan incluida:\n{source}",
                ).format(source=source),
            )
            return None
        self._finish_import(str(source))
        return source

    @staticmethod
    def _default_local_data_directory():
        candidate = PLUGIN_ROOT / "sample_data" / "local_private"
        return candidate if candidate.is_dir() else None

    def local_data_directory(self):
        """Return the configured external test-data directory, if available."""
        configured = QgsSettings().value(KEY_LOCAL_DATA, "", type=str).strip()
        if configured:
            candidate = Path(configured)
            if candidate.is_dir():
                return candidate
        return self._default_local_data_directory()

    def choose_local_data_directory(self):
        current = self.local_data_directory()
        selected = QFileDialog.getExistingDirectory(
            self,
            text(
                "Choose local test-data folder",
                "Elegir carpeta local de datos de prueba",
            ),
            str(current or ""),
        )
        if selected:
            QgsSettings().setValue(KEY_LOCAL_DATA, selected)
            self.settings_dialog.load()
            self.refresh_local_data_menu()

    def refresh_local_data_menu(self):
        """Rebuild the external-data menu without embedding machine paths."""
        self.local_data_menu.clear()
        choose_action = self.local_data_menu.addAction(
            text("Choose test-data folder…", "Elegir carpeta de datos de prueba…")
        )
        choose_action.triggered.connect(self.choose_local_data_directory)
        directory = self.local_data_directory()
        if directory is None:
            unavailable = self.local_data_menu.addAction(
                text("No local folder configured", "No hay carpeta local configurada")
            )
            unavailable.setEnabled(False)
            return

        open_action = self.local_data_menu.addAction(
            text("Open test-data folder", "Abrir carpeta de datos de prueba")
        )
        open_action.triggered.connect(
            lambda _checked=False, path=directory: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(path))
            )
        )
        self.local_data_menu.addSeparator()
        supported = {
            ".tif",
            ".tiff",
            ".grd",
            ".gxf",
            ".asc",
            ".xyz",
            ".csv",
            ".txt",
            ".gdb",
        }
        candidates = [
            path
            for path in directory.rglob("*")
            if (path.is_file() and path.suffix.casefold() in supported)
            or (path.is_dir() and path.suffix.casefold() == ".gdb")
        ]
        # Do not list the internal files of an Esri FileGDB separately.
        filegdb_directories = {
            path
            for path in candidates
            if path.is_dir() and path.suffix.casefold() == ".gdb"
        }
        candidates = [
            path
            for path in candidates
            if path in filegdb_directories
            or not any(parent in filegdb_directories for parent in path.parents)
        ]
        for path in sorted(candidates, key=lambda item: str(item).casefold()):
            label = str(path.relative_to(directory))
            action = self.local_data_menu.addAction(label)
            action.setToolTip(str(path))
            action.triggered.connect(
                lambda _checked=False, source=path: self.open_local_test_data(source)
            )
        if not candidates:
            empty = self.local_data_menu.addAction(
                text(
                    "No supported datasets found",
                    "No se encontraron datasets compatibles",
                )
            )
            empty.setEnabled(False)

    def open_local_test_data(self, source):
        """Open a real local reference dataset while preserving its source file."""
        source = Path(source)
        if (source.is_dir() and (source / "archive.json").is_file()) or source.name == "archive.json":
            return self.import_open_archive(str(source))
        if source.is_dir() and source.suffix.casefold() == ".gdb":
            self.import_filegdb(str(source))
            return
        suffix = source.suffix.casefold()
        if suffix == ".gdb":
            self.import_geosoft_gdb(str(source))
            return
        if suffix in {".tif", ".tiff"}:
            layer = QgsRasterLayer(str(source), source.stem)
            if layer.isValid():
                from ..qgis_plugin.georamp import apply_default_ramp
                apply_default_ramp(layer)
                QgsProject.instance().addMapLayer(layer)
                self.refresh_layers()
                index = self.layer_combo.findData(layer.id())
                if index >= 0:
                    self.layer_combo.setCurrentIndex(index)
                return layer
            QMessageBox.critical(
                self,
                "TerraWorkbench",
                text(
                    "The raster could not be opened:\n{source}",
                    "No se pudo abrir el ráster:\n{source}",
                ).format(source=source),
            )
            return None
        self._finish_import(str(source))
        return None

    def _geosoft_runtime(self):
        from .dependency_dialog import confirm_gx_conversion

        settings = QgsSettings()
        desktop = find_geosoft_runtime(settings.value("TerraWorkbench/geosoftLocation", ""))
        if desktop:
            if not confirm_gx_conversion(self):
                return None
            return desktop
        return self._managed_geosoft_runtime()

    def _managed_geosoft_runtime(self, *, confirm=True):
        """Return the managed GX runtime, which runs in QGIS' own Python."""
        from .dependency_dialog import managed_conversion_runtime

        return managed_conversion_runtime(self, confirm=confirm)

    @staticmethod
    def _geosoft_progress_label(label, current, total, started):
        if total <= 0:
            return label
        percent = min(100.0, 100 * current / total)
        if 0 < current < total:
            seconds = round((monotonic() - started) * (total - current) / current)
            minutes, seconds = divmod(seconds, 60)
            remaining = text("est. remaining", "restante estimado", "restante estimado")
            return f"{label} · {percent:.1f}% · {remaining} {minutes}:{seconds:02d}"
        return f"{label} · {percent:.1f}%"

    @property
    def drop_import_busy(self):
        return bool(
            getattr(self, "_gdb_import_active", False)
            or getattr(self, "_geosoft_process", None) is not None
            or getattr(self, "_survey_import_count", 0)
        )

    def import_geosoft_gdb(self, source=None, *, choose_destination=False):
        """Ignore repeated import events while a prompt or conversion is active."""
        if getattr(self, "_gdb_import_active", False) or getattr(self, "_geosoft_process", None) is not None:
            return
        self._gdb_import_active = True
        try:
            return self._import_geosoft_gdb(source, choose_destination=choose_destination)
        finally:
            self._gdb_import_active = False
            self.dropImportFinished.emit()

    def _import_geosoft_gdb(self, source=None, *, choose_destination=False):
        if not source:
            source, _selected_filter = QFileDialog.getOpenFileName(
                self,
                text("Choose Geosoft GeoDatabase", "Elegir GeoDatabase Geosoft"),
                "",
                "Geosoft GeoDatabase (*.gdb)",
            )
        if not source:
            return
        runtime = self._geosoft_runtime()
        if runtime is None:
            return
        choice_dialog = QMessageBox(self)
        choice_dialog.setWindowTitle(
            text("Geosoft GeoDatabase export", "Exportación de GeoDatabase Geosoft")
        )
        choice_dialog.setText(
            text(
                "Choose what to recover from the Geosoft GeoDatabase.",
                "Elija qué recuperar de la GeoDatabase Geosoft.",
            )
        )
        choice_dialog.setInformativeText(
            text(
                "The recommended archive preserves native types, text, arrays, dummies and per-channel fiducials, then verifies every channel against a second GX read.",
                "La copia recomendada conserva tipos nativos, texto, arrays, dummies y fiduciales por canal, y verifica cada canal con una segunda lectura GX.",
            )
        )
        inventory_button = choice_dialog.addButton(
            text("Inventory only", "Solo inventario"),
            qt_enum(QMessageBox, "ButtonRole", "ActionRole"),
        )
        extract_button = choice_dialog.addButton(
            text("Legacy numeric CSV (lossy)", "CSV numérico heredado (con pérdidas)"),
            qt_enum(QMessageBox, "ButtonRole", "AcceptRole"),
        )
        archive_button = choice_dialog.addButton(
            text("Convert to open archive (recommended)", "Convertir a archivo abierto (recomendado)"),
            qt_enum(QMessageBox, "ButtonRole", "AcceptRole"),
        )
        choice_dialog.setDefaultButton(archive_button)
        cancel_button = choice_dialog.addButton(
            qt_enum(QMessageBox, "StandardButton", "Cancel")
        )
        execute = getattr(choice_dialog, "exec", None) or choice_dialog.exec_
        execute()
        if choice_dialog.clickedButton() == cancel_button:
            return
        extract_all = choice_dialog.clickedButton() == extract_button
        open_archive = choice_dialog.clickedButton() == archive_button
        if choice_dialog.clickedButton() not in (inventory_button, extract_button, archive_button):
            return
        if open_archive and not runtime.standalone:
            # The verified open archive needs QGIS' Python and its managed
            # packages (pyarrow); a desktop install bundles another Python.
            runtime = self._managed_geosoft_runtime(confirm=False)
            if runtime is None:
                return
        destination = None
        if choose_destination:
            destination = QFileDialog.getExistingDirectory(
                self, text("Choose GDB export folder", "Elegir carpeta de exportación GDB")
            )
            if not destination:
                return
        try:
            output, temporary_root = self._import_destination(source, destination)
            output = str(output)
        except OSError as error:
            self._import_error(error)
            return
        bridge = PLUGIN_ROOT / "qgis_plugin/geosoft_bridge.py"
        arguments = [str(bridge), "--input", str(source), "--output", str(output)]
        if extract_all:
            arguments.append("--extract-all")
        if open_archive:
            arguments.append("--open-archive")
        process = QProcess(self)
        process_environment = QProcessEnvironment.systemEnvironment()
        # The child needs TerraWorkbench's managed packages (pyarrow, etc.)
        # with either GX engine, including the installed desktop runtime.
        process_environment.insert(
            "TERRAWORKBENCH_DEPENDENCY_PATH", str(dependency_directory())
        )
        if runtime.standalone:
            process_environment.remove("TERRAWORKBENCH_GX_DESKTOP")
            process_environment.insert("TERRAWORKBENCH_GEOSOFT_SITE", str(runtime.root))
            from ..qgis_plugin.gx_runtime_setup import dotnet_environment

            for key, value in dotnet_environment(dependency_directory() / "_gx_runtime").items():
                process_environment.insert(key, value)
            if runtime.redist:
                process_environment.insert("TERRAWORKBENCH_GX_REDIST", str(runtime.redist))
            process_environment.insert(
                "TERRAWORKBENCH_GEOSOFT_ENGINE",
                "Geosoft GX Developer public runtime (BSD-2-Clause)",
            )
        else:
            process_environment.insert("TERRAWORKBENCH_GX_DESKTOP", "1")
            process_environment.remove("TERRAWORKBENCH_GX_REDIST")
            process_environment.remove("TERRAWORKBENCH_GEOSOFT_SITE")
            process_environment.insert(
                "TERRAWORKBENCH_GEOSOFT_ENGINE",
                "Installed Geosoft Python runtime",
            )
        process.setProcessEnvironment(process_environment)
        starting_message = (
            text(
                "Starting the public Geosoft GX Developer reader…",
                "Iniciando el lector público Geosoft GX Developer…",
            )
            if runtime.standalone
            else text(
                "Starting the installed Geosoft runtime…",
                "Iniciando el runtime instalado de Geosoft…",
            )
        )
        progress = QProgressDialog(
            starting_message, text("Cancel", "Cancelar"), 0, 0, self
        )
        progress.setWindowTitle("TerraWorkbench — Geosoft GeoDatabase")
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        self._geosoft_process = process
        self._geosoft_progress = progress
        cancelled = timed_out = finishing = False
        pending_output = b""
        previous_phase, phase_started = "", monotonic()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        watchdog.setTimerType(qt_enum(Qt, "TimerType", "PreciseTimer"))
        watchdog.setInterval(60_000)
        access_message = text(
            "Geosoft GX could not obtain access. Sign in to Seequent Connect and check its connection and license, then retry.",
            "Geosoft GX no pudo obtener acceso. Inicie sesión en Seequent Connect y compruebe la conexión y la licencia antes de reintentar.",
            "O Geosoft GX não conseguiu obter acesso. Entre no Seequent Connect e verifique a conexão e a licença antes de tentar novamente.",
        )

        labels = {
            "source": text("Checking source…", "Comprobando el original…", "Verificando o original…"),
            "copy": text("Copying source for the GX reader…", "Copiando el original para el lector GX…", "Copiando o original para o leitor GX…"),
            "ready": text("Reading Geosoft metadata…", "Leyendo metadatos Geosoft…", "Lendo metadados Geosoft…"),
            "archive": text("Reading GX and writing archive", "Leyendo GX y guardando el archivo", "Lendo GX e gravando o arquivo"),
            "verify": text("Verifying archive", "Verificando el archivo", "Verificando o arquivo"),
            "seal": text("Rechecking source", "Volviendo a comprobar el original", "Verificando novamente o original"),
        }

        def timeout():
            nonlocal timed_out
            timed_out = True
            process.kill()

        def update_progress():
            nonlocal pending_output, previous_phase, phase_started
            lines = (pending_output + bytes(process.readAllStandardOutput())).split(b"\n")
            pending_output = lines.pop()
            for raw in lines:
                if finishing or cancelled or timed_out:
                    break
                line = raw.decode(errors="replace").strip()
                if not line.startswith("TW_GX_PHASE "):
                    continue
                _, phase, *counts = line.split()
                if phase != previous_phase:
                    previous_phase, phase_started = phase, monotonic()
                if phase == "wait":
                    watchdog.start()
                    progress.setRange(0, 0)
                    progress.setLabelText(text(
                        "Waiting for Geosoft GX / Seequent Connect (up to 60 seconds)…",
                        "Esperando a Geosoft GX / Seequent Connect (hasta 60 segundos)…",
                        "Aguardando o Geosoft GX / Seequent Connect (até 60 segundos)…",
                    ))
                else:
                    watchdog.stop()
                    if phase not in labels:
                        continue
                    if len(counts) == 2:
                        current, total = map(int, counts)
                        if total > 0:
                            progress.setRange(0, 1000)
                            progress.setLabelText(self._geosoft_progress_label(
                                labels[phase], current, total, phase_started
                            ))
                            progress.setValue(current * 1000 // total)
                            continue
                    progress.setRange(0, 0)
                    progress.setLabelText(labels[phase])

        def finished(exit_code, _exit_status=None):
            nonlocal finishing
            if finishing:
                return
            finishing = True
            try:
                finish_import(exit_code)
            finally:
                self._geosoft_process = None
                self._geosoft_progress = None
                self.dropImportFinished.emit()

        def finish_import(exit_code):
            watchdog.stop()
            error_text = (
                bytes(process.readAllStandardError()).decode(errors="replace").strip()
            ) or process.errorString()
            progress.canceled.disconnect(cancel_process)
            progress.close()
            process.deleteLater()
            if cancelled or getattr(self, '_tw_disposing', False):
                return
            from .dependency_dialog import runtime_error_message, show_gx_error

            if timed_out:
                QMessageBox.critical(self, "TerraWorkbench", text(
                    "Geosoft GX did not respond within 60 seconds.",
                    "Geosoft GX no respondió en 60 segundos.",
                    "O Geosoft GX não respondeu em 60 segundos.",
                ) + "\n\n" + access_message)
            elif exit_code == 0:
                if open_archive:
                    self.import_open_archive(Path(output) / (Path(source).stem + ".twarchive"))
                else:
                    self._load_geosoft_outputs(source, output, temporary_root)
            elif runtime.standalone and any(marker in error_text for marker in (
                "GX_DOTNET6:", "GX_REDIST_CONFIG:", "TW_GX_CHECK:", "geodist.dll", "hostfxr",
            )):
                show_gx_error(self, error_text)
            elif any(term in error_text.casefold() for term in (
                "sign-in", "sign in", "not signed in", "authentication", "licence",
                "license", "subscription", "entitlement", "checkout", '"access_required": true',
            )):
                QMessageBox.critical(self, "TerraWorkbench", f"{access_message}\n\n{error_text}")
            else:
                error_text = runtime_error_message(error_text)
                failure_text = (
                    text(
                        "The public Geosoft GX Developer reader failed.",
                        "Falló el lector público Geosoft GX Developer.",
                    )
                    if runtime.standalone
                    else text(
                        "The installed Geosoft runtime failed. Confirm that it is available to this user.",
                        "Falló el runtime instalado de Geosoft. Confirme que esté disponible para este usuario.",
                    )
                )
                diagnostic = error_text or text(
                    "No diagnostic was returned.", "No se devolvió diagnóstico."
                )
                QMessageBox.critical(
                    self,
                    "TerraWorkbench",
                    f"{failure_text}\n\n{diagnostic}",
                )

        def cancel_process():
            nonlocal cancelled
            cancelled = True
            watchdog.stop()
            process.kill()

        def process_error(error):
            if error == qt_enum(QProcess, "ProcessError", "FailedToStart"):
                finished(-1)

        watchdog.timeout.connect(timeout)
        process.readyReadStandardOutput.connect(update_progress)
        process.finished.connect(finished)
        process.errorOccurred.connect(process_error)
        progress.canceled.connect(cancel_process)
        progress.show()
        watchdog.start()
        process.start(str(runtime.python), arguments)

    def import_open_archive(self, source=None):
        """Load a verified open copy with existing survey layers, without GX."""
        from ..terraworkbench_core.gdb_archive import attach_archive
        if source is None:
            source, _ = QFileDialog.getOpenFileName(
                self, text("Open converted survey archive…", "Abrir copia abierta de levantamiento…"),
                "", "Open survey archive (archive.json catalog.sqlite *.parquet)",
            )
        if not source:
            return
        archive = Path(source).resolve()
        if archive.is_file():
            archive = archive.parent.parent if archive.suffix.lower() == ".parquet" else archive.parent

        def import_data(store, canceled, progress):
            started = monotonic()

            def copied(done, total):
                label = text("Copying verified archive", "Copiando el archivo verificado", "Copiando o arquivo verificado")
                progress(self._geosoft_progress_label(label, done, total, started))

            try:
                return attach_archive(store, archive, canceled, copied, require_aligned_xy=True)
            except ValueError as error:
                message = str(error)
                if message.startswith("X/Y fiducials differ."):
                    message = text(
                        message,
                        "Los fiduciales X/Y difieren. El archivo se conserva; crear el mapa requiere una alineación explícita.",
                        "Os fiduciais X/Y diferem. O arquivo é preservado; criar o mapa requer alinhamento explícito.",
                    )
                raise ValueError(message) from error

        self._start_gdb_survey_maps(str(archive.parent), [(archive.stem, import_data)])

    def import_survey_xyz(self, source):
        """Review Geosoft sectioned XYZ in the existing survey text wizard."""
        from .text_import_dialog import TextImportDialog
        from ..terraworkbench_core.survey_store import available_name

        wizard = TextImportDialog(source, self)
        try:
            if wizard.exec() != qt_enum(QDialog, "DialogCode", "Accepted"):
                return
            options, metadata = wizard.options, wizard.survey_metadata
            create_map = wizard.create_map.isChecked()
        finally:
            wizard.deleteLater()
        path = Path(source)

        def import_data(store, canceled, progress):
            used = {row["name"] for row in store.databases(include_archived=True)}
            return store.import_file(
                path, name=available_name(path.stem, used), text_options=options,
                metadata=metadata, canceled=canceled, progress=progress,
            )

        self._start_gdb_survey_maps(path.parent, [(path.stem, import_data)], create_map=create_map)

    def _start_gdb_survey_maps(self, folder, jobs, workspace=None, *, create_map=True):
        """Run the existing survey worker for point data from the GDB importers."""
        from qgis.PyQt.QtCore import QSettings
        from .survey_workspace_dialog import (
            KEY_WORKSPACE,
            StoreWorker,
            SurveyWorkspaceDialog,
            notify_survey_database,
        )
        from ..compat.survey_store import SurveyStore
        from ..qgis_plugin.survey_map_layers import add_survey_map

        saved = QSettings().value(KEY_WORKSPACE, "", type=str)
        fallback = Path(folder) / "TerraWorkbench surveys"
        workspace = workspace or (
            Path(saved)
            if saved and (Path(saved) / "catalog.sqlite").is_file()
            else fallback
        )

        def run(cancel, progress):
            store = SurveyStore(workspace, create=True)
            results = []
            rows_label = text("Importing rows", "Importando filas", "Importando linhas")

            def import_progress(value):
                progress(f"{rows_label} · {value:,}" if isinstance(value, int) else value)

            for name, import_data in jobs:
                try:
                    database_id = import_data(store, canceled=cancel, progress=import_progress)
                    if not create_map:
                        results.append((database_id, name, None, None))
                        continue
                    metadata = json.loads(next(row["metadata"] for row in store.databases() if row["id"] == database_id))
                    results.append(
                        SurveyWorkspaceDialog._try_survey_map(
                            store, database_id, cancel, progress,
                            columns=metadata.get("gdb_map_columns"), automatic=True,
                        )
                    )
                except InterruptedError:
                    raise
                except Exception as error:
                    results.append((None, name, None, str(error)))
            return store, results

        progress = QProgressDialog(
            text("Importing survey observations…", "Importando observaciones del levantamiento…", "Importando observações do levantamento…"),
            text("Cancel", "Cancelar"),
            0,
            0,
            self,
        )
        worker = StoreWorker(run, self)

        def complete(result):
            if getattr(self, "_tw_disposing", False):
                return
            store, results = result
            QSettings().setValue(KEY_WORKSPACE, str(store.root))
            messages, retry = [], []
            for database_id, name, package, error in results:
                if database_id:
                    notify_survey_database(self.iface, store.root, database_id, name, self)
                if package:
                    try:
                        add_survey_map(
                            QgsProject.instance(), store, database_id, name, package
                        )
                        if not package[2]["has_line_channel"]:
                            messages.append(
                                f"{name}: "
                                + text(
                                    "No line channel; samples and boundary only.",
                                    "Sin canal de línea; solo muestras y contorno.",
                                )
                            )
                    except Exception as failure:
                        messages.append(f"{name}: {failure}")
                elif error:
                    messages.append(f"{name}: {error}")
                elif create_map:
                    from .survey_map_dialog import choose_map_channels
                    from ..terraworkbench_core.survey_map import survey_map_channels

                    current = survey_map_channels(store, database_id)[0]
                    fields = [row["name"] for row in store.channels(database_id)]
                    channels = choose_map_channels(self, current, fields)
                    if channels is not None:
                        store.configure_geometry(
                            database_id,
                            channels.x,
                            channels.y,
                            channels.crs,
                            line=channels.line,
                        )
                        retry.append(
                            (name, lambda _store, canceled, progress, value=database_id: value)
                        )
            if retry:
                self._start_gdb_survey_maps(
                    store.root.parent, retry, workspace=store.root
                )
            if messages:
                from qgis.utils import iface

                if iface is not None:
                    iface.messageBar().pushWarning(
                        "TerraWorkbench", " | ".join(messages)
                    )

        def fail(message):
            if not getattr(self, "_tw_disposing", False):
                QMessageBox.warning(self, "TerraWorkbench", message)

        def report_cancelled():
            if self.iface is not None and not getattr(self, "_tw_disposing", False):
                self.iface.messageBar().pushInfo('TerraWorkbench', text(
                    'Survey import cancelled.', 'Importación del levantamiento cancelada.',
                    'Importação do levantamento cancelada.'))

        def release_after(callback):
            def handle(*args):
                try:
                    callback(*args)
                finally:
                    self._survey_import_count -= 1
                    self.dropImportFinished.emit()
            return handle

        worker.completed.connect(release_after(complete))
        worker.failed.connect(release_after(fail))
        worker.cancelled.connect(release_after(report_cancelled))
        def update_import_progress(label):
            if not progress.wasCanceled():
                progress.setLabelText(label)

        worker.progress.connect(update_import_progress)
        progress.canceled.connect(worker.requestInterruption)
        worker.finished.connect(progress.close)
        worker.finished.connect(progress.deleteLater)
        worker.finished.connect(worker.deleteLater)
        self._survey_import_count = getattr(self, '_survey_import_count', 0) + 1
        progress.show()
        worker.start()

    def _load_geosoft_outputs(self, source, output, temporary_root=None):
        self._last_geosoft_point_layer = None
        self._geosoft_survey_map_started = False
        manifest_path = Path(output) / f"{Path(source).stem}_inventory.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            return 0
        loaded = 0
        for key, suffix in (
            ("channels_csv", text("channels", "canales", "canais")),
            ("lines_csv", text("lines", "líneas", "linhas")),
        ):
            path = manifest.get(key)
            if not path or not Path(path).is_file():
                continue
            url = QUrl.fromLocalFile(path)
            query = QUrlQuery()
            query.addQueryItem("type", "csv")
            query.addQueryItem("detectTypes", "yes")
            query.addQueryItem("geomType", "none")
            url.setQuery(query)
            layer = QgsVectorLayer(
                url.toString(),
                f"{Path(source).stem} — {suffix} — Geosoft GeoDatabase",
                "delimitedtext",
            )
            if layer.isValid():
                self._mark_geosoft_source(layer, source, manifest)
                if temporary_root is not None:
                    self._mark_import(layer, temporary_root)
                QgsProject.instance().addMapLayer(layer)
                loaded += 1
        csv_path = manifest.get("csv")
        if csv_path and Path(csv_path).is_file():
            from ..qgis_plugin.survey_map_import import import_geosoft_observations

            name = Path(source).stem

            def import_data(store, canceled, progress):
                return import_geosoft_observations(
                    store, csv_path, name, manifest, canceled, progress
                )

            self._start_gdb_survey_maps(
                QgsApplication.qgisSettingsDirPath(), [(name, import_data)]
            )
            self._geosoft_survey_map_started = True
        return loaded

    def _offer_survey_gridding(self, point_layer):
        """Retained legacy integration hook; no automatic prompt in the 1.2 flow.

        Existing workspace gridding is explicit. External host extensions may
        call this hook; retain until a separately announced deprecation.
        """
        answer = QMessageBox.question(
            self,
            text("Create analysis grid", "Crear grilla de análisis"),
            text(
                "The GeoDatabase points are now open QGIS data. Open the gridding tool to select a channel and create a GeoTIFF for RTP/RTE in TerraWorkbench Workflow?",
                "Los puntos de GeoDatabase ya están abiertos en QGIS. ¿Abrir la herramienta de interpolación para elegir un canal y crear un GeoTIFF para RTP/RTE en Flujo de trabajo TerraWorkbench?",
                "Os pontos da GeoDatabase já estão abertos no QGIS. Abrir a ferramenta de interpolação para selecionar um canal e criar um GeoTIFF para RTP/RTE no Fluxo de trabalho TerraWorkbench?",
            ),
            qt_enum(QMessageBox, "StandardButton", "Yes")
            | qt_enum(QMessageBox, "StandardButton", "No"),
            qt_enum(QMessageBox, "StandardButton", "Yes"),
        )
        if answer != qt_enum(QMessageBox, "StandardButton", "Yes"):
            return
        fields = {name.casefold(): name for name in point_layer.fields().names()}
        preferred = ("magcom", "magdiur", "magraw", "maguncom", "srvmglev", "f_nadr")
        value_field = next((fields[name] for name in preferred if name in fields), "")
        import processing

        processing.execAlgorithmDialog(
            "terraworkbench:grid_survey_points",
            {
                "INPUT": point_layer,
                "VALUE_FIELD": value_field,
                "CELL_SIZE": 0.0,
                "METHOD": 0,
                "POWER": 2.0,
                "NEIGHBORS": 12,
                "SEARCH_RADIUS": 0.0,
            },
        )

    @staticmethod
    def _mark_geosoft_source(layer, source, manifest):
        layer.setCustomProperty(
            "TerraWorkbench/sourceFormat",
            manifest.get("source_format", "Geosoft GeoDatabase"),
        )
        layer.setCustomProperty("TerraWorkbench/sourceFile", str(source))
        layer.setCustomProperty(
            "TerraWorkbench/conversionEngine",
            manifest.get("conversion_engine", "Geosoft runtime"),
        )
        metadata = layer.metadata()
        metadata.setTitle(layer.name())
        metadata.setAbstract(
            "Imported from a Geosoft GeoDatabase and converted to open CSV by "
            "TerraWorkbench. The exported layer is standard QGIS data."
        )
        metadata.addHistoryItem(f"Source: Geosoft GeoDatabase: {Path(source).name}")
        layer.setMetadata(metadata)

    def import_filegdb(self, source=None):
        if not source:
            source = QFileDialog.getExistingDirectory(
                self, text("Choose Esri FileGDB folder", "Elegir carpeta Esri FileGDB")
            )
        if not source:
            return
        if Path(source).suffix.lower() != ".gdb":
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Choose a folder ending in .gdb.",
                    "Elija una carpeta que termine en .gdb.",
                ),
            )
            return
        subdatasets = list_raster_subdatasets(source)
        vector_layers = list_vector_layers(source)
        choices = []
        targets = {}
        if vector_layers:
            all_label = text(
                "[Vector] Load every feature class and table",
                "[Vector] Cargar todas las clases de entidad y tablas",
            )
            choices.append(all_label)
            targets[all_label] = ("all_vectors", None)
            for name in vector_layers:
                label = f"{text('[Vector]', '[Vector]')} {name}"
                choices.append(label)
                targets[label] = ("vector", name)
        for name, description in subdatasets:
            label = f"[Raster] {description or name}"
            choices.append(label)
            targets[label] = ("raster", (name, description or name))
        if not choices:
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "No readable raster, feature class or table was found in this FileGDB.",
                    "No se encontró ningún ráster, clase de entidad o tabla legible en esta FileGDB.",
                ),
            )
            return
        selected, accepted = QInputDialog.getItem(
            self,
            text("Open Esri FileGDB content", "Abrir contenido de Esri FileGDB"),
            text("Dataset", "Dataset"),
            choices,
            0,
            False,
        )
        if not accepted:
            return
        kind, value = targets[selected]
        if kind == "raster":
            dataset, label = value
            self._finish_import(source, dataset, layer_name=label)
            return
        names = vector_layers if kind == "all_vectors" else [value]
        from functools import partial
        from qgis.core import QgsWkbTypes
        from ..qgis_plugin.survey_map_import import import_filegdb_points

        jobs = []
        loaded = 0
        for name in names:
            layer = QgsVectorLayer(f"{source}|layername={name}", name, "ogr")
            if not layer.isValid():
                continue
            point = QgsWkbTypes.flatType(layer.wkbType()) == qt_enum(
                QgsWkbTypes, "Type", "Point"
            )
            if point:
                survey_name = f"{Path(source).stem} — {name}"
                jobs.append(
                    (
                        survey_name,
                        partial(
                            import_filegdb_points,
                            source=source,
                            layer_name=name,
                            name=survey_name,
                        ),
                    )
                )
            else:
                QgsProject.instance().addMapLayer(layer)
            loaded += 1
        if jobs:
            self._start_gdb_survey_maps(Path(source).parent, jobs)
        if loaded != len(names):
            message = text(
                "Loaded {loaded} of {total} FileGDB vector/table layers.",
                "Se cargaron {loaded} de {total} capas vectoriales/tablas de FileGDB.",
            ).format(loaded=loaded, total=len(names))
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                message,
            )

    def _import_error(self, error):
        from ..qgis_plugin.dependencies import HarmonicaUnavailableError

        if isinstance(error, HarmonicaUnavailableError):
            from .dependency_dialog import open_dependency_dialog

            reply = QMessageBox.question(
                self, "TerraWorkbench", text(
                    "QGIS could not load Harmonica to read the Geosoft grid. "
                    "Open the TerraWorkbench dependency manager?",
                    "QGIS no pudo cargar Harmonica para leer la grilla Geosoft. "
                    "¿Abrir el gestor de dependencias de TerraWorkbench?",
                    "O QGIS não conseguiu carregar o Harmonica para ler a grade Geosoft. "
                    "Abrir o gerenciador de dependências do TerraWorkbench?",
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                open_dependency_dialog(self)
            return
        QMessageBox.critical(
            self, "TerraWorkbench",
            text("Import failed:\n{error}", "Falló la importación:\n{error}").format(error=error),
        )

    @staticmethod
    def _mark_import(layer, root=None):
        mark_temporary_import(layer, text("temporary", "temporal"), root)

    def _import_destination(self, source, destination=None):
        directory = destination or self._active_work_directory()
        temporary_root = temporary_import_root() if directory is None else None
        return new_import_directory(source, directory or temporary_root), temporary_root

    def _update_import_actions(self):
        layer = self._selected_raster()
        self.save_import_action.setText(
            text("Save in work folder", "Guardar en la carpeta de trabajo")
            if import_working_directory() else text("Save as…", "Guardar como…")
        )
        self.save_import_action.setEnabled(layer is not None and is_temporary_import(layer))
        self.hillshade.refresh()

    def _work_project_changed(self, *_args):
        self._ignored_temporary_imports.clear()
        self._warned_work_directories.clear()
        self._project_work_directory = project_work_directory()
        self.refresh_work_directory()

    def _active_work_directory(self):
        from qgis import utils

        configured = project_work_directory()
        active = import_working_directory()
        if (configured is not None and active is None
                and configured not in self._warned_work_directories and utils.iface is not None):
            self._warned_work_directories.add(configured)
            utils.iface.messageBar().pushWarning("TerraWorkbench", text(
                "Work folder unavailable: {path}. Using QGIS temporary storage.",
                "Carpeta de trabajo no disponible: {path}. Se usa la carpeta temporal de QGIS.",
            ).format(path=configured))
        return active

    def refresh_work_directory(self):
        self._project_work_directory = project_work_directory()
        active = self._active_work_directory()
        button = self.work_directory_button
        label = text("Work folder", "Carpeta de trabajo")
        if active is None:
            value = text("Temporary (QGIS)", "Temporal (QGIS)")
            button.setToolTip(str(temporary_import_root()))
        else:
            value = button.fontMetrics().elidedText(
                active.name or str(active), qt_enum(Qt, "TextElideMode", "ElideMiddle"), 160
            )
            button.setToolTip(str(active))
        button.setText(f"{label}: {value}")
        self._layout_quick_tools()
        self._update_import_actions()

    def _populate_work_directory_menu(self):
        self.refresh_work_directory()
        menu = self.work_directory_menu
        menu.clear()
        menu.addAction(text("Choose folder…", "Elegir carpeta…"), self._choose_work_directory)
        recents = recent_work_directories()
        if recents:
            menu.addSeparator()
            for directory in recents:
                path = Path(directory)
                label = path.name or str(path)
                action = menu.addAction(label.replace("&", "&&"))
                action.setToolTip(str(path))
                action.setEnabled(path.is_dir())
                action.triggered.connect(lambda _checked=False, path=path: self._set_work_directory(path))
        menu.addSeparator()
        menu.addAction(
            text("Open folder in file explorer", "Abrir carpeta en el explorador"),
            self._open_work_directory,
        )
        menu.addAction(
            text("Use QGIS temporary folder", "Usar temporal de QGIS"),
            lambda: self._set_work_directory(None),
        )

    def _choose_work_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self, text("Choose folder…", "Elegir carpeta…"),
            str(import_working_directory() or QgsProject.instance().homePath()),
        )
        if directory:
            self._set_work_directory(directory)

    def _set_work_directory(self, directory):
        write_project_work_directory(QgsProject.instance(), directory)
        self._project_work_directory = Path(directory).resolve() if directory is not None else None
        if directory is not None:
            remember_work_directory(directory)
        self.refresh_work_directory()

    def _open_work_directory(self):
        directory = self._active_work_directory()
        if directory is None:
            directory = temporary_import_root()
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                self._import_error(error)
                return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def _finish_import(self, source, subdataset=None, temporary=False, *, layer_name=None):
        from ..qgis_plugin.grid_drop import style_imported_grid

        path = Path(source)
        QApplication.setOverrideCursor(qt_enum(Qt, "CursorShape", "WaitCursor"))
        try:
            native = subdataset is None and path.is_file() and path.suffix.casefold() in {".tif", ".tiff"}
            if native:
                imported = str(path)
            elif temporary:
                temporary_root = temporary_import_root()
                batch = new_import_directory(path, temporary_root)
            else:
                batch, temporary_root = self._import_destination(path)
            if not native:
                destination = batch / f"{path.stem}.tif"
                imported, _metadata = import_survey_grid(source, destination, subdataset=subdataset)
            layer = QgsRasterLayer(imported, layer_name or path.stem)
            if not layer.isValid():
                raise QgsProcessingException("The imported GeoTIFF is not a valid QGIS raster.")
            if not native and temporary_root is not None:
                self._mark_import(layer, temporary_root)
            style_imported_grid(layer, path)
            QgsProject.instance().addMapLayer(layer)
            self.refresh_layers()
            self.layer_combo.setCurrentIndex(self.layer_combo.findData(layer.id()))
            return layer
        except (OSError, ValueError, QgsProcessingException) as error:
            failure = error
        finally:
            QApplication.restoreOverrideCursor()
        self._import_error(failure)

    def save_imported_grid(self):
        layer = self._selected_raster()
        if layer is None or not is_temporary_import(layer):
            return
        source = import_layer_path(layer)
        try:
            directory = self._active_work_directory()
            if directory is not None:
                path = new_import_directory(source, directory) / source.name
            else:
                project = QgsProject.instance()
                suggested = Path(project.homePath() or Path.home()) / source.name
                destination, _ = QFileDialog.getSaveFileName(
                    self, text("Save as…", "Guardar como…"), str(suggested), "GeoTIFF (*.tif *.tiff)"
                )
                if not destination:
                    return
                path = Path(destination)
                if path.suffix.casefold() not in {".tif", ".tiff"}:
                    path = path.with_suffix(".tif")
            copy_imported_raster(layer, path, use_filename=directory is None)
            self.refresh_layers()
            self.layer_combo.setCurrentIndex(self.layer_combo.findData(layer.id()))
        except (OSError, ValueError) as error:
            self._import_error(error)

    def warn_temporary_imports(self, document):
        project = QgsProject.instance()
        # Save As has already changed absolutePath at this signal. Resolve
        # against the old location when choosing/reading, then reserialize here.
        configured = self._project_work_directory or project_work_directory(project)
        if configured is not None and configured.is_absolute():
            write_project_work_directory(project, configured)
        layers = [layer for layer in project.mapLayers().values()
                  if layer.id() not in self._ignored_temporary_imports and is_temporary_import(layer)]
        if not layers:
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle(text("Temporary survey imports", "Importaciones temporales de levantamientos"))
        dialog.setText(text(
            "{count} imported layer(s) will be lost when QGIS closes unless saved.",
            "{count} capa(s) importada(s) se perderán al cerrar QGIS si no se guardan.",
        ).format(count=len(layers)))
        move_label = text("Choose work folder and move…", "Elegir carpeta de trabajo y mover…")
        save = dialog.addButton(move_label,
                                qt_enum(QMessageBox, "ButtonRole", "AcceptRole"))
        ignore = dialog.addButton(text("Ignore", "Ignorar"),
                                  qt_enum(QMessageBox, "ButtonRole", "RejectRole"))
        dialog.setDefaultButton(save)
        dialog.setEscapeButton(ignore)
        dialog.exec()
        clicked = dialog.clickedButton()
        dialog.deleteLater()
        if clicked == ignore:
            self._ignored_temporary_imports.update(layer.id() for layer in layers)
            return
        if clicked != save:
            return
        destination = QFileDialog.getExistingDirectory(
            self, move_label, str(import_working_directory(project) or project.homePath())
        )
        if not destination:
            return
        try:
            save_temporary_imports(layers, destination)
            self._set_work_directory(destination)
        except (OSError, ValueError) as error:
            self._import_error(error)
        # QGIS emits writeProject after cloning the tree but before writing the layers.
        persisted = {layer.id(): layer for layer in layers if not is_temporary_import(layer)}
        nodes = document.elementsByTagName("layer-tree-layer")
        for index in range(nodes.count()):
            node = nodes.item(index).toElement()
            if layer := persisted.get(node.attribute("id")):
                node.setAttribute("name", layer.name())
                node.setAttribute("source", layer.source())
        self.refresh_layers()

    def update_current_parameters(self):
        item = self.step_list.currentItem()
        if item is None:
            return True
        step = self._item_step(item)
        valid = True
        for name, (editor, parameter) in self._parameter_editors.items():
            try:
                if isinstance(editor, QComboBox):
                    value = editor.currentIndex()
                else:
                    raw = editor.text().strip()
                    if not raw and processing_parameter_is_optional(parameter):
                        value = None
                    elif isinstance(parameter, (QgsProcessingParameterExtent, QgsProcessingParameterRasterDestination)):
                        value = raw or None
                    elif parameter.dataType() == PROCESSING_NUMBER_INTEGER:
                        value = int(raw) if raw else parameter.defaultValue()
                    else:
                        value = float(raw) if raw else parameter.defaultValue()
                if value is not None and not parameter.checkValueIsAcceptable(value):
                    raise ValueError
                step.parameters[name] = value
                editor.setStyleSheet("")
            except (TypeError, ValueError):
                valid = False
                editor.setStyleSheet("border: 1px solid #d32f2f;")
        self._set_item_step(item, step)
        return valid

    def choose_output_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self,
            text("Choose output folder", "Elegir carpeta de salida"),
            self.output_directory.text(),
        )
        if directory:
            self.output_directory.setText(directory)

    def save_stack(self):
        try:
            self._final_extent()
        except ValueError as error:
            QMessageBox.warning(self, "TerraWorkbench", str(error))
            return
        if not self.update_current_parameters():
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Correct the highlighted parameter values.",
                    "Corrija los valores de parámetros resaltados.",
                ),
            )
            return
        if not self.steps():
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text("The filter stack is empty.", "La pila de filtros está vacía."),
            )
            return
        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            text("Save filter stack", "Guardar pila de filtros"),
            "terraworkbench-stack.json",
            "JSON (*.json)",
        )
        if not path:
            return
        payload = {
            "format": PIPELINE_FORMAT_VERSION,
            "steps": [step.to_dict() for step in self.steps()],
            "final_extent": self.final_extent_edit.text().strip(),
        }
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_stack(self):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            text("Load filter stack", "Cargar pila de filtros"),
            "",
            "JSON (*.json)",
        )
        if not path:
            return
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
            if payload.get("format") != PIPELINE_FORMAT_VERSION:
                raise ValueError("Unsupported filter-stack format")
            steps = [
                PipelineStep.from_dict(value) for value in payload.get("steps", [])
            ]
            if not steps:
                raise ValueError("The saved filter stack is empty")
            missing = [
                step.algorithm_id
                for step in steps
                if self._algorithm(step.algorithm_id) is None
            ]
            if missing:
                raise ValueError(f"Unavailable filters: {', '.join(missing)}")
            extent = payload.get("final_extent", "")
            self._parse_extent(extent)
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
            QMessageBox.critical(
                self,
                "TerraWorkbench",
                text(
                    "Could not load stack:\n{error}",
                    "No se pudo cargar la pila:\n{error}",
                ).format(error=error),
            )
            return

        self._load_recipe_steps(steps, extent)

    def _load_recipe_steps(self, steps, extent=""):
        self.step_list.clear()
        self.final_extent_edit.setText(extent)
        for step in steps:
            item = QListWidgetItem()
            self._set_item_step(item, step)
            self.step_list.addItem(item)
        self.step_list.setCurrentRow(0)

    def show_processing_history(self):
        from .processing_history_dialog import show_layer_history

        layer = self._selected_raster()
        layer_id = layer.id() if layer is not None else None
        return show_layer_history(layer, self, recipe_callback=lambda value: self.load_history_recipe(
            value, history_layer_id=layer_id, selected_layer=self._selected_raster(),
        ))

    def load_history_recipe(self, value, *, history_layer_id=None, selected_layer=None):
        from ..qgis_plugin.processing_history import raster_source
        from ..terraworkbench_core.provenance import basename

        recipe = history_recipe(value)
        warnings = []
        if recipe.skipped:
            warnings.append(text(
                "Unavailable or unsupported filters: {filters}.",
                "Filtros no disponibles o incompatibles: {filters}.",
                "Filtros indisponíveis ou incompatíveis: {filters}.",
            ).format(filters=", ".join(recipe.skipped)))
        if not recipe.steps:
            warnings.append(text(
                "No reusable serial filter steps.", "No hay pasos de filtro en serie reutilizables.",
                "Não há etapas de filtro em série reutilizáveis.",
            ))
            QMessageBox.warning(self, "TerraWorkbench", "\n".join(warnings))
            return

        if selected_layer is None and history_layer_id is None:
            selected_layer = self._selected_raster()
        selected_id = selected_layer.id() if isinstance(selected_layer, QgsRasterLayer) and selected_layer.isValid() else None
        index = self.layer_combo.findData(selected_id) if selected_id and selected_id != history_layer_id else -1
        source = recipe.source
        if index < 0 and isinstance(source, str) and source:
            exact, by_name = [], []
            for candidate in range(self.layer_combo.count()):
                layer_id = self.layer_combo.itemData(candidate)
                layer = QgsProject.instance().mapLayer(layer_id)
                if layer_id == history_layer_id or layer is None:
                    continue
                path = raster_source(layer)
                if source == layer_id or (path and os.path.normcase(path) == os.path.normcase(source)):
                    exact.append(candidate)
                if (path and not Path(source).is_absolute()
                        and os.path.normcase(basename(path)) == os.path.normcase(basename(source))):
                    by_name.append(candidate)
            matches = exact or by_name
            if len(matches) == 1:
                index = matches[0]
        if index < 0:
            warnings.append(text(
                "The source raster could not be identified. Select an input raster and load the recipe again.",
                "No se pudo identificar el ráster de origen. Selecciona un ráster de entrada y vuelve a cargar la receta.",
                "Não foi possível identificar o raster de origem. Selecione um raster de entrada e carregue a receita novamente.",
            ))
            QMessageBox.warning(self, "TerraWorkbench", "\n".join(warnings))
            return
        layer = QgsProject.instance().mapLayer(self.layer_combo.itemData(index))
        if recipe.band > layer.bandCount():
            warnings.append(text(
                "The selected raster has no band {band}.",
                "El ráster seleccionado no tiene la banda {band}.",
                "O raster selecionado não tem a banda {band}.",
            ).format(band=recipe.band))
            QMessageBox.warning(self, "TerraWorkbench", "\n".join(warnings))
            return
        try:
            self._parse_extent(recipe.extent)
        except ValueError as error:
            QMessageBox.warning(self, "TerraWorkbench", "\n".join([*warnings, str(error)]))
            return
        self.layer_combo.setCurrentIndex(index)
        self.band_spin.setValue(recipe.band)
        self._load_recipe_steps(recipe.steps, recipe.extent)
        self.show()
        self.raise_()
        if warnings:
            QMessageBox.warning(self, "TerraWorkbench", "\n".join(warnings))

    def _selected_raster(self):
        layer_id = self.layer_combo.currentData()
        layer = QgsProject.instance().mapLayer(layer_id) if layer_id else None
        return layer if isinstance(layer, QgsRasterLayer) and layer.isValid() else None

    @staticmethod
    def _parse_extent(raw):
        if not isinstance(raw, str):
            raise ValueError("Invalid final extent")
        if not raw.strip():
            return None
        try:
            xmin, xmax, ymin, ymax = (float(value.strip()) for value in raw.split(","))
            if np.isfinite([xmin, xmax, ymin, ymax]).all() and xmin < xmax and ymin < ymax:
                return QgsRectangle(xmin, ymin, xmax, ymax)
        except ValueError:
            pass
        raise ValueError(text("Enter four ordered bounds: E min, E max, N min, N max.",
                              "Introduce cuatro límites ordenados: E mín., E máx., N mín., N máx.",
                              "Insira quatro limites ordenados: E mín., E máx., N mín., N máx."))

    def _final_extent(self):
        return self._parse_extent(self.final_extent_edit.text())

    def preview_spectrum(self):
        if not self.update_current_parameters():
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Correct the highlighted parameter values.",
                    "Corrija los valores de parámetros resaltados.",
                ),
            )
            return
        layer = self._selected_raster()
        if layer is None:
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Choose a valid input raster layer.",
                    "Elija una capa ráster de entrada válida.",
                ),
            )
            return

        QApplication.setOverrideCursor(qt_enum(Qt, "CursorShape", "WaitCursor"))
        try:
            grid = read_raster(layer, self.band_spin.value())
            orientation = to_regular_data_array(grid)
            data = orientation.data
            northing = np.asarray(data.coords["northing"])
            easting = np.asarray(data.coords["easting"])
            spacing_northing = abs(float(northing[1] - northing[0]))
            spacing_easting = abs(float(easting[1] - easting[0]))
            frequencies, original_power = radial_power_spectrum(
                data.values, spacing_northing, spacing_easting
            )

            from ..algorithms.spectral_filters import SpectralFilterBase

            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            preprocessing = None
            prepared = None
            fft_state = None
            combined = None
            spectral_steps = True
            preview_feedback = QgsProcessingFeedback()
            for step in self.steps():
                algorithm = self._algorithm(step.algorithm_id)
                if not isinstance(algorithm, SpectralFilterBase) or not getattr(algorithm, "supports_combined_fft", True):
                    spectral_steps = False
                    break
                current_preprocessing = algorithm.preprocessing_values(
                    step.parameters, context
                )
                if preprocessing is None:
                    preprocessing = current_preprocessing
                    detrend, padding, taper, _restore = preprocessing
                    prepared, fft_state = prepare_fft_grid(
                        data.values, detrend, padding, taper
                    )
                    k_east, k_north, radial = frequency_grid(
                        prepared.shape, spacing_northing, spacing_easting
                    )
                    combined = np.ones(prepared.shape, dtype=np.complex128)
                elif current_preprocessing[:3] != preprocessing[:3]:
                    spectral_steps = False
                    break
                algorithm.prepare(grid, step.parameters, context, preview_feedback)
                combined *= algorithm.transfer(
                    k_east, k_north, radial, step.parameters, context
                )

            if spectral_steps and self.steps():
                restore_trend = preprocessing[3]
                predicted = finish_fft_grid(
                    apply_transfer(prepared, combined), fft_state, restore_trend
                )
                _frequencies, filtered_power = radial_power_spectrum(
                    predicted, spacing_northing, spacing_easting
                )
                note = text(
                    "Black: input radial power spectrum. Red: predicted result from the combined FFT spectral filters in this stack.",
                    "Negro: espectro de potencia radial de entrada. Rojo: resultado previsto por los filtros espectrales FFT combinados de esta pila.",
                )
            else:
                filtered_power = None
                note = text(
                    "Input radial power spectrum. A predicted output is shown only when every stack step belongs to the FFT spectral filters group.",
                    "Espectro de potencia radial de entrada. Solo se muestra una salida prevista cuando cada paso pertenece al grupo de filtros espectrales FFT.",
                )
        except (OSError, ValueError, QgsProcessingException) as error:
            QMessageBox.critical(
                self,
                "TerraWorkbench",
                text(
                    "Spectrum preview failed:\n{error}",
                    "Falló la vista previa del espectro:\n{error}",
                ).format(error=error),
            )
            return
        finally:
            QApplication.restoreOverrideCursor()

        dialog = SpectrumDialog(frequencies, original_power, filtered_power, note, self)
        execute = getattr(dialog, "exec", None) or dialog.exec_
        execute()

    def review_stages(self):
        if self.last_stages:
            from .raster_stage_review import RasterStageReview

            dialog = RasterStageReview(self.last_stages, self)
            dialog.exec()
            dialog.deleteLater()

    def run_stack(self):
        if not self.update_current_parameters():
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Correct the highlighted parameter values.",
                    "Corrija los valores de parámetros resaltados.",
                ),
            )
            return
        layer = self._selected_raster()
        if layer is None:
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text(
                    "Choose a valid input raster layer.",
                    "Elija una capa ráster de entrada válida.",
                ),
            )
            return
        steps = self.steps()
        if not steps:
            QMessageBox.warning(
                self,
                "TerraWorkbench",
                text("Add at least one filter.", "Añada al menos un filtro."),
            )
            return

        output_directory = self.output_directory.text().strip() or None
        progress = QProgressDialog(
            text("Running filter stack…", "Ejecutando pila de filtros…"),
            text("Cancel", "Cancelar"),
            0,
            100,
            self,
        )
        progress.setWindowModality(qt_enum(Qt, "WindowModality", "WindowModal"))
        progress.setMinimumDuration(0)
        feedback = QgsProcessingFeedback()
        feedback.progressChanged.connect(lambda value: progress.setValue(int(value)))
        progress.canceled.connect(feedback.cancel)
        progress.show()
        QApplication.setOverrideCursor(qt_enum(Qt, "CursorShape", "WaitCursor"))
        try:
            extent = self._final_extent()
            if output_directory:
                run_folder = Path(output_directory) / ("run_" + uuid.uuid4().hex)
                run_folder.mkdir(parents=True, exist_ok=False)
                output_directory = str(run_folder)
            source_name = layer.name()
            previous_lineage = layer_filter_lineage(layer)
            named_steps = []
            for step in steps:
                algorithm = self._algorithm(step.algorithm_id)
                if algorithm is None:
                    raise QgsProcessingException(f"Algorithm is not available: {step.algorithm_id}")
                named_steps.append({**step.to_dict(), "label": short_operator_name(algorithm.displayName())})
            result_name, lineage = filter_result_name(source_name, named_steps, previous_lineage)
            final_output, outputs = run_filter_stack(
                layer,
                self.band_spin.value(),
                steps,
                feedback=feedback,
                output_directory=output_directory,
                keep_intermediate=self.keep_intermediate.isChecked(),
                final_extent=extent,
            )
            if feedback.isCanceled():
                return
            self.last_stages = [
                {
                    "label": text("Input", "Entrada", "Entrada") + " · " + source_name,
                    "path": layer.source(),
                    "band": self.band_spin.value(),
                }
            ] + [
                {
                    "label": f"{index + 1} · {named_steps[index]['label']}",
                    "path": str(path),
                    "band": 1,
                    "algorithm": step.algorithm_id,
                    "parameters": dict(step.parameters),
                }
                for index, (step, path) in enumerate(zip(steps, outputs))
            ]
            self.review_stages_button.setEnabled(True)
            source_identity = {
                "source": layer.source(),
                "band": self.band_spin.value(),
                "crs": layer.crs().toWkt(),
                "identity_scope": "file metadata only; not a content hash",
            }
            source_path = Path(layer.source().split("|", 1)[0])
            if source_path.is_file():
                state = source_path.stat()
                source_identity.update(size=state.st_size, mtime_ns=state.st_mtime_ns)
            implementations = {}
            for step in steps:
                algorithm = self._algorithm(step.algorithm_id)
                module_path = inspect.getsourcefile(type(algorithm))
                implementations[step.algorithm_id] = {
                    "module": type(algorithm).__module__,
                    "module_sha256": hashlib.sha256(
                        Path(module_path).read_bytes()
                    ).hexdigest()
                    if module_path
                    else None,
                    "hash_scope": "algorithm module only, not transitive dependencies",
                }
            manifest = {
                "format": PIPELINE_FORMAT_VERSION,
                "steps": [step.to_dict() for step in steps],
                "final_extent": self.final_extent_edit.text().strip(),
                "source": {**source_identity, "name": source_name},
                "filter_lineage": lineage,
                "stages": self.last_stages,
                "implementations": implementations,
                "finished_utc": datetime.now(timezone.utc).isoformat(),
                "host": "QGIS",
                "scope": "execution recipe; source data are not snapshotted",
            }
            recipe_path = Path(final_output).parent / (
                "recipe_" + uuid.uuid4().hex + ".json"
            )
            from ..qgis_plugin.processing_history import full_paths
            from ..terraworkbench_core.provenance import sanitize

            recipe_path.write_text(
                json.dumps(sanitize(manifest, full_paths=full_paths()), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            self.last_recipe = str(recipe_path)
            self.review_stages_button.setToolTip(self.last_recipe)
            result_layer = QgsRasterLayer(str(final_output), result_name)
            store_filter_lineage(result_layer, lineage)
            result_layer.setCustomProperty(
                STACK_DERIVED, bool(layer.customProperty(STACK_DERIVED, False))
                or any(_is_derivative(step) for step in steps),
            )
            if not result_layer.isValid():
                raise QgsProcessingException(
                    f"The final output is invalid: {final_output}"
                )
            from ..qgis_plugin.georamp import apply_default_ramp, apply_processing_ramp, processing_preset

            for step in reversed(steps):
                preset = processing_preset(step.algorithm_id, source_name=source_name)
                if preset != "auto":
                    break
            if apply_processing_ramp(result_layer, preset, source_name=source_name) is None:
                apply_default_ramp(result_layer, steps[-1].algorithm_id)
            if QgsSettings().value(KEY_ADD_RESULT, True, type=bool):
                QgsProject.instance().addMapLayer(result_layer)
            QMessageBox.information(
                self,
                "TerraWorkbench",
                text(
                    f"Completed {len(outputs)} filter(s). The final result was added to the map."
                    if QgsSettings().value(KEY_ADD_RESULT, True, type=bool)
                    else f"Completed {len(outputs)} filter(s). The final result was written to disk.",
                    f"Se completaron {len(outputs)} filtro(s). El resultado final se añadió al mapa."
                    if QgsSettings().value(KEY_ADD_RESULT, True, type=bool)
                    else f"Se completaron {len(outputs)} filtro(s). El resultado final se escribió en disco.",
                ),
            )
        except (OSError, ValueError, TypeError, QgsProcessingException) as error:
            QMessageBox.critical(
                self,
                "TerraWorkbench",
                text(
                    "Filter stack failed:\n{error}",
                    "Falló la pila de filtros:\n{error}",
                ).format(error=error),
            )
        finally:
            QApplication.restoreOverrideCursor()
            progress.close()
