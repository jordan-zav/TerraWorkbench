"""Headless JSON CLI. Exit: 0 success, 2 input, 3 dependency, 4 I/O,
5 execution failure, 130 cancellation. Diagnostics go to stderr.

Run/validate accept a core workflow (steps), a versioned survey job (--workspace),
or registered operation parameters (--operation). Grid evaluates explicit query
axes in metres; no domain, cell size or CRS is inferred.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from importlib.util import find_spec
import json
from pathlib import Path
import sys
from typing import Any

from . import __version__, api

_TOPICS = "Magnetics | Gravity | Radiometrics | 3D Inversion"
_COMMAND_HELP = {
    "info": "Version, API surface, operation catalogue or operation details (JSON)",
    "graph": "Inspect operation ports, workflow recipes and runs, or compile a graph",
    "report": "Export a saved workflow as standalone HTML",
    "sweep": "Execute a workflow for several values of a step parameter",
    "lineage": "Inspect workspace database and channel lineage",
    "ramps": "List built-in color ramp names (JSON)",
    "render": "Export a magnetogram, stacked profiles or a map to PNG, SVG or PDF",
    "import": "Import CSV / Geosoft XYZ into a survey workspace",
    "run": "Execute a workflow, survey job or core operation",
    "validate": "Validate a workflow, survey job or operation recipe",
    "survey-advice": "Measure survey QC from a JSON recipe and local inputs",
    "grid": "Minimum curvature or bidirectional gridding on explicit axes (m)",
    "invert": "3D SimPEG inversion (gravity | susceptibility | mvi)",
}


def _print_banner():
    engines = (
        ("NumPy/SciPy", ("numpy", "scipy")),
        ("PyArrow", ("pyarrow",)),
        ("Harmonica", ("harmonica",)),
        ("SimPEG", ("simpeg",)),
        ("MIRAGE", ("mirage",)),
    )
    statuses = []
    for label, modules in engines:
        available = all(find_spec(module) is not None for module in modules)
        status = "ok" if available else "-"
        statuses.append(f"{label} [{status}]")

    print(f"TerraWorkbench {__version__} -- {_TOPICS}")
    print("Headless geophysical processing & workspaces (Python: import terraworkbench_core)")
    print("\nEngines:  " + "  ".join(statuses))
    print("\nCommands:")
    width = max(map(len, _COMMAND_HELP))
    for name, help_text in _COMMAND_HELP.items():
        print(f"  terraworkbench {name:{width}}   {help_text}")
    print("\nQuickstart:  from terraworkbench_core import api")
    print("Docs:        https://github.com/jordan-zav/TerraWorkbench")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _parser():
    parser = _Parser(description=f"{_TOPICS}\n\n{__doc__}",
                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-V", "--version", action="version",
                        version=f"terraworkbench {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    info = commands.add_parser("info", help=_COMMAND_HELP["info"])
    info.add_argument("--operation", metavar="OP_ID", help="Show operation metadata and ports")
    graph = commands.add_parser("graph", help=_COMMAND_HELP["graph"])
    actions = graph.add_subparsers(dest="action", required=True)
    ports = actions.add_parser("ports", help="Describe operation inputs and known outputs")
    ports.add_argument("operation_id")
    inspect_recipe = actions.add_parser("inspect-recipe", help="Convert recipe JSON to a graph")
    inspect_recipe.add_argument("recipe_json")
    inspect_recipe.add_argument("--svg", type=Path, help="Also write the recipe diagram to a new SVG file")
    inspect_recipe.add_argument("--language", choices=("es", "en", "pt"), default="es",
                                help="Diagram language (default: es)")
    compile_graph = actions.add_parser("compile", help="Compile graph JSON into a workflow recipe")
    compile_graph.add_argument("graph_json")
    compile_graph.add_argument("--output", help="Write the recipe to a new JSON file")
    inspect_run = actions.add_parser("inspect-run", help="Summarize a saved workflow run")
    inspect_run.add_argument("workflow_folder")
    report = commands.add_parser("report", help=_COMMAND_HELP["report"])
    report.add_argument("workflow_folder")
    report.add_argument("--output", required=True, help="New HTML file")
    report.add_argument("--title", default=argparse.SUPPRESS)
    report.add_argument("--no-figures", dest="embed_figures", action="store_false")
    sweep = commands.add_parser("sweep", help=_COMMAND_HELP["sweep"])
    sweep.add_argument("recipe_json", help="Workflow recipe JSON file")
    sweep.add_argument("--step", required=True)
    sweep.add_argument("--parameter", required=True)
    sweep.add_argument("--values", required=True, help="JSON list or path to a JSON list")
    sweep.add_argument("--output", required=True, help="Existing output directory")
    sweep.add_argument("--input", help="Optional NPZ for $array references")
    lineage = commands.add_parser("lineage", help=_COMMAND_HELP["lineage"])
    lineage.add_argument("--workspace", required=True)
    lineage.add_argument("--database", required=True)
    lineage.add_argument("--channel", help="Keep lineage paths through this channel")
    lineage.add_argument("--svg", type=Path, metavar="PATH", help="Also write an SVG lineage diagram")
    lineage.add_argument("--language", choices=("es", "en", "pt"), default="es",
                         help="SVG caption language (default: es)")
    commands.add_parser("ramps", help=_COMMAND_HELP["ramps"])
    render = commands.add_parser("render", help=_COMMAND_HELP["render"])
    render_actions = render.add_subparsers(dest="action", required=True)
    magnetogram = render_actions.add_parser("magnetogram", help="Plot a magnetic grid")
    magnetogram.add_argument("--contours", action="store_true")
    profiles = render_actions.add_parser("profiles", help="Plot profiles on shared axes")
    profiles.add_argument("--xlabel", default="Distance (m)")
    profiles.add_argument("--ylabel", default="Amplitude")
    map_plot = render_actions.add_parser("map", help="Plot a geophysical grid")
    for action in (magnetogram, profiles, map_plot):
        action.add_argument("input_file", help="Grid or profile data in JSON or NPZ")
        action.add_argument("--output", required=True, help="New .png, .svg or .pdf file")
        action.add_argument("--title")
        action.add_argument("--dpi", type=int, default=300)
    profiles.set_defaults(title="Stacked Profiles")
    for action in (magnetogram, map_plot):
        action.add_argument("--hillshade", action="store_true", help="Enable directional shading")
        action.add_argument("--azimuth", type=float, default=315.0,
                            help="Hillshade compass azimuth in degrees (default: 315)")
        action.add_argument("--altitude", type=float, default=45.0,
                            help="Hillshade light altitude in degrees (default: 45)")
        action.add_argument("--ramp")
        action.add_argument("--preset", help="Geophysical product display defaults (e.g. rmi, tilt_deg, thdr)")
        action.add_argument("--symmetric-zero", action=argparse.BooleanOptionalAction,
                            help="Use colour limits symmetric around zero")
        action.add_argument("--vmin", type=float, default=argparse.SUPPRESS)
        action.add_argument("--vmax", type=float, default=argparse.SUPPRESS)
        limits = action.add_mutually_exclusive_group()
        limits.add_argument("--percentiles", type=float, nargs=2, default=argparse.SUPPRESS)
        limits.add_argument("--full-range", dest="percentiles", action="store_const",
                            const=None, default=argparse.SUPPRESS)
        action.add_argument("--georamp-recipe", type=Path, help="GeoRamp v1 recipe JSON")
        action.add_argument(
            "--stretch", choices=("equal_area", "linear"),
            help="Colour distribution without a recipe (magnetogram: equal_area; map: linear)",
        )
        action.add_argument("--units")
        action.add_argument("--crs", help="CRS label for the input grid coordinates")
        action.add_argument("--subtitle", help="Subtitle for the map sheet")
        action.add_argument("--source", help="Data credit in the technical block")
        action.add_argument("--language", choices=("en", "es", "pt"), default="en",
                            help="Language of generated sheet labels")
        action.add_argument("--page-orientation", choices=("auto", "landscape", "portrait"),
                            default="auto", help="Sheet orientation")
        action.add_argument("--survey-date", help="Survey date in YYYY-MM-DD for IGRF")
        action.add_argument("--declination-deg", type=float, help="Manual declination, positive east")
        action.add_argument("--annual-change-deg", type=float, help="Signed annual change in degrees/year")
        action.add_argument("--no-frame", action="store_true", help="Use simple plot axes")
    importer = commands.add_parser("import", help=_COMMAND_HELP["import"])
    importer.add_argument("input")
    importer.add_argument("--workspace", required=True)
    importer.add_argument("--options", required=True, help="TextImportOptions JSON")
    for name in ("run", "validate"):
        command = commands.add_parser(name, help=_COMMAND_HELP[name])
        command.add_argument("recipe")
        command.add_argument("--workspace", help="Survey workspace for a pinned survey-job recipe; level method=variable requires the height channel")
        command.add_argument("--operation")
        command.add_argument("--output")
        command.add_argument("--input", help="Optional NPZ for $array references")
    advice = commands.add_parser("survey-advice", help=_COMMAND_HELP["survey-advice"])
    advice.add_argument("kind", choices=("spacing", "microlevel", "tilt", "datum", "directions", "grid-lines", "grid-compare", "grid-review"))
    advice.add_argument("recipe", help="JSON settings and inputs for survey or grid checks")
    advice.add_argument("--input", metavar="NPZ", help="Input arrays referenced by the JSON recipe")
    grid = commands.add_parser("grid", help=_COMMAND_HELP["grid"])
    grid.add_argument("recipe", help="coordinates, values, x_axis, y_axis, options; add line_ids for bidirectional cubic (or cell_size for minimum curvature)")
    invert = commands.add_parser("invert", help=_COMMAND_HELP["invert"])
    invert.add_argument("--kind", required=True, choices=("gravity", "susceptibility", "mvi"))
    invert.add_argument("--input", required=True)
    invert.add_argument("--recipe", required=True)
    invert.add_argument("--output", required=True)
    invert.add_argument("--mesh-ubc")
    return parser


class _ArrayReferences(dict):
    """Preserve symbolic NPZ references for graph commands."""

    def __contains__(self, name):
        return isinstance(name, str)

    def __missing__(self, name):
        return {"$array": name}


def _read(path, input_npz=None, *, preserve_array_refs=False):
    # Share duplicate-key, nonfinite and size rejection with installed jobs.
    from .operation_jobs import parse_job_parameters, _read_arrays
    if preserve_array_refs:
        arrays = _ArrayReferences()
    else:
        arrays, _ = _read_arrays(input_npz, None)
    return parse_job_parameters(Path(path).read_text(encoding="utf-8-sig"), arrays)[1]


def _execute_graph(args):
    if args.action == "ports":
        return api.operation_signature_ports(args.operation_id)
    if args.action == "inspect-recipe":
        plan = _read(args.recipe_json, preserve_array_refs=True)
        graph = api.recipe_to_workflow_graph(plan)
        if args.svg:
            svg = api.recipe_to_workflow_svg(plan, language=args.language)
            with args.svg.open("x", encoding="utf-8", newline="\n") as output:
                output.write(svg)
        return graph
    if args.action == "inspect-run":
        return api.inspect_workflow_run(args.workflow_folder)

    graph = _read(args.graph_json, preserve_array_refs=True)
    nodes, edges = graph["nodes"], graph["edges"]
    for name, items in (("nodes", nodes), ("edges", edges)):
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError(f"Graph {name} must be a list of objects")
    plan = api.workflow_graph_to_recipe(nodes, edges)
    if args.output is not None:
        formatted = json.dumps(plan, ensure_ascii=True, allow_nan=False, indent=2) + "\n"
        with Path(args.output).open("x", encoding="utf-8", newline="\n") as output:
            output.write(formatted)
    return plan


def _execute_render(args):
    source = Path(args.input_file)
    suffix = source.suffix.lower()
    if suffix == ".json":
        data = _read(source)
    elif suffix == ".npz":
        from zipfile import BadZipFile

        from .operation_jobs import _read_arrays

        try:
            data, _ = _read_arrays(source, None)
        except BadZipFile as error:
            raise ValueError(f"Invalid NPZ archive: {error}") from error
    else:
        raise ValueError("Render input must be a .json or .npz file")

    if args.action == "profiles":
        return api.render_stacked_profiles(
            data["distance"], data["series"], args.output,
            title=args.title, xlabel=args.xlabel, ylabel=args.ylabel, dpi=args.dpi,
        )
    grid = (data["values"], data["x_axis"], data["y_axis"], args.output)
    options = dict(title=args.title, units=args.units, ramp=args.ramp,
                   georamp_recipe=args.georamp_recipe, stretch=args.stretch, dpi=args.dpi, crs=args.crs,
                   subtitle=args.subtitle, source=args.source or (source.name if args.preset == "auto" else None),
                   product_name=source.name if args.preset == "auto" else None,
                   map_frame=not args.no_frame, language=args.language,
                   page_orientation=args.page_orientation, survey_date=args.survey_date,
                   declination_deg=args.declination_deg, annual_change_deg=args.annual_change_deg,
                   hillshade=args.hillshade, azimuth_deg=args.azimuth, altitude_deg=args.altitude)
    options.update(preset=args.preset, symmetric_zero=args.symmetric_zero)
    options.update({key: vars(args)[key] for key in ("vmin", "vmax", "percentiles") if key in vars(args)})
    if args.action == "magnetogram":
        return api.render_magnetogram(*grid, contours=args.contours, **options)
    return api.render_map(*grid, **options)


def _sweep_values(value):
    if value.lstrip().startswith("["):
        return json.loads(value)
    path = Path(value)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8-sig"))
    return json.loads(value)


def _execute(args):
    if args.command == "info":
        if args.operation is not None:
            return {"operation": api.operation_signature_ports(args.operation),
                    "info": api.operation_info(args.operation)}
        return {"distribution": "terraworkbench", "version": __version__,
                "api": api.__all__, "operations": api.list_operations()}
    if args.command == "graph":
        return _execute_graph(args)
    if args.command == "report":
        options = {"title": args.title} if hasattr(args, "title") else {}
        return api.export_workflow_report(
            args.workflow_folder, args.output, embed_figures=args.embed_figures, **options,
        )
    if args.command == "sweep":
        return api.run_workflow_sweep(
            Path(args.recipe_json).read_text(encoding="utf-8-sig"), args.output,
            step_id=args.step, parameter=args.parameter, values=_sweep_values(args.values),
            input_npz=args.input,
        )
    if args.command == "ramps":
        return {"ramps": api.list_color_ramps()}
    if args.command == "render":
        return _execute_render(args)
    if args.command == "lineage":
        if (Path(args.workspace).expanduser().resolve() / ".survey-delete").exists():
            raise ValueError("Workspace has a pending deletion recovery")
        store = api.SurveyStore(args.workspace)
        try:
            graph = api.build_workspace_lineage_graph(store, args.database, channel_filter=args.channel)
        except StopIteration as error:
            raise ValueError(f"Unknown workspace database: {args.database}") from error
        if args.svg is not None:
            args.svg.write_text(api.lineage_graph_to_svg(graph, language=args.language), encoding="utf-8")
        return graph
    if args.command == "import":
        options = _read(args.options)
        options["columns"] = [api.ColumnSpec(**item) for item in options.get("columns", [])]
        store = api.SurveyStore(args.workspace, create=True)
        database = store.import_file(args.input, text_options=api.TextImportOptions(**options))
        return {"workspace": str(store.root), "database_id": database}
    if args.command == "invert":
        from .inversion import main as inversion_main
        argv = ["--kind", args.kind, "--input", args.input,
                "--recipe", args.recipe, "--output", args.output]
        if args.mesh_ubc:
            argv += ["--mesh-ubc", args.mesh_ubc]
        inversion_main(argv)
        return {"output": str(Path(args.output).resolve()),
                "manifest": _read(Path(args.output) / "run.json")}
    plan = _read(args.recipe, getattr(args, "input", None))
    if args.command == "survey-advice":
        from .survey_advice_cli import run_advice

        return run_advice(args.kind, plan)
    if args.command == "grid":
        options = plan.get("options", {})
        if "line_ids" in plan:
            solver = api.BidirectionalGridder(
                plan["coordinates"], plan["values"], plan["line_ids"],
                **{"cross_method": "cubic", **options},
            )
        else:
            solver = api.MinimumCurvatureGridder(
                plan["coordinates"], plan["values"], plan["cell_size"], **options,
            )
        return {"values": solver.grid(plan["x_axis"], plan["y_axis"])}
    if args.operation:
        # Validate the exact registered signature without executing a solver.
        import importlib
        import inspect
        info = api.operation_info(args.operation)
        function = getattr(importlib.import_module(info["module"]), info["function"])
        from .operation_jobs import _read_arrays, parse_job_parameters
        arrays, _ = _read_arrays(args.input, None)
        _, parameters = parse_job_parameters(Path(args.recipe).read_text(encoding="utf-8"), arrays)
        inspect.signature(function).bind(**parameters)
        if args.command == "validate":
            return {"valid": True, "kind": "operation"}
        if not args.output:
            raise ValueError("run --operation requires --output")
        return api.run_core_job(args.operation, Path(args.recipe).read_text(encoding="utf-8"),
                                args.output, input_npz=args.input)
    if plan.get("schema") == "terraworkbench-survey-job":
        api.validate_survey_job(plan)
        if args.command == "validate":
            return {"valid": True, "kind": "survey-job"}
        if not args.workspace:
            raise ValueError("Survey jobs require --workspace")
        record, path = api.run_survey_job(api.SurveyStore(args.workspace), plan)
        return {"record": record, "path": str(path)}
    api.validate_core_workflow(plan)
    if args.command == "validate":
        return {"valid": True, "kind": "workflow"}
    if not args.output:
        raise ValueError("Workflow run requires --output")
    return api.run_core_workflow(Path(args.recipe).read_text(encoding="utf-8"),
                                 args.output, input_npz=args.input)


def _jsonable(value: Any) -> Any:
    """Encode arrays and absent/nonfinite cells as standard JSON (null)."""
    import math
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(v) for v in value]
    if hasattr(value, "tolist"):
        return _jsonable(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Path):
        return str(value)
    return value


def main(argv: list[str] | None = None) -> int:
    """Return a process exit code and emit JSON for subcommand requests."""
    if argv is None:
        argv = sys.argv[1:]
    try:
        if not argv:
            _print_banner()
            return 0
        args = _parser().parse_args(argv)
        with redirect_stdout(sys.stderr):
            result = _execute(args)
        print(json.dumps(_jsonable(result), ensure_ascii=False, allow_nan=False))
        return 0
    except (KeyboardInterrupt, InterruptedError) as error:
        return _error(130, error)
    except ImportError as error:
        return _error(3, error)
    except (ValueError, TypeError, KeyError, IndexError) as error:
        return _error(2, error)
    except OSError as error:
        return _error(4, error)
    except Exception as error:
        return _error(5, error)


def _error(code, error):
    print(json.dumps({"error": type(error).__name__, "message": str(error),
                      "exit_code": code}), file=sys.stderr)
    return code
