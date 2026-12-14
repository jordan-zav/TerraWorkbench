import json
from pathlib import Path

import pytest

from qgis_plugin.plugin_catalog import available_upgrades, repository_install
from qgis_plugin.update_release import MAX_BYTES, parse_release, release_outcome, version_key


@pytest.fixture
def response():
    return (Path(__file__).parent / "data/update_release.json").read_bytes()


def test_semver_precedence():
    assert version_key("v1.10.0") > version_key("1.9.9")
    assert version_key("1.4.0") > version_key("1.4.0-rc.9")
    assert version_key("1.4.0-rc.10") > version_key("1.4.0-rc.2")
    assert version_key("1.4.0+linux") == version_key("1.4.0+windows")
    with pytest.raises(ValueError):
        version_key("1.4.0-rc.01")


def test_release_body_and_trusted_release_link(response):
    payload = json.loads(response)
    payload["html_url"] = "file:///untrusted"
    release = parse_release(200, json.dumps(payload).encode())
    assert release.version == "1.10.0" and release.notes == payload["body"]
    assert release.url == "https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.10.0"


@pytest.mark.parametrize("fields", [{"draft": True}, {"prerelease": True}, {"tag_name": "v1.10.0-rc.1"}])
def test_ignores_nonstable_releases(response, fields):
    assert parse_release(200, json.dumps({**json.loads(response), **fields}).encode()) is None


@pytest.mark.parametrize("status,body", [(403, b"{}"), (429, b"{}"), (500, b""), (200, b"broken"),
                                         (200, b"{}"), (200, b"[]"), (200, b" " * (MAX_BYTES + 1))],
                         ids=["forbidden", "rate-limit", "server", "broken", "empty", "array", "oversize"])
def test_invalid_replies_dont_yield_release(status, body):
    with pytest.raises(ValueError):
        parse_release(status, body)


def test_notification_preferences(response):
    release = parse_release(200, response)
    assert release_outcome(release, "1.4.0") == "update"
    assert release_outcome(release, "1.4.0", "1.10.0") == "silent"
    assert release_outcome(release, "1.4.0", "1.9.0") == "update"
    assert release_outcome(release, "1.4.0", "1.10.0", manual=True) == "update"
    assert release_outcome(release, "1.10.0") == "silent"
    assert release_outcome(release, "1.10.0", manual=True) == "current"
    assert release_outcome(None, "1.4.0", manual=True) == "silent"


def test_catalogue_origin_and_drillhole_upgrades():
    entry = {"installed": True, "zip_repository": "QGIS Official Plugin Repository"}
    assert repository_install({"TerraWorkbench": entry})
    assert not repository_install({"TerraWorkbench": {**entry, "installed": False}})
    assert not repository_install({"TerraWorkbench": {**entry, "zip_repository": ""}})
    fields = {"version_installed": "1.0.0", "version_available": "1.1.0"}
    entries = {"OpenLog": {**fields, "status": "upgradeable", "changelog": "New importer",
                           "version_available_stable": "1.2.0"},
               "geoscience": {**fields, "status": "upgradeable"}}
    names = {"openlog": "OpenLog", "geoscience": "Geoscience"}
    assert list(available_upgrades(entries, names)) == [
        ("OpenLog", "1.0.0", "1.2.0", "New importer"), ("Geoscience", "1.0.0", "1.1.0", ""),
    ]
    entries["OpenLog"]["status"] = "installed"
    assert [name for name, *_ in available_upgrades(entries, names)] == ["Geoscience"]
