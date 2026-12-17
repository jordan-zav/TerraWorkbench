"""Ordered guided survey steps and localized review notes."""

from dataclasses import dataclass


ADD = ("Add guided chain…", "Añadir cadena guiada…", "Adicionar cadeia guiada…")

METHODS = {
    "magnetic": ("Magnetometry", "Magnetometría", "Magnetometria"),
    "gravity": ("Gravimetry", "Gravimetría", "Gravimetria"),
    "radiometry": ("Radiometry", "Radiometría", "Radiometria"),
}
RTP = "terraworkbench:reduction_to_pole_igrf"
RTE = "terraworkbench:reduction_to_equator"
REGIONAL = "terraworkbench:gaussian_lowpass"
RESIDUAL = "terraworkbench:gaussian_highpass"
# The guide uses a conservative cutoff; the operator reviews field direction and stability.
LOW_INCLINATION = 20
ELEMENTS = {"k": "K", "th": "eTh", "u": "eU"}


@dataclass(frozen=True)
class GuidedStep:
    key: str
    operation: str
    reason: tuple[str, str, str]
    recommended: bool = True
    title: tuple[str, str, str] | None = None
    component: str | None = None


def step(operation, en, es, pt, *, key=None, **options):
    return GuidedStep(key or operation, operation, (en, es, pt), **options)


LEVEL = step("level", "Use accepted crossings to estimate line offsets.",
             "Usa cruces aceptados para estimar ajustes entre líneas.",
             "Use cruzamentos aceitos para estimar ajustes entre linhas.")
GRID = step("grid", "Interpolate within the survey's spatial support.",
            "Interpola dentro del soporte espacial del levantamiento.",
            "Interpole dentro do suporte espacial do levantamento.")
MICRO = step("microlevel", "Check flight-line stripes before removing short across-line wavelengths.",
             "Comprueba las franjas de vuelo antes de retirar longitudes de onda transversales cortas.",
             "Verifique as faixas de voo antes de remover comprimentos de onda transversais curtos.",
             recommended=False)

MAGNETIC = (
    step("qc", "Flag gaps, turns and acquisition problems before processing.",
         "Marca huecos, giros y problemas de adquisición antes de procesar.",
         "Sinalize lacunas, curvas e problemas de aquisição antes de processar."),
    step("magnetic", "Review the base reference, timing and heading corrections.",
         "Revisa la referencia de base y las correcciones de tiempo y rumbo.",
         "Revise a referência de base e as correções de tempo e rumo."),
    step("igrf", "Remove the dated main field once, using ellipsoidal heights.",
         "Retira una sola vez el campo principal por fecha, con alturas elipsoidales.",
         "Remova uma única vez o campo principal por data, com altitudes elipsoidais."),
    LEVEL, GRID, MICRO,
    step("grid", "Interpolate the corrected channel to check support and residual stripes.",
         "Interpola el canal corregido para comprobar el soporte y las franjas residuales.",
         "Interpole o canal corrigido para verificar o suporte e as faixas residuais.",
         key="regrid", title=("Grid the corrected channel", "Interpolar el canal corregido", "Interpolar o canal corrigido")),
    step("filter", "Review the field direction and the stability of the magnetic reduction.",
         "Revisa la dirección del campo y la estabilidad de la reducción magnética.",
         "Revise a direção do campo e a estabilidade da redução magnética.", key="reduction"),
    step("filter", "Use the total gradient amplitude (TGA) to highlight anomaly gradients.",
         "Usa la amplitud del gradiente total (TGA) para resaltar gradientes de las anomalías.",
         "Use a amplitude do gradiente total (TGA) para realçar gradientes das anomalias.", key="enhancement",
         title=("Enhancement (TGA)", "Realce (TGA)", "Realce (TGA)")),
)

GRAVITY = (
    step("gravity_record", "Tie relative readings to a base and review drift, tide and motion.",
         "Vincula las lecturas relativas a una base y revisa deriva, marea y movimiento.",
         "Vincule as leituras relativas a uma base e revise deriva, maré e movimento."),
    step("gravity_normal", "Compute the GRS80 reference at each geodetic latitude.",
         "Calcula la referencia GRS80 en cada latitud geodésica.",
         "Calcule a referência GRS80 em cada latitude geodésica."),
    step("gravity_free_air", "Compare observations with normal gravity and account for observation height.",
         "Compara las observaciones con la gravedad normal y considera la altura de observación.",
         "Compare as observações com a gravidade normal e considere a altitude de observação."),
    step("gravity_density", "Inspect the estimate and its relief dependence when reviewing Bouguer density.",
         "Consulta la estimación y su dependencia del relieve al revisar la densidad de Bouguer.",
         "Confira a estimativa e sua dependência do relevo ao revisar a densidade Bouguer."),
    step("gravity_bouguer", "Remove the modeled slab effect with a reviewed density.",
         "Retira el efecto de la lámina calculado con una densidad revisada.",
         "Remova o efeito da placa calculado com uma densidade revisada."),
    step("gravity_complete", "Account for relief and curvature using a compatible elevation model.",
         "Considera el relieve y la curvatura con un modelo de elevación compatible.",
         "Considere o relevo e a curvatura com um modelo de elevação compatível."),
    LEVEL, GRID, MICRO,
    step("filter", "Estimate the long-wavelength component of the anomaly grid.",
         "Estima la componente de longitud de onda larga de la grilla de anomalía.",
         "Estime a componente de comprimento de onda longo da grade de anomalia.", key="regional",
         title=("Regional anomaly", "Anomalía regional", "Anomalia regional")),
    step("filter", "Review shorter wavelengths using the same input grid and cutoff as the regional.",
         "Revisa las longitudes de onda cortas con la misma grilla de entrada y corte del regional.",
         "Revise os comprimentos de onda curtos com a mesma grade de entrada e corte da regional.",
         key="residual", title=("Residual anomaly", "Anomalía residual", "Anomalia residual")),
)

RAD_RAW = (
    step("rad_qc", "Flag invalid energy windows and samples.",
         "Marca ventanas de energía y muestras inválidas.",
         "Sinalize janelas de energia e amostras inválidas."),
    step("rad_live", "Correct rates for time when the detector could not count.",
         "Corrige las tasas por el tiempo en que el detector no pudo contar.",
         "Corrija as taxas pelo tempo em que o detector não pôde contar."),
    step("rad_background", "Subtract aircraft and cosmic contributions.",
         "Resta los aportes de la aeronave y del fondo cósmico.",
         "Subtraia as contribuições da aeronave e do fundo cósmico."),
    step("rad_radon", "Remove airborne radon using a supplied channel or calibrated upward detector.",
         "Retira el radón atmosférico con un canal suministrado o un detector ascendente calibrado.",
         "Remova o radônio atmosférico com um canal fornecido ou detector ascendente calibrado."),
    step("rad_stripping", "Separate overlapping contributions to the energy windows.",
         "Separa los aportes solapados en las ventanas de energía.",
         "Separe as contribuições sobrepostas nas janelas de energia."),
    step("rad_height", "Correct attenuation to the calibration clearance under STP.",
         "Corrige la atenuación al despeje de calibración en STP.",
         "Corrija a atenuação para a altura de calibração em STP."),
    step("rad_concentration", "Convert corrected rates to concentrations with calibration sensitivities.",
         "Convierte las tasas corregidas en concentraciones con sensibilidades de calibración.",
         "Converta as taxas corrigidas em concentrações usando sensibilidades de calibração."),
)


def element_steps(base, title):
    return tuple(GuidedStep(f"{base.key}_{key}", base.operation, base.reason,
                            base == LEVEL or key == "k",
                            tuple(label.format(symbol) for label in title), key)
                 for key, symbol in ELEMENTS.items())


RADIOMETRY = (
    step("rad_ratios", "Review ratio masks and low denominators before interpretation.",
         "Revisa las máscaras de razones y los denominadores bajos antes de interpretar.",
         "Revise as máscaras das razões e os denominadores baixos antes de interpretar."),
    *element_steps(LEVEL, ("Level {}", "Nivelar {}", "Nivelar {}")),
    *element_steps(GRID, ("Grid {}", "Interpolar {}", "Interpolar {}")),
    step("grid", "Map K in red, eTh in green and eU in blue on common support.",
         "Representa K en rojo, eTh en verde y eU en azul sobre un soporte común.",
         "Represente K em vermelho, eTh em verde e eU em azul no suporte comum.", key="ternary"),
)


def guided_steps(method, source_type):
    if method == "magnetic":
        return MAGNETIC
    if method == "gravity":
        return tuple(step for step in GRAVITY if step.key != "gravity_record" or source_type == "relative")
    return (RAD_RAW if source_type == "raw" else ()) + RADIOMETRY
