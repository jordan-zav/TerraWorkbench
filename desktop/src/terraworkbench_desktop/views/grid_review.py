"""Review the active Desktop raster using ordered survey traces from a recipe."""

from PySide6.QtWidgets import QDialog, QFileDialog, QLabel, QMessageBox, QVBoxLayout

from ..engine.colormaps import _hillshade
from ..engine.i18n import tr


def open_grid_review(parent, layer):
    recipe, _ = QFileDialog.getOpenFileName(parent, tr("grid.review.title"), "", "JSON (*.json)")
    if not recipe:
        return
    try:
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from terraworkbench_core.cli import _read
        from terraworkbench_core.grid_check_files import read_grid
        from terraworkbench_core.grid_review import review_grid
        from terraworkbench_core.grid_review_figure import review_figure

        options = _read(recipe)
        options.update(read_grid(layer.path, unit=layer.unit or None))
        result = review_grid(**options, hillshade=_hillshade)
        titles = (
            tr("grid.review.along", angle=result["along_azimuth"]),
            tr("grid.review.across", angle=result["across_azimuth"]),
            tr("grid.review.derivative"),
        )
        figure = review_figure(result, titles)
    except (ImportError, TypeError, ValueError, OSError, RuntimeError, KeyError) as error:
        QMessageBox.warning(parent, tr("grid.review.title"), str(error))
        return
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("grid.review.title"))
    layout = QVBoxLayout(dialog)
    layout.addWidget(FigureCanvasQTAgg(figure))
    coverage = QLabel(tr("grid.review.coverage", **result))
    layout.addWidget(coverage)
    guidance = QLabel(tr("grid.review.guidance"))
    guidance.setOpenExternalLinks(True)
    guidance.setWordWrap(True)
    layout.addWidget(guidance)
    dialog.resize(1180, 540)
    dialog.exec()
