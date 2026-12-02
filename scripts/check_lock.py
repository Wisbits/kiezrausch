"""Fail CI when uv.lock holds a package that looks invented or freshly registered.

AI agents sometimes name packages that do not exist; attackers register those
names. Every locked package must come from PyPI with hashes, exist at the locked
version, not be yanked, and its project must be at least MIN_AGE_DAYS old.
A new, legitimate dependency that is younger than that goes into ALLOWED, with a
comment saying who publishes it and where the source lives.
"""

from __future__ import annotations

import json
import sys
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

MIN_AGE_DAYS = 30
ALLOWED: set[str] = set()


def check(package: dict) -> list[str]:
    name, version = package["name"], package["version"]
    source = package["source"]
    if source.get("editable") == ".":
        return []
    if source.get("registry") != "https://pypi.org/simple":
        return [f"source is not PyPI: {source}"]
    files = package.get("wheels", []) + (
        [package["sdist"]] if "sdist" in package else []
    )
    if not files or not all(f.get("hash") for f in files):
        return ["files without a hash"]
    try:
        project = _get(f"https://pypi.org/pypi/{name}/json")
        release = _get(f"https://pypi.org/pypi/{name}/{version}/json")
    except urllib.error.HTTPError as exc:
        return [f"not on PyPI at {version} (HTTP {exc.code})"]
    problems = []
    if release["info"].get("yanked"):
        problems.append("version is yanked")
    first = min(
        f["upload_time_iso_8601"] for r in project["releases"].values() for f in r
    )
    age = (datetime.now(UTC) - datetime.fromisoformat(first)).days
    if age < MIN_AGE_DAYS and name not in ALLOWED:
        problems.append(f"project first published {age} days ago")
    return problems


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def main() -> int:
    lock = tomllib.loads((Path(__file__).parent.parent / "uv.lock").read_text())
    packages = lock["package"]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(check, packages))
    failed = False
    for package, problems in zip(packages, results):
        for problem in problems:
            failed = True
            print(f"{package['name']} {package['version']}: {problem}")
    print(f"{len(packages)} locked packages checked, {'FAILED' if failed else 'ok'}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
