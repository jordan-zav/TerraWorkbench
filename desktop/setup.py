"""Bundle only the public runtime resources, also when building from an sdist."""

import json
from pathlib import Path
from shutil import copy2

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

HERE = Path(__file__).resolve().parent
BUNDLED = Path("src/terraworkbench_desktop/_resources")


def resources():
    bundled = HERE / BUNDLED
    if bundled.is_dir():
        return [(path, path.relative_to(bundled)) for path in sorted(bundled.rglob("*"))
                if path.is_file()]
    root = HERE.parent
    # Explicit public files: never recursively copy the repository documentation.
    public = set((root / "public_manifest.txt").read_text(encoding="utf-8").splitlines())
    names = [f"docs/handbook/{lang}/handbook.md" for lang in ("en", "es", "pt")]
    names += [f"docs/guides/{lang}/potential_structure.md" for lang in ("en", "es", "pt")]
    sample_manifest = "sample_data/synthetic/manifest.json"
    names += ["sample_data/README.md", sample_manifest]
    names += [f"sample_data/workflows/{name}" for name in (
        "gravity_layer.json", "magnetic_profile_chain.json", "variogram_kriging_chain.json",
    )]
    manifest = json.loads((root / sample_manifest).read_text(encoding="utf-8"))
    names += [f"sample_data/synthetic/{name}" for name in manifest["files"]]
    names += ["desktop/README.md"]
    names += ["ui/potential_forward_editor.py", "metadata.txt"]
    names += [f"qgis_plugin/{name}" for name in (
        "__init__.py", "geosoft_bridge.py", "gdb_archive_gx.py", "geosoft_runtime.py",
        "gx_runtime_setup.py", "gx_runtime_check.py", "metadata_utils.py", "geosoft_grid.py", "grid_drop.py",
    )]
    names += [f"docs/guides/{lang}/potential_forward.md" for lang in ("en", "es", "pt")]
    names += [f"docs/guides/images/potential-forward-desktop-{lang}.png" for lang in ("en", "es", "pt")]
    names += ["docs/validation/measured_gradiometry_inventory.md"]
    names += ["ui/inversion_transect.py"]
    names += [f"docs/guides/{lang}/inversion_transect.md" for lang in ("en", "es", "pt")]
    names += [name for name in sorted(public)
              if name.startswith("docs/guides/assets/transect/")]
    names += [f"desktop/{guide}{locale}.md" for guide in ("INSTALL", "QUICKSTART")
              for locale in ("", ".es", ".pt")]
    names += [name for name in sorted(public)
              if name.startswith("desktop/images/quickstart/") and name.endswith(".png")]
    names += [name for name in sorted(public)
              if name.startswith("docs/guides/assets/potential_structure/")
              and Path(name).suffix in (".png", ".json", ".tif")]
    for name in names:
        if name not in public:
            raise ValueError(f"Desktop resource is outside the public manifest: {name}")
    return [(root / name, Path(name)) for name in names]


def copy_resources(destination):
    for source, relative in resources():
        target = Path(destination) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(source, target)


class BuildPy(build_py):
    def run(self):
        super().run()
        copy_resources(Path(self.build_lib) / "terraworkbench_desktop/_resources")


class Sdist(sdist):
    def make_release_tree(self, base_dir, files):
        super().make_release_tree(base_dir, files)
        copy_resources(Path(base_dir) / BUNDLED)


setup(cmdclass={"build_py": BuildPy, "sdist": Sdist})
