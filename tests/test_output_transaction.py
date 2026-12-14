"""Controlled write failures and cancellation cannot publish partial outputs."""

import json

import pytest

from qgis_plugin.output_transaction import publish_outputs


@pytest.mark.parametrize("failure", ["sidecar", "disk", "cancel", "publish"])
def test_rollback_preserves_originals(tmp_path, monkeypatch, failure):
    original = tmp_path / "original.tif"
    original.write_bytes(b"original")
    paths = [tmp_path / "out.gpkg", tmp_path / "out.provenance.json", tmp_path / "out.tif"]
    canceled = [False]
    def writer(staged):
        staged[0].write_bytes(b"vector")
        if failure == "sidecar":
            raise PermissionError("sidecar rejected")
        if failure == "disk":
            raise OSError(28, "disk full")
        for path in staged[1:]:
            path.write_bytes(b"data")
        if failure == "cancel":
            canceled[0] = True
    if failure == "publish":
        import os
        original_link = os.link
        def link(source, target):
            if target == paths[1]:
                raise OSError(28, "full during commit")
            return original_link(source, target)
        monkeypatch.setattr(os, "link", link)
    with pytest.raises((OSError, InterruptedError)):
        publish_outputs(paths, writer, cancelled=lambda: canceled[0])
    assert original.read_bytes() == b"original"
    assert not any(p.exists() for p in paths)
    assert json.loads(paths[0].with_suffix(".tw-transaction.json").read_text())["status"] in ("failed", "cancelled")
    assert not list(tmp_path.glob(".tw-stage-*"))


def test_no_overwrite_and_complete_marker(tmp_path):
    paths = [tmp_path / "a.gpkg", tmp_path / "b.json"]
    def writer(staged):
        for p in staged:
            p.write_bytes(b"complete")
    journal = publish_outputs(paths, writer)
    assert json.loads(journal.read_text())["status"] == "complete"
    with pytest.raises(FileExistsError):
        publish_outputs(paths, writer)
    assert all(p.read_bytes() == b"complete" for p in paths)
