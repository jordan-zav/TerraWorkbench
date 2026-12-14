"""Export saved workflows and run parameter sweeps without a GUI."""
from __future__ import annotations

from base64 import b64encode
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from uuid import uuid4

from .operation_jobs import _cancel, _read_arrays, parse_job_parameters
from .operation_workflows import run_core_workflow, validate_core_workflow
from .workflow_graph import _child, inspect_workflow_run, recipe_to_workflow_graph


_MAX_PNG_BYTES = 8 * 1024**2
_COLORS = {
    "completed": ("#e8f6ed", "#24663d"),
    "failed": ("#fce9e9", "#9e3335"),
    "partial": ("#fff2d9", "#825311"),
    "missing": ("#eef1f5", "#49566a"),
    "input": ("#e8f0fc", "#295582"),
}
_STYLE = """
:root { color-scheme: light; --ink: #0f172a; --muted: #475569; --line: #e2e8f0;
        --surface: #ffffff; --teal: #0f766e; --blue: #1d4ed8; }
* { box-sizing: border-box; }
body { background: #f8fafc; color: var(--ink); font: 15px/1.55 system-ui, sans-serif;
       margin: 0 auto; padding: clamp(1rem, 4vw, 3rem); max-width: 89rem; }
h1, h2 { line-height: 1.15; letter-spacing: -.025em; }
h1 { font-size: clamp(2rem, 4vw, 3.1rem); margin: 0 0 .5rem; }
h2 { font-size: 1.35rem; margin: 0 0 1rem; }
header { border-top: 3px solid var(--teal); padding-top: 1.4rem; }
header p { color: var(--muted); margin-top: 0; }
section, .summary { margin: 1.25rem 0; padding: clamp(.75rem, 2vw, 1.5rem);
    background: var(--surface); border: 1px solid var(--line); border-radius: .65rem; }
.summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr));
           gap: 1rem; align-items: start; }
.summary .archive { grid-column: 1 / -1; border-top: 1px solid var(--line); padding-top: .8rem; }
dt { color: var(--muted); font-size: .78rem; font-weight: 700; }
dd { margin: .2rem 0 0; font-variant-numeric: tabular-nums; }
.badge { display: inline-block; border: 1px solid; border-radius: 1rem;
         padding: .05rem .6rem; font-size: .8rem; font-weight: 700; }
.scroll { overflow: auto; }
table { width: 100%; border-collapse: collapse; min-width: 42rem; font-size: .875rem; }
th, td { border-bottom: 1px solid var(--line); padding: .75rem; vertical-align: top;
         text-align: left; overflow-wrap: anywhere; }
thead { background: #f1f5f9; color: var(--muted); }
tbody th { width: 24%; }
tbody th small { display: block; color: var(--muted); font-weight: 400; }
tr[id] { scroll-margin-top: 1.25rem; transition: all 180ms ease; }
tr:target, tr.is-highlighted { background: #e6f5f2; outline: 2px solid var(--teal);
                               outline-offset: -2px; }
details + details { margin-top: .35rem; }
summary { cursor: pointer; color: var(--teal); font-weight: 650; }
pre { white-space: pre-wrap; margin: .5rem 0; padding: .6rem;
      background: #f8fafc; overflow-wrap: anywhere; font-size: .8rem; }
.digest { display: flex; gap: .55rem; align-items: start; flex-wrap: wrap; }
.digest code { overflow-wrap: anywhere; }
td .digest { max-width: 16rem; }
button { font: inherit; cursor: pointer; }
.copy { background: var(--surface); border: 1px solid #cbd5e1; color: var(--blue);
        border-radius: .35rem; padding: .1rem .45rem; font-size: .74rem; }
.copy:hover, .copy:focus-visible { background: #eff6ff; border-color: var(--blue); }
svg { display: block; height: auto; }
.port { paint-order: stroke; stroke: white; stroke-width: 4px; stroke-linejoin: round; }
.step-node rect { transition: all 180ms ease; }
.step-node:hover rect, .step-node:focus-visible rect, .step-node.is-active rect {
    fill: #eff6ff; stroke: var(--blue); stroke-width: 2.5; }
figure { margin: 0 0 1rem; break-inside: avoid; }
figcaption { margin-bottom: .35rem; font-weight: 650; }
.preview { display: block; width: fit-content; max-width: 100%; padding: 0;
           border: 1px solid var(--line); border-radius: .4rem; background: white;
           text-align: left; color: var(--blue); }
.preview img { display: block; width: min(100%, 27rem); height: auto; }
.preview[aria-expanded="true"] img { width: auto; max-width: 100%; }
.preview .preview-label { display: block; padding: .4rem .7rem; font-size: .8rem; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition: none !important; }
}
@media print {
  body { margin: 0; padding: 0; color: black; background: white; font-size: 10pt; }
  section, .summary { padding: .55rem; border-radius: 0; }
  h2 { break-after: avoid; }
  .scroll { overflow: visible; }
  svg { max-width: 100%; }
  table { min-width: 0; table-layout: fixed; font-size: 8pt; }
  tr, pre { break-inside: avoid; }
  .copy, .preview-label { display: none !important; }
  .preview img { width: auto; max-width: 100%; }
}
"""
_SCRIPT = """
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
let highlightedStep, activeNode;
document.querySelectorAll('.step-node').forEach(node => {
  node.addEventListener('click', event => {
    const row = document.getElementById(node.dataset.step);
    if (!row) return;
    event.preventDefault();
    highlightedStep?.classList.remove('is-highlighted');
    activeNode?.classList.remove('is-active');
    highlightedStep = row;
    activeNode = node;
    row.classList.add('is-highlighted');
    node.classList.add('is-active');
    row.focus({preventScroll: true});
    if (reducedMotion.matches) row.scrollIntoView();
    else row.scrollIntoView({behavior: 'smooth'});
  });
});
document.querySelectorAll('.copy').forEach(button => {
  let reset;
  button.addEventListener('click', async () => {
    const code = button.previousElementSibling;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = 'Copied';
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
      if (document.execCommand('copy')) {
        selection.removeAllRanges();
        button.textContent = 'Copied';
      } else {
        button.textContent = 'Selected';
      }
    }
    clearTimeout(reset);
    reset = setTimeout(() => { button.textContent = 'Copy SHA-256'; }, 1800);
  });
});
document.querySelectorAll('.preview').forEach(button => {
  button.addEventListener('click', () => {
    const expanded = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', String(!expanded));
    button.querySelector('.preview-label').textContent =
      expanded ? 'Expand preview' : 'Collapse preview';
  });
});
"""


def _json(value, *, indent=2):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, indent=indent,
        separators=(",", ":") if indent is None else None,
    )


def _status_badge(status):
    fill, ink = _COLORS.get(status, _COLORS["missing"])
    return f'<span class="badge" style="background:{fill};color:{ink}">{escape(status)}</span>'


def _dag(recipe, steps, anchors):
    graph = recipe_to_workflow_graph(recipe)
    # Keep the graph's levels and ranks while allowing room for step IDs and ports.
    column, row, box_width, box_height, margin = 365, 100, 250, 64, 12
    positions = {
        node["id"]: (
            margin + int(node["x"] / 280) * column,
            margin + int(node["y"] / 140) * row,
        )
        for node in graph["nodes"]
    }
    width = max(x for x, _ in positions.values()) + box_width + margin
    height = max(y for _, y in positions.values()) + box_height + margin
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" role="group" aria-label="Workflow dependency diagram">',
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" '
        'refY="4" orient="auto"><path d="M0 0 L8 4 L0 8 Z" fill="#53647b"/>'
        '</marker></defs>',
    ]
    outgoing = Counter(edge["source"] for edge in graph["edges"])
    incoming = Counter(edge["target"] for edge in graph["edges"])
    used_out, used_in = Counter(), Counter()
    labels = []
    for edge in graph["edges"]:
        source, target = edge["source"], edge["target"]
        x1, y1 = positions[source]
        x2, y2 = positions[target]
        x1 += box_width
        used_out[source] += 1
        used_in[target] += 1
        y1 += box_height * used_out[source] / (outgoing[source] + 1)
        y2 += box_height * used_in[target] / (incoming[target] + 1)
        mid = (x1 + x2) / 2
        output_port = ".".join(map(str, edge["output_path"])) or "array"
        input_port = ".".join(map(str, edge["param_path"]))
        label = escape(f"{output_port} → {input_port}")
        pieces.append(
            f'<path d="M{x1} {y1:.2f} C{mid} {y1:.2f} {mid} {y2:.2f} {x2} {y2:.2f}" '
            f'fill="none" stroke="#53647b" marker-end="url(#arrow)"><title>'
            f'{label}</title></path>'
        )
        labels.append(
            f'<text class="port" x="{mid}" y="{(y1 + y2) / 2 - 4:.2f}" text-anchor="middle" '
            f'font-size="11">{label}</text>'
        )
    pieces.extend(labels)
    for node in graph["nodes"]:
        node_id = node["id"]
        x, y = positions[node_id]
        if node["kind"] == "step":
            status = steps.get(node_id, {}).get("status", "missing")
            name, detail = node_id, node["operation"]
        else:
            status = "input"
            name, detail = node["array_name"], "External NPZ array"
        fill, ink = _COLORS.get(status, _COLORS["missing"])
        short_name = name if len(name) <= 33 else name[:32] + "…"
        anchor = anchors.get(node_id) if node["kind"] == "step" else None
        if anchor:
            pieces.append(f'<a class="step-node" href="#{anchor}" data-step="{anchor}">')
        pieces.append(
            f'<g><title>{escape(name)}: {escape(detail)} ({escape(status)})</title>'
            f'<rect x="{x}" y="{y}" width="{box_width}" height="{box_height}" rx="10" '
            f'fill="{fill}" stroke="{ink}"/>'
            f'<text x="{x+12}" y="{y+30}" fill="{ink}" font-family="monospace" '
            f'font-size="12" font-weight="bold">{escape(short_name)}</text>'
            f'<text x="{x+12}" y="{y+53}" fill="{ink}" font-size="12">'
            f'{escape(detail)} · {escape(status)}</text></g>'
        )
        if anchor:
            pieces.append("</a>")
    return "".join(pieces) + "</svg>"


def _read_summary(root, status):
    path = _child(root, "workflow.json")
    if path.is_file():
        try:
            return json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            if status != "partial":
                raise
    return {}


def _step_metadata(root, folder, step):
    digest = step["manifest_sha256"]
    if digest is None:
        return {}, []
    manifest = _child(_child(root, folder).resolve(), "manifest.json")
    raw = manifest.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Step {step['id']!r} manifest checksum mismatch")
    try:
        record = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}, ["Step manifest is incomplete."]

    warnings = record.get("warnings") or step["provenance"].get("warnings") or []
    for key, value in record.get("result", {}).get("entries", []):
        if key.get("value") == "warnings":
            warnings = (
                [item["value"] for item in value.get("items", []) if item["kind"] == "scalar"]
                if value["kind"] in {"list", "tuple"}
                else value.get("value", warnings)
            )
            break
    return record.get("parameters", {}), warnings


def _preview(root, step):
    value = step["scalars"].get("path")
    if not isinstance(value, str):
        return ""
    path = root / value
    try:
        if path.suffix.lower() != ".png" or not path.is_file():
            return ""
        if path.stat().st_size > _MAX_PNG_BYTES:
            return ""
        with path.open("rb") as image:
            data = image.read(_MAX_PNG_BYTES + 1)
    except (OSError, ValueError):
        return ""
    if len(data) > _MAX_PNG_BYTES or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    encoded = b64encode(data).decode("ascii")
    step_id = escape(step["id"])
    return (
        f'<figure><figcaption>{step_id}</figcaption>'
        '<button class="preview" type="button" aria-expanded="false">'
        f'<img alt="PNG output from {step_id}" src="data:image/png;base64,{encoded}">'
        '<span class="preview-label">Expand preview</span></button></figure>'
    )


def _digest(value):
    if not value:
        return "—"
    return (
        f'<span class="digest"><code>{escape(value)}</code>'
        '<button type="button" class="copy" aria-live="polite">Copy SHA-256</button></span>'
    )


def export_workflow_report(
    workflow_folder: str | Path,
    output_html: str | Path,
    *,
    title: str = "TerraWorkbench Workflow Report",
    embed_figures: bool = True,
) -> dict:
    """Write a standalone HTML report for a completed or partial workflow."""
    root, out = Path(workflow_folder).resolve(), Path(output_html)
    if out.exists() or out.is_symlink():
        raise ValueError(f"Report output already exists: {out}")
    if not out.parent.is_dir():
        raise OSError(f"Report output directory does not exist: {out.parent}")
    inspection = inspect_workflow_run(root)
    status, steps = inspection["status"], inspection["steps"]
    if status == "missing":
        raise ValueError(f"No saved workflow at {root}")
    summary = _read_summary(root, status)
    recipe = summary.get("recipe")
    anchors = {step_id: f"step-{index}" for index, step_id in enumerate(steps, 1)}
    diagram = _dag(recipe, steps, anchors) if recipe is not None else "<p>Recipe unavailable.</p>"
    folders = {record["id"]: record.get("folder", record["id"])
               for record in summary.get("steps", [])}
    rows, figures = [], []
    for step_id, step in steps.items():
        parameters, warnings = _step_metadata(root, folders.get(step_id, step_id), step)
        metadata = "".join(
            f"<details><summary>{label}</summary><pre>{escape(_json(value))}</pre></details>"
            for label, value in (
                ("Parameters", parameters), ("Array summaries", step["arrays"]),
                ("Scalar results", step["scalars"]), ("Warnings", warnings),
            )
            if value or label in {"Parameters", "Array summaries"}
        )
        rows.append(
            f'<tr id="{anchors[step_id]}" tabindex="-1"><th scope="row">{escape(step_id)}'
            f'<small>{escape(step["operation"] or "—")}</small></th>'
            f'<td>{_status_badge(step["status"])}</td>'
            f'<td>{_digest(step["manifest_sha256"])}</td><td>{metadata}</td></tr>'
        )
        if embed_figures and (figure := _preview(root, step)):
            figures.append(figure)

    title = escape(title)
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    input_hash = _digest(inspection["input_archive_sha256"])
    previews = "<section><h2>Figures</h2>" + "".join(figures) + "</section>" if figures else ""
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{_STYLE}</style></head>
<body><main><header><h1>{title}</h1>
<p>Generated <time datetime="{generated}">{generated}</time> (UTC)</p></header>
<dl class="summary"><div><dt>Status</dt><dd>{_status_badge(status)}</dd></div>
<div><dt>Steps</dt><dd>{len(steps):,}</dd></div>
<div><dt>Cumulative array size</dt><dd>{inspection["cumulative_result_array_bytes"]:,} bytes</dd></div>
<div><dt>Embedded figures</dt><dd>{len(figures):,}</dd></div>
<div class="archive"><dt>Input archive SHA-256</dt><dd>{input_hash}</dd></div></dl>
<section><h2>Workflow dependencies</h2><div class="scroll">{diagram}</div></section>
<section><h2>Steps</h2><div class="scroll"><table><thead><tr>
<th scope="col">Step</th><th scope="col">Status</th><th scope="col">Manifest SHA-256</th>
<th scope="col">Details</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>
{previews}</main><script>{_SCRIPT}</script></body></html>
"""
    data = html.encode("utf-8")
    try:
        with out.open("xb") as handle:
            handle.write(data)
    except FileExistsError as error:
        raise ValueError(f"Report output already exists: {out}") from error
    return {
        "path": str(out), "status": status, "steps": len(steps),
        "embedded_figures": len(figures), "sha256": sha256(data).hexdigest(),
    }


def run_workflow_sweep(
    recipe_json: str | dict,
    output_root: str | Path,
    *,
    step_id: str,
    parameter: str,
    values: list,
    input_npz: str | Path | None = None,
    cancel=None,
    progress=None,
) -> dict:
    """Run a workflow per value and include any unpublished partial runs."""
    if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= 32:
        raise ValueError("Sweep values must be a list or tuple of 1 to 32 items")
    if not isinstance(parameter, str) or not parameter:
        raise ValueError("Sweep parameter must be a non-empty string")
    values = json.loads(_json(values))
    text = _json(recipe_json, indent=None) if isinstance(recipe_json, dict) else recipe_json
    root = Path(output_root).resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing output folder")
    _cancel(cancel)
    arrays, _ = _read_arrays(input_npz, cancel)
    recipe, plan = parse_job_parameters(text, arrays)
    validate_core_workflow(plan)
    step = next((item for item in recipe["steps"] if item["id"] == step_id), None)
    if step is None:
        raise ValueError(f"Unknown sweep step: {step_id!r}")
    del arrays, plan

    sweep_dir = root / f"sweep_{uuid4().hex}"
    sweep_dir.mkdir()
    runs = []
    partials = set()
    for index, value in enumerate(values):
        step["parameters"][parameter] = value
        try:
            run = run_core_workflow(
                _json(recipe, indent=None), sweep_dir,
                input_npz=input_npz, cancel=cancel, progress=progress,
            )
            folder = Path(run["folder"])
        except RuntimeError:
            # Each invocation creates at most one new staging folder in this sweep.
            new_partials = set(sweep_dir.glob("workflow_*.partial")) - partials
            if len(new_partials) != 1:
                raise
            folder = new_partials.pop()
            partials.add(folder)
        inspection = inspect_workflow_run(folder)
        runs.append({
            "index": index, "value": value, "folder": str(folder),
            "status": inspection["status"], "steps": inspection["steps"],
        })
    manifest = sweep_dir / "sweep.json"
    result = {
        "folder": str(sweep_dir), "manifest": str(manifest), "step_id": step_id,
        "parameter": parameter, "count": len(runs), "runs": runs,
    }
    with manifest.open("x", encoding="utf-8") as handle:
        handle.write(_json(result) + "\n")
    return result
