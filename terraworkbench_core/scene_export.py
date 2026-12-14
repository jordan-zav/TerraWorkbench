"""Interchange exports in canonical model coordinates."""

from contextlib import contextmanager
import csv
from dataclasses import dataclass
from base64 import b64encode
import json
import os
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

import numpy as np

from .inversion_scene import checkpoint


PORTABLE_MAX_BYTES = 50_000_000
PORTABLE_VERTEX_BUDGET = 2_200_000
VERTICES_PER_PRIMITIVE = {0: 1, 1: 2, 4: 3}


@dataclass(frozen=True)
class PortableLayer:
    """One layer of unindexed points, segments or triangles in source XYZ metres."""

    name: str
    mode: int
    xyz: np.ndarray
    rgba: np.ndarray
    exaggeration: float = 1.
    pivot_z: float = 0.
    extras: dict | None = None
    texture_png: bytes | None = None
    uv: np.ndarray | None = None


def _glb_chunks(layers, frame, cancel):
    """Serialize positions in (east, up, south) and exaggerate with node transforms."""
    origin = np.asarray(frame["origin_xyz"], dtype=float)
    if origin.shape != (3,) or not np.isfinite(origin).all():
        raise ValueError("Invalid scene origin")
    gltf = {
        "asset": {"version": "2.0", "generator": "TerraWorkbench"},
        "scene": 0, "scenes": [{"nodes": [], "extras": frame}],
        "nodes": [], "meshes": [], "bufferViews": [], "accessors": [],
        "extensionsUsed": ["KHR_materials_unlit"],
        "materials": [
            {"extensions": {"KHR_materials_unlit": {}}, "doubleSided": True,
             "alphaMode": mode, "pbrMetallicRoughness": {"metallicFactor": 0}}
            for mode in ("OPAQUE", "BLEND")
        ],
    }
    binary = []
    offset = 0

    def buffer_view(data, target=None):
        nonlocal offset
        index = len(gltf["bufferViews"])
        size = memoryview(data).nbytes
        binary.append(data)
        view = {"buffer": 0, "byteOffset": offset, "byteLength": size}
        if target is not None:
            view["target"] = target
        gltf["bufferViews"].append(view)
        padding = -size % 4
        if padding:
            binary.append(b"\0" * padding)
        offset += size + padding
        return index

    def accessor(data, component, *, bounds=False):
        index = buffer_view(data, 34962)
        value = {"bufferView": index, "componentType": component, "count": len(data),
                 "type": f"VEC{data.shape[1]}"}
        if bounds:
            value.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        if component == 5121:
            value["normalized"] = True
        gltf["accessors"].append(value)
        return len(gltf["accessors"]) - 1

    # glTF vertex colours are linear. Source cartographic colours are sRGB bytes.
    srgb = np.arange(256) / 255
    linear = np.rint(255 * np.where(srgb <= .04045, srgb / 12.92,
                                  ((srgb + .055) / 1.055) ** 2.4)).astype(np.uint8)
    for layer in layers:
        checkpoint(cancel)
        xyz, rgba = np.asarray(layer.xyz), np.asarray(layer.rgba)
        n = VERTICES_PER_PRIMITIVE.get(layer.mode)
        if (not n or xyz.ndim != 2 or xyz.shape[1] != 3 or not len(xyz) or len(xyz) % n
                or rgba.shape != (len(xyz), 4) or rgba.dtype != np.uint8
                or not np.isfinite(xyz).all()
                or not np.isfinite(layer.exaggeration) or layer.exaggeration <= 0
                or not np.isfinite(layer.pivot_z)):
            raise ValueError(f"Invalid portable geometry: {layer.name}")
        position = np.ascontiguousarray((xyz[:, [0, 2, 1]] - origin[[0, 2, 1]]) * [1, 1, -1], dtype="<f4")
        if not np.isfinite(position).all():
            raise ValueError(f"Coordinates exceed float32: {layer.name}")
        color = rgba.copy()
        color[:, :3] = linear[color[:, :3]]
        primitive = {"mode": layer.mode, "material": int(np.any(color[:, 3] < 255)),
                     "attributes": {"POSITION": accessor(position, 5126, bounds=True),
                                    "COLOR_0": accessor(color, 5121)}}
        if layer.texture_png is not None:
            uv = np.ascontiguousarray(layer.uv, dtype="<f4")
            if (layer.mode != 4 or uv.shape != (len(xyz), 2) or not np.isfinite(uv).all()
                    or not layer.texture_png.startswith(b"\x89PNG\r\n\x1a\n")):
                raise ValueError(f"Invalid portable texture: {layer.name}")
            images = gltf.setdefault("images", [])
            textures = gltf.setdefault("textures", [])
            if not textures:
                gltf["samplers"] = [{"wrapS": 33071, "wrapT": 33071, "magFilter": 9729, "minFilter": 9987}]
            primitive["attributes"]["TEXCOORD_0"] = accessor(uv, 5126)
            images.append({"bufferView": buffer_view(layer.texture_png), "mimeType": "image/png"})
            textures.append({"source": len(images) - 1, "sampler": 0})
            primitive["material"] = len(gltf["materials"])
            gltf["materials"].append({
                "extensions": {"KHR_materials_unlit": {}}, "doubleSided": True, "alphaMode": "BLEND",
                "pbrMetallicRoughness": {"metallicFactor": 0, "baseColorTexture": {"index": len(textures) - 1}},
            })
        index = len(gltf["meshes"])
        gltf["meshes"].append({"primitives": [primitive]})
        extras = {**(layer.extras or {}), "vertical_exaggeration": layer.exaggeration,
                  "vertical_pivot_z": layer.pivot_z}
        gltf["nodes"].append({"name": layer.name, "mesh": index, "extras": extras,
                              "scale": [1, layer.exaggeration, 1],
                              "translation": [0, (layer.pivot_z - origin[2]) * (1 - layer.exaggeration), 0]})
        gltf["scenes"][0]["nodes"].append(index)
    if not offset:
        raise ValueError("No portable scene geometry")
    gltf["buffers"] = [{"byteLength": offset}]
    metadata = json.dumps(gltf, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    metadata += b" " * (-len(metadata) % 4)
    size = 28 + len(metadata) + offset
    header = struct.pack("<4sIII4s", b"glTF", 2, size, len(metadata), b"JSON")
    bin_header = struct.pack("<I4s", offset, b"BIN\0")
    return size, [header, metadata, bin_header, *binary]


def export_portable_scene(path, layers, frame, *, template=None, language="en",
                          max_bytes=PORTABLE_MAX_BYTES, cancel=None, progress=None):
    """Write GLB or embed it in a single HTML template, publishing atomically."""
    path = Path(path)
    size, chunks = _glb_chunks(layers, frame, cancel)
    if template is not None:
        if language not in {"en", "es", "pt"}:
            raise ValueError("Unsupported scene language")
        before, after = template.replace("@@LANG@@", language).encode().split(b"@@GLB@@")
        size = len(before) + 4 * ((size + 2) // 3) + len(after)
    if size > max_bytes:
        raise ValueError("Portable scene exceeds the file size limit")

    checkpoint(cancel)
    staging = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".tw-scene-", suffix=".tmp", delete=False) as stream:
            staging = Path(stream.name)
            if template is not None:
                stream.write(before)
            tail = b""
            for chunk in chunks:
                data = memoryview(chunk).cast("B")
                for start in range(0, len(data), 768 * 1024):
                    checkpoint(cancel)
                    block = data[start:start + 768 * 1024]
                    if template is not None:
                        block = tail + block.tobytes()
                        end = len(block) // 3 * 3
                        stream.write(b64encode(block[:end]))
                        tail = block[end:]
                    else:
                        stream.write(block)
                    if progress:
                        progress(stream.tell() / size)
            if template is not None:
                stream.write(b64encode(tail))
                stream.write(after)
        checkpoint(cancel)
        os.replace(staging, path)
    finally:
        if staging is not None:
            staging.unlink(missing_ok=True)
    if progress:
        progress(1.)
    return path


@contextmanager
def _export(path, model, property, scene_exaggeration, metadata):
    path = Path(path)
    sidecar = path.with_suffix(path.suffix + ".json")
    if not np.isfinite(scene_exaggeration) or scene_exaggeration <= 0:
        raise ValueError("Invalid vertical exaggeration")
    frame = {
        "file": path.name, "crs": model.crs or None,
        "coordinate_units": "m", "vertical_axis": "up",
        "vertical_crs": model.metadata.get("vertical_crs"),
        "vertical_datum": model.metadata.get("vertical_datum"),
        "vertical_reference": model.metadata.get("vertical_reference"),
        "vertical_exaggeration": 1.0, "scene_vertical_exaggeration": float(scene_exaggeration),
        "property": property, "value_units": model.units[property], **metadata,
    }
    # Exclusive creation protects existing exports and concurrent requests.
    created = []
    try:
        with path.open("x", encoding="utf-8", newline="") as data:
            created.append(path)
            with sidecar.open("x", encoding="utf-8", newline="\n") as json_file:
                created.append(sidecar)
                yield data
                json.dump(frame, json_file, ensure_ascii=False, indent=2, allow_nan=False)
                json_file.write("\n")
    except BaseException:
        for item in reversed(created):
            item.unlink()
        raise


def export_blocks(path, model, property, *, scene_exaggeration=1., cancel=None):
    """Write every active cell with a finite property, in source cell order."""
    checkpoint(cancel)
    values = model.properties[property]
    ids = np.flatnonzero(model.active & np.isfinite(values))
    metadata = {"format": "CSV", "xyz_reference": "cell_center",
                "dimensions": "full_cell_widths", "blocks": len(ids)}
    with _export(path, model, property, scene_exaggeration, metadata) as data:
        writer = csv.writer(data, lineterminator="\n")
        writer.writerow(("x", "y", "z", "dx", "dy", "dz", "valor"))
        for start in range(0, len(ids), 8192):
            checkpoint(cancel)
            batch = ids[start:start + 8192]
            writer.writerows(np.column_stack((model.centers[batch], model.widths[batch], values[batch])))
        checkpoint(cancel)
    return Path(path)


def export_isosurfaces(path, model, property, surfaces, *, scene_exaggeration=1., cancel=None):
    """Write indexed Wavefront OBJ triangles with a group per isovalue."""
    surfaces = tuple(surfaces)
    if not surfaces:
        raise ValueError("No isosurfaces to export")
    metadata = {"format": "Wavefront OBJ", "surfaces": [
        {"group": f"iso_{index}", "level": float(surface.level), "triangles": len(surface.faces)}
        for index, surface in enumerate(surfaces, 1)
    ]}
    checkpoint(cancel)
    with _export(path, model, property, scene_exaggeration, metadata) as data:
        data.write("# Canonical XYZ, vertical exaggeration 1. See the JSON sidecar.\n")
        offset = 1
        for item, surface in zip(metadata["surfaces"], surfaces):
            data.write(f'g {item["group"]}\n')
            # Marching cubes may have generated unused vertices next to a mask.
            indices, inverse = np.unique(surface.faces, return_inverse=True)
            for index, vertex in enumerate(surface.vertices[indices]):
                if index % 4096 == 0:
                    checkpoint(cancel)
                data.write("v {:.17g} {:.17g} {:.17g}\n".format(*vertex))
            for index, face in enumerate(inverse.reshape(-1, 3)):
                if index % 4096 == 0:
                    checkpoint(cancel)
                data.write("f {} {} {}\n".format(*(face + offset)))
            offset += len(indices)
        checkpoint(cancel)
    return Path(path)
