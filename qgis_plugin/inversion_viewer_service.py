"""Main-thread bridge between Processing completion and the viewer dock."""

from pathlib import Path

_open_viewer = None
_messages = []


def register_viewer(callback):
    """Install a host-owned opener; disconnect completion buttons on unload."""
    global _open_viewer
    _open_viewer = callback
    if callback is None:
        for bar, item in _messages:
            try:
                bar.popWidget(item)
            except RuntimeError:
                pass  # A user may already have dismissed this message.
        _messages.clear()


def open_inversion_3d(viewer, *, drape=None):
    """Open settings for the loaded result, optionally supplying a core DrapeGrid."""
    from ..ui.i18n import translate
    from ..ui.inversion_3d import Inversion3DDialog

    if viewer.model is None:
        return None
    dialog = next((item for item in viewer.scene_dialogs if not item.disposed), None)
    if dialog is None:
        dialog = Inversion3DDialog(viewer)
        viewer.scene_dialogs.append(dialog)
    if drape is not None:
        dialog.drape = drape
    dialog.setWindowTitle(translate("View in 3D"))
    dialog.show()
    dialog.raise_()
    return dialog


def offer_result(folder):
    """Offer a nonmodal open button after a completed inversion, if QGIS has UI."""
    if _open_viewer is None:
        return
    from qgis.utils import iface
    if iface is None:
        return
    path = next((Path(folder) / name for name in ("inversion_model.npz", "joint_inversion_model.npz") if (Path(folder) / name).is_file()), None)
    if path is None:
        return
    from ..ui.inversion_viewer import create_result_offer
    _messages.append(create_result_offer(iface, path, lambda selected: _open_viewer(selected) if _open_viewer else None))
