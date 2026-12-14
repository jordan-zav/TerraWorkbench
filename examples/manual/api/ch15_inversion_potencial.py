from _common import main
from _inversion import invert


def run(output):
    """Generate gravity and susceptibility inversion artifacts from bundled observations."""
    return {kind: invert(output, kind)[1] for kind in ("gravity", "susceptibility")}


if __name__ == "__main__":
    main(run)
