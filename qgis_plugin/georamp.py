"""Optional GeoRamp integration through its public plugin/dialog interface."""

from dataclasses import asdict

import numpy as np

from ..terraworkbench_core.color_ramps import _color_scale
from ..terraworkbench_core.geophysical_presets import (
    get_geophysical_preset,
    infer_geophysical_preset,
    inferred_product_units,
    normalize_product_id,
    residual_geophysical_preset,
)
from ..terraworkbench_core.live_preview import product_palette


PRESET_PROPERTY = "TerraWorkbench/preset"
DISPLAY_UNITS_PROPERTY = "TerraWorkbench/displayUnits"
_PROCESSING_PRESETS = {
    "terraworkbench:tilt": "tilt_deg",
    "rtp_tilt": "rtp",
    "mag_tilt": "tilt_deg",
    "grav_tilt": "tilt_deg",
    "tilt_angle": "tilt_deg",
    "reduction_to_pole": "rtp",
    "reduction_to_pole_igrf": "rtp",
    "reduction_to_equator": "rtp",
    "first_vertical_derivative": "1vd",
    "second_vertical_derivative": "1vd",
    "derivative_upward": "1vd",
    "fft_derivative_upward": "1vd",
    "fft_derivative_vertical": "1vd",
    "mag_dz": "1vd",
    "grav_dz": "1vd",
    "total_horizontal_derivative": "thdr",
    "mag_thdr": "thdr",
    "grav_thdr": "thdr",
    "total_gradient_amplitude": "analytic_signal",
    "mag_as": "analytic_signal",
    "grav_tga": "analytic_signal",
    "continuation_residual": "rmi",
    "mag_rs": "rmi",
    "grav_residual": "isostasy",
    "simple_bouguer_anomaly": "bouguer",
    "complete_bouguer_anomaly": "bouguer",
    "airy_isostatic_anomaly": "isostasy",
    "airy_isostatic_anomaly_fft": "isostasy",
    "gravity_bouguer": "bouguer",
    "gravity_complete": "bouguer",
    "eu": "u",
    "eth": "th",
}


def product_preset(algorithm_id):
    """Resolve a product alias or TerraWorkbench Processing identifier."""
    name = normalize_product_id(algorithm_id)
    key = _PROCESSING_PRESETS.get(name) or name.rsplit(":", 1)[-1]
    key = _PROCESSING_PRESETS.get(key, key)
    try:
        get_geophysical_preset(key)
    except ValueError:
        return None
    return key


_CONTINUATIONS = {
    "upward_continuation", "downward_continuation", "equivalent_source_continuation",
}
_RESIDUALS = {
    "continuation_residual", "gaussian_highpass", "butterworth_highpass",
    "butterworth_bandpass", "cosine_rolloff_highpass", "ideal_bandpass",
}


def processing_preset(algorithm_id, output_name="OUTPUT", *, source_name=None):
    """Resolve the output product independently of the destination filename."""
    name = normalize_product_id(algorithm_id).rsplit(":", 1)[-1]
    if name == "rtp_tilt" and output_name == "TILT":
        return "tilt_deg"
    if name in _CONTINUATIONS:
        return "auto"
    if name in _RESIDUALS:
        return residual_geophysical_preset(source_name)
    return product_preset(algorithm_id)


def _layer_preset(layer, algorithm_id, preset):
    if preset is not None:
        get_geophysical_preset(preset)
        return preset
    if algorithm_id:
        return product_preset(algorithm_id)
    return layer.customProperty(PRESET_PROPERTY, "") or None


def _finite_band(layer):
    # Native cells preserve the same percentiles and population as a headless
    # render of the layer. QGIS masks both source and user-declared NoData.
    width, height = layer.width(), layer.height()
    block = layer.dataProvider().block(1, layer.extent(), width, height)
    if not block or not block.isValid():
        raise ValueError("The raster could not be read for styling.")
    from qgis.core import Qgis

    dtype = {
        Qgis.DataType.Byte: np.uint8,
        Qgis.DataType.UInt16: np.uint16,
        Qgis.DataType.Int16: np.int16,
        Qgis.DataType.UInt32: np.uint32,
        Qgis.DataType.Int32: np.int32,
        Qgis.DataType.Float32: np.float32,
        Qgis.DataType.Float64: np.float64,
    }.get(block.dataType())
    if dtype is not None and (block.hasNoDataValue() or not block.hasNoData()):
        values = np.frombuffer(block.data(), dtype=dtype)
        valid = np.isfinite(values)
        if block.hasNoDataValue():
            valid &= values != block.noDataValue()
        return values[valid].astype(float, copy=False)
    values = np.fromiter(
        (block.value(index) for index in range(width * height) if not block.isNoData(index)),
        dtype=float,
    )
    return values[np.isfinite(values)]


def _preset_scale(layer, preset, *, ramp=None):
    options = asdict(get_geophysical_preset(preset))
    units = options.pop("units")
    if ramp is not None:
        options["ramp"] = ramp
    fixed_limits = options["vmin"] is not None and options["vmax"] is not None
    if options["stretch"] == "linear" and fixed_limits:
        values = np.empty(0)
    else:
        values = _finite_band(layer)
    colorize, scale = _color_scale(values, **options, recipe=None, invert=False, alpha=255)
    return colorize, dict(scale, units=units)


def _select(combo, value):
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)


def _manual_limits(dialog, low, high):
    # GeoRamp uses QDoubleSpinBox defaults of eight decimal places. Preserve
    # the resolved double (including pi/2 and small gradient values).
    for spin, value in ((dialog.minimum_spin, low), (dialog.maximum_spin, high)):
        if hasattr(spin, "decimals"):
            leading_zeros = max(0, -int(np.floor(np.log10(abs(value))))) if value else 0
            spin.setDecimals(max(spin.decimals(), min(323, 17 + leading_zeros)))
            spin.setRange(min(spin.minimum(), value), max(spin.maximum(), value))
        spin.setValue(value)
    dialog.manual_check.setChecked(True)



def installed_georamp(plugins=None):
    """Return an active GeoRamp plugin without importing or enabling it."""
    if plugins is None:
        from qgis.utils import plugins
    return plugins.get("georamp")


def open_georamp(iface, layer, algorithm_id="", plugins=None, *, preset=None):
    """Open GeoRamp on a layer, or its QGIS plugin-manager details if absent.

    GeoRampPlugin.run and ColourDialog's named public controls are used; no
    private methods, numerical routines or copied palette tables are involved.
    """
    plugin = installed_georamp(plugins)
    if plugin is None:
        show_georamp_manager(iface)
        return False
    if layer is None:
        return False
    iface.setActiveLayer(layer)
    plugin.run()
    dialog = plugin.dialog
    _select(dialog.layer_combo, layer.id())
    preset = _layer_preset(layer, algorithm_id, preset)
    if preset is not None:
        _, scale = _preset_scale(layer, preset)
        _select(dialog.palette_combo, scale["ramp"])
        _select(dialog.method_combo, scale["method"])
        dialog.percentile_check.setChecked(False)
        low, high = scale["vmin"], scale["vmax"]
        if low == high:
            # GeoRamp requires an increasing interval even for constant grids.
            padding = max(abs(low), 1.0) * 1e-12
            low, high = low - padding, high + padding
        _manual_limits(dialog, low, high)
        return True
    palette = product_palette(algorithm_id)
    _select(dialog.palette_combo, palette)
    if palette == "blue_white_red":
        from qgis.core import QgsRasterBandStats

        stats = layer.dataProvider().bandStatistics(
            1, QgsRasterBandStats.All, layer.extent(), 65536
        )
        limit = max(abs(stats.minimumValue), abs(stats.maximumValue))
        if limit > 0:
            _manual_limits(dialog, -limit, limit)
    return True


def show_georamp_manager(iface):
    """Select GeoRamp in QGIS 3's manager using Qt's public widget API.

    QGIS 3's manager interface only accepts a tab number, not a plugin ID.
    A queued callback filters its named search control after the modal opens.
    """
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt.QtWidgets import QApplication, QLineEdit, QListView

    def select(attempt=0):
        for window in QApplication.topLevelWidgets():
            search = window.findChild(QLineEdit, "leFilter")
            listing = window.findChild(QListView, "vwPlugins")
            if window.isVisible() and search is not None and listing is not None:
                search.setText("GeoRamp")
                if listing.model().rowCount():
                    listing.setCurrentIndex(listing.model().index(0, 0))
                return
        if attempt < 150:
            QTimer.singleShot(200, lambda: select(attempt + 1))

    QTimer.singleShot(0, select)
    try:
        from pyplugin_installer import instance
    except ImportError:
        iface.pluginManagerInterface().showPluginManager(0)
    else:
        instance().showPluginManagerWhenReady(0)


def apply_inferred_ramp(layer, source):
    """Style a recognized product, using full-band extrema for ambiguous tilt units."""
    if not layer.isValid() or layer.bandCount() != 1:
        return None
    preset = infer_geophysical_preset(source)
    if preset is None:
        return None
    if preset == "tilt_rad":
        from qgis.core import Qgis, QgsRasterBandStats

        statistic = getattr(Qgis, "RasterBandStatistic", QgsRasterBandStats)
        stats = layer.dataProvider().bandStatistics(
            1, statistic.Min | statistic.Max, layer.extent(), 0,
        )
        preset = infer_geophysical_preset(source, data=[stats.minimumValue, stats.maximumValue])
    apply_default_ramp(layer, preset=preset, units=inferred_product_units(source, preset))
    return preset


def apply_default_ramp(layer, algorithm_id="", *, preset=None, ramp=None, units=None):
    """Style single-band products locally; GeoRamp remains an optional editor."""
    if layer.bandCount() != 1:
        return
    preset = _layer_preset(layer, algorithm_id, preset)
    if preset is not None:
        _apply_preset_renderer(layer, preset, ramp=ramp, units=units)
        return
    from .inversion_layers import style_section
    signed = product_palette(algorithm_id) == "blue_white_red"
    property_key = layer.customProperty("TerraWorkbench/property", "")
    if not property_key:
        layer.setCustomProperty("TerraWorkbench/property", "x" if signed else "")
    limits = layer.dataProvider().cumulativeCut(1, .02, .98, layer.extent(), 65536)
    style_section(layer, limits=limits, ramp=None if property_key or signed else "classic")


def _apply_preset_renderer(layer, preset, *, ramp=None, units=None):
    from qgis.PyQt.QtGui import QColor
    from qgis.core import QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer

    colorize, scale = _preset_scale(layer, preset, ramp=ramp)
    low, high = scale["vmin"], scale["vmax"]
    if low == high:
        positions = np.array([low])
    elif scale["method"] == "linear":
        positions = [low + (high - low) * fraction for fraction, _ in scale["stops"]]
    else:
        positions = np.unique(np.linspace(low, high, 1025))
    shader_function = QgsColorRampShader(low, high)
    shader_function.setColorRampType(QgsColorRampShader.Interpolated)
    shader_function.setClip(False)
    shader_function.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(float(value), QColor(*map(int, rgba)), f"{value:.6g}")
        for value, rgba in zip(positions, colorize(np.asarray(positions)))
    ])
    shader = QgsRasterShader(low, high)
    shader.setRasterShaderFunction(shader_function)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(low)
    renderer.setClassificationMax(high)
    layer.setRenderer(renderer)
    layer.setCustomProperty(PRESET_PROPERTY, preset)
    layer.setCustomProperty(DISPLAY_UNITS_PROPERTY, scale["units"] if units is None else units)
    layer.triggerRepaint()


def apply_processing_ramp(layer, preset, *, source_name=None):
    """Style a filter result and retain the physical units written to its band."""
    if preset == "auto":
        return apply_inferred_ramp(layer, source_name)
    if preset is None:
        return None

    from osgeo import gdal

    dataset = gdal.OpenEx(layer.source().split("|", 1)[0], gdal.OF_RASTER | gdal.OF_READONLY)
    units = None
    if dataset is not None and dataset.RasterCount == 1:
        units = dataset.GetRasterBand(1).GetUnitType() or dataset.GetMetadataItem("TW_UNIT")
    if not units or units.startswith("input unit"):
        units = inferred_product_units(source_name, preset)
    apply_default_ramp(layer, preset=preset, units=units)
    return preset


def attach_preset_postprocessor(details, preset, *, source_name=None, context=None):
    """Style results that Processing adds to a QGIS project on completion."""
    from qgis.core import QgsProcessingLayerPostProcessorInterface

    class ProductStyle(QgsProcessingLayerPostProcessorInterface):
        def postProcessLayer(self, layer, context, feedback):
            try:
                apply_processing_ramp(layer, preset, source_name=source_name)
            except (ValueError, RuntimeError) as error:
                feedback.reportError(str(error))

    processor = ProductStyle()
    details.setPostProcessor(processor)
    # LayerDetails copies made by Processing preserve the C++ pointer. Keep
    # the SIP wrapper alive for the virtual Python method on those copies.
    owner = context if context is not None else details
    if not hasattr(owner, "_tw_product_styles"):
        owner._tw_product_styles = []
    owner._tw_product_styles.append(processor)
