from base64 import b64decode
import csv
from dataclasses import replace
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct

import numpy as np
import pytest

from terraworkbench_core.inversion_scene import SceneCancelled, Surface
from terraworkbench_core.inversion_viewer import InversionModel
from terraworkbench_core.scene_export import PortableLayer, export_blocks, export_isosurfaces, export_portable_scene


@pytest.fixture
def model():
    return InversionModel([[480000.25, 4500000, -53.5], [480100, 4500075, -50], [480200, 4500000, -9]],
                          [[100, 80, 20], [50, 60, 20], [100, 70, 15]],
                          [True, False, True], {"density": [.04, 40, -.2]}, {"density": "g/cm3"},
                          "EPSG:26910")


def test_blocks_round_trip(tmp_path, model):
    path = export_blocks(tmp_path / "blocks.csv", model, "density", scene_exaggeration=2.25)
    with path.open(newline="", encoding="utf8") as stream:
        reader = csv.reader(stream)
        assert next(reader) == ["x", "y", "z", "dx", "dy", "dz", "valor"]
        values = np.asarray(list(reader), float)
    ids = model.active
    np.testing.assert_array_equal(values, np.column_stack((
        model.centers[ids], model.widths[ids], model.properties["density"][ids],
    )))
    data = json.loads(path.with_suffix(".csv.json").read_text(encoding="utf8"))
    assert data["crs"] == "EPSG:26910"
    assert data["vertical_crs"] is None
    assert data["coordinate_units"] == "m"
    assert data["value_units"] == "g/cm3"
    assert data["vertical_exaggeration"] == 1
    assert data["scene_vertical_exaggeration"] == 2.25
    assert data["blocks"] == 2


def test_obj_round_trip(tmp_path, model):
    vertices = np.array([[480000.123456789, 4500000, -53.5], [480100, 4500075, -50],
                         [480200, 4500000, -9], [0, 0, 0]])
    faces = np.array([[2, 0, 1]])
    surfaces = [Surface(vertices, faces, -.2), Surface(vertices + [0, 0, 10], faces, .03)]
    path = export_isosurfaces(tmp_path / "surfaces.obj", model, "density", surfaces, scene_exaggeration=3)
    entries = [line.split() for line in path.read_text(encoding="utf8").splitlines()]
    xyz = np.asarray([line[1:] for line in entries if line[0] == "v"], float)
    indices = np.asarray([line[1:] for line in entries if line[0] == "f"], int) - 1
    np.testing.assert_array_equal(xyz[indices], np.stack([s.vertices[faces[0]] for s in surfaces]))
    data = json.loads(path.with_suffix(".obj.json").read_text(encoding="utf8"))
    assert data["surfaces"] == [{"group": "iso_1", "level": -.2, "triangles": 1},
                                {"group": "iso_2", "level": .03, "triangles": 1}]
    assert data["vertical_exaggeration"] == 1
    assert data["scene_vertical_exaggeration"] == 3


def test_export_collision_and_cancellation(tmp_path, model):
    path = tmp_path / "blocks.csv"
    sidecar = tmp_path / "blocks.csv.json"
    sidecar.write_text("existing", encoding="utf8")
    with pytest.raises(FileExistsError):
        export_blocks(path, model, "density")
    assert not path.exists()
    assert sidecar.read_text(encoding="utf8") == "existing"
    other = tmp_path / "cancelled.csv"
    flags = iter((False, True))
    with pytest.raises(SceneCancelled):
        export_blocks(other, model, "density", cancel=lambda: next(flags))
    assert not other.exists()
    assert not other.with_suffix(".csv.json").exists()


@pytest.fixture
def portable():
    origin = np.array([480000.25, 4_500_000.75, -53.5])
    offsets = np.array([[.02, -.03, 3.], [7., 0., 0.], [0., 12., 0.]])
    colors = np.array([[128, 255, 0, 255], [0, 0, 255, 144], [255, 0, 0, 255]], dtype=np.uint8)
    layers = [PortableLayer("Isosurface", 4, origin + offsets, colors, 2.5, -50.,
                            {"legends": [{"label": "Density (g/cm³)"}]}),
              PortableLayer("</script> Trace", 1, origin + offsets[:2], colors[:2]),
              PortableLayer("Samples", 0, origin + offsets[:1], colors[:1])]
    frame = {"origin_xyz": origin.tolist(), "crs": "EPSG:26910", "coordinate_units": "m",
             "vertical_exaggeration": 2.5}
    return layers, frame


def read_glb(raw):
    """Read this GLB subset independently and check chunk and accessor boundaries."""
    magic, version, size = struct.unpack_from("<4sII", raw)
    assert (magic, version, size) == (b"glTF", 2, len(raw))
    json_size, kind = struct.unpack_from("<I4s", raw, 12)
    assert kind == b"JSON" and json_size % 4 == 0
    doc = json.loads(raw[20:20 + json_size])
    assert doc["asset"]["version"] == "2.0"
    bin_size, kind = struct.unpack_from("<I4s", raw, 20 + json_size)
    assert kind == b"BIN\0" and bin_size % 4 == 0
    binary = raw[28 + json_size:]
    assert len(binary) == bin_size == doc["buffers"][0]["byteLength"]
    assert "uri" not in doc["buffers"][0]
    arrays = []
    for accessor in doc["accessors"]:
        view = doc["bufferViews"][accessor["bufferView"]]
        dtype = np.dtype({5126: "<f4", 5121: "u1"}[accessor["componentType"]])
        width = {"VEC2": 2, "VEC3": 3, "VEC4": 4}[accessor["type"]]
        offset = view["byteOffset"]
        assert offset % 4 == 0 and view["buffer"] == 0 and view["target"] == 34962
        assert view["byteLength"] == width * accessor["count"] * dtype.itemsize
        assert offset + view["byteLength"] <= bin_size
        arrays.append(np.frombuffer(binary, dtype, width * accessor["count"], offset).reshape(-1, width))
    for primitive in (mesh["primitives"][0] for mesh in doc["meshes"]):
        position = primitive["attributes"]["POSITION"]
        color = primitive["attributes"]["COLOR_0"]
        assert len(arrays[position]) == len(arrays[color])
        assert doc["accessors"][color]["normalized"]
        np.testing.assert_equal(doc["accessors"][position]["min"], arrays[position].min(axis=0))
        np.testing.assert_equal(doc["accessors"][position]["max"], arrays[position].max(axis=0))
    return doc, arrays


def test_portable_glb_preserves_layers_and_local_frame(tmp_path, portable):
    layers, frame = portable
    path = export_portable_scene(tmp_path / "scene.glb", layers, frame)
    doc, arrays = read_glb(path.read_bytes())
    assert doc["scenes"][0] == {"nodes": [0, 1, 2], "extras": frame}
    assert doc["extensionsUsed"] == ["KHR_materials_unlit"]
    assert [mesh["primitives"][0]["mode"] for mesh in doc["meshes"]] == [4, 1, 0]
    assert [material["alphaMode"] for material in doc["materials"]] == ["OPAQUE", "BLEND"]
    node = doc["nodes"][0]
    assert node["extras"]["legends"] == layers[0].extras["legends"]
    np.testing.assert_allclose(arrays[0], [[.02, 3., .03], [7., 0., 0.], [0., 0., -12.]])
    canonical = arrays[0][:, [0, 2, 1]] * [1, -1, 1] + frame["origin_xyz"]
    np.testing.assert_allclose(canonical, layers[0].xyz, atol=1e-7, rtol=0)
    rendered = arrays[0] * node["scale"] + node["translation"]
    np.testing.assert_allclose(rendered[:, 1] + frame["origin_xyz"][2],
                               -50 + 2.5 * (layers[0].xyz[:, 2] + 50))
    np.testing.assert_equal(arrays[1][0], [55, 255, 0, 255])
    assert arrays[1][1, 3] == 144


def test_portable_html_embeds_identical_glb_without_external_resources(tmp_path, portable):
    layers, frame = portable
    template = (Path(__file__).resolve().parents[1] / "assets/runtime/scene_viewer.html").read_text(encoding="utf-8")
    glb = export_portable_scene(tmp_path / "scene.glb", layers, frame)
    html = export_portable_scene(tmp_path / "scene.html", layers, frame, template=template, language="es")
    source = html.read_text(encoding="utf-8")
    encoded = re.search(r'<script id="model" type="application/octet-stream">([^<]+)</script>', source)[1]
    assert b64decode(encoded, validate=True) == glb.read_bytes()
    assert '<html lang="es">' in source and "@@GLB@@" not in source
    assert "default-src 'none'" in source
    assert "</script> Trace" not in source
    assert "overlay.dataset.scaleMetres = distance" in source
    assert 'id="layers"' in source
    assert not re.search(r"https?://|\bfetch\s*\(|XMLHttpRequest|sendBeacon|@import", source)

    class OfflineParser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            assert tag not in {"link", "iframe", "object", "embed"}
            assert not {"src", "href", "srcset"}.intersection(dict(attrs))

    OfflineParser().feed(source)


def test_portable_texture_keeps_image_and_uv_separate_from_mesh(tmp_path, portable):
    layers, frame = portable
    png = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    uv = np.array([[0., 1.], [1., 1.], [0., 0.]], dtype=np.float32)
    layers[0] = replace(layers[0], texture_png=png, uv=uv)
    path = export_portable_scene(tmp_path / "texture.glb", layers, frame)
    raw = path.read_bytes()
    doc, arrays = read_glb(raw)
    primitive = doc["meshes"][0]["primitives"][0]
    np.testing.assert_array_equal(arrays[primitive["attributes"]["TEXCOORD_0"]], uv)
    material = doc["materials"][primitive["material"]]
    texture = doc["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    image = doc["images"][texture["source"]]
    assert image["mimeType"] == "image/png"
    view = doc["bufferViews"][image["bufferView"]]
    offset = 28 + struct.unpack_from("<I", raw, 12)[0] + view["byteOffset"]
    assert raw[offset:offset + view["byteLength"]] == png


def test_portable_size_limit_and_cancel_keep_destination(tmp_path, portable):
    layers, frame = portable
    path = tmp_path / "scene.html"
    path.write_bytes(b"previous version")
    template = "<script>@@GLB@@</script>"
    with pytest.raises(ValueError, match="file size limit"):
        export_portable_scene(path, layers, frame, template=template, max_bytes=200)
    progress = []
    with pytest.raises(SceneCancelled):
        export_portable_scene(path, layers, frame, template=template, progress=progress.append,
                              cancel=lambda: bool(progress))
    assert progress and path.read_bytes() == b"previous version"
    assert list(tmp_path.iterdir()) == [path]
