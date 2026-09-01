"""Version triple alignment (todo3.md P0.1, G1).

The four `SUITE_VERSION` declarations must agree:

  - certification/constants.py : SUITE_VERSION
  - pyproject.toml            : [project] version
  - CHANGELOG.md              : latest tag in the file
  - master cert schema        : (regenerated every run from constants)

If any pair disagrees, this test fails.  This is the gate per G1
in todo3.md.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

try:
    import tomllib as _tomllib  # type: ignore  # Python 3.11+ stdlib
    _HAS_TOMLLIB = True
    _tomli = None  # type: ignore
except ImportError:
    _HAS_TOMLLIB = False
    try:
        import tomli as _tomli  # type: ignore  # backport for Python <3.11
    except ImportError:
        _tomli = None  # type: ignore  # fallback to regex parser below


REPO_ROOT = Path(__file__).resolve().parent.parent


def _read_pyproject_version() -> str:
    """Read the project version from pyproject.toml.

    Falls back to a tiny regex parser if neither `tomllib` (Py 3.11+)
    nor `tomli` is available; we still get the `[project] version = "…"`
    line out, which is all the gate needs.
    """
    pp = REPO_ROOT / "pyproject.toml"
    if _HAS_TOMLLIB:
        with pp.open("rb") as f:
            return _tomllib.load(f)["project"]["version"]
    try:
        with pp.open("rb") as f:
            return _tomli.load(f)["project"]["version"]
    except Exception:
        text = pp.read_text(encoding="utf-8")
        m = re.search(r'^\s*version\s*=\s*"([^"]+)"', text, re.MULTILINE)
        assert m, "pyproject.toml has no [project] version line"
        return m.group(1)


def _read_constants_version() -> str:
    from certification.constants import SUITE_VERSION
    return SUITE_VERSION


def _read_changelog_latest() -> str | None:
    """Find the most recent version tag in CHANGELOG.md.

    Looks for a heading of the form `## [VERSION] — DATE` or
    `## [Unreleased]`; the most recent concrete tag is the test target.
    """
    p = REPO_ROOT / "CHANGELOG.md"
    if not p.exists():
        return None
    text = p.read_text(encoding="utf-8")
    # Find a `[1.2.x]` style version inside `## [...]` headers
    for m in re.finditer(r"^##\s+\[([^\]]+)\][^\n]*$", text, re.MULTILINE):
        tag = m.group(1).strip()
        if tag.lower() == "unreleased":
            continue
        return tag
    return None


class TestVersionTripleAligned(unittest.TestCase):
    def test_constants_matches_pyproject(self):
        c = _read_constants_version()
        p = _read_pyproject_version()
        self.assertEqual(c, p, f"certification/constants.py:{c} != pyproject.toml:{p}")

    def test_changelog_latest_matches_constants(self):
        c = _read_constants_version()
        latest = _read_changelog_latest()
        if latest is None:
            self.skipTest("CHANGELOG.md has no concrete version tag")
        self.assertEqual(
            c, latest,
            f"certification/constants.py:{c} != CHANGELOG.md latest tag:{latest}"
        )

    def test_pyproject_has_standard_format(self):
        v = _read_pyproject_version()
        # Three-part semver MAJOR.MINOR.PATCH
        self.assertRegex(v, r"^\d+\.\d+\.\d+$", f"version {v!r} is not semver")


if __name__ == "__main__":
    unittest.main()
