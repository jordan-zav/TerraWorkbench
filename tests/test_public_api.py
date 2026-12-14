"""Public aliases preserve contracts and stay independent of GUI imports."""
import importlib
import subprocess
import sys

import pytest

from terraworkbench_core import api


def test_public_aliases_have_identity_and_documentation():
    for name, (module, attribute) in api._EXPORTS.items():
        value = getattr(api, name)
        assert value is getattr(importlib.import_module("terraworkbench_core." + module), attribute)
        assert callable(value)
    assert set(api.__all__) <= set(dir(api))
    with pytest.raises(AttributeError):
        api.not_a_public_name


def test_all_modules_import_without_host():
    code = '''
import sys, pkgutil, importlib
class Block:
 def find_spec(self, fullname, path=None, target=None):
  if fullname.split('.')[0] in {'qgis','PyQt5','PyQt6','PySide2','PySide6','ui'}:
   raise AssertionError(fullname)
sys.meta_path.insert(0, Block())
import terraworkbench_core
for module in pkgutil.iter_modules(terraworkbench_core.__path__):
 importlib.import_module('terraworkbench_core.'+module.name)
'''
    subprocess.run([sys.executable, "-c", code], check=True)
