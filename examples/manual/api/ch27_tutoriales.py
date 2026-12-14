from _common import main


def run(output):
    """Run the bundled workspace, spectral and registered-workflow tutorials together."""
    from importlib import import_module

    runs = {
        "workspace": "ch05_bases_canales",
        "spectral": "ch09_fft_espectros",
        "workflow": "ch25_api_workflows",
    }
    result = {}
    for name, module in runs.items():
        target = output / name
        target.mkdir()
        result[name] = import_module(module).run(target)
    return result


if __name__ == "__main__":
    main(run)
