"""Stage a set of new files and publish without overwriting any destination.

The journal is the commit marker. Consumers must require status=complete.
Multi-file rename is not atomic on a filesystem; controlled failures roll back
only our links, while a process crash leaves a journal for explicit recovery.
"""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import tempfile

if __package__ == "qgis_plugin":
    from terraworkbench_core.provenance import sanitize, sidecar
else:
    from ..terraworkbench_core.provenance import sanitize, sidecar


def publish_outputs(destinations, writer, *, cancelled=None):
    paths = [Path(path).resolve() for path in destinations]
    if len(set(paths)) != len(paths):
        raise ValueError("Output paths must be distinct.")
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
    journal = paths[0].with_suffix(".tw-transaction.json")
    state = {"status": "writing", "outputs": [p.name for p in paths]}
    # Reserve once; never replace an earlier operation or its recovery journal.
    with journal.open("x", encoding="utf-8") as stream:
        json.dump(state, stream)
    published = []

    def check():
        if cancelled and cancelled():
            raise InterruptedError("Output publication cancelled.")

    try:
        with ExitStack() as stack:
            staged = [Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".tw-stage-", dir=p.parent))) / p.name for p in paths]
            check()
            writer(staged)
            check()
            for temporary, path in zip(staged, paths):
                check()
                if not temporary.is_file():
                    raise OSError(f"Missing staged output: {temporary.name}")
                # Hard links fail if a competing writer created the destination.
                # Staging on the destination volume avoids cross-device copies.
                os.link(temporary, path)
                published.append(path)
                history = sidecar(temporary)
                if temporary.suffix.lower() in (".tif", ".tiff") and history.is_file():
                    history_path = sidecar(path)
                    os.link(history, history_path)
                    published.append(history_path)
            check()
            state["status"] = "complete"
            journal.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except BaseException as error:
        for path in reversed(published):
            path.unlink()
        state.update(status="cancelled" if isinstance(error, InterruptedError) else "failed", cause=sanitize(f"{type(error).__name__}: {error}"))
        # Retain the original exception even if the full disk also rejects the journal.
        try:
            journal.write_text(json.dumps(state, indent=2), encoding="utf-8")
        except OSError:
            pass
        raise
    return journal
