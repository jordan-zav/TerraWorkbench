"""Render a workspace lineage DAG as a portable, layered SVG."""

from collections import defaultdict
from html import escape
import json
from math import ceil
from pathlib import PureWindowsPath
import re
from textwrap import wrap

from .provenance import sanitize

_LANGUAGES = ("es", "en", "pt")
_LABELS = {
    "title": ("Linaje del levantamiento", "Survey lineage", "Linhagem do levantamento"),
    "recipe_links": ("Consulta los puertos de cada flecha en la lista inferior.",
                     "Find each arrow's ports in the list below.",
                     "Consulte as portas de cada seta na lista abaixo."),
    "recipe_title": ("Diagrama de la receta", "Recipe diagram", "Diagrama da receita"),
    "input_array": ("Matriz de entrada", "Input array", "Matriz de entrada"),
    "ports": ("Puertos conectados", "Connected ports", "Portas conectadas"),
    "links": ("Los enlaces numerados continúan en el mismo número.",
              "Numbered links continue at the matching number.",
              "Os links numerados continuam no mesmo número."),
    "database": ("Base de datos", "Database", "Banco de dados"),
    "channel": ("Canal", "Channel", "Canal"),
    "channel_count": ("{count} canales", "{count} channels", "{count} canais"),
    "step_count": ("{count} pasos", "{count} steps", "{count} etapas"),
    "maximum_correction": ("Tope: {value} nT", "Correction cap: {value} nT", "Limite: {value} nT"),
    "cell_size": ("Celda: {value} m", "Cell size: {value} m", "Célula: {value} m"),
    "cutoff": ("Corte: {value} m", "Cutoff: {value} m", "Corte: {value} m"),
    "max_gain": ("Ganancia máx. {value}", "Max. gain {value}", "Ganho máx. {value}"),
    "reference_m": ("Referencia STP: {value} m", "STP reference: {value} m", "Referência STP: {value} m"),
    "radius": ("Radio: {value} muestras", "Radius: {value} samples", "Raio: {value} amostras"),
    "hann": ("Hann: {value} muestras", "Hann: {value} samples", "Hann: {value} amostras"),
    "order": ("Orden {value}", "Order {value}", "Ordem {value}"),
    "channels": ("Canales", "Channels", "Canais"),
    "job": ("Procesamiento", "Processing", "Processamento"),
    "grid": ("Grilla", "Grid", "Grade"),
    "filter": ("Filtro", "Filter", "Filtro"),
    "hillshade": ("Sombreado", "Hillshade", "Sombreamento"),
    "inversion": ("Inversión", "Inversion", "Inversão"),
    "derive": ("Calcular canales", "Calculate channels", "Calcular canais"),
    "formula": ("Calculadora de canales", "Channel calculator", "Calculadora de canais"),
    "grid survey points": ("Grillar canal", "Grid channel", "Interpolar canal"),
    "reduction to pole igrf": ("Reducción al polo (RTP)", "Reduction to the pole (RTP)", "Redução ao polo (RTP)"),
    "reduction to equator": ("Reducción al ecuador (RTE)", "Reduction to the equator (RTE)",
                            "Redução ao equador (RTE)"),
    "total gradient amplitude": ("Amplitud del gradiente total (TGA)", "Total gradient amplitude (TGA)",
                                 "Amplitude do gradiente total (TGA)"),
    "fft derivative upward": ("Primera derivada vertical (1VD)", "First vertical derivative (1VD)",
                              "Primeira derivada vertical (1VD)"),
    "butterworth lowpass": ("Butterworth de paso bajo", "Butterworth low-pass", "Butterworth passa-baixa"),
    "publish channels": ("Publicar canales", "Publish channels", "Publicar canais"),
    "qc": ("Control de calidad", "Quality control", "Controle de qualidade"),
    "igrf": ("Retirar IGRF", "Remove IGRF", "Remover IGRF"),
    "level": ("Nivelar líneas", "Level lines", "Nivelar linhas"),
    "microlevel": ("Micronivelación direccional", "Directional microleveling", "Micronivelamento direcional"),
    "survey point gridding": ("Grillar canal", "Grid channel", "Interpolar canal"),
    "tilt": ("Ángulo Tilt", "Tilt angle", "Ângulo Tilt"),
    "tilt angle": ("Ángulo Tilt", "Tilt angle", "Ângulo Tilt"),
    "analytic signal": ("Amplitud del gradiente total (TGA)", "Total gradient amplitude (TGA)",
                        "Amplitude do gradiente total (TGA)"),
    "asig": ("TGA", "TGA", "TGA"),
    "tdr": ("Ángulo Tilt", "Tilt angle", "Ângulo Tilt"),
}
_TECHNICAL = {"publish channels", "derive", "formula"}
_COLUMNS = 5
_CARD = 204
_PITCH = 264
_INK = "#17394c"
_ARROW = "#31556c"
_PATH = re.compile(r"(?i)(?:https?://|[a-z]:[\\/]|\\\\|(?<!\S)/)\S+")
_HOST = re.compile(r"(?i)\b(?:localhost|(?:desktop|laptop|workstation)-[\w-]+|[\w.-]+\.(?:local|lan))\b")


def _safe_text(value):
    value = _PATH.sub(lambda match: PureWindowsPath(match[0]).name or "", str(sanitize(value)))
    value = _HOST.sub("", value)
    return " ".join("".join(c for c in value if c in "\t\n\r" or
                            32 <= ord(c) < 0xD800 or 0xE000 <= ord(c) <= 0xFFFD or
                            ord(c) >= 0x10000).split())


def _key(value):
    return value.casefold().replace("_", " ").strip()


def _layers(nodes, edges):
    parents, children = defaultdict(list), defaultdict(list)
    for source, target in edges:
        parents[target].append(source)
        children[source].append(target)
    depth = dict.fromkeys(nodes, 0)
    pending = [node for node in nodes if not parents[node]]
    counts = {node: len(parents[node]) for node in nodes}
    for source in pending:
        for target in children[source]:
            depth[target] = max(depth[target], depth[source] + 1)
            counts[target] -= 1
            if counts[target] == 0:
                pending.append(target)
    if len(pending) != len(nodes):
        raise ValueError("Diagram graph must be acyclic")
    return depth, parents, children


def _collapse(nodes, edges):
    _, parents, children = _layers(nodes, edges)
    representative = {}
    groups = {}
    for key, node in nodes.items():
        kind, name = node["kind"], _key(node["title"])
        if kind == "channel" or name in _TECHNICAL:
            signature = (kind, name if kind != "channel" else "",
                         frozenset(parents[key]), frozenset(children[key]))
            representative[key] = groups.setdefault(signature, key)
    intermediate = set()
    for key, node in nodes.items():
        # Contract a chain only when its internal vertices have no other inputs
        # or outputs. Converging and diverging branches retain their ancestry.
        if _key(node["title"]) not in _TECHNICAL or len(parents[key]) != 1:
            continue
        parent, = parents[key]
        connector = None
        if (nodes[parent]["kind"] == "channel" and len(parents[parent]) == 1
                and len(children[parent]) == 1):
            connector = parent
            parent, = parents[connector]
        if len(children[parent]) == 1 and _key(nodes[parent]["title"]) == _key(node["title"]):
            representative[key] = parent
            if connector is not None:
                representative[connector] = parent
                intermediate.add(connector)

    compact = {}
    for key, node in nodes.items():
        root = key
        while representative.get(root, root) != root:
            root = representative[root]
        representative[key] = root
        entry = compact.setdefault(root, dict(nodes[root], count=0))
        entry["count"] += key not in intermediate
    links = dict.fromkeys((representative[a], representative[b]) for a, b in edges
                          if representative[a] != representative[b])
    return compact, links


def _text(x, y, value, size, *, bold=False):
    weight = ' font-weight="bold"' if bold else ""
    return f'<text x="{x}" y="{y}" font-size="{size}"{weight}>{escape(value, quote=False)}</text>'


def lineage_graph_to_svg(graph, *, language="es", title=None, collapse=True, labels=None):
    """Render a workspace lineage graph as a standalone Qt5-compatible SVG.

    Use a graph from build_workspace_lineage_graph, optionally filtered by
    channel. Language is es, en or pt. Title replaces the localized heading.
    Collapse groups equivalent channels and repeated publication/calculation
    steps. Labels maps normalized operation titles and kind-prefixed keys
    such as kind:grid to captions in the selected language. The SVG omits catalogue metadata and file paths.
    """
    locale = _LANGUAGES.index(language)
    labels = {_key(key): value for key, value in (labels or {}).items()}

    def local(key, default=None):
        return _safe_text(labels.get(key, _LABELS.get(key, (default,) * 3)[locale]))

    nodes = {node["id"]: node for node in graph["nodes"]}
    edges = dict.fromkeys((edge["source"], edge["target"]) for edge in graph["edges"])
    if collapse:
        nodes, edges = _collapse(nodes, edges)
    def describe(node):
        kind, name = node["kind"], node["title"]
        count = node.get("count", 1)
        category = local(f"kind:{kind}", _LABELS.get(kind, (kind.capitalize(),) * 3)[locale])
        metadata = node.get("metadata", {})
        tool = metadata.get("tool") or metadata.get("operation", "")
        normalized = _key(name)
        if kind == "channel" and count > 1:
            name = local("channels")
        elif kind in {"job", "grid", "filter", "hillshade", "inversion"}:
            operation = _key(tool.rsplit(":", 1)[-1])
            if operation in labels or operation in _LABELS:
                name = local(operation)
            else:
                name = local(normalized, name if any(c.isupper() for c in name) else normalized.capitalize())
        name = _safe_text(name) or category
        parameters = node.get("parameters") or {}
        settings = []
        if count > 1:
            count_label = "channel_count" if kind == "channel" else "step_count"
            settings.append(local(count_label).format(count=count))
        if node.get("subtitle"):
            settings.append(local(node["subtitle"], node["subtitle"]))
        for setting, label_key in (("maximum_correction", "maximum_correction"),
                             ("CELL_SIZE", "cell_size"), ("cell_size", "cell_size"),
                             ("LOWPASS", "cutoff"), ("WAVELENGTH", "cutoff"),
                             ("MAX_GAIN", "max_gain"), ("reference_m", "reference_m"), ("ORDER", "order")):
            value = parameters.get(setting)
            if isinstance(value, (int, float)) and value > 0:
                caption = local(label_key).format(value=f"{value:g}")
                if caption not in settings:
                    settings.append(caption)
        if normalized == "rad ratios accumulated" and isinstance(parameters.get("radius"), int):
            settings.append(local("radius").format(value=parameters["radius"]))
        if parameters.get("pre_grid_smooth") == "hann" and isinstance(parameters.get("smooth_samples"), int):
            settings.append(local("hann").format(value=parameters["smooth_samples"]))
        return category, name, settings

    return _render_svg(nodes, edges, describe, local, title or local("title"))


def _port_path(path):
    return "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in path)


def recipe_to_workflow_svg(plan, *, language="es", title=None, operation_labels=None, parameter_labels=None):
    """Render a validated Core recipe as a standalone Qt5-compatible SVG.

    Pass a recipe dictionary with steps, including any external array references.
    Numbered arrows identify the source and target ports in the connection list.
    Cards summarize up to four scalar or short list parameters per step.
    Language is es, en or pt. Title overrides the localized heading.
    Operation labels optionally map registered operation IDs to display names.
    Parameter labels optionally map argument names to display names.
    The export does not run the recipe or need the referenced input arrays.
    """
    from .workflow_graph import recipe_to_workflow_graph

    locale = _LANGUAGES.index(language)

    def local(key):
        return _LABELS[key][locale]

    graph = recipe_to_workflow_graph(plan)
    nodes = {node["id"]: node for node in graph["nodes"]}
    edges = defaultdict(list)
    for edge in graph["edges"]:
        source, target = edge["source"], edge["target"]
        if edge["kind"] == "array":
            output = nodes[source]["array_name"] + ".array"
        else:
            output = source + _port_path(edge["output_path"])
        edges[source, target].append(_safe_text(output) + " → " + _safe_text(target + _port_path(edge["param_path"])))

    labels = operation_labels or {}
    arguments = parameter_labels or {}

    def describe(node):
        if node["kind"] == "input_array":
            return local("input_array"), _safe_text(node["array_name"]), []
        operation = node["operation"]
        name = labels.get(operation, operation.rsplit(".", 1)[-1].replace("_", " ").capitalize())
        settings = []
        for key, value in node["literal_parameters"].items():
            scalar = (str, int, float, bool)
            if isinstance(value, scalar) or (
                isinstance(value, list) and 0 < len(value) <= 4 and all(isinstance(v, scalar) for v in value)
            ):
                value = _safe_text(value) if isinstance(value, str) else _safe_text(json.dumps(value, ensure_ascii=False))
                key = _safe_text(arguments.get(key, key.replace("_", " ")))
                settings.append(f"{key}: {value[:32]}{'…' if len(value) > 32 else ''}")
            if len(settings) == 4:
                break
        return "", _safe_text(name), settings

    return _render_svg(nodes, edges, describe, local, title or local("recipe_title"), connections=edges)


def _render_svg(nodes, edges, describe, local, title, *, connections=None):
    depths, parents, children = _layers(nodes, edges)
    layers = max(depths.values(), default=0) + 1
    columns_per_band = ceil(layers / ceil(layers / _COLUMNS))
    width = 76 + _CARD + _PITCH * (columns_per_band - 1)
    bands = defaultdict(lambda: defaultdict(list))
    for key, depth in depths.items():
        band, column = divmod(depth, columns_per_band)
        bands[band][column].append(key)

    bridges = {edge: index for index, edge in enumerate(
        (edge for edge in edges if depths[edge[1]] != depths[edge[0]] + 1
         or depths[edge[1]] % columns_per_band == 0), start=1)}
    heading = wrap(_safe_text(title), max(12, (width - 64) // 18))
    y = 38
    captions = []
    for line in heading:
        captions.append(_text(32, y, line, 26, bold=True))
        y += 29
    if connections or bridges:
        hint = local("recipe_links" if connections else "links")
        for line in wrap(hint, max(24, (width - 64) // 9)):
            captions.append(_text(32, y, line, 15))
            y += 19
    y += 8

    cards, positions = [], {}

    def parent_center(key):
        centers = [positions[parent][1] + positions[parent][2] / 2
                   for parent in parents[key] if parent in positions]
        return sum(centers) / max(1, len(centers))

    for _, columns in sorted(bands.items()):
        bottom = y
        for column, keys in sorted(columns.items()):
            top = y
            x = 38 + _PITCH * column
            for key in sorted(keys, key=parent_center):
                node = nodes[key]
                category, name, settings = describe(node)
                settings = [line for setting in settings for line in wrap(setting, 25)]
                lines = wrap(name, 22)
                # A line of wide glyphs can exceed the length-based estimate.
                lines = [part for line in lines for part in
                         (wrap(line, 16) if sum(c in "MWmw@%" or c.isupper() for c in line) > 14 else [line])]
                categories = wrap(category, 24)
                title_offset = 17 * (len(categories) - 1)
                height = max(66, 34 + title_offset + 19 * len(lines) + 17 * len(settings),
                             13 * max(len(parents[key]), len(children[key])) + 12)
                positions[key] = x, top, height
                fill, stroke = {
                    "database": ("#edf4ff", "#577da7"),
                    "channel": ("#edf4ff", "#577da7"),
                    "grid": ("#e9f6ee", "#56836b"),
                    "filter": ("#fff3d9", "#9b6c29"),
                }.get(node["kind"], ("#eef5f8", "#7194a8"))
                cards.append(f'<rect x="{x}" y="{top}" width="{_CARD}" height="{height}" '
                             f'rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
                cards.extend(_text(x + 12, top + 19 + 17 * i, line, 13)
                             for i, line in enumerate(categories))
                cards.extend(_text(x + 12, top + title_offset + 40 + 19 * i, line, 15, bold=True)
                             for i, line in enumerate(lines))
                cards.extend(_text(x + 12, top + title_offset + 38 + 19 * len(lines) + 17 * i, line, 13)
                             for i, line in enumerate(settings))
                top += height + 17
            bottom = max(bottom, top)
        y = bottom + 26

    numbers = {edge: index for index, edge in enumerate(edges, 1)} if connections else bridges
    wires = []
    for source, target in edges:
        x1, top1, h1 = positions[source]
        x2, top2, h2 = positions[target]
        x1 += _CARD
        y1 = top1 + h1 * (children[source].index(target) + 1) // (len(children[source]) + 1)
        y2 = top2 + h2 * (parents[target].index(source) + 1) // (len(parents[target]) + 1)
        number = numbers.get((source, target))
        if (source, target) in bridges:
            if connections:
                wires.append(f'<path d="M{x1},{y1} h15" fill="none" stroke="{_ARROW}" stroke-width="1.5"/>')
                positions_for_number = ((x1 + 5, y1 - 5), (x2 - 15, y2 - 5))
            else:
                positions_for_number = ((x1 + 7, y1 + 4), (x2 - 33, y2 + 4))
            for x, baseline in positions_for_number:
                wires.append(_text(x, baseline, str(number), 11, bold=True))
            x1, y1 = x2 - 15, y2
        elif number is not None:
            wires.append(_text(x2 - 29, y2 - 5, str(number), 11, bold=True))
        middle = (x1 + x2) // 2
        wires.append(f'<path d="M{x1},{y1} C{middle},{y1} {middle},{y2} {x2},{y2}" '
                     f'fill="none" stroke="{_ARROW}" stroke-width="1.5"/>')
        wires.append(f'<polygon points="{x2},{y2} {x2-7},{y2-4} {x2-7},{y2+4}" fill="{_ARROW}"/>')

    if connections:
        captions.append(_text(32, y, local("ports"), 16, bold=True))
        y += 22
        for edge, descriptions in connections.items():
            for description in descriptions:
                link = f"{numbers[edge]}  {description}"
                for line in wrap(link, max(25, (width - 64) // 9)):
                    captions.append(_text(32, y, line, 13))
                    y += 18
        y += 14

    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{y}" viewBox="0 0 {width} {y}">',
        f'<rect width="{width}" height="{y}" rx="12" fill="#f8fbfd"/>',
        f'<g font-family="Arial" fill="{_INK}">',
        *captions, *cards, *wires, "</g>", "</svg>", "",
    ])
