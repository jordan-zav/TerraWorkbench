from _common import main
from _inversion import invert


def run(output):
    """Run vector inversion and record its fit and predicted data."""
    return invert(output, "mvi")[1]


if __name__ == "__main__":
    main(run)
