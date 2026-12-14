"""Desktop entry points with dependency checks that never import Qt."""

import sys

DEPENDENCIES = ("PySide6", "terraworkbench_core", "pyarrow", "rasterio", "pyproj",
                "harmonica", "simpeg", "pyvista")


def desktop_version():
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version("terraworkbench-desktop")
    except PackageNotFoundError:
        try:
            from . import __version__
        except ImportError:
            from terraworkbench_core import __version__
        return __version__


def _check():
    from importlib.util import find_spec

    lines = ["+--------------------------------+", "|     TerraWorkbench Desktop    |", "+--------------------------------+"]
    lines.extend(f"  {module:<22} {'available' if find_spec(module) else 'missing'}" for module in DEPENDENCIES)
    print("\n".join(lines))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv == ["--check"]:
        _check()
        return 0

    import argparse
    parser = argparse.ArgumentParser(prog="terraworkbench-desktop")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--workspace")
    parser.add_argument("--raster")
    parser.add_argument("--lang", choices=("en", "es", "pt"), default="en")
    parser.add_argument("--theme", choices=("dark", "light"), default="dark")
    args = parser.parse_args(argv)
    if args.version:
        print(desktop_version())
    if args.check:
        _check()
    if args.version or args.check:
        return 0

    from PySide6.QtWidgets import QApplication
    from .main_window import TerraWorkbenchMainWindow

    app = QApplication.instance() or QApplication([])
    window = TerraWorkbenchMainWindow(language=args.lang, theme=args.theme)
    if args.workspace:
        window.open_workspace(args.workspace)
    if args.raster:
        window.open_raster(args.raster)
    window.show()
    return app.exec()
