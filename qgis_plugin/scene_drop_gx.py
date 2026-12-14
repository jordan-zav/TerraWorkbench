"""Route voxel reads through the same managed GX bridge used for GDB."""

import os
from pathlib import Path
import subprocess
import uuid

import numpy as np

from ..terraworkbench_core.inversion_scene import checkpoint
from ..terraworkbench_core.scene_drop_read import lattice
from ..ui.host_errors import host_error


def voxel_runtime(parent):
    from ..ui.dependency_dialog import managed_conversion_runtime

    runtime = managed_conversion_runtime(parent)
    if runtime is None:
        from qgis.PyQt.QtWidgets import QMessageBox

        QMessageBox.information(parent, "Geosoft GX", voxel_alternative())
        return None
    return {"python": str(runtime.python), "root": str(runtime.root), "redist": str(runtime.redist)}


def voxel_alternative():
    return host_error("GX could not read this voxel. Export it as UBC or GOCAD Voxet.")


def read_voxel(source, folder, runtime, cancel, *, depth=False):
    from .gx_runtime_setup import dotnet_environment

    root = Path(runtime["root"])
    environment = dict(os.environ, TERRAWORKBENCH_DEPENDENCY_PATH=str(root),
                       TERRAWORKBENCH_GEOSOFT_SITE=str(root), TERRAWORKBENCH_GX_REDIST=runtime["redist"])
    environment.pop("TERRAWORKBENCH_GX_DESKTOP", None)
    environment.update(dotnet_environment(root / "_gx_runtime"))
    destination = folder / f"gx-{uuid.uuid4().hex}.npz"
    script = Path(__file__).with_name("geosoft_bridge.py")
    command = [runtime["python"], "-u", str(script), "--voxel", "--input", str(source),
               "--output", str(destination)]
    if depth:
        command.append("--depth")
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=environment, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        try:
            while True:
                checkpoint(cancel)
                try:
                    output, _ = process.communicate(timeout=.25)
                    break
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    if process.returncode != 0 or not destination.is_file():
        details = output.decode("utf-8", errors="replace").strip()
        raise ValueError("GX could not read this voxel. Export it as UBC or GOCAD Voxet."
                         + (f" · {details[-600:]}" if details else ""))
    with np.load(destination, allow_pickle=False) as raw:
        return lattice([raw[axis] for axis in "xyz"], [raw["d"+axis] for axis in "xyz"], raw["values"])
