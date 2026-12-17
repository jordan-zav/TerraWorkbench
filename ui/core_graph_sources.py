"""Source selectors and versioned survey inputs for the QGIS graph editor."""

from dataclasses import dataclass

import numpy as np
from osgeo import osr
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QSpinBox,
)
from qgis.core import QgsProject, QgsRasterLayer

from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.operation_jobs import _cancel
from ..terraworkbench_core.survey_map import survey_map_channels
from ..terraworkbench_core.survey_store import _arrow
from .core_graph_snapshot import RasterBinding, check_budget, check_metric
from .survey_workspace_dialog import tr

RASTER = ("Add raster layer…", "Añadir capa ráster…", "Adicionar camada raster…")
CHANNEL = ("Add channel…", "Añadir canal…", "Adicionar canal…")


class _Picker(QDialog):
    def __init__(self, title, parent):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.form = QFormLayout(self)
        self.buttons = QDialogButtonBox(
            qt_enum(QDialogButtonBox, "StandardButton", "Ok")
            | qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        )
        self.buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).setText(
            tr("OK", "Aceptar", "Confirmar"))
        self.buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Cancel")).setText(
            tr("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def field(self, label, widget):
        self.form.addRow(tr(*label), widget)
        return widget

    def role(self, roles, current):
        if current is None:
            return None
        combo = self.field(("Component", "Componente", "Componente"), QComboBox())
        for role in roles:
            combo.addItem(role)
        combo.setCurrentText(current)
        return combo


def choose_raster(parent, current=None):
    layers = sorted(
        (layer for layer in QgsProject.instance().mapLayers().values()
         if isinstance(layer, QgsRasterLayer) and layer.isValid() and layer.bandCount()),
        key=lambda layer: (layer.name().casefold(), layer.id()),
    )
    if not layers:
        raise ValueError(tr("Add a raster layer to the QGIS project first.",
                            "Añade primero una capa ráster al proyecto de QGIS.",
                            "Primeiro adicione uma camada raster ao projeto do QGIS."))
    picker = _Picker(tr(*RASTER), parent)
    layer = picker.field(("Layer", "Capa", "Camada"), QComboBox())
    band = picker.field(("Band", "Banda", "Banda"), QSpinBox())
    roles = ("values", "spacing")
    component = picker.role(roles, current)
    for item in layers:
        layer.addItem(item.name(), item.id())
        layer.setItemData(layer.count() - 1, item.publicSource(),
                          qt_enum(Qt, "ItemDataRole", "ToolTipRole"))
    layer.currentIndexChanged.connect(lambda i: band.setRange(1, layers[i].bandCount()))
    band.setRange(1, layers[0].bandCount())
    picker.form.addRow(picker.buttons)
    try:
        if picker.exec():
            chosen = RasterBinding(layer.currentData(), band.value())
            label = f"{layer.currentText()} [{tr('Band', 'Banda', 'Banda')} {band.value()}]"
            return chosen, label, roles, component.currentText() if component else None
    finally:
        picker.deleteLater()
    return None


@dataclass(frozen=True)
class ChannelSource:
    store: object
    database_id: str
    version_id: str
    line: str

    def prepare(self):
        return self

    def read(self, roles, remaining, metric_step, cancel):
        import pyarrow as pa
        import pyarrow.compute as pc

        store = self.store
        database = next((row for row in store.databases() if row["id"] == self.database_id), None)
        if database is None:
            raise ValueError(tr("The linked survey database is unavailable.",
                                "La base de levantamiento vinculada no está disponible.",
                                "O banco de levantamentos vinculado está indisponível."))
        versions = store.channel_versions(self.database_id)
        selected = next((row for row in versions if row["id"] == self.version_id), None)
        if selected is None:
            raise ValueError(tr("The linked channel version is unavailable.",
                                "La versión del canal vinculado no está disponible.",
                                "A versão do canal vinculado está indisponível."))
        geometry, _ = survey_map_channels(store, self.database_id)
        if (self.line and not geometry.line) or (roles & {"x", "y"} and not (geometry.x and geometry.y)):
            raise ValueError(tr("The linked survey geometry or line channel is unavailable.",
                                "La geometría vinculada o el canal de línea no está disponible.",
                                "A geometria vinculada ou o canal de linha está indisponível."))
        crs = geometry.crs or ""
        if metric_step and roles & {"x", "y"}:
            ref = osr.SpatialReference()
            spatial_ref = ref if crs and ref.SetFromUserInput(crs) == 0 else None
            check_metric(spatial_ref, metric_step, database["name"])
        _, pq = _arrow()
        counts = {}

        def row_count(row):
            path = row["path"]
            if path not in counts:
                counts[path] = pq.read_metadata(store._path(path)).num_rows
            return counts[path]

        rows = row_count(selected)
        columns = {"values": selected}
        if geometry.x and geometry.y:
            columns.update(x=_aligned_version(versions, geometry.x, selected, row_count),
                           y=_aligned_version(versions, geometry.y, selected, row_count))
        if self.line:
            columns["line"] = _aligned_version(versions, geometry.line, selected, row_count)
        snapshots = [dict(record, name=role) for role, record in columns.items()]
        chunks = {role: [] for role in roles}
        size = 0
        if not self.line:
            check_budget(rows * len(roles) * 8, remaining)
        bounds = np.full(4, np.nan)
        for batch in store._batches(snapshots, canceled=cancel, expected_rows=rows):
            if self.line:
                # Match the exact survey identifier using the stored column type.
                batch = batch.filter(pc.equal(batch["line"], pa.scalar(self.line).cast(batch["line"].type)))
            if not len(batch):
                continue
            size += len(batch)
            check_budget(size * len(roles) * 8, remaining)
            numeric = {role: _numeric(batch[role]) for role in roles | ({"x", "y"} & columns.keys())}
            for role, parts in chunks.items():
                parts.append(numeric[role])
            if "x" in numeric and "y" in numeric:
                x, y = numeric["x"], numeric["y"]
                valid = np.isfinite(x) & np.isfinite(y)
                if valid.any():
                    bounds[:2] = np.fmin(bounds[:2], [x[valid].min(), y[valid].min()])
                    bounds[2:] = np.fmax(bounds[2:], [x[valid].max(), y[valid].max()])
        _cancel(cancel)
        if not size:
            raise ValueError(tr("The linked channel has no rows for this selection.",
                                "El canal vinculado no tiene filas para esta selección.",
                                "O canal vinculado não tem linhas para esta seleção."))
        arrays = {role: np.concatenate(parts) for role, parts in chunks.items()}
        metadata = dict(
            kind="channel", database=database["name"], channel=selected["name"], version=selected["number"],
            version_id=selected["id"], band=None, crs=crs, unit=selected["unit"], line=self.line or None,
            extent=bounds.tolist() if np.isfinite(bounds).all() else None,
            columns={role: dict(channel=row["name"], version=row["number"], version_id=row["id"], unit=row["unit"])
                     for role, row in columns.items()},
        )
        return arrays, metadata, None


def _aligned_version(versions, name, selected, row_count):
    if name == selected["name"]:
        return selected
    candidates = [row for row in reversed(versions) if row["name"] == name]
    # Prefer the geometry available when the selected channel version was made.
    # An append creates longer versions, so an old version keeps its old rows.
    candidates.sort(key=lambda row: row["created"] > selected["created"])
    for row in candidates:
        if row_count(row) == row_count(selected):
            return row
    raise ValueError(tr("No row-aligned version of channel: ", "Sin versión alineada del canal: ",
                        "Canal sem versão alinhada por linha: ") + name)


def _numeric(column):
    try:
        return np.asarray(column.to_numpy(zero_copy_only=False), dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError(tr("The selected survey data must be numeric.",
                            "Los datos de levantamiento seleccionados deben ser numéricos.",
                            "Os dados do levantamento selecionados devem ser numéricos.")) from error


def choose_channel(parent, store, current=None):
    if store is None:
        raise ValueError(tr("Open a survey workspace from Survey databases first.",
                            "Abre primero un espacio de trabajo desde Bases de levantamientos.",
                            "Abra primeiro um espaço de trabalho em Bancos de levantamentos."))
    picker = _Picker(tr(*CHANNEL), parent)
    database = picker.field(("Database", "Base", "Banco"), QComboBox())
    channel = picker.field(("Channel", "Canal", "Canal"), QComboBox())
    version = picker.field(("Version", "Versión", "Versão"), QComboBox())
    line = picker.field(("One line (optional)", "Una línea (opcional)", "Uma linha (opcional)"), QLineEdit())
    line.setPlaceholderText(tr("Exact line identifier", "Identificador exacto de la línea",
                               "Identificador exato da linha"))
    component = picker.role(("values", "x", "y"), current)
    picker.form.addRow(picker.buttons)
    entries, roles = [], ()

    def refresh_versions():
        version.clear()
        for row in reversed(entries):
            if row["name"] == channel.currentText():
                version.addItem(str(row["number"]), row["id"])

    def refresh_database():
        nonlocal entries, roles
        db = database.currentData()
        geometry, _ = survey_map_channels(store, db)
        entries = store.channel_versions(db)
        roles = ("values", "x", "y") if geometry.x and geometry.y else ("values",)
        channel.clear()
        channel.addItems(sorted({row["name"] for row in store.channels(db)}, key=str.casefold))
        line.clear()
        line.setEnabled(bool(geometry.line))
        if component:
            component.clear()
            component.addItems(roles)
            component.setCurrentText(current)
        picker.buttons.button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).setEnabled(bool(version.count()))

    for row in store.databases():
        database.addItem(row["name"], row["id"])
    if not database.count():
        picker.deleteLater()
        raise ValueError(tr("The open workspace has no survey databases.", "El espacio abierto no contiene bases.",
                            "O espaço aberto não contém bancos de levantamentos."))
    channel.currentIndexChanged.connect(refresh_versions)
    database.currentIndexChanged.connect(refresh_database)
    refresh_database()
    try:
        if picker.exec():
            source = ChannelSource(store, database.currentData(), version.currentData(), line.text())
            label = f"{database.currentText()} · {channel.currentText()} [v{version.currentText()}]"
            return source, label, roles, component.currentText() if component else None
    finally:
        picker.deleteLater()
    return None
