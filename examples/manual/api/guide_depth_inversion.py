from importlib import import_module

from _common import main
from _inversion import invert


def run(output):
    """Run Euler, SPI and Werner, and persist a separate 3D inversion model."""
    depths = import_module("ch14_estructura_profundidad").run(output)
    _, inversion = invert(output, "susceptibility")
    return {"depths": depths, "inversion": inversion}


if __name__ == "__main__":
    main(run)
