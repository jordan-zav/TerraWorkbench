"""Functional diagnostic distinctions and safe planning without real installs."""

from importlib import metadata, util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


spec = util.spec_from_file_location("tw_dependency_diagnostics", Path(__file__).parents[1] / "embedded_qpip/diagnostics.py")
diagnostics = util.module_from_spec(spec)
sys.modules[spec.name] = diagnostics
spec.loader.exec_module(diagnostics)


def test_missing_incompatible_and_transitive_cause_are_distinct():
    def missing(name):
        raise metadata.PackageNotFoundError(name)
    assert diagnostics.diagnose("numpy>=1.26", distribution=missing).state == "missing"
    def old(name):
        return SimpleNamespace(version="1.25.0")
    assert diagnostics.diagnose("numpy>=1.26", distribution=old).state == "incompatible"
    def broken(name):
        raise ModuleNotFoundError("No module named 'skimage'", name="skimage")
    status = diagnostics.diagnose("mirage-geo==1.3.0", distribution=lambda _: SimpleNamespace(version="1.3.0"), importer=broken)
    assert status.state == "import_error" and "skimage" in status.cause and status.action


def test_lazy_facade_is_not_availability():
    calls = []
    def importer(name):
        calls.append(name)
        if name == "mirage.engine":
            raise ModuleNotFoundError("blocked skimage", name="skimage")
        return SimpleNamespace(routes=lambda: [], __version__="1.3.0")
    status = diagnostics.diagnose("mirage-geo==1.3.0", distribution=lambda _: SimpleNamespace(version="1.3.0"), importer=importer)
    assert status.state == "import_error" and calls == ["mirage", "mirage.engine"]


def test_plan_rejects_host_replacement():
    with pytest.raises(RuntimeError, match="Unsafe host replacement"):
        diagnostics.safe_resolved_pins({"install": [{"metadata": {"name": "numpy", "version": "2.0.0"}}]})


def test_old_python_guard(monkeypatch):
    monkeypatch.setattr(diagnostics.sys, "version_info", (3, 10))
    with pytest.raises(RuntimeError, match="Python >= 3.11"):
        diagnostics.mirage_install_plan()
