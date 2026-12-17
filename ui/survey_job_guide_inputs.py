"""Resolve guided checklist prerequisites using existing survey role defaults."""

from dataclasses import dataclass
import json

from pyproj import CRS
from pyproj.exceptions import CRSError

from . import survey_job_radiometry as radiometry
from .survey_job_dialog import INPUTS, LABELS, ROLES, control_mask_channels, step_channel_defaults
from .survey_job_templates import LOW_INCLINATION, RAD_RAW, REGIONAL, RESIDUAL, RTE, RTP
from .survey_sheet import tr
from .workflow_dock import available_algorithms
from ..terraworkbench_core.survey_job_gravity import BOUGUER_STEPS, gravity_record_roles
from ..terraworkbench_core.survey_job_radiometry import RADIOMETRY_STEPS, required_radiometry_bindings
from ..terraworkbench_core.survey_jobs import REQUIRED_CHANNELS, survey_job_outputs
from ..terraworkbench_core.survey_map import qc_seconds_channel, survey_map_channels


RAD_ORDER = {step.operation: index for index, step in enumerate(RAD_RAW)}
DATE = ("acquisition date", "fecha de adquisición", "data de aquisição")
GRID = ("support grid", "grilla de apoyo", "grade de apoio")
MOVING = ("moving lines", "líneas móviles", "linhas móveis")
DEM = ("compatible DEM", "MDE compatible", "MDE compatível")
CRS_REQUIRED = ("projected metre CRS", "SRC proyectado en metros", "SRC projetado em metros")
APPLIED = ("The input field already has IGRF removed.", "El campo de entrada ya tiene el IGRF retirado.",
           "O campo de entrada já tem o IGRF removido.")
CORRECTED = ("accepted microleveling", "micronivelación aceptada", "micronivelamento aceito")
ANGLE = ("reviewed field inclination", "inclinación del campo revisada", "inclinação do campo revisada")
UNAVAILABLE = ("filter unavailable", "filtro no disponible", "filtro indisponível")


@dataclass(frozen=True)
class GuideOptions:
    source: str = ""
    moving: bool = False
    dem: str = ""
    residual_field: bool = False
    inclination: float | None = None


@dataclass
class Proposal:
    channels: dict
    parameters: dict
    missing: list
    title: str

    def preview(self, identifier, operation):
        return dict(id=identifier, operation=operation, channels=self.channels, parameters=self.parameters)


class GuideContext:
    def __init__(self, owner, method, options):
        self.method, self.options = method, options
        self.rows = owner.store.channels(owner.database)
        self.detected, self.metadata = survey_map_channels(owner.store, owner.database)
        self.masks = control_mask_channels(self.rows)
        self.clock = qc_seconds_channel(self.detected, self.rows)
        self.filters = {algorithm.id() for algorithm in available_algorithms()}
        self.provenance = {row["name"]: json.loads(row.get("provenance") or "{}") for row in self.rows}
        try:
            crs = CRS.from_user_input(self.detected.crs)
            self.crs = crs
            self.projected = crs.is_projected and all(axis.unit_conversion_factor == 1 for axis in crs.axis_info[:2])
        except CRSError:
            self.crs = None
            self.projected = False

    def removed_igrf(self, source, previous):
        """Follow value bindings through reviewed steps and materialized channels."""
        by_id = {step["id"]: step for step in previous}
        visited = set()
        while source and source not in visited:
            visited.add(source)
            if source.startswith("@"):
                identifier, output = source[1:].split(".", 1)
                parent = by_id.get(identifier, {})
                if parent.get("operation") == "igrf" and output == "value":
                    return True
                source = parent.get("channels", {}).get("value")
            else:
                record = self.provenance.get(source, {})
                parent = record.get("step", {})
                if parent.get("operation") == "igrf" and record.get("job_outputs", {}).get("value") == source:
                    return True
                source = record.get("bindings", {}).get("value")
        return False

    def propose(self, item, previous, accepted):
        op = item.operation
        channels = step_channel_defaults(self.rows, self.detected, self.metadata, previous, op)
        params, missing = {}, []
        title = tr(*(item.title or LABELS[op]))
        if self.method == "magnetic":
            self.magnetic_inputs(item, channels, params, missing, previous, accepted)
            if item.key == "reduction":
                product = params.get("product")
                title = {RTP: "RTP", RTE: "RTE", "RTP": "RTP"}.get(
                    product, tr("RTP / RTE", "RTP / RTE", "RTP / RTE"))
        elif self.method == "gravity":
            self.gravity_inputs(item, channels, params, missing, previous, accepted)
        else:
            self.radiometry_inputs(item, channels, params, missing, previous, accepted)
            if item.key == "ternary":
                title = tr(*radiometry.TERNARY)
        moving_lines = self.method == "magnetic" or self.options.moving
        if op == "grid" and item.key != "ternary" and moving_lines and channels.get("line"):
            control = self.control(channels.get("control"))
            if control:
                channels["control"] = control
                params["method"] = "traverse_cubic"
        if op == "grid" and not channels.get("control"):
            # The form may already show a line method, which needs reviewed controls.
            params["method"] = "idw"
        roles = (*INPUTS[op], *radiometry.TERNARY_FIELDS) if item.key == "ternary" else INPUTS[op]
        if op in BOUGUER_STEPS:
            roles = (*roles, "water_depth")
        channels = {role: channels[role] for role in roles if channels.get(role)}
        required = set(REQUIRED_CHANNELS[op])
        if op == "gravity_record":
            required, _ = gravity_record_roles(params)
        if op in RADIOMETRY_STEPS:
            required = required_radiometry_bindings(op, params)
        if op in ("grid", "microlevel") and item.key not in ("regrid", "ternary"):
            required.add("value")
        if op in ("igrf", "gravity_normal") and not self.crs:
            missing.append(tr("survey CRS", "SRC del levantamiento", "SRC do levantamento"))
        if op in ("grid", "microlevel", "filter", "level", "gravity_complete") and not self.projected:
            missing.append(tr(*CRS_REQUIRED))
        if op in ("microlevel", "filter") and not params.get("grid_step"):
            missing.append(tr(*GRID))
        for role in sorted(required - channels.keys()):
            labels = radiometry.RATIO_ROLES if op == "rad_ratios" else radiometry.ROLES if op in RADIOMETRY_STEPS else {}
            missing.append(tr(*(labels.get(role) or ROLES[role])))
        return Proposal(channels, params, missing, title)

    def control(self, preferred):
        return preferred if preferred in self.masks else next(iter(self.masks), None)

    def magnetic_inputs(self, item, channels, params, missing, previous, accepted):
        key = item.key
        if key == "qc":
            channels["line"] = self.detected.line
        if key == "magnetic":
            if not self.clock and not str(channels.get("time") or "").startswith("@"):
                channels.pop("time", None)
            if self.projected and "qc" in accepted:
                channels["azimuth"] = output(accepted["qc"], "azimuth_grid")
                params["heading_frame"] = "grid"
        if key in ("magnetic", "igrf") and (
            self.options.residual_field or self.removed_igrf(channels.get("value"), previous)
        ):
            missing.append(tr(*APPLIED))
        if key == "igrf" and not channels.get("date") and not self.options.residual_field and not missing:
            missing.append(tr(*DATE))
        if key == "regrid":
            channels["value"] = output(accepted.get("microlevel"))
            if not channels["value"]:
                missing.append(tr(*CORRECTED))
        if key in ("level", "grid") and key != "regrid":
            last = accepted.get("level")
            if last:
                channels["value"] = output(last)
        if key == "level":
            channels["control"] = self.control(channels.get("control"))
        if key == "microlevel":
            self.micro_inputs(channels, params, accepted.values())
        if key not in ("reduction", "enhancement"):
            return
        params["grid_step"] = latest_grid(tuple(accepted.values()))
        if key == "enhancement":
            params["product"] = "AS"
            return
        inc = self.options.inclination
        if inc is None:
            missing.append(tr(*ANGLE))
        elif abs(inc) < LOW_INCLINATION:
            params["product"] = RTE
            if RTE not in self.filters:
                missing.append(tr(*UNAVAILABLE))
        else:
            params["product"] = RTP if RTP in self.filters else "RTP"
        if inc is not None:
            params["inclination"] = inc

    def gravity_inputs(self, item, channels, params, missing, previous, accepted):
        key = item.key
        if key == "gravity_record" and not channels.get("tide"):
            params["tide_mode"] = "none"
        if key == "gravity_free_air" and self.options.source == "relative":
            # A relative reading cannot become absolute by skipping the meter adjustment.
            if not str(channels.get("value") or "").startswith("@"):
                source = self.provenance.get(channels.get("value"), {})
                if source.get("step", {}).get("operation") != "gravity_record":
                    channels.pop("value", None)
        if key == "gravity_complete":
            if self.options.dem:
                params["dem"] = self.options.dem
            else:
                missing.append(tr(*DEM))
        if key in ("level", "grid"):
            last = next((accepted[k] for k in ("level", "gravity_complete", "gravity_bouguer", "gravity_free_air")
                         if k in accepted), None)
            if last:
                channels["value"] = output(last)
            elif self.options.source == "relative":
                channels.pop("value", None)
        if key == "level":
            channels["control"] = self.control(channels.get("control"))
        if key == "microlevel":
            self.micro_inputs(channels, params, accepted.values())
            if not self.options.moving or not self.detected.line:
                missing.append(tr(*MOVING))
        if key in ("regional", "residual"):
            regional = accepted.get("regional", {}).get("parameters", {})
            source = regional.get("grid_step") if key == "residual" else None
            params["grid_step"] = source or latest_grid(tuple(accepted.values()))
            params["product"] = REGIONAL if key == "regional" else RESIDUAL
            if params["product"] not in self.filters:
                missing.append(tr(*UNAVAILABLE))
            if key == "residual" and regional.get("algorithm_id") == REGIONAL:
                params["wavelength"] = regional.get("filter_parameters", {}).get("WAVELENGTH")

    def micro_inputs(self, channels, params, previous):
        params["grid_step"] = latest_grid(previous, ("grid",))
        source = next((s for s in previous if s["id"] == params["grid_step"]), None)
        channels["value"] = source["channels"].get("value") if source else None

    def radiometry_inputs(self, item, channels, params, missing, previous, accepted):
        op = item.operation
        if op in RADIOMETRY_STEPS and op not in ("rad_qc", "rad_ratios"):
            # Preserve the most recent compatible count-rate stages when an intermediate step is omitted.
            raw = step_channel_defaults(self.rows, self.detected, self.metadata, [], "rad_qc")
            upstream = {stage.operation for stage in RAD_RAW[:RAD_ORDER[op]]}
            roles = ("k", "u", "th", "total", "cosmic", "upward", "live", "radon")
            for role in roles:
                if role not in INPUTS[op] or channels.get(role):
                    continue
                channels[role] = next((
                    output(prior, role) for prior in reversed(previous)
                    if prior["operation"] in upstream
                    and role in survey_job_outputs(prior)
                ), raw.get(role))
            if op == "rad_radon" and not channels.get("radon") and channels.get("upward"):
                params["mode"] = "upward"
            if op == "rad_live" and not channels.get("live") and channels.get("total"):
                params["mode"] = "dead"
            if op == "rad_height":
                mode, clearance = radiometry.height_defaults(self.rows, channels)
                params["mode"], channels["clearance"] = mode, clearance
        concentrations = radiometry.concentration_channels(self.rows, previous)
        if item.component:
            role = item.component
            channels["value"] = (output(accepted.get(f"level_{role}")) if op == "grid" else None) or concentrations[role]
            if op == "level":
                channels["control"] = next(iter(self.masks), None)
        if item.key == "ternary":
            params["ternary_stretch"] = "percentile"
            for field, role in radiometry.TERNARY_FIELDS.items():
                channels[field] = output(accepted.get(f"level_{role}")) or concentrations[role]
                if not channels[field]:
                    missing.append(tr(*radiometry.RATIO_ROLES[role]))
            channels["value"] = channels["ternary_k"]


def output(step, role="value"):
    return f"@{step['id']}.{role}" if step else None


def latest_grid(previous, operations=("grid", "microlevel", "filter")):
    return next((s["id"] for s in reversed(previous) if s["operation"] in operations
                 and not s.get("parameters", {}).get("ternary_stretch")), None)
