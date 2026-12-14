"""The optional MIRAGE facade must load its real engine before availability."""
from types import SimpleNamespace

import pytest

from terraworkbench_core import lineaments


def test_engine_loads_transitive_dependencies(monkeypatch):
    facade = SimpleNamespace(__version__="1.4.0", **{
        name: lambda: None for name in ("extract", "recommend", "preview", "routes", "provenance")
    })
    calls = []
    def importer(name):
        calls.append(name)
        if name == "mirage.engine":
            raise RuntimeError("broken transitive engine")
        return facade
    monkeypatch.setattr(lineaments, "import_module", importer)
    with pytest.raises(lineaments.MirageUnavailable) as caught:
        lineaments.engine()
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert calls == ["mirage", "mirage.engine"]
    monkeypatch.setattr(lineaments, "import_module", lambda name: facade)
    assert lineaments.engine() is facade


def test_engine_rejects_unsupported_python_before_import(monkeypatch):
    monkeypatch.setattr(lineaments.sys, "version_info", (3, 10))
    monkeypatch.setattr(lineaments, "import_module", lambda name: pytest.fail(name))
    with pytest.raises(lineaments.MirageUnavailable, match="Python >=3.11"):
        lineaments.engine()
