"""Headless JSON CLI. Exit: 0 success, 2 input, 3 dependency, 4 I/O,
5 execution failure, 130 cancellation. Diagnostics go to stderr.

Run/validate accept a core workflow (steps), a versioned survey job (--workspace),
or registered operation parameters (--operation). Grid evaluates explicit query
axes in metres; no domain, cell size or CRS is inferred.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from typing import Any

from . import __version__, api


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _parser():
    parser = _Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info")
    importer = commands.add_parser("import", help="Import text into a workspace")
    importer.add_argument("input")
    importer.add_argument("--workspace", required=True)
    importer.add_argument("--options", required=True, help="TextImportOptions JSON")
    for name in ("run", "validate"):
        command = commands.add_parser(name)
        command.add_argument("recipe")
        command.add_argument("--workspace")
        command.add_argument("--operation")
        command.add_argument("--output")
        command.add_argument("--input", help="Optional NPZ for $array references")
    grid = commands.add_parser("grid", help="Evaluate existing core gridder")
    grid.add_argument("recipe", help="coordinates, values, x_axis, y_axis, cell_size, options")
    invert = commands.add_parser("invert", help="Potential-field inversion")
    invert.add_argument("--kind", required=True, choices=("gravity", "susceptibility", "mvi"))
    invert.add_argument("--input", required=True)
    invert.add_argument("--recipe", required=True)
    invert.add_argument("--output", required=True)
    invert.add_argument("--mesh-ubc")
    return parser


def _read(path, input_npz=None):
    # Share duplicate-key, nonfinite and size rejection with installed jobs.
    from .operation_jobs import parse_job_parameters, _read_arrays
    arrays, _ = _read_arrays(input_npz, None)
    return parse_job_parameters(Path(path).read_text(encoding="utf-8"), arrays)[1]


def _execute(args):
    if args.command == "info":
        return {"distribution": "terraworkbench", "version": __version__,
                "api": api.__all__, "operations": api.list_operations()}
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
    if args.command == "grid":
        return {"values": api.MinimumCurvatureGridder(
            plan["coordinates"], plan["values"], plan["cell_size"],
            **plan.get("options", {})).grid(plan["x_axis"], plan["y_axis"])}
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
    """Return a process exit code; stdout contains one JSON document per request."""
    try:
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
