
"""Portable history and compatibility tests."""

import json

import pytest

from terraworkbench_core import provenance as p


def test_chain_and_two_parents():
    value = p.document({"name": "points"}, [p.step("source", "CSV")])
    for kind, title in (("database", "Base"), ("grid", "Grid"), ("filter", "RTP"),
                        ("filter", "TDR"), ("hillshade", "Hillshade")):
        value = p.document({"name": title}, [p.step(kind, title)], parents=[value])
    assert [item["title"] for item in value["steps"]] == ["CSV", "Base", "Grid", "RTP", "TDR", "Hillshade"]
    other = p.document({"name": "other"}, [p.step("source", "Other")])
    merged = p.document({}, [p.step("filter", "Subtract")], parents=[value, other])
    assert merged["parents"] == [value["id"], other["id"]]
    assert merged["steps"][0]["id"].startswith("p1/")
    assert merged["steps"][-2]["id"].startswith("p2/")
    with pytest.raises(ValueError):
        p.loads(json.dumps(dict(value, version=100)))


def test_privacy_external_and_compression(tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", "private-user")
    monkeypatch.setenv("COMPUTERNAME", "private-host")
    source = tmp_path / "lookup.grd"
    source.write_bytes(b"data")
    external = p.external(source, author="private-user")
    entry = external["steps"][0]["inputs"][0]
    assert entry["name"] == "lookup.grd"
    assert entry["format"] == "grd" and len(entry["sha256"]) == 64
    value = p.document({}, [p.step("grid", "private-host private-user", parameters={
        "windows": r"X:\Users\private-user\one.csv", "linux": "/home/private-user/two.xyz",
        "unc": r"\\private-host\share\three.tif", "relative": "logs/job.log",
        "large": "x" * (49 * 1024),
    })], parents=[external])
    compact = p.dumps(value)
    assert all(item not in compact for item in ("private-user", "private-host", "Users", "/home/", "share"))
    assert value["steps"][-1]["parameters"]["relative"] == "logs/job.log"
    payload, encoding = p.encode(value)
    assert encoding == "zlib-base64"
    assert p.decode(payload, encoding) == value
    assert p.encode(external)[1] == "json"


def test_raster_companion_coexists_with_vector_and_reads_legacy(tmp_path):
    raster = tmp_path / "output.tif"
    vector = raster.with_suffix(".gpkg")
    legacy = p.sidecar(vector)
    assert p.read_raster_history(raster) is None
    previous = p.document({"kind": "raster", "name": "legacy"})
    p.write_sidecar(vector, previous)
    assert p.read_raster_history(raster) == previous

    current = p.document({"kind": "raster", "name": "current"})
    p.write_sidecar(raster, current)
    assert p.sidecar(raster).name == "output.tif.provenance.json"
    assert p.read_raster_history(raster) == current
    assert p.loads(legacy.read_text(encoding="utf-8")) == previous


@pytest.mark.parametrize("keep_open", [False, True])
def test_rotated_run_reserves_space_for_completion(tmp_path, monkeypatch, keep_open):
    monkeypatch.setattr(p, "_MAX_LOG", 480)
    run = p.Run("Grid", tmp_path, keep_open=keep_open)
    for _ in range(20):
        run.write("INFO", "detail" * 15)
    run.write("END", "Completed")
    run.close()
    assert " [END] Completed" in run.path.read_text(encoding="utf-8").splitlines()[-1]
    logs = list((tmp_path / "logs").glob("*.log"))
    assert len(logs) == 2
    assert all(path.stat().st_size <= 480 for path in logs)
