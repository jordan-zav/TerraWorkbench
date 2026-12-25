"""Processing adapter for the same workspace recipe used by the chain editor."""

import json
from pathlib import Path

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputFile,
    QgsProcessingParameterFile,
)

from .base import ProcessingAlgorithmBase
from ..terraworkbench_core.survey_store import SurveyStore
from ..qgis_plugin.catalog_recipes import run_survey_job
from ..ui.i18n import language


def tr(en, es, pt):
    return {"en": en, "es": es, "pt": pt}.get(language(), en)


class SurveyJobAlgorithm(ProcessingAlgorithmBase):
    def name(self):
        return "survey_job"

    def displayName(self):
        return tr(
            "Connected survey workspace job",
            "Trabajo conectado del levantamiento",
            "Trabalho conectado do levantamento",
        )

    def group(self):
        return tr(
            "Survey data preparation",
            "Preparación de levantamientos",
            "Preparação de levantamentos",
        )

    def groupId(self):
        return "survey_data_preparation"

    def createInstance(self):
        return type(self)()

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterFile(
                "WORKSPACE",
                tr(
                    "Survey workspace folder",
                    "Carpeta del workspace",
                    "Pasta do workspace",
                ),
                behavior=QgsProcessingParameterFile.Behavior.Folder,
            )
        )
        self.addParameter(
            QgsProcessingParameterFile(
                "RECIPE",
                tr(
                    "Reviewed workspace recipe",
                    "Receta revisada del workspace",
                    "Receita revisada do workspace",
                ),
                extension="json",
            )
        )
        self.addOutput(
            QgsProcessingOutputFile(
                "JOB",
                tr(
                    "Recorded job and channel versions",
                    "Trabajo y versiones de canales registrados",
                    "Trabalho e versões de canais registrados",
                ),
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        try:
            store = SurveyStore(
                self.parameterAsString(parameters, "WORKSPACE", context)
            )
            recipe = Path(
                self.parameterAsString(parameters, "RECIPE", context)
            ).resolve()
            if not recipe.is_relative_to(store.root):
                raise ValueError(
                    "Select a reviewed recipe saved inside this workspace."
                )
            plan = json.loads(recipe.read_text(encoding="utf-8"))
            record, path = run_survey_job(
                store,
                plan,
                canceled=feedback.isCanceled,
                progress=lambda fraction, step: feedback.setProgress(fraction * 100),
            )
            feedback.pushInfo(str(record["id"]))
            return {"JOB": str(path)}
        except Exception as error:
            raise QgsProcessingException(str(error)) from error

    def shortHelpString(self):
        return tr(
            "Run the exact reviewed channel versions and backward references saved by the workspace chain editor. Raw channels and prior runs are preserved. Review QC and inversion stopping diagnostics separately from execution success. A magnetic level step can select variable along-line correction with a common-datum observation height in metres. Inspect the nested control holdout and the correction channel.",
            "Ejecuta las versiones revisadas y referencias a pasos previos guardadas por el editor del workspace. Se conservan originales y trabajos anteriores. Revisa el QC y la parada de inversión por separado del éxito de ejecución. La nivelación magnética admite corrección variable a lo largo de la línea con cotas de observación en metros y datum común. Revisa la reserva anidada de controles y el canal de corrección.",
            "Executa as versões revisadas e referências às etapas anteriores salvas pelo editor do workspace. Originais e trabalhos anteriores são preservados. Revise QC e parada da inversão separadamente do sucesso da execução. O nivelamento magnético admite correção variável ao longo da linha com altitudes de observação em metros e datum comum. Revise a reserva aninhada de controles e o canal de correção.",
        )
