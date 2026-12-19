"""Build the localized tutorial SVGs from recorded workspace lineage.

Run the corresponding tutorial capture or replay first. Use --workspace with
the resulting SurveyStore, optionally adding related raster --product paths
in workflow order. Use --check to verify existing SVGs without QGIS or data.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from terraworkbench_core import api  # noqa: E402
from terraworkbench_core.provenance import read_raster_history, sanitize  # noqa: E402

IMAGES = ROOT / "docs/guides/images"
REFERENCES = ROOT / "docs/guides/lineage"
TUTORIALS = ("kemess", "altiplano", "carson", "hydraulic")
LANGUAGES = ("es", "en", "pt")
LABELS = {
    "Kemess · Search III": ("Kemess · Search III",) * 3,
    "Altiplano · 0530-004": ("Altiplano · 0530-004",) * 3,
    "Carson Sink · CG-5": ("Carson Sink · CG-5",) * 3,
    "gravity record": ("Marea y deriva multibase", "Tide and multibase drift", "Maré e deriva multibase"),
    "gravity normal": ("Gravedad normal GRS80", "GRS80 normal gravity", "Gravidade normal GRS80"),
    "gravity free air": ("Anomalía de aire libre", "Free-air anomaly", "Anomalia de ar livre"),
    "gravity complete": ("Bouguer completa", "Complete Bouguer", "Bouguer completa"),
    "carson terrain": ("TC_Omega · MDE 400 m", "TC_Omega · 400 m DEM", "TC_Omega · MDE de 400 m"),
    "carson grid": ("Grilla CBA", "CBA grid", "Grade CBA"),
    "first vertical derivative": ("Primera derivada vertical (1VD)", "First vertical derivative (1VD)",
                                  "Primeira derivada vertical (1VD)"),
    "airy isostatic anomaly": ("Residual isostático Airy", "Airy isostatic residual", "Residual isostático Airy"),
    "carson airy regional": ("MDE regional de 1200 m", "1200 m regional DEM", "MDE regional de 1200 m"),
    "Hydraulic": ("Hydraulic",) * 3,
    "formula star diu": ("Diurna · estribor", "Diurnal · starboard", "Diurna · estibordo"),
    "formula port diu": ("Diurna · babor", "Diurnal · port", "Diurna · bombordo"),
    "formula ave diu": ("Promediar sensores", "Average sensors", "Média dos sensores"),
    "reviewed map controls": ("Aceptar controles", "Accept control lines", "Aceitar linhas de controle"),
    "grid survey points": ("Grillado de vuelos", "Grid flight lines", "Interpolar linhas de voo"),
    "tilt residual": ("Entrada: campo residual", "Input: residual field", "Entrada: campo residual"),
    "tilt rte": ("Entrada: campo RTE", "Input: RTE field", "Entrada: campo RTE"),
    "rtp discarded": ("Comparación descartada", "Comparison discarded", "Comparação descartada"),
    "qc": ("Control de calidad", "Quality control", "Controle de qualidade"),
    "level": ("Nivelación en cruces", "Crossover leveling", "Nivelamento em cruzamentos"),
    "microlevel": ("Micronivelación", "Microleveling", "Micronivelamento"),
    "rad qc": ("Control de ventanas gamma", "Gamma window checks", "Controle das janelas gama"),
    "rad live": ("Corrección de tiempo muerto", "Dead-time correction", "Correção de tempo morto"),
    "rad background": ("Fondo de aeronave y cósmico", "Aircraft and cosmic background",
                       "Fundo da aeronave e cósmico"),
    "rad radon": ("Corrección de radón", "Radon correction", "Correção de radônio"),
    "rad stripping": ("Separación Compton", "Compton stripping", "Separação Compton"),
    "rad height": ("Atenuación de altura", "Height attenuation", "Atenuação por altitude"),
    "rad concentration": ("Concentraciones y dosis", "Concentrations and dose", "Concentrações e dose"),
    "rad ratios point": ("Razones por muestra", "Ratios per sample", "Razões por amostra"),
    "rad ratios accumulated": ("Razones acumuladas", "Accumulated ratios", "Razões acumuladas"),
    "level k": ("Nivelar K", "Level K", "Nivelar K"),
    "level u": ("Nivelar eU", "Level eU", "Nivelar eU"),
    "level th": ("Nivelar eTh", "Level eTh", "Nivelar eTh"),
    "minimum curvature": ("Mínima curvatura", "Minimum curvature", "Mínima curvatura"),
    "radioelement ternary rgb": ("Ternario radioelemental", "Radioelement ternary", "Ternário radioelementar"),
    "support grid": ("Grilla de apoyo", "Support grid", "Grade de apoio"),
    "remove planar trend": ("Retirar tendencia plana", "Remove planar trend", "Remover tendência plana"),
    "prepare fft grid": ("Extensión para FFT", "FFT edge extension", "Extensão para FFT"),
}
TITLES = dict(zip(TUTORIALS, ("Kemess · Search III", "Altiplano · 0530-004", "Carson Sink · CG-5", "Hydraulic")))
PARAMETERS = {
    "maximum_correction", "across_wavelength", "along_wavelength", "along_smoothing", "method",
    "cell_size", "working_factor", "blanking_distance", "crs", "degree", "padding_percent", "taper_m",
    "METHOD", "CELL_SIZE", "TARGET_CRS", "CROSS_METHOD", "WORKING_FACTOR", "WAVELENGTH", "ORDER",
    "LOWPASS", "HORIZONTAL_METHOD", "VERTICAL_POSITIVE", "INCLINATION", "DECLINATION", "MAX_GAIN",
    "FFT_DETREND_ORDER", "FFT_PADDING_PERCENT", "FFT_TAPER_PERCENT", "FFT_RESTORE_TREND",
    "alpha", "beta", "gamma", "reference_m", "radius", "density", "maximum_gap",
    "mode", "ternary_stretch", "pre_grid_smooth", "smooth_samples", "gap_seconds",
}
CARSON_PARAMETERS = {
    "tide_mode", "tide_factor", "drift_mode", "vertical_gradient", "height_reference",
    "terrain_mode", "dem_height_tolerance", "minimum_clearance", "max_iterations", "convex_hull",
    "reference_depth", "density_crust", "density_mantle", "regional_cell_m", "block_size",
}
CARSON_SUBTITLES = {
    "gravity record": "Longman 1959",
    "gravity complete": "carson terrain",
    "carson grid": "minimum curvature",
    "airy isostatic anomaly": "carson airy regional",
}

# Altiplano's tutorial explicitly discusses the discarded gain-8 comparison.
# The gain-1e6 experiment was never part of the tutorial. Exclude that leaf only.
EXCLUDED_STEPS = {"altiplano": (("reduction to pole igrf", "MAX_GAIN", 1e6),)}


def curate_reference(graph, tutorial):
    """Exclude documented trial steps and identify the recorded Tilt inputs."""
    nodes = {node["id"]: node for node in graph["nodes"]}
    excluded = {key for key, node in nodes.items()
                if any(node["title"] == step and node["parameters"].get(parameter) == value
                       for step, parameter, value in EXCLUDED_STEPS.get(tutorial, ()))}
    edges = [edge for edge in graph["edges"] if edge["target"] not in excluded]
    if graph["root"] in excluded or any(edge["source"] in excluded for edge in edges):
        raise ValueError("Excluded tutorial steps must be leaves")
    included = [dict(node) for key, node in nodes.items() if key not in excluded]
    if tutorial == "altiplano":
        parents = defaultdict(list)
        for edge in edges:
            parents[edge["target"]].append(edge["source"])
        for node in included:
            if node["title"] == "tilt":
                pending = list(parents[node["id"]])
                for key in pending:
                    pending.extend(parents[key])
                has_rte = any(nodes[key]["title"] == "reduction to equator" for key in pending)
                node["subtitle"] = "tilt rte" if has_rte else "tilt residual"
            if node["title"] == "reduction to pole igrf" and node["parameters"].get("MAX_GAIN") == 8:
                node["subtitle"] = "rtp discarded"
    return dict(graph, nodes=included, edges=edges)


def reference_graph(graph, tutorial):
    """Summarize recorded processing by connecting steps through channel versions."""
    nodes = {node["id"]: node for node in graph["nodes"]}
    by_target = defaultdict(list)
    for edge in graph["edges"]:
        by_target[edge["target"]].append(edge["source"])
    included = {key: str(i) for i, key in enumerate(
        (key for key, node in nodes.items() if node["kind"] != "channel"))}

    def upstream(key):
        pending = list(by_target[key])
        seen = set()
        found = []
        while pending:
            source = pending.pop(0)
            if source in seen:
                continue
            seen.add(source)
            if source in included:
                found.append(source)
            else:
                pending.extend(by_target[source])
        return found

    incoming = {key: upstream(key) for key in included}

    def ancestors(keys):
        found = set()
        pending = list(keys)
        while pending:
            parent = pending.pop()
            if parent not in found:
                found.add(parent)
                pending.extend(incoming[parent])
        return found

    reference = {"root": included[graph["root"]], "nodes": [], "edges": []}
    parameter_names = PARAMETERS | CARSON_PARAMETERS if tutorial == "carson" else PARAMETERS
    for key, short_id in included.items():
        node = nodes[key]
        title = node["metadata"].get("tool", "").rsplit(":", 1)[-1].replace("_", " ") or node["title"]
        if node["kind"] == "database":
            title = TITLES[tutorial]
        if title == "formula" and tutorial == "kemess":
            title = f"formula {node['channel'].replace('_', ' ')}"
        if node["kind"] == "grid" and title == "grid" and tutorial == "kemess":
            title = "support grid"
        if node["kind"] == "grid" and title == "grid" and tutorial == "carson":
            title = "carson grid"
        if tutorial == "hydraulic":
            if title == "rad ratios":
                title = f"{title} {node['parameters']['mode']}"
            if title == "level":
                value = node["metadata"]["bindings"]["value"]
                title = f"{title} {value.rsplit('.', 1)[-1]}"
            if title == "grid" and node["parameters"].get("ternary_stretch"):
                title = "radioelement ternary rgb"
        settings = {key: value for key, value in node["parameters"].items()
                    if key in parameter_names and isinstance(value, (str, int, float))}
        entry = dict(id=short_id, title=title, kind=node["kind"], parameters=settings)
        if title == "radioelement ternary rgb" and settings.get("method") == "minimum_curvature":
            entry["subtitle"] = "minimum curvature"
        if tutorial == "carson" and title in CARSON_SUBTITLES:
            entry["subtitle"] = CARSON_SUBTITLES[title]
        reference["nodes"].append(entry)
        for parent in incoming[key]:
            # A path through another recorded step already conveys this dependency.
            indirect = ancestors(other for other in incoming[key] if other != parent)
            if parent not in indirect:
                reference["edges"].append(dict(source=included[parent], target=short_id))
    return curate_reference(sanitize(reference), tutorial)


def render(tutorial, graph, language):
    """Apply tutorial captions and render one SVG using the public exporter."""
    locale = LANGUAGES.index(language)
    labels = {key: value[locale] for key, value in LABELS.items()}
    title = TITLES[tutorial]
    return api.lineage_graph_to_svg(graph, language=language, title=title, labels=labels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tutorial", choices=TUTORIALS)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--database", help="Catalogue ID if the workspace has more than one database")
    parser.add_argument("--product", type=Path, action="append", default=[], help="Related GeoTIFF with lineage")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.workspace:
        if not args.tutorial or args.check:
            parser.error("--workspace requires --tutorial and writes a new reference")
        store = api.SurveyStore(args.workspace)
        matches = store.databases()
        database = args.database or (matches[0]["id"] if len(matches) == 1 else None)
        if database is None:
            parser.error("--database is required unless exactly one database is active")
        histories = []
        for path in args.product:
            history = read_raster_history(path)
            if history is None:
                parser.error(f"No processing history in {path.name}")
            histories.append(history)
        graph = api.build_workspace_lineage_graph(store, database, product_histories=histories)
        reference = reference_graph(graph, args.tutorial)
        REFERENCES.mkdir(parents=True, exist_ok=True)
        (REFERENCES / f"{args.tutorial}.json").write_text(
            json.dumps(reference, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif args.database or args.product:
        parser.error("--database and --product require --workspace")
    cases = [args.tutorial] if args.tutorial else [path.stem for path in sorted(REFERENCES.glob("*.json"))]
    if not cases:
        parser.error("No reference graphs found")
    for tutorial in cases:
        graph = json.loads((REFERENCES / f"{tutorial}.json").read_text(encoding="utf-8"))
        for language in LANGUAGES:
            path = IMAGES / f"{language}-lineage-{tutorial}.svg"
            expected = render(tutorial, graph, language)
            if args.check:
                if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                    raise SystemExit(f"Stale tutorial lineage SVG: {path.name}")
            else:
                path.write_text(expected, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
