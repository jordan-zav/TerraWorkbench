"""Installed-engine contract, provenance and headless core boundary."""
import ast
from importlib.metadata import version
from pathlib import Path
import sys
import types

import numpy as np
import pytest
from packaging.version import Version

from terraworkbench_core import lineaments


def test_missing_engine_has_a_specific_optional_dependency_error(monkeypatch):
    monkeypatch.setitem(sys.modules,'mirage',None)
    with pytest.raises(lineaments.MirageUnavailable):
        lineaments.engine()


def test_unrelated_mirage_distribution_is_not_accepted(monkeypatch):
    monkeypatch.setitem(sys.modules,'mirage',types.ModuleType('mirage'))
    with pytest.raises(lineaments.MirageUnavailable):
        lineaments.engine()


def test_adapter_uses_installed_public_engine_and_records_its_sources():
    pytest.importorskip('mirage')
    image = np.tile(np.tanh((np.arange(64)-32)/3),(64,1))
    result,provenance = lineaments.extract(image,pixel_size=25.,method='worming',heights=(0,50))
    assert result.lines
    assert provenance['version'] == version('mirage-geo')
    assert Version('1.3') <= Version(provenance['version']) < Version('2')
    assert len(provenance['source_sha256']['engine.py']) == 64
    assert provenance['geological_origin_inference'] is False


def test_preparation_delegates_to_existing_scientific_core():
    image = np.tile(np.arange(32),(32,1))
    np.testing.assert_array_equal(lineaments.prepare(image,1),image)
    with pytest.raises(ValueError):
        lineaments.prepare(image,0)
    try:
        import harmonica  # noqa: F401
    except ImportError:
        pytest.skip('Optional Harmonica is absent')
    gradient = lineaments.prepare(image,25,'thdr')
    np.testing.assert_allclose(gradient[5:-5,5:-5],1/25,atol=1e-10)


def test_installed_calibrated_and_previous_array_profiles_are_explicit():
    pytest.importorskip('mirage')
    image = np.tile(np.tanh((np.arange(128) - 63) / 3), (128, 1))
    result, record = lineaments.extract(image, pixel_size=50, method='calibrated')
    assert result.lines
    assert record['profile'] == 'geophysics'
    assert record['method'] == lineaments.profile_defaults()['method']
    assert record['effective_threshold'] == lineaments.profile_defaults()['threshold']
    previous, record = lineaments.extract(image, pixel_size=50, method='legacy-array')
    assert previous.lines
    assert record['profile'] == 'legacy-array'
    assert record['method'] == 'thdr'
    assert record['effective_threshold'] == .2


def test_core_adapter_has_no_qgis_qt_or_local_engine_source_import():
    source = Path(lineaments.__file__).read_text(encoding='utf-8')
    tree = ast.parse(source)
    imports = [node.module for node in ast.walk(tree) if isinstance(node,ast.ImportFrom)]
    assert not any(name and any(token in name.lower() for token in ('qgis','pyside','pyqt','ui.')) for name in imports)
    assert 'sys.path' not in source
    assert 'MIRAGE-paquete' not in source
