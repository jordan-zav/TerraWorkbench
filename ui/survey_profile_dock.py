"""Dockable acquisition-line editor."""

import numpy as np
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDockWidget,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsPointXY,
    QgsProject,
)
from qgis.gui import QgsVertexMarker

from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.profile_distance import along_profile_distance
from ..terraworkbench_core.survey_map import _line_label, _station_mode, survey_map_channels
from ..terraworkbench_core.survey_profile_edits import (
    ProfileEdits,
    publish_profile_edits,
)
from .profile_canvas import ProfileCanvas
from .survey_profile_widget import _comparison_modes, _initial_scale
from .survey_sheet import background, line_spans, tr

CHECKED = qt_enum(Qt, "CheckState", "Checked")
UNCHECKED = qt_enum(Qt, "CheckState", "Unchecked")


class SurveyProfileDock(QDockWidget):
    """Navigate survey lines, edit full-resolution samples and publish derivatives."""

    published = pyqtSignal()
    mapPickRequested = pyqtSignal()

    def __init__(self, parent, canvas=None):
        super().__init__(parent)
        self.setObjectName("TerraWorkbenchProfiles")
        self.canvas = canvas
        self.context = None
        self._generation = 0
        self._drafts = {}
        self._data = {}
        self._lines = {}
        self._preview = None
        self._positions = np.empty(0, dtype=int)
        self._fourth = False
        self._saving = False
        self._marker = self._transform = None
        self._labels = []
        self._map_point = None
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)
        top = QHBoxLayout()
        layout.addLayout(top)
        self._button(top, ("‹", "‹", "‹"), lambda: self.navigate(-1))
        self.line = QComboBox()
        top.addWidget(self.line, 1)
        self._button(top, ("›", "›", "›"), lambda: self.navigate(1))
        self.axis = QComboBox()
        top.addWidget(self.axis)
        self._button(
            top, ("Fit", "Ajustar", "Ajustar"), lambda: self.redraw(reset=True)
        )
        self.history_button = self._button(
            top, ("View processing history", "Ver historial de procesamiento", "Ver histórico de processamento"),
            self.show_processing_history,
        )
        self.history_button.setEnabled(False)
        if canvas is not None:
            self._button(
                top,
                ("Pick on map", "Elegir en mapa", "Escolher no mapa"),
                self.mapPickRequested.emit,
            )

        comparison = QHBoxLayout()
        layout.addLayout(comparison)
        self.compare = QCheckBox()
        self._labels.append((self.compare.setText, ("Compare A/B", "Comparar A/B", "Comparar A/B")))
        self.scale = QComboBox()
        for mode in _comparison_modes():
            self.scale.addItem("", mode)
        self._pair = ()
        comparison.addWidget(self.compare)
        comparison.addWidget(self.scale)
        comparison.addStretch(1)
        self._button(comparison, ("2D GRAV–MAG…", "GRAV–MAG 2D…", "GRAV–MAG 2D…"), self.open_forward_model)
        self.comparison_note = QLabel()
        self.comparison_note.setWordWrap(True)
        layout.addWidget(self.comparison_note)
        self.readout = QLabel()
        self.readout.setWordWrap(True)
        layout.addWidget(self.readout)

        middle = QHBoxLayout()
        layout.addLayout(middle, 1)
        self.channels = QListWidget()
        self.channels.setMaximumWidth(155)
        middle.addWidget(self.channels)
        self.plot = ProfileCanvas()
        middle.addWidget(self.plot, 1)
        self.status, self.stats = QLabel(), QLabel()
        for label in (self.status, self.stats):
            label.setWordWrap(True)
            layout.addWidget(label)
        edits = QHBoxLayout()
        layout.addLayout(edits)
        self._button(edits, ("Dummy", "Dummy", "Dummy"), lambda: self.edit("dummy"))
        self._button(edits, ("Undo", "Deshacer", "Desfazer"), lambda: self.edit("undo"))
        self._button(edits, ("Redo", "Rehacer", "Refazer"), lambda: self.edit("redo"))
        self._menu(
            edits,
            ("Interpolate", "Interpolar", "Interpolar"),
            (
                (("Linear", "Lineal", "Linear"), lambda: self.edit("linear")),
                (("Akima", "Akima", "Akima"), lambda: self.edit("akima")),
            ),
        )
        self._menu(
            edits,
            ("Tools", "Herramientas", "Ferramentas"),
            (
                (
                    ("Median / MAD…", "Mediana / MAD…", "Mediana / MAD…"),
                    lambda: self.preview_spikes(True),
                ),
                (
                    ("Absolute threshold…", "Umbral absoluto…", "Limiar absoluto…"),
                    lambda: self.preview_spikes(False),
                ),
                (
                    ("Fourth difference", "Cuarta diferencia", "Quarta diferença"),
                    self.toggle_fourth,
                ),
            ),
        )
        self.apply = self._button(
            edits,
            ("Apply preview", "Aplicar vista previa", "Aplicar prévia"),
            self.apply_preview,
        )
        edits.addStretch(1)
        self.save = self._button(
            edits,
            ("Save channel…", "Guardar canal…", "Salvar canal…"),
            self.save_channel,
        )
        self.line.currentIndexChanged.connect(self.load_line)
        self.axis.currentIndexChanged.connect(lambda: self.redraw(reset=True))
        self.channels.itemChanged.connect(self.load_line)
        self.channels.currentItemChanged.connect(self._activate)
        self.plot.selected.connect(self.update_statistics)
        self.plot.hovered.connect(self.mark_map)
        self.plot.hovered.connect(self._cursor_values)
        self.compare.toggled.connect(lambda: self.redraw(reset=True))
        self.scale.currentIndexChanged.connect(lambda: self.redraw())
        self.plot.navigate.connect(self.navigate)
        self.plot.channelClicked.connect(self._select_channel)
        self.visibilityChanged.connect(self._visibility)
        self.retranslate()

    def show_processing_history(self):
        from ..terraworkbench_core.provenance import workspace_document
        from .processing_history_dialog import ProcessingHistoryDialog

        dialog = ProcessingHistoryDialog(workspace_document(self.store, self.database, include_results=True),
                                         self.store.root, self)
        dialog.show()
        return dialog

    def _button(self, layout, labels, callback=None):
        button = QPushButton()
        self._labels.append((button.setText, labels))
        if callback:
            button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    def _menu(self, layout, labels, items):
        button = self._button(layout, labels)
        menu = QMenu(button)
        for labels, callback in items:
            action = menu.addAction("")
            self._labels.append((action.setText, labels))
            action.triggered.connect(callback)
        button.setMenu(menu)

    def retranslate(self):
        """Refresh interface text in the active language."""
        self.setWindowTitle(tr("Profiles", "Perfiles", "Perfis"))
        for setter, labels in self._labels:
            setter(tr(*labels))
        for index in range(self.axis.count()):
            self.axis.setItemText(index, self._axis_caption(self.axis.itemData(index)))
        for index, label in enumerate(_comparison_modes().values()):
            self.scale.setItemText(index, label)
        self.redraw()

    @staticmethod
    def _axis_caption(key):
        return {
            "distance": tr("Distance (m)", "Distancia (m)", "Distância (m)"),
            "fiducial": tr("Fiducial", "Fiducial", "Fiducial"),
            "sample": tr("Sample", "Muestra", "Amostra"),
        }[key]

    def open_survey(
        self,
        store,
        database,
        *,
        line=None,
        field=None,
        channels=(),
        indexed=None,
        point=None,
    ):
        """Open a database at an optional line and map position."""
        if self._saving:
            return
        roles, metadata = survey_map_channels(store, database)
        field = field or roles.line
        self.show()
        station_mode = _station_mode(field, (row["name"] for row in store.channels(database)))
        snapshots = {row["name"]: row for row in store._sheet_channels(database)}
        context = (store.root, database, field, roles, snapshots[field]["version_id"] if field else None, station_mode)
        self._map_point = point
        if context == self.context and snapshots == self._snapshots and self._lines:
            if channels:
                self._fill_channels(channels)
            self._select_line(line)
            return
        self.context = context
        self.store, self.database, self.roles = store, database, roles
        self.station_mode = station_mode
        self._pair = ()
        self.history_button.setEnabled(True)
        self._snapshots = snapshots
        self._lines, self._data = {}, {}
        self._generation += 1
        self._fill_channels(channels)
        self.axis.blockSignals(True)
        self.axis.clear()
        keys = ["fiducial"] if roles.fiducial and not station_mode else []
        if roles.x and roles.y and roles.crs:
            keys.append("distance")
        for key in (["sample", *keys] if station_mode else [*keys, "sample"]):
            self.axis.addItem(self._axis_caption(key), key)
        self.axis.blockSignals(False)
        self.status.setText(tr("Reading lines…", "Leyendo líneas…", "Lendo linhas…"))
        self.redraw(reset=True)
        key = self._generation, line
        if not field:
            rows = next(row["rows"] for row in store.databases() if row["id"] == database)
            caption = tr("All stations", "Todas las estaciones", "Todas as estações")
            self._index_ready(key, {caption: ([(0, rows)], [rows], None)}, None)
        elif indexed is not None:
            self._index_ready(key, indexed, None)
        else:
            background(
                key,
                lambda: line_spans(
                    store,
                    database,
                    field,
                    roles.line_type,
                    metadata,
                    lambda: False,
                ),
                self._index_ready,
            )

    def _fill_channels(self, selected):
        self.channels.blockSignals(True)
        self.channels.clear()
        roles = {
            self.roles.x,
            self.roles.y,
            self.roles.fiducial,
            self.roles.time,
            self.context[2],
        }
        names = [
            name
            for name, row in self._snapshots.items()
            if row["data_type"].startswith(
                ("int", "uint", "float", "double", "decimal")
            )
        ]
        selected = [name for name in selected if name in names]
        if not selected and names:
            selected = [next((name for name in names if name not in roles), names[0])]
        for index, name in enumerate(names):
            self.channels.addItem(name)
            self.channels.item(index).setCheckState(
                CHECKED if name in selected else UNCHECKED
            )
        if selected:
            self._select_channel(selected[0])
        self.channels.blockSignals(False)

    def _index_ready(self, key, result, error):
        generation, line = key
        if generation != self._generation:
            return
        self._lines = result or {}
        self.line.blockSignals(True)
        self.line.clear()
        for value in self._lines:
            self.line.addItem(str(value), value)
        self.line.blockSignals(False)
        if self._lines:
            self._select_line(line)
        else:
            self.status.setText(error or tr("No lines", "Sin líneas", "Sem linhas"))

    def _select_line(self, line):
        index = next(
            (
                i
                for i, key in enumerate(self._lines)
                if line is not None and _line_label(key) == _line_label(line)
            ),
            -1,
        )
        if index >= 0 and index != self.line.currentIndex():
            self.line.setCurrentIndex(index)
        else:
            self.load_line()

    def navigate(self, step):
        """Move to the neighboring line in catalogue order."""
        index = self.line.currentIndex() + step
        if 0 <= index < self.line.count():
            self.line.setCurrentIndex(index)

    def _checked(self):
        return [
            self.channels.item(i).text()
            for i in range(self.channels.count())
            if self.channels.item(i).checkState() == CHECKED
        ]

    def _select_channel(self, name):
        for index in range(self.channels.count()):
            if self.channels.item(index).text() == name:
                self.channels.setCurrentRow(index)
                break

    def _active(self):
        item = self.channels.currentItem()
        return item.text() if item else ""

    def _activate(self, *_):
        self._preview = None
        self.redraw()

    def load_line(self, *_):
        """Load checked channels and geometry from pinned Parquet versions."""
        if not self._lines:
            return
        line = self.line.currentData()
        names = self._checked()
        roles, store = self.roles, self.store
        fields = dict.fromkeys(filter(None, [*names, roles.x, roles.y, roles.fiducial]))
        snapshot = [self._snapshots[name] for name in fields]
        spans = self._lines[line][0]
        self._generation += 1
        self._data = {}
        self._preview = None
        self.readout.clear()
        self._visibility(False)
        self.redraw(reset=True)
        self.status.setText(
            tr("Reading samples…", "Leyendo muestras…", "Lendo amostras…")
        )

        def read():
            positions = [
                position for start, stop in spans for position in range(start, stop)
            ]
            rows = store._sheet_rows(snapshot, positions)
            arrays = {
                name: np.asarray(values, dtype=float) for name, values in rows.items()
            }
            axes = {"sample": np.arange(1, len(positions) + 1, dtype=float)}
            if roles.fiducial:
                axes["fiducial"] = arrays[roles.fiducial]
            return np.asarray(positions), arrays, axes, names

        background(self._generation, read, self._line_ready)

    def open_forward_model(self):
        from qgis.PyQt import QtWidgets, QtGui, QtCore
        from .potential_forward_editor import choose_profile, create_editor
        from .i18n import language
        from ..terraworkbench_core import potential_forward
        try:
            if "distance" not in self._axes:
                raise ValueError(tr("A metric profile distance is required", "Se requiere distancia métrica del perfil",
                                    "É necessária distância métrica do perfil"))
            arrays = {name: model.values for name, model in self._data.items()}
            units = {name: self._snapshots[name]["unit"] for name in arrays}
            recipe = choose_profile(QtWidgets, potential_forward, self._axes["distance"], arrays, units,
                                    self, language(), str(self.roles.crs))
            if recipe is not None:
                self._forward_editor = create_editor(QtWidgets, QtGui, QtCore, potential_forward,
                                                     self, language(), recipe)
                self._forward_editor.show()
        except (ValueError, KeyError, AttributeError, TypeError) as error:
            self.status.setText(str(error))

    def _key(self, name, line):
        fields = dict.fromkeys(
            filter(
                None,
                (
                    name,
                    self.roles.fiducial,
                    self.roles.x,
                    self.roles.y,
                ),
            )
        )
        versions = tuple(self._snapshots[field]["version_id"] for field in fields)
        return self.context, name, versions, line

    def _line_ready(self, generation, result, error):
        if generation != self._generation:
            return
        if error:
            self.status.setText(error)
            return
        self._positions, self._arrays, self._axes, names = result
        self.status.clear()
        roles = self.roles
        if roles.x and roles.y and roles.crs:
            x, y = self._arrays[roles.x], self._arrays[roles.y]
            self._axes["distance"] = np.full(x.shape, np.nan)
            if (np.isfinite(x) & np.isfinite(y)).any():
                try:
                    # QGIS LTR on Windows can crash initializing pyproj in pooled threads.
                    self._axes["distance"] = along_profile_distance(x, y, roles.crs)
                except (ValueError, ImportError) as error:
                    self.status.setText(str(error))
        for name in names:
            key = self._key(name, self.line.currentData())
            draft = self._drafts.get(key)
            self._data[name] = draft[1] if draft else ProfileEdits(self._arrays[name])
        if names and self._active() not in names:
            self._select_channel(names[0])
        self.redraw(reset=True)
        if self._map_point is not None:
            point, crs = self._map_point
            self._map_point = None
            self.mark_profile(point, crs)

    def redraw(self, *, reset=False):
        """Redraw the visible tracks and their selection."""
        active = self._active()
        series = {}
        for name, model in self._data.items():
            unit = self._snapshots[name]["unit"]
            series[name] = (f"{name} ({unit})" if unit else name, model.values)
        can_compare = len(series) == 2
        self.compare.setEnabled(can_compare)
        comparison = self._comparison_series(series) if can_compare and self.compare.isChecked() else None
        self.scale.setEnabled(bool(comparison))
        if not comparison:
            self.comparison_note.clear()
        if self._fourth and active in self._data and not comparison:
            caption = tr("Fourth difference", "Cuarta diferencia", "Quarta diferença")
            series[""] = (caption, self._data[active].fourth_difference())
        key = self.axis.currentData()
        axis = self._axes[key] if self._data else np.empty(0)
        preview = (
            self._preview[0] if self._preview is not None else np.empty(0, dtype=int)
        )
        breaks = np.r_[False, np.diff(self._positions) != 1] if len(axis) else None
        self.plot.set_data(
            axis, series, self.axis.currentText(), active, preview, reset=reset,
            comparison=comparison, station_mode=getattr(self, "station_mode", False), breaks=breaks,
        )
        self.apply.setVisible(self._preview is not None)
        self.save.setEnabled(active in self._data and not self._saving)
        self.update_statistics()

    def _comparison_series(self, series):
        names = tuple(series)
        units = tuple((self._snapshots[name]["unit"] or "").strip() for name in names)
        if names != self._pair:
            self._pair = names
            mode = _initial_scale([series[name][1] for name in names], units)
            self.scale.blockSignals(True)
            self.scale.setCurrentIndex(self.scale.findData(mode))
            self.scale.blockSignals(False)
        mode = self.scale.currentData()
        notes = []
        if not any(units):
            notes.append(tr("Both channels have undeclared units.",
                            "Los dos canales tienen unidades sin declarar.",
                            "Os dois canais têm unidades não declaradas."))
        elif units[0] != units[1]:
            notes.append(tr("Units differ or are missing. Paired difference is unavailable.",
                            "Las unidades difieren o faltan. La diferencia pareada no está disponible.",
                            "As unidades diferem ou estão ausentes. A diferença pareada está indisponível."))
        else:
            a, b = (series[name][1] for name in names)
            paired = np.isfinite(a) & np.isfinite(b)
            if paired.any():
                delta = a[paired] - b[paired]
                notes.append(tr(
                    "{n} paired · Raw A − B mean {mean:.7g} {unit} · RMS {rms:.7g} {unit}",
                    "{n} pares · Media A − B original {mean:.7g} {unit} · RMS {rms:.7g} {unit}",
                    "{n} pares · Média A − B original {mean:.7g} {unit} · RMS {rms:.7g} {unit}",
                ).format(n=delta.size, mean=delta.mean(), rms=np.sqrt(np.mean(delta**2)), unit=units[0]))
        self.comparison_note.setText(" ".join(notes))
        for index, name in enumerate(names):
            label, values = series[name]
            finite = np.isfinite(values)
            if mode == "centered" and finite.any():
                values = values - values[finite].mean()
            series[name] = (f"{'AB'[index]} · {label}", values)
        return mode

    def _cursor_values(self, sample):
        values = []
        for name, model in self._data.items():
            value = model.values[sample]
            if np.isfinite(value):
                unit = self._snapshots[name]["unit"]
                values.append(f"{name}: {value:.9g} {unit}".strip())
        row = self._positions[sample] + 1
        self.readout.setText(tr("Source row {n}", "Fila de origen {n}", "Linha de origem {n}").format(n=row)
                             + (" · " + " · ".join(values) if values else ""))


    def update_statistics(self, *_):
        """Summarize the selected full-resolution samples."""
        model = self._data.get(self._active())
        if model is None or self.plot.selection is None:
            self.stats.clear()
            return
        valid, dummy, low, high, mean, sd = model.statistics(*self.plot.selection)
        from ..terraworkbench_core.database_operations import format_value
        channel = self._snapshots.get(self._active(), {})
        settings = channel.get("display_format", {})
        rendered = {key: format_value(value, settings) for key, value in
                    (("low", low), ("high", high), ("mean", mean), ("sd", sd))}
        self.stats.setText(tr(
            "{n} valid · {d} dummy · Min {low} · Max {high} · Mean {mean} · SD {sd}",
            "{n} válidas · {d} dummy · Mín {low} · Máx {high} · Media {mean} · DE {sd}",
            "{n} válidas · {d} dummy · Mín {low} · Máx {high} · Média {mean} · DP {sd}"
        ).format(n=valid, d=dummy, **rendered) + " " + channel.get("unit", ""))

    def edit(self, method):
        """Edit the active channel or navigate its undo history."""
        model = self._data.get(self._active())
        if model is None or self._saving:
            return
        selection = self.plot.selection
        try:
            if method == "undo":
                model.undo()
            elif method == "redo":
                model.redo()
            elif method == "dummy":
                if selection:
                    model.dummy(*selection)
            else:
                axis = self.axis.currentData()
                model.interpolate(
                    self._axes[axis],
                    *(selection or (0, model.values.size - 1)),
                    method,
                    axis_name=axis,
                )
        except ValueError as error:
            self.status.setText(str(error))
            return
        self._remember_edit(model)
        self._preview = None
        self.status.clear()
        self.redraw()

    def _remember_edit(self, model):
        key = self._key(self._active(), self.line.currentData())
        self._drafts[key] = self._positions, model

    def preview_spikes(self, relative):
        """Highlight outliers for review before applying dummies."""
        model = self._data.get(self._active())
        if model is None or self._saving:
            return
        label = (
            tr("MAD multiplier", "Multiplicador MAD", "Multiplicador MAD")
            if relative
            else tr("Channel units", "Unidades del canal", "Unidades do canal")
        )
        threshold, ok = QInputDialog.getDouble(
            self, self.windowTitle(), label, 3, 0.000001, 1e12, 6
        )
        if ok:
            indices = model.spike_candidates(threshold, relative=relative)
            if self.plot.selection:
                first, last = self.plot.selection
                indices = indices[(indices >= first) & (indices <= last)]
            self._preview = indices, threshold, relative
            self.status.setText(
                tr("Candidates: {}", "Candidatos: {}", "Candidatos: {}").format(
                    len(indices)
                )
            )
            self.redraw()

    def apply_preview(self):
        """Mark reviewed candidates dummy as one reversible operation."""
        if self._preview is not None and not self._saving:
            indices, threshold, relative = self._preview
            model = self._data[self._active()]
            model.apply_spikes(indices, threshold, relative=relative)
            self._remember_edit(model)
            self._preview = None
            self.status.clear()
            self.redraw()

    def toggle_fourth(self):
        """Toggle the centered fourth-difference track."""
        self._fourth = not self._fourth
        self.redraw()

    def save_channel(self):
        """Publish the active channel's edits across all visited lines."""
        name = self._active()
        if name not in self._data or self._saving:
            return
        edits = []
        fields = {name, self.context[2]}
        versions = self._key(name, self.line.currentData())[2]
        for (context, channel, source_versions, line), (
            positions,
            model,
        ) in self._drafts.items():
            if (context, channel, source_versions) != (self.context, name, versions):
                continue
            indices, values = model.changes()
            if indices.size:
                edits.append(
                    (
                        positions[indices],
                        values,
                        {
                            "line": str(line),
                            "physical_rows": positions[indices].tolist(),
                            "operations": model.operations,
                        },
                    )
                )
                axes = {operation.get("axis") for operation in model.operations}
                if "fiducial" in axes:
                    fields.add(self.roles.fiducial)
                if "distance" in axes:
                    fields.update((self.roles.x, self.roles.y))
        if not edits:
            self.status.setText(
                tr(
                    "No edits to save.",
                    "No hay cambios que guardar.",
                    "Sem edições para salvar.",
                )
            )
            return
        caption = tr("New channel", "Canal nuevo", "Novo canal")
        output, ok = QInputDialog.getText(
            self, self.windowTitle(), caption, text=name + "_edited"
        )
        if not ok or not output.strip():
            return
        store, database = self.store, self.database
        unit = self._snapshots[name]["unit"]
        inputs = {field: self._snapshots[field]["version_id"] for field in fields}
        self._saving = True
        self.redraw()
        background(
            output.strip(),
            lambda: publish_profile_edits(
                store,
                database,
                name,
                output.strip(),
                inputs,
                unit,
                edits,
            ),
            self._saved,
        )

    def _saved(self, output, result, error):
        self._saving = False
        if not error:
            for row in self.store.channels(self.database):
                self._snapshots.setdefault(row["name"], row)
            active = self._active()
            self._fill_channels(self._checked())
            self.channels.blockSignals(True)
            self._select_channel(active)
            self.channels.blockSignals(False)
            self.published.emit()
        self.status.setText(
            error or tr("Saved {}", "Guardado {}", "Salvo {}").format(output)
        )
        self.redraw()

    def mark_map(self, sample):
        """Place a QGIS marker at the exact hovered sample."""
        roles = self.roles
        if self.canvas is None or not (roles.crs and roles.x and roles.y):
            return
        x, y = self._arrays[roles.x][sample], self._arrays[roles.y][sample]
        if not np.isfinite([x, y]).all():
            self._visibility(False)
            return
        target = self.canvas.mapSettings().destinationCrs()
        key = roles.crs, target
        if self._transform is None or self._transform[0] != key:
            source = QgsCoordinateReferenceSystem(roles.crs)
            self._transform = (
                key,
                QgsCoordinateTransform(source, target, QgsProject.instance()),
            )
        try:
            center = self._transform[1].transform(QgsPointXY(x, y))
        except QgsCsException:
            self._visibility(False)
            return
        if self._marker is None:
            self._marker = QgsVertexMarker(self.canvas)
            self._marker.setColor(QColor("#da652a"))
            self._marker.setIconSize(13)
            self._marker.setPenWidth(2)
        self._marker.setCenter(center)
        self._marker.show()

    def mark_profile(self, point, crs):
        """Mark the closest plottable sample to a map position."""
        roles = self.roles
        if not self._data or not (roles.crs and roles.x and roles.y):
            return
        transform = QgsCoordinateTransform(
            crs,
            QgsCoordinateReferenceSystem(roles.crs),
            QgsProject.instance(),
        )
        try:
            point = transform.transform(point)
        except QgsCsException:
            return
        x, y = self._arrays[roles.x], self._arrays[roles.y]
        distance = np.hypot(x - point.x(), y - point.y())
        distance[~np.isfinite(self.plot.axis)] = np.nan
        if np.isfinite(distance).any():
            self.plot.cursor = int(np.nanargmin(distance))
            self.plot.update()

    def _visibility(self, visible):
        if not visible and self._marker is not None:
            self._marker.hide()

    def dispose(self):
        """Release the map marker and invalidate queued profile reads."""
        self._generation += 1
        if self._marker is not None:
            self.canvas.scene().removeItem(self._marker)
            self._marker = None
