from terraworkbench_core import api
from _common import main


def run(output):
    """Discover the installed standalone package and the registered workflow entry points."""
    from importlib.util import find_spec

    import terraworkbench_core

    assert api.operation_info("potential.layer_response")["id"] == "potential.layer_response"
    return {"core_version": terraworkbench_core.__version__, "registry_count": len(api.list_operations()),
            "qgis_available": find_spec("qgis") is not None}


if __name__ == "__main__":
    main(run)
