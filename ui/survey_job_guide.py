"""Review a guided chain through the normal connected survey step dialogs."""

from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .survey_job_dialog import SurveyStepDialog, job_error
from .survey_job_guide_inputs import APPLIED, DATE, GuideContext, GuideOptions
from .survey_job_templates import ADD, METHODS, RTE, RTP, guided_steps
from .survey_sheet import tr
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.survey_jobs import create_survey_job


RECOMMENDED = ("Recommended", "Recomendado", "Recomendado")
OPTIONAL = ("Optional", "Opcional", "Opcional")
MISSING = ("Missing", "Falta", "Falta")
REQUIREMENTS = ("Requirements", "Requisitos", "Requisitos")
def wrapped(text):
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def buttons(dialog, layout, accept, cancel):
    box = QDialogButtonBox()
    ok = box.addButton(tr(*accept), qt_enum(QDialogButtonBox, "ButtonRole", "AcceptRole"))
    box.addButton(tr(*cancel), qt_enum(QDialogButtonBox, "ButtonRole", "RejectRole"))
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    layout.addWidget(box)
    return ok


class GuidedChecklist(QDialog):
    def __init__(self, owner, method):
        super().__init__(owner)
        self.owner, self.method = owner, method
        self.setWindowTitle(tr(*ADD).rstrip("…") + " · " + tr(*METHODS[method]))
        self.resize(700, 660)
        self.context = GuideContext(owner, method, GuideOptions())
        self.wanted = {}
        self.checked = []
        self.selection = {}
        layout = QVBoxLayout(self)
        settings = QFormLayout()
        layout.addLayout(settings)
        self.source = QComboBox()
        self.moving = QCheckBox(tr("Acquired on moving lines", "Adquirido en líneas móviles",
                                   "Adquirido em linhas móveis"))
        self.residual_field = QCheckBox(tr("The input field already has IGRF removed",
                                          "El campo de entrada ya tiene el IGRF retirado",
                                          "O campo de entrada já tem o IGRF removido"))
        self.inclination = QLineEdit()
        self.dem = ""
        if method == "gravity":
            self.source_choices(settings, ("Gravity observations", "Observaciones de gravedad", "Observações de gravidade"), (
                ("relative", ("Relative meter readings", "Lecturas relativas de gravímetro", "Leituras relativas de gravímetro")),
                ("absolute", ("Absolute gravity", "Gravedad absoluta", "Gravidade absoluta")),
            ))
            settings.addRow(self.moving)
            self.dem_button = QPushButton()
            self.dem_button.clicked.connect(self.pick_dem)
            self.dem_button.setText(tr("Choose DEM (optional)…", "Elegir MDE (opcional)…", "Escolher MDE (opcional)…"))
            settings.addRow(self.dem_button)
            from .terrain_quality import terrain_quality_note

            settings.addRow(wrapped(terrain_quality_note()))
        elif method == "radiometry":
            self.source_choices(settings, ("Radiometric observations", "Observaciones radiométricas",
                                           "Observações radiométricas"), (
                ("raw", ("Raw count-rate windows", "Ventanas crudas de tasas", "Janelas brutas de taxas")),
                ("published", ("Published concentrations", "Concentraciones publicadas", "Concentrações publicadas")),
            ))
        else:
            settings.addRow(self.residual_field)
            if hasattr(owner, "open_survey_advice"):
                advice = QPushButton(tr("Survey QC…", "Control de calidad…", "Controle de qualidade…"))
                advice.clicked.connect(owner.open_survey_advice)
                settings.addRow(advice)
            self.inclination.setPlaceholderText(tr("Optional", "Opcional", "Opcional"))
            settings.addRow(tr("Field inclination (degrees, down positive)", "Inclinación del campo (grados, positiva abajo)",
                               "Inclinação do campo (graus, positiva para baixo)"), self.inclination)
        layout.addWidget(wrapped(tr(
            "Select the steps to review in order. Each step requires separate confirmation.",
            "Selecciona los pasos que revisarás en orden. Cada paso requiere confirmación por separado.",
            "Selecione as etapas para revisar em ordem. Cada etapa exige confirmação separada.",
        )))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        self.items = QVBoxLayout(page)
        scroll.setWidget(page)
        layout.addWidget(scroll)
        self.continue_button = buttons(self, layout, ("Review selected steps", "Revisar pasos seleccionados",
                                                       "Revisar etapas selecionadas"),
                                      ("Cancel", "Cancelar", "Cancelar"))
        self.source.currentIndexChanged.connect(self.rebuild)
        self.moving.toggled.connect(self.refresh)
        self.residual_field.toggled.connect(self.refresh)
        self.inclination.textChanged.connect(self.refresh)
        self.rebuild()

    def source_choices(self, layout, label, options):
        self.source.addItem(tr("Choose the input type", "Elige el tipo de entrada", "Escolha o tipo de entrada"), "")
        for value, labels in options:
            self.source.addItem(tr(*labels), value)
        layout.addRow(tr(*label), self.source)

    def options(self):
        try:
            inclination = float(self.inclination.text().replace(",", "."))
            if not -90 <= inclination <= 90:
                inclination = None
        except ValueError:
            inclination = None
        return GuideOptions(self.source.currentData() or "", self.moving.isChecked(), self.dem,
                            self.residual_field.isChecked(), inclination)

    def pick_dem(self):
        path, _ = QFileDialog.getOpenFileName(self, self.dem_button.text())
        if path:
            self.dem = path
            self.dem_button.setText(tr("Change DEM…", "Cambiar MDE…", "Trocar MDE…"))
            self.dem_button.setToolTip(Path(path).name)
            self.refresh()

    def rebuild(self):
        while self.items.count():
            widget = self.items.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        self.selection.clear()
        source = self.options().source
        self.entries = guided_steps(self.method, source) if source or self.method == "magnetic" else ()
        for entry in self.entries:
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 2, 0, 2)
            check = QCheckBox()
            description = wrapped("")
            layout.addWidget(check)
            layout.addWidget(description, 1)
            self.items.addWidget(row)
            self.selection[entry.key] = check, description
            check.toggled.connect(lambda checked, key=entry.key: self.toggle(key, checked))
        self.items.addStretch()
        self.refresh()

    def toggle(self, key, checked):
        self.wanted[key] = checked
        self.refresh()

    def refresh(self):
        self.context.options = self.options()
        previous = list(self.owner.steps)
        accepted = {}
        self.checked = []
        for number, entry in enumerate(self.entries, 1):
            proposal = self.context.propose(entry, previous, accepted)
            check, description = self.selection[entry.key]
            checked = not proposal.missing and self.wanted.get(entry.key, entry.recommended)
            check.blockSignals(True)
            check.setChecked(checked)
            check.setEnabled(not proposal.missing)
            check.blockSignals(False)
            heading = f"{number}. {proposal.title} · " + tr(*(RECOMMENDED if entry.recommended else OPTIONAL))
            check.setAccessibleName(heading)
            text = heading + "\n" + tr(*entry.reason)
            if proposal.missing:
                marker = REQUIREMENTS if tr(*APPLIED) in proposal.missing else MISSING
                text += "\n" + tr(*marker) + " · " + ", ".join(dict.fromkeys(proposal.missing))
            description.setText(text)
            if checked:
                self.checked.append(entry)
                provisional = proposal.preview(f"guide_preview_{number}", entry.operation)
                previous.append(provisional)
                accepted[entry.key] = provisional
        self.continue_button.setEnabled(bool(self.checked))


SKIP = ("Skip", "Omitir", "Pular")
STOP = ("Stop", "Detener", "Parar")
ACCEPT = ("Accept step", "Aceptar paso", "Aceitar etapa")
DISCARD = ("Discard steps added by the guide", "Descartar pasos añadidos por la guía",
           "Descartar etapas adicionadas pelo guia")


def apply_proposal(dialog, proposal):
    for name, value in proposal.parameters.items():
        if name == "wavelength":
            continue
        widget = dialog.parameters.get(name)
        if isinstance(widget, QComboBox):
            index = widget.findData(value)
            widget.setCurrentIndex(index)
        elif isinstance(widget, QLineEdit):
            widget.setText(str(value))
        elif widget is not None:
            widget.setValue(value)
    for role, widget in dialog.fields.items():
        channel = proposal.channels.get(role)
        widget.setCurrentIndex(widget.findData(channel))
    if proposal.parameters.get("product") in (RTP, RTE):
        dialog.filter_editors["FIELD_MODE"][0].setText("0")
        dialog.filter_editors["INCLINATION"][0].setText(str(proposal.parameters["inclination"]))
    wavelength = proposal.parameters.get("wavelength")
    if wavelength is not None and "WAVELENGTH" in dialog.filter_editors:
        dialog.filter_editors["WAVELENGTH"][0].setText(str(wavelength))


def review_step(owner, context, item, proposal, position, total):
    dialog = SurveyStepDialog(owner, item.operation, owner.steps)
    dialog.setWindowTitle(proposal.title)
    progress = tr("Step {step} of {total}", "Paso {step} de {total}",
                  "Etapa {step} de {total}").format(step=position, total=total)
    dialog.outer.insertWidget(0, wrapped(progress + " · " + tr(*item.reason)))
    warning = wrapped(tr(*MISSING) + " · " + ", ".join(dict.fromkeys(proposal.missing))
                      if proposal.missing else "")
    warning.setVisible(bool(proposal.missing))
    dialog.outer.insertWidget(1, warning)
    apply_proposal(dialog, proposal)
    dialog.buttons.clear()
    ok = dialog.buttons.addButton(tr(*ACCEPT), qt_enum(QDialogButtonBox, "ButtonRole", "ActionRole"))
    skip = dialog.buttons.addButton(tr(*SKIP), qt_enum(QDialogButtonBox, "ButtonRole", "ActionRole"))
    dialog.buttons.addButton(tr(*STOP), qt_enum(QDialogButtonBox, "ButtonRole", "RejectRole"))
    skip.clicked.connect(lambda: dialog.done(2))
    step = None

    def accept_step():
        nonlocal step
        try:
            candidate = dialog.step(owner.next_step_id())
            if item.operation == "igrf":
                if context.options.residual_field or context.removed_igrf(candidate["channels"].get("value"), owner.steps):
                    raise ValueError(tr(*APPLIED))
                if not candidate["channels"].get("date") and not candidate["parameters"].get("date"):
                    raise ValueError(tr(*MISSING) + " · " + tr(*DATE))
            create_survey_job(owner.store, owner.database, [*owner.steps, candidate])
        except (ValueError, TypeError, OSError) as error:
            warning.setText(job_error(error))
            warning.show()
            return
        step = candidate
        dialog.accept()

    ok.clicked.connect(accept_step)
    result = dialog.exec()
    dialog.deleteLater()
    return result, step


def keep_steps(owner, count):
    dialog = QDialog(owner)
    dialog.setWindowTitle(tr(*STOP))
    layout = QVBoxLayout(dialog)
    layout.addWidget(wrapped(tr(
        "{count} steps were accepted in this guide.", "Se aceptaron {count} pasos en esta guía.",
        "{count} etapas foram aceitas neste guia.",
    ).format(count=count)))
    box = QDialogButtonBox()
    box.addButton(tr("Keep accepted steps", "Conservar los pasos aceptados", "Manter as etapas aceitas"),
                  qt_enum(QDialogButtonBox, "ButtonRole", "AcceptRole"))
    discard = box.addButton(tr(*DISCARD), qt_enum(QDialogButtonBox, "ButtonRole", "ActionRole"))
    box.accepted.connect(dialog.accept)
    discard.clicked.connect(lambda: dialog.done(2))
    layout.addWidget(box)
    return dialog.exec() != 2


def review_chain(owner, method):
    checklist = GuidedChecklist(owner, method)
    result = checklist.exec()
    items, context = checklist.checked, checklist.context
    checklist.deleteLater()
    if not result:
        return
    first = len(owner.steps)
    accepted = {}
    for position, item in enumerate(items, 1):
        proposal = context.propose(item, owner.steps, accepted)
        result, step = review_step(owner, context, item, proposal, position, len(items))
        if step:
            owner.steps.append(step)
            accepted[item.key] = step
            owner.update_steps()
        elif result != 2:
            if accepted and not keep_steps(owner, len(accepted)):
                del owner.steps[first:]
                owner.update_steps()
            break
