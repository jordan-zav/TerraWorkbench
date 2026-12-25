"""Host preparation, output/provenance and dependency messages for MIRAGE."""
import json
from pathlib import Path

import numpy as np
from qgis.core import QgsProcessingException, QgsUnitTypes

from ..terraworkbench_core import lineaments
from ..terraworkbench_core.provenance import sanitize
from ..ui.lineament_text import label
from .processing_history import attach, read_raster_history, recording
from .raster_io import read_raster


def input_source(layer):
    """Snapshot host metadata on the main thread; do not read pixel arrays."""
    from .raster_io import _physical_source
    if layer is None or not layer.isValid() or layer.crs().isGeographic() or layer.crs().mapUnits() != QgsUnitTypes.DistanceUnit.DistanceMeters:
        raise QgsProcessingException(label('metric'))
    return _physical_source(layer)


def read_source(source, *, window=None, cancelled=None):
    """Read a native central window before allocating; worker accesses GDAL only."""
    from osgeo import gdal
    from .raster_io import RasterGrid
    if cancelled and cancelled():
        raise InterruptedError('MIRAGE processing cancelled.')
    dataset = gdal.Open(source, gdal.GA_ReadOnly)
    if dataset is None:
        raise OSError('GDAL could not open the input raster.')
    nx, ny = dataset.RasterXSize, dataset.RasterYSize
    if window is None and nx * ny > 16_000_000:
        raise ValueError("MIRAGE requires a finite north-up metric square-pixel grid within the cell limit.")
    gt = dataset.GetGeoTransform()
    if not np.allclose([gt[2], gt[4]], 0) or gt[1] <= 0 or gt[5] >= 0 or not np.isclose(gt[1], -gt[5]):
        raise ValueError("MIRAGE requires a finite north-up metric square-pixel grid within the cell limit.")
    width, height = (min(nx, window), min(ny, window)) if window else (nx, ny)
    col, row = (nx - width) // 2, (ny - height) // 2
    band = dataset.GetRasterBand(1)
    values = np.asarray(band.ReadAsArray(col, row, width, height), dtype=np.float64)
    nodata = band.GetNoDataValue()
    if not np.isfinite(values).all() or (nodata is not None and np.any(values == nodata)):
        raise ValueError("MIRAGE requires a finite north-up metric square-pixel grid within the cell limit.")
    grid = RasterGrid(values, (gt[0] + col * gt[1], gt[1], 0, gt[3] + row * gt[5], 0, gt[5]),
                      dataset.GetProjection(), nodata, dataset.GetMetadata() or {}, source,
                      provenance=read_raster_history(source, dataset) if window is None else None)
    dataset = None
    if cancelled and cancelled():
        raise InterruptedError('MIRAGE processing cancelled.')
    return grid


def engine():
    """Host capability check loads the actual motor, not just its lazy facade."""
    from ..embedded_qpip.diagnostics import diagnose, MIRAGE_REQUIREMENTS
    import sys
    if sys.version_info < (3, 11):
        raise lineaments.MirageUnavailable('MIRAGE requires Python >= 3.11.')
    for requirement in MIRAGE_REQUIREMENTS:
        status = diagnose(requirement)
        if status.state != 'ready':
            raise lineaments.MirageUnavailable(f'{status.requirement}: {status.state}; {status.cause}; {status.action}')
    return lineaments.engine()


def read_input(layer):
    if layer is None or not layer.isValid() or layer.width()*layer.height() > 16_000_000:
        raise QgsProcessingException(label('metric'))
    grid = read_raster(layer, 1)
    gt = grid.geotransform
    if layer.crs().isGeographic() or layer.crs().mapUnits() != QgsUnitTypes.DistanceUnit.DistanceMeters or not np.allclose([gt[2],gt[4]],0) or gt[1] <= 0 or gt[5] >= 0 or not np.isclose(gt[1],-gt[5]) or not np.isfinite(grid.values).all():
        raise QgsProcessingException(label('metric'))
    return grid


def execute(grid, destination, *, raster=None, preview=False, cancelled=None,
            feedback=None, tool="terraworkbench:mirage_extract", **parameters):
    if destination is None:
        return _execute(grid, destination, raster, preview, cancelled, parameters)
    sources = [grid.source_path] if grid.source_path else []
    folder = Path(destination).parent if raster is None else None
    with recording("filter", label("title"), tool, parameters, sources,
                   folder=folder, feedback=feedback) as (operation, adapter):
        return _execute(grid, destination, raster, preview, cancelled, parameters,
                        operation=operation, feedback=adapter)


def _execute(grid, destination, raster, preview, cancelled, parameters, *, operation=None, feedback=None):
    engine()
    gt = grid.geotransform
    transform = (gt[1],gt[2],gt[0],gt[4],gt[5],gt[3])
    try:
        result, provenance = lineaments.extract(grid.values, pixel_size=gt[1],
                                                transform=transform, preview=preview,
                                                cancelled=cancelled, **parameters)
    except lineaments.MirageUnavailable as exc:
        raise QgsProcessingException(str(exc)) from exc
    if cancelled and cancelled():
        raise InterruptedError('MIRAGE processing cancelled.')
    if destination is not None:
        destination = Path(destination)
        sidecar = destination.with_suffix('.provenance.json')
        provenance.update(source_path=grid.source_path, parameters=parameters,
                          transform=transform, crs=grid.projection)
        from .output_transaction import publish_outputs
        paths = [destination, sidecar] + ([Path(raster)] if raster else [])

        operation.run.write("INFO", f"MIRAGE {provenance['version']}")
        if feedback is not None:
            feedback.pushInfo(label("installed").format(version=provenance["version"]))

        def stored_raster_rows(dataset):
            for index in range(1, dataset.RasterCount + 1):
                band = dataset.GetRasterBand(index)
                for row in range(0, dataset.RasterYSize, 256):
                    if cancelled and cancelled():
                        raise InterruptedError('MIRAGE processing cancelled.')
                    rows = min(256, dataset.RasterYSize - row)
                    values = band.ReadAsArray(0, row, dataset.RasterXSize, rows)
                    if values is None:
                        raise OSError('Unreadable staged MIRAGE raster block.')
                    yield values

        def writer(staged):
            from hashlib import sha256
            from osgeo import gdal
            result.write(staged[0], grid.projection, raster=staged[2] if raster else None, transform=transform)
            # Some GDAL drivers report full-disk failures without raising. Read
            # every raster block back before a transaction can become complete.
            vector = gdal.OpenEx(str(staged[0]), gdal.OF_VECTOR)
            if vector is None or vector.GetLayerByName('lineaments') is None or vector.GetLayerByName('lineaments').GetFeatureCount() != len(result.lines):
                raise OSError('Incomplete staged MIRAGE vector output.')
            vector = None
            if raster:
                dataset = gdal.Open(str(staged[2]), gdal.GA_Update)
                if dataset is None or (dataset.RasterYSize, dataset.RasterXSize) != result.strength.shape:
                    raise OSError('Incomplete staged MIRAGE raster output.')
                attach(dataset, staged[2], stored_raster_rows(dataset), grid=grid, operation=operation)
                dataset.FlushCache()
                dataset = None
            fingerprints = []
            for temporary, final in [(staged[0], paths[0])] + ([(staged[2], paths[2])] if raster else []):
                digest = sha256()
                with temporary.open('rb') as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        if cancelled and cancelled():
                            raise InterruptedError('MIRAGE processing cancelled.')
                        digest.update(chunk)
                fingerprints.append(dict(file=final.name, bytes=temporary.stat().st_size, sha256=digest.hexdigest()))
            provenance['output_files'] = fingerprints
            with staged[1].open('x', encoding='utf-8') as handle:
                json.dump(sanitize(provenance, full_paths=operation.full_paths),
                          handle, ensure_ascii=False, indent=2)
        publish_outputs(paths, writer, cancelled=cancelled)
    return result, provenance


def style_lineaments(layer):
    """Keep MIRAGE geometry readable over both bright and dark raster ramps."""
    from qgis.core import QgsLineSymbol, QgsSimpleLineSymbolLayer

    symbol = QgsLineSymbol.createSimple({"line_color": "#ffffff", "line_width": "1.0", "capstyle": "round", "joinstyle": "round"})
    symbol.appendSymbolLayer(QgsSimpleLineSymbolLayer.create({"line_color": "#202532", "line_width": ".45", "capstyle": "round", "joinstyle": "round"}))
    layer.renderer().setSymbol(symbol)
    layer.triggerRepaint()
