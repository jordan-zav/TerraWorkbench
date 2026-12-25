"""Channel-first gridding form, reusing QGIS wrappers and cancellable runner.

Only the form is specialized. AlgorithmDialog owns validation, task execution,
cancellation, progress and postprocessing, including workspace recipe signals.
"""

import math

from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProcessingContext,
    QgsProcessingException, QgsProcessingParameterDefinition, QgsProject, QgsTask,
)
from qgis.gui import QgsProcessingParameterWidgetContext, QgsProcessingParametersGenerator
from qgis.PyQt.QtCore import QTimer, Qt
from qgis.PyQt.QtWidgets import (
    QDialogButtonBox, QFormLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QWidget,
)

from .i18n import text, translate
from .survey_gridding_dialog import (
    NATIVE_PROCESSING_PANEL, SurveyGriddingDialog, SurveyGriddingParametersPanel,
)
from ..terraworkbench_core.gridding_parameters import (
    AUTOMATIC_BLANKING, BLANKING_PARAMETERS, COMMON_PARAMETERS, parameters_for_method,
)
from ..terraworkbench_core.gridding_methods import suggest_survey_cell_size


def visible_parameters(method):
    """Keep routine controls short; the complete method contract stays in Core."""
    keys = set(parameters_for_method(method)) - {"DUMMY_VALUE", "BOUNDARY"}
    if method == 5:
        keys = set(COMMON_PARAMETERS) - {"DUMMY_VALUE", "BOUNDARY"} | {
            "RANGRID_TOLERANCE", "RANGRID_TENSION", "RANGRID_BLANKING",
            "RANGRID_MAX_ITERATIONS",
        }
    return keys


class ChannelGriddingPanel(SurveyGriddingParametersPanel):
    """Own Qt form; standard QGIS wrappers preserve parameter serialization."""

    def _channel_wrapper(self, parameter, context):
        if NATIVE_PROCESSING_PANEL:
            wrapper = self.wrapper(parameter.name())
            label = wrapper.wrappedLabel()
            if label is not None:
                label.hide()
            return wrapper, wrapper.wrappedWidget()
        from processing.gui.wrappers import WidgetWrapperFactory

        wrapper = WidgetWrapperFactory.create_wrapper(parameter, self.parent())
        wrapper.setWidgetContext(context)
        wrapper.registerProcessingContextGenerator(self.context_generator)
        wrapper.registerProcessingParametersGenerator(self)
        self.wrappers[parameter.name()] = wrapper
        return wrapper, wrapper.createWrappedWidget(self.processing_context)

    def initWidgets(self):
        if NATIVE_PROCESSING_PANEL:
            super().initWidgets()
        self.channel_wrappers = {}
        self.rows = {}
        self.visible_parameters = set()
        self.preview_task = None
        self.preview_pending = False
        self.preview_size = None
        self.preview_signature = None
        self.preview_closed = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.update_preview)
        content = QWidget(self)
        content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.form = QFormLayout(content)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.addExtraWidget(content)
        # QGIS appends extra widgets after an expanding spacer. Disable that
        # spacer for this complete form and keep spare height below its rows.
        scroll = self.findChild(QScrollArea)
        layout = scroll.widget().layout()
        for index in range(layout.count()):
            spacer = layout.itemAt(index).spacerItem()
            if spacer is not None:
                spacer.changeSize(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Minimum)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        context = QgsProcessingParameterWidgetContext()
        context.setProject(QgsProject.instance())
        context.setMessageBar(self.parent().messageBar())
        # Build common controls first and method controls below them.
        definitions = {p.name(): p for p in self.algorithm().parameterDefinitions()}
        order = list(COMMON_PARAMETERS) + [k for k in definitions if k not in COMMON_PARAMETERS]
        for key in order:
            parameter = definitions[key]
            if parameter.flags() & QgsProcessingParameterDefinition.Flag.FlagHidden:
                continue
            wrapper, widget = self._channel_wrapper(parameter, context)
            short_labels = {
                "TARGET_CRS": translate("Projected output CRS"),
                "VALUE_FIELD": translate("Channel"),
                "METHOD": translate("Interpolation method"),
                "CELL_SIZE": translate("Cell size (0 = automatic)"),
                "LINE_FIELD": translate("Flight-line ID field"),
                "LINE_SPACING_DIVISOR": translate("Fraction of line spacing"),
                "INPUT": translate("Survey points"),
                "EXCLUDE_LINES": translate("Exclude control lines"),
                "OUTPUT": translate("Output GeoTIFF"),
                "SEARCH_RADIUS": translate("Search radius (0 = unlimited)"),
                "RANGRID_TOLERANCE": translate("Tolerance (channel units)"),
                "RANGRID_MAX_ITERATIONS": translate("Maximum iterations"),
                "RANGRID_TENSION": translate("Tension (0–1)"),
            }
            label = QLabel(short_labels.get(key, parameter.description()), content)
            label.setWordWrap(True)
            label.setFixedWidth(235)
            label.setMinimumHeight(label.heightForWidth(235))
            label.setBuddy(widget)
            self.form.addRow(label, widget)
            self.rows[key] = (label, widget)
            self.channel_wrappers[key] = wrapper
            wrapper.widgetValueHasChanged.connect(self.changed)
            if key == "CELL_SIZE":
                self.preview_label = QLabel(translate("Calculating automatic cell size…"), content)
                self.preview_label.setWordWrap(True)
                self.form.addRow(self.preview_label)
        if not NATIVE_PROCESSING_PANEL:
            for wrapper in self.channel_wrappers.values():
                wrapper.postInitialize(list(self.channel_wrappers.values()))
        self.changed()

    def raw_parameters(self):
        return super().createProcessingParameters(QgsProcessingParametersGenerator.Flag.SkipValidation)

    def setParameters(self, parameters):
        if parameters.get("METHOD") == 6 and "CROSS_METHOD" in parameters and "WORKING_FACTOR" not in parameters:
            parameters = {**parameters, "WORKING_FACTOR": 4 if parameters["CROSS_METHOD"] in (3, 4) else 1}
        super().setParameters(parameters)
        self.changed()

    def changed(self, *_args):
        method = int(self.channel_wrappers["METHOD"].parameterValue() or 0)
        self.visible_parameters = visible_parameters(method)
        if int(self.channel_wrappers["CROSS_METHOD"].parameterValue() or 0) not in (2, 4):
            self.visible_parameters.discard("GRADIENT_FIELD")
        if self.algorithm().survey_source:
            self.visible_parameters -= {"INPUT", "VALUE_FIELD", "LINE_FIELD"}
        # Remove layout items, retaining widgets, so hidden controls occupy no rows.
        while self.form.rowCount():
            self.form.takeRow(0)
        for key, (label, widget) in self.rows.items():
            label.setVisible(key in self.visible_parameters)
            widget.setVisible(key in self.visible_parameters)
            if key in self.visible_parameters:
                self.form.addRow(label, widget)
            if key == "CELL_SIZE":
                self.form.addRow(self.preview_label)
        # Debounce and cancel stale previews. Only one preview is active at once.
        self.preview_size = None
        self.preview_signature = None
        if float(self.channel_wrappers["CELL_SIZE"].parameterValue() or 0) > 0:
            self.timer.stop()
            if self.preview_task is not None:
                self.preview_task.cancel()
            self.preview_label.clear()
            return
        self.preview_label.setText(translate("Calculating automatic cell size…"))
        self.timer.start()

    def update_preview(self):
        if self.preview_task is not None:
            self.preview_pending = True
            self.preview_task.cancel()
            return
        parameters = self.raw_parameters()
        algorithm = self.algorithm()
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        try:
            # Only resolve QGIS layers on the GUI thread. Store setup and all reads are done in the task.
            source = None if algorithm.survey_source else algorithm.observation_source(parameters, context)
            if source is None and not algorithm.survey_source:
                raise ValueError(translate("Select a point layer and a numeric channel."))
            channel = str(parameters.get("VALUE_FIELD") or "")
            line = str(parameters.get("LINE_FIELD") or "")
            if source is not None and (source.fields().indexOf(channel) < 0 or
                                       (line and source.fields().indexOf(line) < 0)):
                raise ValueError(translate("Select a point layer and a numeric channel."))
            crs = algorithm.parameterAsCrs(parameters, "TARGET_CRS", context)
            if crs.isGeographic() or (not crs.isValid() and not algorithm.survey_source):
                raise ValueError(translate("Choose a projected output CRS."))
            dummy = parameters.get("DUMMY_VALUE")
            dummy = None if dummy in (None, "") else float(dummy)
            excluded = str(parameters.get("EXCLUDE_LINES") or "")
            if excluded.strip() and not line:
                raise ValueError(translate("Select a line field before excluding control lines."))
            divisor = 4 + int(parameters.get("LINE_SPACING_DIVISOR") or 0)
        except (ValueError, TypeError, QgsProcessingException) as error:
            self.preview_label.setText(str(error))
            return
        signature = self.preview_key(parameters)
        collect = algorithm.collect_observations

        def calculate(task):
            # Keep the Processing context alive with its feature source.
            observations = source if source is not None else algorithm.observation_source(parameters, context)
            target = crs if crs.isValid() else algorithm._automatic_target_crs(
                observations, observations.sourceCrs(), task,
            )
            transform = (QgsCoordinateTransform(observations.sourceCrs(), target, context.transformContext())
                         if observations.sourceCrs() != target else None)
            extent = algorithm.parameterAsExtent(parameters, "EXTENT", context, target)
            coordinates, values, lines = collect(
                observations, channel, line, transform, dummy, excluded, task, extent,
            )
            size = suggest_survey_cell_size(coordinates, lines, divisor)
            return size, bool(line), divisor

        def finished(error, result=None):
            self.preview_task = None
            if self.preview_closed:
                return
            if float(self.channel_wrappers["CELL_SIZE"].parameterValue() or 0) > 0:
                self.preview_pending = False
                return
            if self.preview_pending or signature != self.preview_key(self.raw_parameters()):
                self.preview_pending = False
                self.timer.start()
                return
            if error or result is None:
                self.preview_label.setText(translate(str(error)) if error else translate("Processing canceled."))
                return
            size, has_lines, divisor = result
            self.preview_size = size
            self.preview_signature = signature
            message = (
                translate("Automatic cell: {size:.3f}; line spacing {spacing:.3f} / {divisor} (CRS units)")
                .format(size=size, spacing=size * divisor, divisor=divisor)
                if has_lines else
                translate("Automatic cell: {size:.3f} CRS units (point density; no line field)").format(size=size)
            )
            parameters = self.raw_parameters()
            blanking_key = BLANKING_PARAMETERS.get(int(parameters.get("METHOD") or 0))
            if has_lines and parameters.get(blanking_key) == AUTOMATIC_BLANKING:
                message += " · " + text(
                    "Suggested blanking: {distance:.3f} CRS units",
                    "Enmascarado propuesto: {distance:.3f} unidades del SRC",
                    "Mascaramento sugerido: {distance:.3f} unidades do SRC",
                ).format(distance=2 * size * divisor)
            self.preview_label.setText(message)

        self.preview_task = QgsTask.fromFunction(
            translate("Calculate automatic cell size"), calculate, on_finished=finished,
        )
        QgsApplication.taskManager().addTask(self.preview_task)

    @staticmethod
    def preview_key(parameters):
        return tuple(str(parameters.get(k)) for k in (
            "INPUT", "VALUE_FIELD", "TARGET_CRS", "LINE_FIELD", "EXCLUDE_LINES",
            "LINE_SPACING_DIVISOR", "DUMMY_VALUE", "EXTENT",
        ))

    def createProcessingParameters(self, flags=QgsProcessingParametersGenerator.Flags()):
        return self._resolve_cell_size(super().createProcessingParameters(flags), flags)

    def createAndValidateParameters(self, flags):
        parameters, validation = super().createAndValidateParameters(flags)
        if not validation:
            parameters = self._resolve_cell_size(parameters, flags)
        return parameters, validation

    def _resolve_cell_size(self, parameters, flags):
        if flags & QgsProcessingParametersGenerator.Flag.SkipValidation:
            return parameters
        crs = self.algorithm().parameterAsCrs(parameters, "TARGET_CRS", self.processing_context)
        if crs.isGeographic() or (not crs.isValid() and not self.algorithm().survey_source):
            raise QgsProcessingException(translate("Choose a projected output CRS."))
        cell = float(parameters.get("CELL_SIZE") or 0)
        if cell == 0:
            if self.preview_signature != self.preview_key(parameters) or self.preview_size is None:
                raise QgsProcessingException(translate("Wait for the automatic cell size before running."))
            if not math.isfinite(self.preview_size) or self.preview_size <= 0:
                raise QgsProcessingException(translate("Choose a projected output CRS."))
            # Execute exactly the value shown to the user, through the same algorithm.
            parameters["CELL_SIZE"] = self.preview_size
        return parameters

    def stop_preview(self):
        self.timer.stop()
        self.preview_closed = True
        self.preview_pending = False
        if self.preview_task is not None:
            self.preview_task.cancel()


class ChannelGriddingDialog(SurveyGriddingDialog):
    def __init__(self, algorithm, parent=None):
        self._closing = False
        super().__init__(algorithm, parent=parent)
        self.setWindowTitle(translate("Create grid from channel"))
        self.hideShortHelp()
        self.resize(860, 780)
        self.runAsBatchButton.hide()
        self.buttonBox().removeButton(self.runAsBatchButton)
        for button in self.buttonBox().buttons():
            if getattr(button, "menu", lambda: None)() is not None:
                self.buttonBox().removeButton(button)
                button.hide()
        self.changeParametersButton().setText(translate("Change parameters"))
        self.buttonBox().button(QDialogButtonBox.StandardButton.Close).setText(text("Close", "Cerrar", "Fechar"))
        self.advanced_button = QPushButton(translate("Advanced…"), self)
        self.buttonBox().addButton(self.advanced_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.advanced_button.clicked.connect(self.open_advanced)
        self.advanced_dialog = None
        crs = QgsProject.instance().crs()
        if algorithm.survey_source and (not crs.isValid() or crs.isGeographic()):
            source_crs = QgsCoordinateReferenceSystem(algorithm.survey_source["crs"])
            if not source_crs.isGeographic():
                crs = source_crs
        self.setParameters({
            "METHOD": 5,
            **dict.fromkeys(BLANKING_PARAMETERS.values(), AUTOMATIC_BLANKING),
            **({"TARGET_CRS": crs} if crs.isValid() and not crs.isGeographic() else {}),
        })

    panel_class = ChannelGriddingPanel

    def setParameters(self, parameters):
        parameters = dict(parameters)
        if "INPUT" in parameters and "TARGET_CRS" not in parameters:
            context = self.mainWidget().processing_context
            current = self.algorithm().parameterAsCrs(
                self.mainWidget().raw_parameters(), "TARGET_CRS", context,
            )
            if not current.isValid() or current.isGeographic():
                source = self.algorithm().parameterAsSource(parameters, "INPUT", context)
                if source is not None and source.sourceCrs().isValid():
                    parameters["TARGET_CRS"] = self.algorithm()._automatic_target_crs(source, source.sourceCrs())
        super().setParameters(parameters)

    def runAlgorithm(self):
        try:
            self.mainWidget().createProcessingParameters()
        except QgsProcessingException as error:
            self.messageBar().pushWarning(self.windowTitle(), str(error))
            return
        super().runAlgorithm()

    def open_advanced(self):
        # Use a full dialog directly, bypassing createCustomParametersWidget.
        if self.advanced_dialog is None:
            self.advanced_dialog = SurveyGriddingDialog(self.algorithm().create(), parent=self)
            self.advanced_dialog.setWindowTitle(self.windowTitle())
            self.advanced_dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.advanced_dialog.destroyed.connect(self._advanced_destroyed)
            self.advanced_dialog.algorithmAboutToRun.connect(self.algorithmAboutToRun.emit)
            self.advanced_dialog.algorithmFinished.connect(self.algorithmFinished.emit)
        self.advanced_dialog.setParameters(self.mainWidget().raw_parameters())
        self.advanced_dialog.show()
        self.advanced_dialog.raise_()
        self.runButton().setEnabled(False)
        self.mainWidget().setEnabled(False)
        self.advanced_button.setEnabled(False)

    def _advanced_destroyed(self):
        self.advanced_dialog = None
        if self._closing:
            return
        self.runButton().setEnabled(True)
        self.mainWidget().setEnabled(True)
        self.advanced_button.setEnabled(True)

    def closeEvent(self, event):
        self._closing = True
        self.mainWidget().stop_preview()
        if self.advanced_dialog is not None:
            self.advanced_dialog.close()
        super().closeEvent(event)
