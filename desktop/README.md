# TerraWorkbench Desktop

[English](INSTALL.md) · [Español](INSTALL.es.md) · [Português](INSTALL.pt.md)

Standalone Qt6 interface using the QGIS-independent TerraWorkbench Core. Install version 1.3.1 from the [coordinated GitHub release](https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.3.1).
Python 3.10 or newer is required; Python 3.11 or newer is needed for the optional
inversion and lineaments engines. QGIS is not required.

Build compatible Core and Desktop wheels from the same checkout and install them
in a fresh virtual environment. See the installation guides for commands, extras,
offline resources and diagnostics. The installed commands are
terraworkbench-desktop and tw-desktop; both accept --help, --version and --check.

The wheel includes the practical handbook in English, Spanish and Portuguese and
the CC0 synthetic examples. Raster and survey examples require the io extra.
The physics and 3d extras enable additional engines; the base installation does
not include these optional capabilities. Desktop is separate from the QGIS ZIP.

License: GPL-3.0-or-later. Synthetic data: CC0-1.0, as recorded in their manifest.

Desktop quick start with CC0 data, linked map/profile/table selection and PNG export:
[English](QUICKSTART.md) · [Español](QUICKSTART.es.md) · [Português](QUICKSTART.pt.md).
