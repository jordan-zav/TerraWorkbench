"""Connect the desktop to the canonical survey and operation APIs."""

from collections.abc import Callable, Iterable, Mapping
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from threading import RLock
from types import ModuleType
from typing import TYPE_CHECKING
import sys

import numpy as np

from ..contracts import SurveyOverlay
from .lru_cache import ByteBudgetLRU

if TYPE_CHECKING:
    from terraworkbench_core.survey_store import SurveyStore

_CORE_LOCK = RLock()
_OPTIONAL_MODULES = (
    "pyarrow", "pandas", "pyproj", "shapely", "rasterio", "harmonica", "ppigrf",
    "simpeg", "discretize", "choclo", "pymatsolver", "mirage", "fiona",
    "pyvista", "pyvistaqt",
)


def ensure_core() -> ModuleType:
    """Import the installed Core or the sibling Core of a source checkout."""
    with _CORE_LOCK:
        try:
            return import_module("terraworkbench_core")
        except ModuleNotFoundError as exc:
            if exc.name != "terraworkbench_core":
                raise
            root = next(
                (parent for parent in Path(__file__).resolve().parents
                 if (parent / "terraworkbench_core" / "__init__.py").is_file()), None
            )
            if root is None:
                raise ImportError("Install terraworkbench==1.3.0 to use the desktop") from exc
            sys.path.insert(0, str(root))
            return import_module("terraworkbench_core")


def open_store(path: str | Path, *, create: bool = False) -> "SurveyStore":
    ensure_core()
    from terraworkbench_core.survey_store import SurveyStore

    return SurveyStore(path, create=create)


def discover_engines(*, refresh: bool = False) -> dict[str, bool]:
    """Report discoverability without importing optional scientific engines."""
    if refresh:
        _discover_engines.cache_clear()
    return _discover_engines().copy()


@lru_cache(maxsize=1)
def _discover_engines() -> dict[str, bool]:
    found = {}
    for name in _OPTIONAL_MODULES:
        try:
            found[name] = find_spec(name) is not None
        except (ImportError, ValueError):
            found[name] = False
    return found


@dataclass(frozen=True)
class CRSStatus:
    kind: str
    horizontal_datum: str = ""
    vertical_datum: str = ""
    unit: str = ""
    warnings: tuple[str, ...] = ()


def validate_crs(crs: str, vertical_datum: str = "", lang: str | None = None) -> CRSStatus:
    """Return CRS and datum status plus user-facing warnings."""
    from .i18n import tr

    vertical_warning = () if vertical_datum else (tr("crs.vertical_missing", lang),)
    if not crs:
        return CRSStatus("missing", vertical_datum=vertical_datum,
                         warnings=(tr("crs.missing", lang), *vertical_warning))
    try:
        from pyproj import CRS
        from pyproj.exceptions import CRSError
    except ImportError:
        return CRSStatus("unverified", vertical_datum=vertical_datum,
                         warnings=(tr("crs.unverified", lang), *vertical_warning))
    try:
        parsed = CRS.from_user_input(crs)
    except CRSError:
        return CRSStatus("invalid", vertical_datum=vertical_datum,
                         warnings=(tr("crs.invalid", lang), *vertical_warning))
    warnings = ()
    if parsed.is_geographic:
        kind = "geographic"
        warnings = (tr("crs.geographic", lang),)
    elif parsed.is_projected:
        kind = "projected"
    else:
        kind = "unsupported"
        warnings = (tr("crs.unsupported", lang),)
    horizontal = parsed.datum.name if parsed.datum else ""
    if not horizontal or horizontal.casefold().startswith(("unknown", "unnamed")):
        warnings += (tr("crs.horizontal_missing", lang),)
    unit = parsed.axis_info[0].unit_name if parsed.axis_info else ""
    return CRSStatus(kind, horizontal, vertical_datum, unit, warnings + vertical_warning)


def _hull(
    x: np.ndarray, y: np.ndarray, crs: str,
) -> tuple[np.ndarray, float | None]:
    from scipy.spatial import ConvexHull, QhullError
    from terraworkbench_core.survey_map import _working_coordinates

    valid = np.isfinite(x) & np.isfinite(y)
    xy = np.column_stack((x[valid], y[valid])).astype(float, copy=False)
    area = None
    metric = xy
    if crs and xy.size:
        try:
            metric, _, _ = _working_coordinates(crs, xy)
        except (ValueError, ImportError, RuntimeError):
            # The view can still draw the hull in the source coordinates.
            pass
        else:
            valid_metric = np.isfinite(metric).all(axis=1)
            metric, xy = metric[valid_metric], xy[valid_metric]
            area = 0.0
    if len(metric) <= 1:
        return xy, area
    if len(metric) >= 3:
        try:
            hull = ConvexHull(metric)
        except QhullError:
            pass
        else:
            ring = xy[np.r_[hull.vertices, hull.vertices[0]]]
            return ring, None if area is None else float(hull.volume / 1e6)
    axis = np.argmax(np.ptp(metric, axis=0))
    ends = np.unique([metric[:, axis].argmin(), metric[:, axis].argmax()])
    return xy[ends], area


class CoreBridge:
    """A project-bound adapter with a cache keyed by immutable channel versions."""

    def __init__(
        self, store: "SurveyStore | str | Path", *, create: bool = False,
        cache: ByteBudgetLRU | None = None,
    ) -> None:
        self.store = open_store(store, create=create) if isinstance(store, (str, Path)) else store
        self.cache = ByteBudgetLRU() if cache is None else cache
        self._prefix = (str(self.store.root),)

    def list_surveys(self, include_archived: bool = False) -> list[dict]:
        return self.store.databases(include_archived=include_archived)

    def list_channels(self, survey_id: str, include_archived: bool = False) -> list[dict]:
        return self.store.channels(survey_id, include_archived=include_archived)

    def channel_units(self, survey_id: str) -> dict[str, str]:
        return {row["name"]: row["unit"] for row in self.list_channels(survey_id)}

    def read_channels(
        self, survey_id: str, names: Iterable[str], *, offset: int = 0,
        limit: int | None = None, filters: Mapping[str, Iterable] | None = None,
        canceled: Callable[[], bool] | None = None,
    ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """Read a page after filtering, returning zero-based source row keys."""
        names = tuple(names)
        if not names or len(set(names)) != len(names):
            raise ValueError("Select distinct channels")
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("offset and limit must be nonnegative")
        selected = {name: tuple(values) for name, values in (filters or {}).items()}
        available = {row["name"]: row for row in self.list_channels(survey_id)}
        versions = {name: available[name]["version_id"] for name in (*names, *selected)}
        key = (
            *self._prefix, survey_id, names, offset, limit,
            tuple(selected.items()), tuple(versions.items()),
        )
        if canceled and canceled():
            raise InterruptedError("Survey read canceled")
        cached = self.cache.get(key)
        if cached is not None:
            rows, values = cached
            return rows, values.copy()

        row_key = "_desktop_source_row"
        while row_key in available:
            row_key += "_"
        chunks: list[list[np.ndarray]] = [[] for _ in range(len(names) + 1)]
        if limit != 0:
            stream = self.store.batches(
                survey_id, names, filters=selected, canceled=canceled, row_key=row_key,
                expected_versions=versions,
            )
            with closing(stream):
                remaining = limit
                for batch in stream:
                    if offset >= batch.num_rows:
                        offset -= batch.num_rows
                        continue
                    count = batch.num_rows - offset
                    if remaining is not None:
                        count = min(count, remaining)
                    for parts, column in zip(chunks, batch.slice(offset, count).columns):
                        parts.append(column.to_numpy(zero_copy_only=False))
                    offset = 0
                    if remaining is not None:
                        remaining -= count
                        if not remaining:
                            break
        dtypes = [_empty_dtype(available[name]["data_type"]) for name in names]
        *columns, rows = [
            np.concatenate(parts) if len(parts) > 1 else parts[0].copy() if parts
            else np.empty(0, dtype=dtype)
            for parts, dtype in zip(chunks, [*dtypes, np.dtype(np.int64)])
        ]
        result = dict(zip(names, columns))
        self.cache.put(key, (rows, result))
        return rows, result.copy()

    def read_line(
        self, survey_id: str, line, names: Iterable[str], *,
        line_channel: str | None = None, offset: int = 0, limit: int | None = None,
        canceled: Callable[[], bool] | None = None,
    ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        ensure_core()
        from terraworkbench_core.survey_map import survey_map_channels

        if line_channel is None:
            line_channel = survey_map_channels(self.store, survey_id)[0].line
        if line_channel is None:
            raise ValueError("This survey has no line channel")
        return self.read_channels(
            survey_id, names, offset=offset, limit=limit, filters={line_channel: (line,)},
            canceled=canceled,
        )

    def survey_overlay(
        self, survey_id: str, value_channel: str = "", *,
        canceled: Callable[[], bool] | None = None,
    ) -> tuple[SurveyOverlay, float | None, CRSStatus]:
        """Return original-CRS geometry, convex hull area in km² and datum status."""
        ensure_core()
        from terraworkbench_core.survey_map import _key, _station_mode, survey_map_channels

        nav, metadata = survey_map_channels(self.store, survey_id)
        if not nav.x or not nav.y or nav.x == nav.y:
            raise ValueError("Choose distinct X and Y channels")
        available = {row["name"]: row for row in self.list_channels(survey_id)}
        station = next((name for name in available
                        if _key(name) in {"stationid", "stationcode", "stationnumber"}), None)
        names = tuple(dict.fromkeys(
            name for name in (nav.x, nav.y, nav.line, nav.line_type, station, value_channel) if name
        ))
        rows, channels = self.read_channels(survey_id, names, canceled=canceled)
        x, y = (_numeric(channels[name]) for name in (nav.x, nav.y))
        crs = nav.crs or ""
        vertical = str(metadata.get("vertical_datum") or
                       metadata.get("geometry", {}).get("vertical_datum") or "")
        status = validate_crs(crs, vertical)
        hull, area = _hull(x, y, crs if status.kind in {"geographic", "projected"} else "")
        unit = available[value_channel]["unit"] if value_channel else ""
        name = next(row["name"] for row in self.list_surveys() if row["id"] == survey_id)
        return SurveyOverlay(
            survey_id, name, x, y, rows, line=channels.get(nav.line),
            line_type=channels.get(nav.line_type), station=channels.get(station),
            values=_numeric(channels[value_channel]) if value_channel else None,
            value_channel=value_channel, crs=crs,
            vertical_datum=vertical, is_station_survey=_station_mode(nav.line, available),
            hull_xy=hull, unit=unit,
        ), area, status

    def run_job(self, plan, *, canceled=None, progress=None, **options):
        ensure_core()
        from terraworkbench_core.survey_jobs import run_survey_job

        try:
            return run_survey_job(
                self.store, plan, canceled=canceled, progress=progress, **options
            )
        finally:
            self.cache.invalidate_prefix(self._prefix)

    def create_job(self, survey_id: str, steps):
        ensure_core()
        from terraworkbench_core.survey_jobs import create_survey_job

        return create_survey_job(self.store, survey_id, steps)


def _numeric(values: np.ndarray) -> np.ndarray:
    try:
        return values.astype(float, copy=False)
    except (TypeError, ValueError, OverflowError):
        from terraworkbench_core.survey_map import _number

        return _number(values)


def _empty_dtype(data_type: str) -> np.dtype:
    if data_type.startswith(("string", "large_string", "dictionary")):
        return np.dtype(object)
    try:
        return np.dtype({"double": "float64", "float": "float32"}.get(data_type, data_type))
    except TypeError:
        return np.dtype(object)


def list_operations():
    ensure_core()
    from terraworkbench_core.operations import list_operations as core_list

    return core_list()


def run_operation(operation_id: str, **parameters):
    ensure_core()
    from terraworkbench_core.operations import run_operation as core_run

    return core_run(operation_id, **parameters)
