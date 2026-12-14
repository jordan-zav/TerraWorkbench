"""Compatibility import for the core microleveling kernel."""

if __package__ == "qgis_plugin":
    from terraworkbench_core.microlevel import microlevel_grid
else:
    from ..terraworkbench_core.microlevel import microlevel_grid

__all__ = ["microlevel_grid"]
