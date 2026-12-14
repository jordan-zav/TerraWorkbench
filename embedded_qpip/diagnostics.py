"""Functional dependency checks and conservative MIRAGE installation planning."""

from dataclasses import dataclass
from importlib import import_module, metadata
import sys

from packaging.requirements import Requirement


MIRAGE_REQUIREMENTS = (
    "mirage-geo==1.4.1", "numpy>=1.26,<3", "scipy>=1.11,<2", "scikit-image>=0.22,<0.27",
    "pyproj>=3.6,<4", "shapely>=2,<3",
)
IMPORT_NAMES = {"scikit-image": "skimage", "mirage-geo": "mirage",
                "pywavelets": "pywt", "scikit-learn": "sklearn"}


@dataclass(frozen=True)
class Diagnostic:
    requirement: str
    state: str
    version: str | None
    cause: str = ""
    action: str = ""


def diagnose(requirement, *, importer=import_module, distribution=metadata.distribution):
    """Separate absent distribution, incompatible version and broken import.

    Import failures preserve the complete exception chain. MIRAGE explicitly
    loads its engine: its public facade intentionally imports lazily.
    """
    req = Requirement(str(requirement))
    try:
        version = distribution(req.name).version
    except metadata.PackageNotFoundError:
        return Diagnostic(str(req), "missing", None, action="Install in the plugin dependency directory.")
    if not req.specifier.contains(version, prereleases=True):
        return Diagnostic(str(req), "incompatible", version,
                          action="Use a compatible QGIS runtime; do not replace host binaries.")
    name = IMPORT_NAMES.get(req.name.lower(), req.name.lower().replace("-", "_"))
    try:
        module = importer(name)
        if name == "mirage":
            importer("mirage.engine")
            module.routes()
        actual = getattr(module, "__version__", version)
        if not req.specifier.contains(str(actual), prereleases=True):
            return Diagnostic(str(req), "incompatible", str(actual),
                              "Loaded module differs from installed metadata.", "Restart with a compatible QGIS runtime.")
    except Exception as error:
        causes = []
        current = error
        while current is not None and id(current) not in {item[0] for item in causes}:
            causes.append((id(current), f"{type(current).__name__}: {current}"))
            current = current.__cause__ or current.__context__
        return Diagnostic(str(req), "import_error", version,
                          " <- ".join(item[1] for item in causes),
                          "Repair the named dependency in an isolated profile, then restart QGIS.")
    return Diagnostic(str(req), "ready", version)


def mirage_install_plan():
    """Return missing direct requirements; refuse unsafe host replacements."""
    if sys.version_info < (3, 11):
        raise RuntimeError("MIRAGE requires Python >= 3.11. Use QGIS with a compatible Python runtime.")
    statuses = [diagnose(req) for req in MIRAGE_REQUIREMENTS]
    unsafe = [s for s in statuses if s.state in ("incompatible", "import_error")]
    # MIRAGE itself is pure Python and may be updated inside our own target;
    # conflicting native libraries cannot win under the host-first import policy.
    if unsafe:
        raise RuntimeError("\n".join(f"{s.requirement}: {s.state}; {s.cause}; {s.action}" for s in unsafe))
    return [s.requirement for s in statuses if s.state == "missing"]


def safe_resolved_pins(report):
    """Accept only missing distributions, including the resolver's transitives.

    A dry run without --target sees the host. Recheck every planned distribution
    before installation so pip cannot silently replace an installed host library.
    """
    pins = []
    for item in report.get("install", []):
        name, version = item["metadata"]["name"], item["metadata"]["version"]
        try:
            metadata.distribution(name)
        except metadata.PackageNotFoundError:
            pins.append(f"{name}=={version}")
        else:
            raise RuntimeError(f"Unsafe host replacement requested: {name}=={version}. Use a compatible QGIS runtime.")
    return pins
