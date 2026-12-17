"""Generate the twelve localized, offline-safe workflow diagrams."""

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs/guides/images"
CATALOG = ROOT / "ui/tool_reference_data.json"
LOCALES = ("es", "en", "pt")
METHODS = ("overview", "magnetic", "gravity", "radiometry")
WIDTH = 880
CENTER = WIDTH // 2
INK = "#17394c"
ARROW = "#31556c"
PALETTE = {
    "data": ("#edf4ff", "#577da7"),
    "process": ("#eef5f8", "#7194a8"),
    "decision": ("#fff3d9", "#9b6c29"),
    "result": ("#e9f6ee", "#56836b"),
}


def estimate_width(line, size, *, bold=False):
    """Conservative Arial advance estimate, in pixels."""
    narrow = " ilIíìîïÍıjtfr.,:;!|'’()[]"
    wide = "mwMW@%&—"
    units = sum(0.93 if char in wide else 0.37 if char in narrow else
                0.73 if char.isupper() else 0.60 for char in line)
    return units * size * (1.06 if bold else 1)


def wrap(line, available, size, *, bold=False):
    lines = []
    current = ""
    for word in line.split():
        candidate = f"{current} {word}".strip()
        if current and estimate_width(candidate, size, bold=bold) > available:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def svg_text(x, y, content, size, *, bold=False, anchor="middle"):
    weight = ' font-weight="bold"' if bold else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}"'
            f'{weight}>{escape(content)}</text>')


@dataclass(frozen=True)
class Box:
    center: int
    y: int
    width: int
    height: int

    @property
    def top(self):
        return self.center, self.y

    @property
    def bottom(self):
        return self.center, self.y + self.height

    @property
    def left(self):
        return self.center - self.width // 2, self.y + self.height // 2

    @property
    def right(self):
        return self.center + self.width // 2, self.left[1]


class Diagram:
    def __init__(self, locale, tools, title, description):
        self.locale = locale
        self.tools = tools
        self.title = self.local(title)
        self.description = self.local(description)
        self.cursor = 127
        self.boxes = []
        self.edges = []
        self.labels = []
        self.yes = self.local(("Sí", "Yes", "Sim"))
        self.no = self.local(("No", "No", "Não"))

    def local(self, value):
        if isinstance(value, tuple):
            return value[LOCALES.index(self.locale)]
        if value.startswith("@"):
            name = self.tools[value[1:]][self.locale]["name"]
            # Catalogue names may start with a menu ordinal such as "10 ".
            return re.sub(r"^\d{2} ", "", name)
        return value

    def box(self, title, *details, kind="process", center=CENTER, width=568, height=86, y=None):
        if y is None:
            y = self.cursor
            self.cursor += height + 35
        box = Box(center, y, width, height)
        title = self.local(title)
        fill, stroke = PALETTE[kind]
        paint = f'fill="{fill}" stroke="{stroke}" stroke-width="2"'
        available = width - 28
        if kind == "decision":
            left, right = box.left[0], box.right[0]
            points = ((left + 43, y), (right - 43, y), box.right,
                      (right - 43, y + height), (left + 43, y + height), box.left)
            shape = f'<polygon points="{coordinates(points)}" {paint}/>'
            available = width - 96
        else:
            shape = (f'<rect x="{box.left[0]}" y="{y}" width="{width}" height="{height}"'
                     f' rx="10" {paint}/>')
        title_size = 20 if width < 400 else 22
        detail_size = 18 if width < 400 else 19
        heading = wrap(title, available, title_size, bold=True)
        notes = [line for detail in details for line in wrap(self.local(detail), available, detail_size)]
        if len(heading) > (1 if kind == "decision" else 2) or len(notes) > 2:
            raise ValueError(f"{self.locale}: box too small for {title!r}: {heading + notes}")
        lines = [(line, title_size, True) for line in heading] + [(line, detail_size, False) for line in notes]
        baseline = box.left[1] - 12 * (len(lines) - 1) + 7
        content = [
            svg_text(center, baseline + 24 * index, line, size, bold=bold)
            for index, (line, size, bold) in enumerate(lines)
        ]
        self.boxes.append("\n".join((f'<g data-kind="{kind}">', shape, *content, "</g>")))
        return box

    def after(self, previous, *args, **kwargs):
        box = self.box(*args, **kwargs)
        self.edge(previous.bottom, box.top)
        return box

    def decision(self, previous, title):
        return self.after(previous, title, kind="decision", width=570, height=77)

    def edge(self, *points, arrow=True, color=ARROW):
        self.edges.append(
            f'<polyline points="{coordinates(points)}" fill="none" stroke="{color}"'
            ' stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        if arrow:
            (start_x, start_y), (end_x, end_y) = points[-2:]
            dx = (end_x > start_x) - (end_x < start_x)
            dy = (end_y > start_y) - (end_y < start_y)
            base_x, base_y = end_x - 10 * dx, end_y - 10 * dy
            tip = ((end_x, end_y), (base_x + 5 * dy, base_y - 5 * dx),
                   (base_x - 5 * dy, base_y + 5 * dx))
            self.edges.append(f'<polygon points="{coordinates(tip)}" fill="{color}"/>')

    def label(self, x, y, value, *, anchor="middle"):
        self.labels.append(svg_text(x, y, value, 19, bold=True, anchor=anchor))

    def dot(self, x, y):
        self.edges.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{ARROW}"/>')

    def split(self, previous, cards, labels=()):
        """Connect a central node to two or three cards on one row."""
        centers = (228, 652) if len(cards) == 2 else (152, 440, 728)
        width = 374 if len(cards) == 2 else 264
        y = self.cursor + (19 if labels else 0)
        boxes = [self.box(*card, center=x, width=width, height=110, y=y)
                 for x, card in zip(centers, cards)]
        bus = previous.bottom[1] + 17
        self.edge(previous.bottom, (CENTER, bus), arrow=False)
        self.edge((centers[0], bus), (centers[-1], bus), arrow=False)
        for box in boxes:
            self.edge((box.center, bus), box.top)
        self.dot(CENTER, bus)
        for box, label in zip(boxes, labels):
            self.label(box.center + 13, y - 12, label, anchor="start")
        self.cursor = y + 155
        return boxes

    def join(self, previous, *args, **kwargs):
        box = self.box(*args, **kwargs)
        bus = box.y - 18
        for item in previous:
            self.edge(item.bottom, (item.center, bus), arrow=False)
        self.edge((previous[0].center, bus), (previous[-1].center, bus), arrow=False)
        self.dot(CENTER, bus)
        self.edge((CENTER, bus), box.top)
        return box

    def skip(self, decision, destination, *, on_yes=False):
        """Route a branch around the intervening steps."""
        rail = 54
        fork_y = decision.left[1]
        bus = destination.y - 16
        self.edge(decision.left, (rail, fork_y), (rail, bus), (CENTER, bus), arrow=False)
        self.dot(CENTER, bus)
        self.label(85, fork_y - 12, self.yes if on_yes else self.no)
        self.label(CENTER + 15, decision.bottom[1] + 24, self.no if on_yes else self.yes, anchor="start")

    def microlevel(self, grid, question, *notes):
        decision = self.decision(grid, question)
        side = self.box("@recipe:microlevel", *notes, center=714, width=292,
                        height=110, y=decision.bottom[1] + 22)
        rail = 869
        self.edge(decision.right, (side.center + 22, decision.right[1]),
                  (side.center + 22, side.y))
        self.label(side.center + 32, side.y - 12, self.yes, anchor="start")
        self.edge(side.right, (rail, side.right[1]), (rail, grid.right[1]), grid.right,
                  color="#387367")
        self.label(CENTER + 15, decision.bottom[1] + 26, self.no, anchor="start")
        self.cursor = side.bottom[1] + 25
        return decision

    def render(self):
        height = self.cursor - 4
        legend = []
        for x, (kind, label) in zip((34, 208, 400, 597), (
            ("data", ("Datos", "Data", "Dados")),
            ("process", ("Proceso", "Process", "Processo")),
            ("decision", ("Decisión", "Decision", "Decisão")),
            ("result", ("Resultado", "Result", "Resultado")),
        )):
            fill, stroke = PALETTE[kind]
            paint = f'fill="{fill}" stroke="{stroke}" stroke-width="2"'
            if kind == "decision":
                legend.append(f'<polygon points="{x},85 {x+5},76 {x+19},76 {x+24},85'
                              f' {x+19},94 {x+5},94" {paint}/>')
            else:
                legend.append(f'<rect x="{x}" y="76" width="24" height="18" rx="4" {paint}/>')
            legend.append(svg_text(x + 33, 92, self.local(label), 19, anchor="start"))
        return "\n".join((
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" xml:lang="{self.locale}" role="img"'
            f' aria-labelledby="title description" width="{WIDTH}" height="{height}"'
            f' viewBox="0 0 {WIDTH} {height}">',
            f'<title id="title">{escape(self.title)}</title>',
            f'<desc id="description">{escape(self.description)}</desc>',
            f'<rect width="{WIDTH}" height="{height}" fill="white"/>',
            f'<g font-family="Arial" fill="{INK}">',
            svg_text(34, 49, self.title, 32, bold=True, anchor="start"),
            *legend, '<path d="M34,108 H846" stroke="#d6e2ea"/>',
            *self.edges, *self.boxes, *self.labels, "</g>", "</svg>", "",
        ))


def coordinates(points):
    return " ".join(f"{x},{y}" for x, y in points)


def overview(locale, tools):
    d = Diagram(locale, tools, (
        "Flujo de trabajo TerraWorkbench",
        "TerraWorkbench workflow",
        "Fluxo de trabalho TerraWorkbench",
    ), (
        "Nueve etapas con correcciones según el método. Si hay franjas en datos de línea, "
        "se micronivela y se vuelve a grillar. La radiometría pasa a mapas sin inversión.",
        "Nine stages with method-specific corrections. For striping in line data, microlevel "
        "and regrid. Radiometry proceeds to mapping without inversion.",
        "Nove etapas com correções por método. Se houver faixas nos dados de linha, "
        "micronivele e gere outra grade. A radiometria segue para mapas sem inversão.",
    ))
    source = d.box(("1. Importar y organizar", "1. Import and organize", "1. Importar e organizar"),
                   ("Canales, geometría y unidades", "Channels, geometry and units",
                    "Canais, geometria e unidades"), kind="data")
    qc = d.after(source, ("2. Control de calidad", "2. Quality control", "2. Controle de qualidade"),
                 ("Perfiles, cobertura y banderas", "Profiles, coverage and flags",
                  "Perfis, cobertura e indicadores"))
    corrections = d.after(qc, ("3. Correcciones", "3. Corrections", "3. Correções"),
                          ("Según el método y el estado de los datos",
                           "By method and input processing state", "Conforme o método e o estado dos dados"))
    branches = d.split(corrections, (
        (("Magnetometría", "Magnetics", "Magnetometria"),
         ("Base, lag, rumbo e IGRF", "Base, lag, heading and IGRF", "Base, lag, rumo e IGRF")),
        (("Gravimetría", "Gravity", "Gravimetria"),
         ("Gravímetro, aire libre y Bouguer", "Meter, free-air and Bouguer", "Gravímetro, ar livre e Bouguer")),
        (("Radiometría", "Radiometry", "Radiometria"),
         ("Ventanas a K/eTh/eU", "Windows to K/eTh/eU", "Janelas para K/eTh/eU")),
    ))
    level = d.join(branches, ("4. Nivelación y micronivelación", "4. Leveling and microleveling",
                              "4. Nivelamento e micronivelamento"),
                   "@recipe:level")
    grid = d.after(level, ("5. Grillado", "5. Gridding", "5. Interpolação em grade"), "@recipe:grid")
    stripes = d.microlevel(grid, ("¿Franjas residuales en líneas?", "Residual striping in line data?",
                                  "Faixas residuais nos dados de linha?"),
                          ("Canal corregido → grillar", "Corrected channel → regrid",
                           "Canal corrigido → nova grade"))
    filters = d.after(stripes, ("6. Filtrado y realce", "6. Filtering and enhancement",
                                "6. Filtragem e realce"),
                      ("Productos según el método", "Products by method", "Produtos conforme o método"))
    interpretation = d.after(filters, ("7. Interpretación", "7. Interpretation", "7. Interpretação"),
                             ("Estructuras, fuentes o radioelementos", "Structures, sources or radioelements",
                              "Estruturas, fontes ou radioelementos"))
    potential = d.decision(interpretation, ("¿Magnetometría o gravimetría?", "Magnetics or gravity?",
                                            "Magnetometria ou gravimetria?"))
    inverse = d.after(potential, ("8. Inversión", "8. Inversion", "8. Inversão"),
                      ("Susceptibilidad, magnetización o densidad", "Susceptibility, magnetization or density",
                       "Suscetibilidade, magnetização ou densidade"))
    result = d.after(inverse, ("9. Salidas y mapas", "9. Outputs and maps", "9. Saídas e mapas"),
                     ("Capas, mapas e historial", "Layers, maps and history", "Camadas, mapas e histórico"),
                     kind="result")
    d.skip(potential, result)
    return d


def magnetic(locale, tools):
    d = Diagram(locale, tools, ("Magnetometría", "Magnetics", "Magnetometria"), (
        "Flujo magnético desde el campo observado. La nivelación por cruces requiere controles aceptados. "
        "El canal micronivelado vuelve a interpolarse. La remanencia orienta la elección de inversión.",
        "Magnetic workflow from the observed field. Crossover leveling requires accepted controls. "
        "Regrid the microleveled channel. Remanence guides the choice of inversion.",
        "Fluxo magnético desde o campo observado. O nivelamento por cruzamentos exige controles aceitos. "
        "Gere outra grade do canal micronivelado. A remanência orienta a escolha da inversão.",
    ))
    source = d.box(("Importar el levantamiento", "Import the survey", "Importar o levantamento"),
                   ("Campo, posición, reloj, fecha y líneas", "Field, position, clock, date and lines",
                    "Campo, posição, relógio, data e linhas"), kind="data")
    qc = d.after(source, "@recipe:qc",
                 ("Geometría, cobertura y banderas", "Geometry, coverage and flags",
                  "Geometria, cobertura e indicadores"))
    acquisition = d.after(qc, "@recipe:magnetic",
                          ("Base sincronizada", "Synchronized base", "Base sincronizada"),
                          ("Lag y rumbo con calibración aceptada", "Lag and heading with accepted calibration",
                           "Lag e rumo com calibração aceita"))
    igrf = d.after(acquisition, "@recipe:igrf",
                   ("Altura elipsoidal", "Ellipsoidal height", "Altura elipsoidal"),
                   ("Retirar una sola vez", "Remove only once", "Remover uma única vez"))
    accepted = d.decision(igrf, ("¿Controles aceptados?", "Accepted control lines?", "Linhas de controle aceitas?"))
    level = d.after(accepted, "@recipe:level",
                    ("Ajustar y revisar residuos de cruces", "Adjust and review crossover residuals",
                     "Ajustar e revisar resíduos nos cruzamentos"))
    grid = d.after(level, "@recipe:grid",
                   ("Campo magnético residual", "Residual magnetic field", "Campo magnético residual"))
    d.skip(accepted, grid)
    stripes = d.microlevel(grid, ("¿Franjas residuales?", "Residual striping?", "Faixas residuais?"),
                          ("Grilla de apoyo", "Support grid", "Grade de apoio"),
                          ("Publicar canal corregido", "Publish corrected channel", "Publicar canal corrigido"))
    reduction = d.after(stripes, ("RTP o RTE", "RTP or RTE", "RTP ou RTE"),
                        ("RTP estabilizada", "Stabilized RTP", "RTP estabilizada"),
                        ("RTE a baja inclinación", "RTE at low inclination", "RTE em baixa inclinação"))
    enhancement = d.after(reduction, ("Realces", "Enhancements", "Realces"), ("Ángulo Tilt · THDR · 1VD · TGA", "Tilt angle · THDR · 1VD · TGA",
                            "Ângulo Tilt · THDR · 1VD · TGA"))
    interpretation = d.after(enhancement, ("Estructuras y profundidad", "Structures and source depth",
                                           "Estruturas e profundidade"),
                             "@processing:LineamentsAlgorithm", "Euler / SPI / Werner")
    remanence = d.decision(interpretation, ("¿Remanencia importante?", "Significant remanence?",
                                            "Remanência significativa?"))
    data = ("Anomalía en receptores", "Anomaly at receivers", "Anomalia nos receptores")
    inversion = d.split(remanence, (
        ("@processing:MagneticVectorInversionAlgorithm", data),
        ("@processing:MagneticSusceptibilityInversionAlgorithm", data),
    ), (d.yes, d.no))
    d.join(inversion, ("Salidas y mapas", "Outputs and maps", "Saídas e mapas"),
           ("Grillas, lineamientos, modelos y residuos", "Grids, lineaments, models and residuals",
            "Grades, lineamentos, modelos e resíduos"), kind="result")
    return d


def gravity(locale, tools):
    d = Diagram(locale, tools, ("Gravimetría", "Gravity", "Gravimetria"), (
        "Reducción desde lecturas relativas o gravedad absoluta corregida. Las alternativas de Bouguer "
        "parten de aire libre y usan la densidad elegida. Airy se aplica a una grilla de Bouguer completa.",
        "Reduction from relative readings or corrected absolute gravity. Bouguer alternatives "
        "use the free-air anomaly and selected density. Airy uses a complete Bouguer grid.",
        "Redução desde leituras relativas ou gravidade absoluta corrigida. As alternativas "
        "Bouguer usam a anomalia ar livre e a densidade escolhida. Airy usa uma grade Bouguer completa.",
    ))
    source = d.box(("Importar el levantamiento", "Import the survey", "Importar o levantamento"),
                   ("Lecturas, coordenadas, cotas y datum", "Readings, coordinates, heights and datum",
                    "Leituras, coordenadas, cotas e datum"), kind="data")
    relative = d.decision(source, ("¿Lecturas relativas?", "Relative readings?", "Leituras relativas?"))
    inputs = d.split(relative, (
        ("@recipe:gravity_record",
         ("Red multibase si aplica", "Multi-base network if applicable", "Rede multibase se aplicável"),
         ("Eötvös solo con sensor móvil", "Eötvös for a moving sensor only", "Eötvös só com sensor móvel")),
        (("Gravedad absoluta corregida", "Corrected absolute gravity", "Gravidade absoluta corrigida"),),
    ), (d.yes, d.no))
    normal = d.join(inputs, "@recipe:gravity_normal",
                    ("Latitud geodésica", "Geodetic latitude", "Latitude geodésica"))
    free_air = d.after(normal, "@recipe:gravity_free_air",
                       ("Altura ortométrica", "Orthometric height", "Altura ortométrica"))
    density = d.after(free_air, "@recipe:gravity_density",
                      ("Ajuste sobre la anomalía de aire libre", "Fit to the free-air anomaly",
                       "Ajuste sobre a anomalia ar livre"))
    bouguer = d.split(density, (
        ("@recipe:gravity_bouguer", ("Corrección de lámina", "Slab correction", "Correção de lâmina")),
        ("@recipe:gravity_complete", ("Lámina, terreno y curvatura", "Slab, terrain and curvature",
                                      "Lâmina, terreno e curvatura")),
        ("@processing:CoastalBouguerAlgorithm",
         ("Profundidad del agua", "Water depth", "Profundidade da água"),
         ("MDE con fondo (CBA)", "Seabed DEM (CBA)", "MDE com fundo (CBA)")),
    ))
    accepted = d.join(bouguer, ("¿Controles aceptados?", "Accepted control lines?",
                                "Linhas de controle aceitas?"), kind="decision", width=570, height=77)
    level = d.after(accepted, "@recipe:level",
                    ("Usar la anomalía elegida", "Use the selected anomaly", "Usar a anomalia escolhida"))
    grid = d.after(level, "@recipe:grid",
                   ("Anomalía elegida en mGal", "Selected anomaly in mGal", "Anomalia escolhida em mGal"))
    d.skip(accepted, grid)
    stripes = d.microlevel(grid, ("¿Franjas en líneas aéreas o marinas?", "Striping on airborne or marine lines?",
                                  "Faixas em linhas aéreas ou marinhas?"),
                          ("Solo si se justifica", "Optional if warranted", "Opcional se justificável"),
                          ("Publicar canal corregido", "Publish corrected channel", "Publicar canal corrigido"))
    use_airy = d.decision(stripes, ("¿Aplicar Airy a Bouguer completa?", "Apply Airy to complete Bouguer?",
                                    "Aplicar Airy à Bouguer completa?"))
    airy = d.after(use_airy, "@processing:AiryIsostaticAnomalyAlgorithm",
                   ("Grilla de Bouguer completa + MDE", "Complete Bouguer grid + DEM",
                    "Grade Bouguer completa + MDE"))
    filters = d.after(airy, ("Realces gravimétricos", "Gravity enhancements", "Realces gravimétricos"),
                      ("Regional / residual · continuación · 1VD", "Regional / residual · continuation · 1VD",
                       "Regional / residual · continuação · 1VD"))
    d.skip(use_airy, filters)
    inversion = d.after(filters, "@processing:GravityDensityInversionAlgorithm",
                        ("Anomalía residual en receptores", "Residual anomaly at receivers",
                         "Anomalia residual nos receptores"))
    d.after(inversion, ("Salidas y mapas", "Outputs and maps", "Saídas e mapas"),
            ("Grillas, contraste de densidad e historial", "Grids, density contrast and history",
             "Grades, contraste de densidade e histórico"), kind="result")
    return d


def radiometry(locale, tools):
    d = Diagram(locale, tools, ("Radiometría aérea", "Airborne radiometry", "Radiometria aérea"), (
        "Las ventanas gamma crudas requieren una cadena de calibración. Las concentraciones publicadas "
        "se incorporan en nivelación e interpolación. El flujo termina en mapas, incluido el ternario.",
        "Raw gamma windows require a calibration chain. Published concentrations enter at leveling "
        "and gridding. The workflow ends with maps, including the ternary image.",
        "As janelas gama brutas exigem uma cadeia de calibração. As concentrações publicadas entram "
        "no nivelamento e na interpolação. O fluxo termina em mapas, incluindo o ternário.",
    ))
    source = d.box(("Importar radiometría", "Import radiometry", "Importar radiometria"),
                   ("Ventanas gamma o concentraciones", "Gamma windows or concentrations",
                    "Janelas gama ou concentrações"), kind="data")
    published = d.decision(source, ("¿Concentraciones ya publicadas?", "Published concentrations?",
                                     "Concentrações já publicadas?"))
    box = published
    for tool, *details in (
        ("rad_qc", ("Ventanas y canales auxiliares", "Windows and auxiliary channels", "Janelas e canais auxiliares")),
        ("rad_live", ("Normalizar las tasas de conteo", "Normalize count rates", "Normalizar taxas de contagem")),
        ("rad_background", ("Restar fondos calibrados", "Subtract calibrated backgrounds",
                            "Subtrair fundos calibrados")),
        ("rad_radon", ("Canal suministrado", "Supplied channel", "Canal fornecido"),
         ("O ascendente con calibración de la aeronave", "Or upward channel with aircraft-specific calibration",
          "Ou ascendente com calibração da aeronave")),
        ("rad_stripping", ("Corregir solapamiento de ventanas", "Correct window overlap",
                           "Corrigir sobreposição de janelas")),
        ("rad_height", ("Ajustar al despeje STP de referencia", "Adjust to reference STP clearance",
                        "Ajustar à altura STP de referência")),
        ("rad_concentration", ("K (%) · eTh y eU (ppm)", "K (%) · eTh and eU (ppm)", "K (%) · eTh e eU (ppm)")),
        ("rad_ratios", ("eU/eTh · eU/K · eTh/K", "eU/eTh · eU/K · eTh/K", "eU/eTh · eU/K · eTh/K")),
    ):
        box = d.after(box, f"@recipe:{tool}", *details)
    level = d.after(box, "@recipe:level",
                    ("Si hay controles aceptados", "If accepted controls are available", "Se houver controles aceitos"))
    d.skip(published, level, on_yes=True)
    smooth = d.after(level, ("Suavizado por línea", "Along-line smoothing", "Suavização por linha"),
                     ("Opcional · Hann, media móvil o Savitzky–Golay",
                      "Optional · Hann, moving average or Savitzky–Golay",
                      "Opcional · Hann, média móvel ou Savitzky–Golay"))
    grid = d.after(smooth, "@recipe:grid",
                   ("Malla y soporte común para K/eTh/eU", "Common grid and support for K/eTh/eU",
                    "Malha e suporte comum para K/eTh/eU"))
    ternary = d.after(grid, "@processing:RadiometryTernaryAlgorithm",
                      ("K en rojo · eTh en verde · eU en azul", "K red · eTh green · eU blue",
                       "K em vermelho · eTh em verde · eU em azul"))
    d.after(ternary, ("Historial y mapas", "History and maps", "Histórico e mapas"),
            ("GeoTIFF y receta del ternario", "GeoTIFF and ternary recipe", "GeoTIFF e receita do ternário"),
            kind="result")
    return d


def products():
    tools = json.loads(CATALOG.read_text(encoding="utf-8"))["tools"]
    builders = (overview, magnetic, gravity, radiometry)
    return {
        IMAGES / f"{locale}-workflow-{method}.svg": build(locale, tools).render().encode("utf-8")
        for locale in LOCALES
        for method, build in zip(METHODS, builders)
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report missing or stale diagrams without writing.")
    args = parser.parse_args(argv)
    stale = []
    for path, expected in products().items():
        if args.check:
            if not path.is_file() or path.read_bytes() != expected:
                stale.append(path)
        else:
            path.write_bytes(expected)
    for path in stale:
        print(f"Missing or stale: {path.relative_to(ROOT).as_posix()}")
    return bool(stale)


if __name__ == "__main__":
    raise SystemExit(main())
