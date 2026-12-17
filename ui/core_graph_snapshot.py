"""Resolve linked graph arrays and record exactly what the Core runner receives."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from osgeo import gdal
from qgis.core import QgsProcessingException, QgsProject, QgsRasterLayer, QgsRasterRange

from ..qgis_plugin.qgis_compat import qt_enum
from ..qgis_plugin.raster_io import _physical_source_path, _read_raster_band
from ..terraworkbench_core.operation_jobs import MAX_INPUT_BYTES, _cancel, _read_arrays
from ..terraworkbench_core.operation_workflows import _file_hash
from ..terraworkbench_core.workflow_graph import operation_signature_ports
from .survey_workspace_dialog import tr


@dataclass(frozen=True)
class RasterBinding:
    layer_id: str
    band: int

    def prepare(self):
        # QGIS layer/provider methods run exclusively on the GUI thread.
        layer = QgsProject.instance().mapLayer(self.layer_id)
        if not isinstance(layer, QgsRasterLayer) or not layer.isValid():
            raise ValueError(tr("The linked raster is unavailable.", "La capa ráster vinculada no está disponible.",
                                "A camada raster vinculada está indisponível."))
        provider = layer.dataProvider()
        if not 1 <= self.band <= provider.bandCount():
            raise ValueError(tr("The linked band is unavailable.", "La banda vinculada no está disponible.",
                                "A banda vinculada está indisponível."))
        inclusive = qt_enum(QgsRasterRange, "BoundsType", "IncludeMinAndMax")
        ranges = tuple((r.min(), r.max(),
                        r.bounds() in (inclusive, qt_enum(QgsRasterRange, "BoundsType", "IncludeMin")),
                        r.bounds() in (inclusive, qt_enum(QgsRasterRange, "BoundsType", "IncludeMax")))
                       for r in provider.userNoDataValues(self.band))
        use_nodata = provider.useSourceNoDataValue(self.band)
        crs = layer.crs()
        return RasterSource(layer.source(), layer.name(), self.band, crs.authid(), crs.toWkt(), ranges, use_nodata)


@dataclass(frozen=True)
class RasterReference:
    name: str
    band: int
    shape: tuple
    transform: tuple
    projection: str

    def storage_order(self, values):
        return values[::1 if self.transform[5] > 0 else -1, ::1 if self.transform[1] > 0 else -1]


@dataclass(frozen=True)
class RasterSource:
    path: str
    name: str
    band: int
    crs: str
    projection: str
    ranges: tuple
    use_nodata: bool

    def read(self, roles, remaining, metric_step, cancel):
        try:
            path = _physical_source_path(self.path)
        except QgsProcessingException as error:
            raise ValueError(tr(
                "This provider cannot be read directly. Save the raster as a local GeoTIFF and link it again.",
                "Este proveedor no admite lectura directa. Guarda el ráster como GeoTIFF local y vuelve a vincularlo.",
                "Este provedor não permite leitura direta. Salve o raster como GeoTIFF local e vincule novamente.",
            )) from error
        dataset = gdal.Open(path, gdal.GA_ReadOnly)
        if dataset is None or not 1 <= self.band <= dataset.RasterCount:
            raise ValueError(tr("Could not open the linked raster band.", "No se pudo abrir la banda vinculada.",
                                "Não foi possível abrir a banda vinculada."))
        transform = dataset.GetGeoTransform(can_return_null=True)
        if not transform or not all(np.isfinite(transform)) or not transform[1] or not transform[5]:
            raise ValueError(tr("The raster has no valid geotransform.", "El ráster no tiene una geotransformación válida.",
                                "O raster não tem geotransformação válida."))
        if transform[2] or transform[4]:
            raise ValueError(tr("Link a raster without rotation or shear.", "Vincula un ráster sin rotación ni cizalla.",
                                "Vincule um raster sem rotação ou cisalhamento."))
        spatial_ref = dataset.GetSpatialRef()
        projection = self.projection or dataset.GetProjection()
        if self.projection:
            from osgeo import osr

            spatial_ref = osr.SpatialReference(wkt=self.projection)
        check_metric(spatial_ref, metric_step, self.name)
        band = dataset.GetRasterBand(self.band)
        if band.DataType == gdal.GDT_Unknown or gdal.DataTypeIsComplex(band.DataType):
            raise ValueError(tr("Choose a real numeric raster band.", "Elige una banda ráster numérica real.",
                                "Escolha uma banda raster numérica real."))
        shape = (dataset.RasterYSize, dataset.RasterXSize)
        check_budget(8 * (shape[0] * shape[1] + 2 * ("spacing" in roles)), remaining)
        reference = RasterReference(self.name, self.band, shape, transform, projection)
        grid = _read_raster_band(path, dataset, self.band)
        _cancel(cancel)
        values = grid.values
        mask = ~np.isfinite(values)
        if self.use_nodata and grid.nodata is not None:
            mask |= values == grid.nodata
        flags = band.GetMaskFlags()
        if not (flags & gdal.GMF_ALL_VALID or flags == gdal.GMF_NODATA and not self.use_nodata):
            mask |= band.GetMaskBand().ReadAsArray() == 0
        for lo, hi, include_min, include_max in self.ranges:
            mask |= (values >= lo if include_min else values > lo) & (values <= hi if include_max else values < hi)
        values[mask] = np.nan
        x0, dx, _, y0, _, dy = transform
        x1, y1 = x0 + shape[1] * dx, y0 + shape[0] * dy
        metadata = dict(
            kind="raster", layer=self.name, version=None, band=self.band,
            crs=self.crs or projection, extent=[min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)],
            unit=grid.unit, geotransform=transform, nodata_cells=int(mask.sum()),
            spacing_unit=(spatial_ref.GetAngularUnitsName() if spatial_ref.IsGeographic()
                          else spatial_ref.GetLinearUnitsName()) if spatial_ref else "",
            array_axes=["increasing_y", "increasing_x"],
        )
        arrays = dict(values=reference.storage_order(values), spacing=np.array([abs(dy), abs(dx)]))
        return arrays, metadata, reference


def check_budget(size, remaining):
    if size > remaining:
        raise ValueError(tr("Inputs exceed the Core limit of 256 MiB.",
                            "Las entradas superan el límite de 256 MiB del Core.",
                            "As entradas excedem o limite de 256 MiB do Core."))


def check_metric(spatial_ref, step, name):
    if step and (spatial_ref is None or not spatial_ref.IsProjected()
                 or not np.isclose(spatial_ref.GetLinearUnits(), 1.0)):
        raise ValueError(tr(
            "{step} requires a projected CRS in metres for {name}.",
            "{step} requiere un CRS proyectado en metros para {name}.",
            "{step} requer um SRC projetado em metros para {name}.",
        ).format(step=step, name=name))


def _references(value, key):
    if isinstance(value, dict):
        if set(value) == {key}:
            yield value[key]
        else:
            for child in value.values():
                yield from _references(child, key)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child, key)


def linked_steps(plan, bindings):
    """Trace linked inputs through result references, in recipe order."""
    dependencies, metric = {}, {}
    for step in plan["steps"]:
        params = step["parameters"]
        keys = set(_references(params, "$array"))
        for ref in _references(params, "$result"):
            keys.update(dependencies[ref[0]])
        dependencies[step["id"]] = keys
        operation = step["operation"]
        if not keys & bindings.keys():
            continue
        ports = operation_signature_ports(operation)["inputs"]
        if any(port["name"] == "spacing" for port in ports) or operation in {
            "depth.euler_grid", "depth.interpret_grid", "structural.skeleton_paths",
        }:
            for key in sorted(keys & bindings.keys()):
                metric.setdefault(bindings[key][0], step["id"])
    return dependencies, metric


def snapshot_inputs(plan, bindings, manual, output, cancel, progress, notice):
    """Read in the worker and publish one unique input archive/provenance pair."""
    dependencies, metric = linked_steps(plan, bindings)
    needed = set().union(*dependencies.values())
    if manual and not bindings.keys() & needed:
        return manual, {}
    arrays, manual_hash = _read_arrays(manual, cancel)
    overlap = arrays.keys() & bindings.keys() & needed
    if overlap:
        raise ValueError(tr("Duplicate input keys: ", "Claves de entrada repetidas: ",
                            "Chaves de entrada repetidas: ") + ", ".join(sorted(overlap)))
    missing = needed - arrays.keys() - bindings.keys()
    if missing:
        raise ValueError(tr("Link these inputs or provide their NPZ keys: ",
                            "Vincula estas entradas o proporciona sus claves NPZ: ",
                            "Vincule estas entradas ou forneça suas chaves NPZ: ") + ", ".join(sorted(missing)))
    if not bindings.keys() & needed:
        return manual, {}
    remaining = MAX_INPUT_BYTES - sum(a.nbytes for a in arrays.values())
    sources = {}
    for key, (source, role) in bindings.items():
        if key in needed:
            sources.setdefault(source, {})[key] = role
    records, references = [], {}
    for source, keys in sources.items():
        _cancel(cancel)
        progress(tr("Reading linked inputs…", "Leyendo entradas vinculadas…", "Lendo entradas vinculadas…"))
        values, record, reference = source.read(set(keys.values()), remaining, metric.get(source), cancel)
        members = {}
        for key, role in keys.items():
            array = np.ascontiguousarray(values[role])
            arrays[key] = array
            remaining -= array.nbytes
            members[key] = dict(role=role, sha256=hashlib.sha256(array).hexdigest(),
                                shape=array.shape, dtype=array.dtype.str)
        records.append(dict(record, arrays=members))
        if reference:
            references[source] = reference
        if record.get("nodata_cells"):
            message = tr("{name}: {count} NoData cells preserved as NaN.",
                         "{name}: {count} celdas NoData conservadas como NaN.",
                         "{name}: {count} células NoData preservadas como NaN.").format(
                name=record["layer"], count=record["nodata_cells"])
            notice(message)
            progress(message)
    check_budget(0, remaining)
    if len(arrays) > 256:
        raise ValueError(tr("Core accepts up to 256 input arrays.", "El Core admite hasta 256 matrices de entrada.",
                            "O Core aceita até 256 matrizes de entrada."))

    root = Path(output) / ("inputs_" + uuid4().hex)
    staging = root.with_suffix(".partial")
    staging.mkdir()
    archive = staging / "inputs.npz"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for name, values in arrays.items():
            _cancel(cancel)
            with bundle.open(name + ".npy", "w") as stream:
                np.lib.format.write_array(stream, values, allow_pickle=False)
        check_budget(sum(member.file_size for member in bundle.infolist()), MAX_INPUT_BYTES)
    provenance = dict(schema_version=1, archive=archive.name, sha256=_file_hash(archive), sources=records,
                      manual=dict(file=Path(manual).name, sha256=manual_hash) if manual else None)
    (staging / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    _cancel(cancel)
    staging.rename(root)
    by_step = {
        step: tuple(dict.fromkeys(
            references[bindings[key][0]] for key in sorted(keys & bindings.keys())
            if bindings[key][0] in references
        )) for step, keys in dependencies.items()
    }
    return root / archive.name, by_step
