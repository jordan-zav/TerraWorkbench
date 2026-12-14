"""Data exchanged between the desktop engine, views and workflows."""

from dataclasses import dataclass, field

import numpy as np


@dataclass
class ColormapSpec:
    name: str = "viridis"
    stretch: str = "p2_p98"
    vmin: float | None = None
    vmax: float | None = None
    hillshade: bool = False
    azimuth_deg: float = 315.0
    altitude_deg: float = 45.0
    hillshade_strength: float = 0.35
    opacity: float = 1.0
    reverse: bool = False


@dataclass
class RasterLayer:
    id: str
    name: str
    path: str | None
    data: np.ndarray
    bounds: tuple[float, float, float, float]
    crs: str = ""
    unit: str = ""
    nodata: float | None = None
    is_rgba: bool = False
    visible: bool = True
    provenance: dict | None = None
    colormap: ColormapSpec = field(default_factory=ColormapSpec)


@dataclass
class SurveyOverlay:
    survey_id: str
    name: str
    x: np.ndarray
    y: np.ndarray
    row_index: np.ndarray
    line: np.ndarray | None = None
    line_type: np.ndarray | None = None
    station: np.ndarray | None = None
    values: np.ndarray | None = None
    value_channel: str = ""
    crs: str = ""
    vertical_datum: str = ""
    is_station_survey: bool = False
    hull_xy: np.ndarray | None = None
    visible: bool = True
    unit: str = ""
    colormap: ColormapSpec = field(default_factory=ColormapSpec)


@dataclass
class CursorSyncState:
    survey_id: str
    row: int
    x: float
    y: float
    line_label: str = ""
    station_label: str = ""
    value_a: float | None = None
    unit_a: str = ""
    value_b: float | None = None
    unit_b: str = ""


@dataclass
class ProfileEnvelope:
    x_out: np.ndarray
    y_out: np.ndarray
    row_out: np.ndarray
    is_sparse_points: bool
