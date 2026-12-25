
"""Connect Processing parameters, output datasets and local run records."""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
import json
import re
import shutil
from pathlib import Path
from time import perf_counter

from osgeo import gdal
from qgis.core import (
    Qgis, QgsApplication, QgsMapLayer, QgsProcessingFeedback, QgsProcessingFeatureSourceDefinition,
    QgsProcessingParameterBoolean, QgsProcessingParameterEnum, QgsProcessingParameterFeatureSource,
    QgsProcessingParameterFile, QgsProcessingParameterMapLayer, QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterRasterLayer, QgsProcessingParameterVectorLayer,
    QgsProcessingUtils, QgsProject, QgsRasterLayer, QgsSettings, QgsVariantUtils, QgsVectorLayer,
)

from ..terraworkbench_core import __version__, provenance as p
from ..terraworkbench_core.provenance import Run
from ..ui.i18n import text


_SCOPE = ContextVar("processing_history", default=None)
VECTOR_HISTORY = "TerraWorkbench/vectorHistory"
_FULL_PATHS = "TerraWorkbench/processingHistory/fullPaths"
_INPUT_TYPES = (
    QgsProcessingParameterFeatureSource, QgsProcessingParameterFile,
    QgsProcessingParameterRasterLayer, QgsProcessingParameterVectorLayer,
)
_ASSET_TYPES = (*_INPUT_TYPES, QgsProcessingParameterMapLayer, QgsProcessingParameterMultipleLayers)
_LABEL_UNIT = re.compile(
    r"\s*\((m(?:m|Gal)?|km|cm|ft|s|ms|min|Hz|nT|µT|K|ppm|rad|%|°|"
    r"deg(?:rees)?|grados|graus|SI|kg/m[³3]|g/cm[³3]|m/s(?:[²2])?|nT/s|"
    r"CRS units|unidades del SRC|unidades do SRC)"
    r"(\s*[),;]|\s+)"
)


def full_paths():
    return QgsSettings().value(_FULL_PATHS, False, type=bool)


def set_full_paths(value):
    QgsSettings().setValue(_FULL_PATHS, bool(value))


class HistoryFeedback(QgsProcessingFeedback):
    def __init__(self, parent, run):
        super().__init__()
        self.parent = parent
        self.run = run
        self._progress = None
        self._progress_time = 0.0

    def isCanceled(self):
        return super().isCanceled() or self.parent.isCanceled()

    def pushInfo(self, message):
        self.run.write("INFO", message)
        self.parent.pushInfo(message)

    def pushWarning(self, message):
        self.run.write("WARNING", message)
        self.parent.pushWarning(message)

    def reportError(self, error, fatalError=False):
        self.run.write("ERROR", error)
        self.parent.reportError(error, fatalError)

    def pushCommandInfo(self, message):
        self.run.write("COMMAND", message)
        self.parent.pushCommandInfo(message)

    def pushDebugInfo(self, message):
        self.parent.pushDebugInfo(message)

    def pushConsoleInfo(self, message):
        self.parent.pushConsoleInfo(message)

    def setProgressText(self, message):
        self.run.write("INFO", message)
        self.parent.setProgressText(message)

    def setProgress(self, value):
        stamp = perf_counter()
        if value != self._progress and (value >= 100 or stamp - self._progress_time >= 0.15):
            self.run.write("PROGRESS", f"{value:g}%")
            self._progress, self._progress_time = value, stamp
        super().setProgress(value)
        self.parent.setProgress(value)


@lru_cache(maxsize=1)
def software():
    libraries = {}
    for package in ("numpy", "harmonica", "scipy"):
        try:
            libraries[package] = version(package)
        except PackageNotFoundError:
            pass
    from .metadata_utils import plugin_version
    import platform

    return dict(terraworkbench=plugin_version(), core=__version__, qgis=Qgis.QGIS_VERSION,
                python=platform.python_version(), libraries=libraries)


def raster_source(value, context=None):
    if isinstance(value, QgsProcessingFeatureSourceDefinition):
        value = value.source.staticValue()
    if isinstance(value, QgsMapLayer):
        value = value.source()
    if isinstance(value, (str, Path)):
        candidate = str(value).split("|", 1)[0]
        if Path(candidate).exists() or candidate.startswith("/vsi"):
            return candidate
        if context is not None:
            layer = QgsProcessingUtils.mapLayerFromString(str(value), context, False)
            if layer is not None:
                return raster_source(layer)
    return None


def read_raster_history(path, dataset=None):
    if dataset is None and str(path).lower().endswith((".tif", ".tiff", ".grd", ".vrt", ".asc", ".img", ".gxf")):
        gdal.PushErrorHandler("CPLQuietErrorHandler")
        try:
            dataset = gdal.OpenEx(str(path), gdal.OF_RASTER | gdal.OF_READONLY)
        except RuntimeError:
            pass
        finally:
            gdal.PopErrorHandler()
    return p.read_raster_history(path, dataset)


def parent_history(path, dataset=None, **metadata):
    return read_raster_history(path, dataset) or p.external(path, **metadata)


class Operation:
    def __init__(self, kind, title, tool, parameters, sources, run, *, use_full_paths=None):
        self.kind, self.title, self.tool = kind, title, tool
        self.parameters, self.sources, self.run = parameters, sources, run
        self.full_paths = full_paths() if use_full_paths is None else use_full_paths
        self._parents = {}
        self.started = p.now()
        self.clock = perf_counter()
        self.result = None
        self.records_feedback = False

    def parent(self, source, grid=None):
        if source not in self._parents:
            if grid is not None and grid.source_path == source:
                value = grid.provenance or p.external(source, crs=grid.projection, unit=grid.unit)
            else:
                value = parent_history(source)
            self._parents[source] = value
        return self._parents[source]

    def step(self, output, **extra):
        elapsed = dict(self.run.fields(), started=self.started, duration_s=round(perf_counter() - self.clock, 6))
        return p.step(
            self.kind, self.title, self.tool, parameters=self.parameters,
            inputs=[{"name": source} for source in self.sources], outputs=[{"name": str(output)}],
            **elapsed, **extra,
        )


@contextmanager
def recording(kind, title, tool, parameters, sources=(), *, folder=None, feedback=None,
              separate=False, use_full_paths=None):
    old = _SCOPE.get()
    owner = old is None or separate
    run = Run(title, folder, keep_open=True) if owner else old.run
    operation = Operation(kind, title, tool, parameters, tuple(dict.fromkeys(sources)), run,
                          use_full_paths=use_full_paths)
    inherited_feedback = not owner and old.records_feedback
    operation.records_feedback = inherited_feedback or feedback is not None
    token = _SCOPE.set(operation)
    status = "END"
    try:
        if owner:
            run.write("PARAMETERS", str(parameters))
        # QGIS multi-step feedback already forwards to the recorded stack feedback.
        adapter = HistoryFeedback(feedback, run) if feedback is not None and not inherited_feedback else feedback
        yield operation, adapter
    except BaseException as error:
        status = "CANCELLED" if isinstance(error, InterruptedError) or (feedback and feedback.isCanceled()) else "FAILED"
        if owner:
            run.write("ERROR" if status == "FAILED" else "INFO", str(error))
        raise
    finally:
        try:
            if owner:
                if run.path is None:
                    run.bind(folder or QgsProcessingUtils.tempFolder())
                if status == "END" and feedback and feedback.isCanceled():
                    status = "CANCELLED"
                run.write(status, title)
        finally:
            try:
                if owner:
                    run.close()
            finally:
                _SCOPE.reset(token)


def processing_run(algorithm, parameters, context, feedback):
    name = algorithm.name()
    if name.startswith("invert_") or "inversion" in name:
        kind = "inversion"
    elif "gridding" in name:
        kind = "grid"
    elif name == "survey_job":
        kind = "job"
    else:
        kind = "filter"
    definitions = algorithm.parameterDefinitions()
    normalized = {}
    sources = []
    for item in definitions:
        key = item.name()
        if item.isDestination():
            continue
        value = parameters.get(key, item.defaultValue())
        if isinstance(item, _INPUT_TYPES):
            path = raster_source(value, context)
            if path:
                sources.append(path)
                value = path
        if hasattr(value, "authid"):
            value = value.authid() or value.toWkt()
        elif hasattr(value, "toString"):
            value = value.toString()
        normalized[key] = value
    folder = normalized.get("WORKSPACE") if name == "survey_job" else None
    if normalized.get("SURVEY_SOURCE"):
        try:
            descriptor = json.loads(normalized["SURVEY_SOURCE"])
            folder = descriptor.get("workspace")
            normalized["SURVEY_SOURCE"] = descriptor
        except (ValueError, TypeError, AttributeError):
            pass
    return recording(kind, algorithm.displayName(), "terraworkbench:" + name, normalized,
                     sources, feedback=feedback, folder=folder)


def attach(dataset, path, arrays=None, *, grid=None, operation=None, parents=(), steps=(), name=None):
    """Add a product while the writer still has the pixel arrays in memory."""
    if str(path).startswith("/vsimem/") or (grid and grid.metadata.get("TW_PREVIEW") == "1"):
        return None
    operation = operation or _SCOPE.get()
    local = operation is None
    if local:
        operation = Operation("external", "Write raster", "", {}, (), Run("Write raster"))
    output_folder = Path(path).parent
    if output_folder.name.startswith((".tw-stage-", ".tw-grid-")):
        output_folder = output_folder.parent
    workspace = next((folder for folder in (output_folder, *output_folder.parents[:4])
                      if (folder / "catalog.sqlite").is_file()), None)
    operation.run.bind(workspace or output_folder)
    if arrays is None:
        arrays = (dataset.GetRasterBand(index).ReadAsArray() for index in range(1, dataset.RasterCount + 1))
    reference = dataset.GetSpatialRef()
    crs = f"{reference.GetAuthorityName(None)}:{reference.GetAuthorityCode(None)}" if (
        reference and reference.GetAuthorityCode(None)
    ) else dataset.GetProjection()
    product = p.raster_product(
        path, name=name, arrays=arrays, crs=crs, cell_size=abs(dataset.GetGeoTransform()[1]),
        unit=dataset.GetRasterBand(1).GetUnitType() or (grid.unit if grid else ""),
    )
    inputs = list(parents)
    log_root = operation.run.path.parent.parent
    for source in operation.sources:
        inputs.append(operation.parent(source, grid))
        copy_logs(source, log_root / Path(path).name, inputs[-1])
    if grid and grid.source_path and grid.source_path not in operation.sources and not parents:
        if not grid.source_path.startswith("/vsimem"):
            inputs.append(operation.parent(grid.source_path, grid))
            copy_logs(grid.source_path, log_root / Path(path).name, inputs[-1])
    value = p.document(product, [*steps, operation.step(path)], parents=inputs,
                       software=software(), full_paths=operation.full_paths)
    p.write_gdal_history(dataset, path, value, full_paths=operation.full_paths)
    operation.result = value
    if local:
        operation.run.write("END", operation.title)
    return value


def vector_history(destination, title, source, details):
    """Build a point product history and persist a companion for file outputs."""
    operation = _SCOPE.get()
    if operation is None:
        return None
    path = raster_source(destination)
    if path:
        operation.run.bind(Path(path).parent)
    parents = [operation.parent(item) for item in operation.sources]
    if source is not None:
        inherited = layer_history(source)
        if inherited:
            parents.append(inherited)
    value = p.document(
        {"name": title, "kind": "vector", "unit": "mGal"},
        [operation.step(path or title, diagnostics=details)], parents=parents,
        software=software(), full_paths=operation.full_paths,
    )
    if path:
        p.write_sidecar(path, value)
    return value


def layer_history(layer):
    if isinstance(layer, QgsVectorLayer):
        if value := layer.customProperty(VECTOR_HISTORY):
            try:
                return p.loads(value)
            except (ValueError, TypeError):
                pass
        source = raster_source(layer)
        return read_raster_history(source) if source else None
    if not isinstance(layer, QgsRasterLayer):
        return None
    source = raster_source(layer)
    value = read_raster_history(source) if source else None
    if value:
        return value
    chain = layer.customProperty("TerraWorkbench/filterLineage", "")
    if chain:
        if isinstance(chain, str):
            try:
                chain = json.loads(chain)
            except ValueError:
                chain = chain.split(" > ")
        if isinstance(chain, dict):
            chain = chain.get("steps", [])
        if isinstance(chain, (tuple, list)):
            return p.document({"name": layer.name(), "kind": "raster"}, [
                p.step("filter", item.get("label", "Filter"), item.get("algorithm_id", ""))
                if isinstance(item, dict) else p.step("filter", str(item)) for item in chain
            ])
    return None


def step_title(item):
    tool = item.get("tool", "")
    known = {
        "terraworkbench:import": text("Import survey table", "Importar tabla de levantamiento", "Importar tabela de levantamento"),
        "terraworkbench:gdb_open_archive": text("Register GDB archive", "Registrar archivo GDB", "Registrar arquivo GDB"),
        "terraworkbench:geometry": text("Set survey geometry", "Configurar geometría", "Configurar geometria"),
        "terraworkbench:import_grid": text("Import grid", "Importar grilla", "Importar grade"),
        "terraworkbench:hillshade": text("Hillshade", "Sombreado", "Sombreamento"),
        "terraworkbench:inversion_section": text("Inversion section", "Sección de inversión", "Seção de inversão"),
    }
    if tool in known:
        return known[tool]
    if tool == "terraworkbench:survey_job":
        return {"formula": text("Channel formula", "Fórmula de canal", "Fórmula de canal"),
                "grid": text("Grid survey channel", "Crear grilla del canal", "Gerar grade do canal")}.get(item["title"], item["title"])
    if tool:
        algorithm = QgsApplication.processingRegistry().algorithmById(tool)
        if algorithm is not None:
            return algorithm.displayName()
    return item["title"]


def parameter_value(value):
    """Read a raw parameter or a historical value with an explicit unit."""
    if isinstance(value, dict) and {"value", "unit"} <= value.keys():
        return value["value"], value["unit"]
    return value, ""


def _display(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _label_and_unit(label):
    match = _LABEL_UNIT.search(label)
    if not match:
        return label, ""
    # A qualifier like "(m, 0 = off)" still needs its opening parenthesis.
    suffix = match.group(2).strip()
    remainder = label[match.end():] if suffix == ")" else " (" + label[match.end():].lstrip()
    return label[:match.start()] + remainder, match.group(1)


def _enum_label(value, options, static_strings):
    if static_strings:
        return value
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(options):
        return options[value]
    if isinstance(value, str) and value.isdecimal():
        return _enum_label(int(value), options, False)
    return value


def _asset_name(value):
    if isinstance(value, list):
        return [_asset_name(item) for item in value]
    if isinstance(value, str):
        layer = QgsProject.instance().mapLayer(value)
        return layer.name() if layer else p.basename(value) or value
    return value


def _parameter_rows(item, algorithm, *, internal=False):
    parameters = item.get("parameters", {})
    job_labels = {}
    if not internal and item.get("tool") == "terraworkbench:survey_job":
        from ..ui.survey_job_dialog import history_parameter_labels

        job_labels = history_parameter_labels(item.get("title", ""))
        if job_labels:
            algorithm = None
    for key, raw in parameters.items():
        value, unit = parameter_value(raw)
        if internal:
            yield key, _display(value), unit
            continue
        definition = algorithm.parameterDefinition(key) if algorithm is not None else None
        label, choices = job_labels.get(key, (key, {}))
        if definition is not None:
            label = definition.description()
            if QgsVariantUtils.isNull(value):
                value = None
            elif isinstance(definition, QgsProcessingParameterEnum):
                options = definition.options()
                static = definition.usesStaticStrings()
                if isinstance(value, list):
                    value = [_enum_label(index, options, static) for index in value]
                else:
                    value = _enum_label(value, options, static)
            elif isinstance(definition, QgsProcessingParameterBoolean):
                flag = str(value).casefold()
                if flag in ("0", "1", "false", "true"):
                    value = flag in ("1", "true")
            elif isinstance(definition, _ASSET_TYPES):
                value = _asset_name(value)
        if choices and isinstance(value, (str, int, float)):
            value = choices.get(value, value)
        if definition is None and key == "combined_fft" and item.get("kind") == "filter":
            label = text("Combined FFT", "FFT combinada", "FFT combinada")
        if (definition is not None or label != key) and isinstance(value, bool):
            value = text("Yes", "Sí", "Sim") if value else text("No", "No", "Não")
        label, declared_unit = _label_and_unit(label)
        yield label, _display(value), unit or declared_unit


def parameter_rows(item, *, internal=False):
    if not item.get("parameters"):
        return []
    tool = item.get("tool")
    # An initialized copy reads the current interface language even if the
    # Processing provider still holds definitions in its previous language.
    algorithm = QgsApplication.processingRegistry().createAlgorithmById(tool) if tool and not internal else None
    return list(_parameter_rows(item, algorithm, internal=internal))


def summary_lines(value, *, internal=False):
    lines = []
    for index, item in enumerate(value["steps"], 1):
        parameters = ", ".join(
            f"{label} = {value} {unit}".rstrip()
            for label, value, unit in parameter_rows(item, internal=internal)
        )
        title = f"{index}. {step_title(item)}"
        lines.append(f"{title} · {parameters}" if parameters else title)
    return lines


def apply_layer_history(layer):
    value = layer_history(layer)
    if value:
        metadata = layer.metadata()
        lines = summary_lines(value)
        metadata.setHistory(lines)
        metadata.setIdentifier(value["id"])
        metadata.setAbstract(text("TerraWorkbench processing history", "Historial de procesamiento de TerraWorkbench",
                                  "Histórico de processamento do TerraWorkbench") + "\n" + "\n".join(lines))
        layer.setMetadata(metadata)
    return value



def locate_log(relative, root):
    if not isinstance(relative, str) or not relative or root is None:
        return None
    fragment = Path(relative)
    if fragment.parts != ("logs", fragment.name) or fragment.suffix.lower() != ".log" or fragment.name in (".", ".."):
        return None
    root = Path(root).resolve()
    for folder in (root, *root.parents[:5]):
        candidate = folder / fragment
        if candidate.is_file() and candidate.resolve().is_relative_to(folder):
            return candidate
    return None


def copy_logs(source, destination, value):
    source_folder, destination_folder = Path(source).parent, Path(destination).parent
    if source_folder == destination_folder:
        return
    for relative in {item.get("log") for item in value["steps"]}:
        source_log = locate_log(relative, source_folder)
        if source_log:
            target = destination_folder / relative
            if target != source_log and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source_log, target)


def model_history(result, operation):
    for output in (result or {}).values():
        if not isinstance(output, str) or not Path(output).is_dir():
            continue
        for path in Path(output).glob("*inversion_model.npz"):
            operation.run.bind(path.parent)
            value = p.document({"name": path.name, "kind": "inversion"},
                               [operation.step(path)],
                               parents=[operation.parent(source) for source in operation.sources],
                               software=software(), full_paths=operation.full_paths)
            p.write_sidecar(path, value)
