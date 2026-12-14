"""Native Qt desktop views."""

from .import_dialogs import (
    AppendSurveyDialog,
    ChannelCalculatorDialog,
    ChannelStatsDialog,
    TextImportWizardDialog,
)
from .layer_panel import LayerPanelDock
from .map_canvas import MapCanvasWidget
from .profile_dock import ProfileDockWidget, ProfileSurvey
from .workspace_panel import (
    SurveyTableView,
    VirtualSurveyTableModel,
    WorkspaceExplorerWidget,
)

__all__ = [
    "AppendSurveyDialog",
    "ChannelCalculatorDialog",
    "ChannelStatsDialog",
    "LayerPanelDock",
    "MapCanvasWidget",
    "ProfileDockWidget",
    "ProfileSurvey",
    "SurveyTableView",
    "TextImportWizardDialog",
    "VirtualSurveyTableModel",
    "WorkspaceExplorerWidget",
]
