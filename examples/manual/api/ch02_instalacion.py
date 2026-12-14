from _common import main


def run(output):
    """Verify the standalone CLI and inventory the actual installed optional engines."""
    import json
    from importlib.metadata import PackageNotFoundError, version
    import subprocess
    import sys

    response = subprocess.run([sys.executable, "-m", "terraworkbench_core", "info"],
                              check=True, capture_output=True, text=True)
    json.loads(response.stdout)
    installed = {}
    for name in ("terraworkbench", "numpy", "scipy", "pyarrow", "pyproj", "simpeg",
                 "discretize", "choclo", "mirage-geo"):
        try:
            installed[name] = version(name)
        except PackageNotFoundError:
            installed[name] = None
    assert all(installed[k] for k in ("numpy", "scipy"))
    return {"python": sys.version.split()[0], "installed": installed}


if __name__ == "__main__":
    main(run)
