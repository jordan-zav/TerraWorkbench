from _common import main


def run(output):
    """Compute the source-depth tables from the chapter before map composition."""
    import importlib

    return importlib.import_module("ch14_estructura_profundidad").run(output)


if __name__ == "__main__":
    main(run)
