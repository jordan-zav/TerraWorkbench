"""Parse GitHub release metadata and compare semantic versions."""

from dataclasses import dataclass
import json
import re


RELEASES = "https://github.com/jordan-zav/TerraWorkbench/releases"
MAX_BYTES = 512 * 1024
SEMVER = re.compile(
    r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?",
    re.ASCII,
)


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    url: str


def version_key(value):
    """Parse SemVer precedence, including numeric prerelease identifiers."""
    match = SEMVER.fullmatch(value.strip())
    if not match:
        raise ValueError("Invalid semantic version")
    major, minor, patch, pre = match.groups()
    identifiers = []
    for part in pre.split(".") if pre else ():
        if part.isdigit() and len(part) > 1 and part.startswith("0"):
            raise ValueError("Invalid numeric prerelease identifier")
        identifiers.append((0, int(part)) if part.isdigit() else (1, part))
    return int(major), int(minor), int(patch), not pre, tuple(identifiers)


def parse_release(status, data):
    if status != 200 or len(data) > MAX_BYTES:
        raise ValueError("Invalid GitHub release response")
    payload = json.loads(data)
    if not isinstance(payload, dict):
        raise ValueError("Invalid GitHub release metadata")
    if payload.get("draft") is True or payload.get("prerelease") is True:
        return None
    tag, body = payload.get("tag_name"), payload.get("body")
    if not isinstance(tag, str) or not (body is None or isinstance(body, str)):
        raise ValueError("Invalid GitHub release fields")
    if not version_key(tag)[3]:
        return None
    tag = tag.strip()
    expected_url = f"{RELEASES}/tag/{tag.replace('+', '%2B')}"
    return Release(tag.removeprefix("v"), body or "", expected_url)


def release_outcome(release, current, skipped="", *, manual=False):
    if release is None:
        return "silent"
    if version_key(release.version) <= version_key(current):
        return "current" if manual else "silent"
    if skipped and not manual and release.version.split("+", 1)[0] == skipped:
        return "silent"
    return "update"
