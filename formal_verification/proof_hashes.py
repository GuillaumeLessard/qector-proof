"""proof_hashes.py — D1→D2 wire for the QECTOR proof suite.

Per `todo.txt` §6.1 (D1 / D2 of the cert process):

  D1:  statement string -> hash only                (current state)
  D2:  hash of compiled Lean/Coq/Isabelle artifact (target)

This module is the small bridge that gets us from D1 to D2 without
making false claims:

  - It computes a real SHA-256 over the *source* file of each
    proof-assistant artefact.
  - It records it next to (never inside) the distance-certificate
    store, with a clear note about what kind of artefact was hashed
    (source vs compiled, present vs future).
  - It refuses to claim a `compiled_artifact_hash` if no compiled
    artifact (.olean, .vo, .thy.ML) exists.  The honest value is
    `None`, with a `pending_compile: true` flag.

Cross-platform design
---------------------
* No hardcoded absolute paths.  All source/bridge paths are stored as
  repo-relative `pathlib.PurePosixPath` (forward slashes are
  interoperable across POSIX and Windows; pathlib normalises them
  when joined to a system `Path`).
* `find_repo_root()` walks up from this file's location, looking for
  `pyproject.toml` or `.git`.  No environment variables required.
  If the walk fails (e.g. installed in a site-packages tree that is
  not the source repo), the function returns `None` and the caller
  can supply an explicit root.
* The module is importable as a library AND runnable as a CLI:
      python -m formal_verification.proof_hashes
      python -m formal_verification.proof_hashes --root /path/to/repo --print
      python -m formal_verification.proof_hashes --root . --write
* CRLF is fine: file hashes are computed on raw bytes, not on lines.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath
from typing import Dict, Optional, List, Any, Iterable


# ----------------------------------------------------------------------
# 1.  Path constants  (all repo-relative, all forward-slash)
# ----------------------------------------------------------------------

# Repo-relative source files.  Using PurePosixPath keeps the strings
# identical on Windows and POSIX, and pathlib's `/` operator
# normalises to the host separator at join time.
_LEAN_SRC   = PurePosixPath("formal_verification/lean/QectorLean.lean")
_COQ_SRC    = PurePosixPath("formal_verification/coq/QectorCoq.v")
_ISABELLE_SRC = PurePosixPath("formal_verification/isabelle/attic/Qector_B1.thy")

# Repo-relative bridge JSONs that get the proof_artifact block
# appended to them.  These are the files a user-facing audit
# already consults; we are not creating a new sidecar file here.
_BRIDGE_LEAN     = PurePosixPath("proof_artifacts/lean4_mathlib_overview.json")
_BRIDGE_COQ      = PurePosixPath("proof_artifacts/coq_bridge.json")
_BRIDGE_ISABELLE = PurePosixPath("proof_artifacts/isabelle_blossom_mapping.json")

# Compiled-artifact candidates.  Looked up in order; first hit wins.
# On Windows, the path may need to be a Windows-style absolute path
# when actually opening the file; pathlib handles that automatically.
_LEAN_COMPILED_CANDIDATES: List[PurePosixPath] = [
    PurePosixPath("proof_artifacts/lean/QectorLean.olean"),
    PurePosixPath("formal_verification/lean/QectorLean.olean"),
    PurePosixPath("formal_verification/lean/.lake/build/lib/QectorLean.olean"),
    PurePosixPath("formal_verification/lean/.lake/build/lib/lean/QectorLean.olean"),
    PurePosixPath("formal_verification/lean/.lake/build/lib/QectorLean/QectorLean.olean"),
]
_COQ_COMPILED_CANDIDATES: List[PurePosixPath] = [
    PurePosixPath("formal_verification/coq/QectorCoq.vo"),
    PurePosixPath("proof_artifacts/coq/QectorCoq.vo"),
    PurePosixPath("formal_verification/coq/QectorCoq.glob"),
]
_ISABELLE_COMPILED_CANDIDATES: List[PurePosixPath] = [
    PurePosixPath("proof_artifacts/isabelle/Qector_B1.heap.sha256"),
    PurePosixPath("formal_verification/isabelle/attic/Qector_B1.thy.ML"),
    PurePosixPath("formal_verification/isabelle/Qector_B1.thy.ML"),
    PurePosixPath("formal_verification/isabelle/Qector_B1.thy.gz"),
]


# Map of artefact key -> (relative source, relative bridge, list of
# compiled candidates).  Single source of truth.
ARTIFACT_TABLE: Dict[str, Dict[str, Any]] = {
    "lean": {
        "source": _LEAN_SRC,
        "bridge": _BRIDGE_LEAN,
        "compiled_candidates": _LEAN_COMPILED_CANDIDATES,
    },
    "coq": {
        "source": _COQ_SRC,
        "bridge": _BRIDGE_COQ,
        "compiled_candidates": _COQ_COMPILED_CANDIDATES,
    },
    "isabelle": {
        "source": _ISABELLE_SRC,
        "bridge": _BRIDGE_ISABELLE,
        "compiled_candidates": _ISABELLE_COMPILED_CANDIDATES,
    },
}

# Schema version bumped when the record shape changes.
BRIDGE_SCHEMA_VERSION = "qector-proof-artifact-v1"

# Canonical keys (the only ones we ship in the master cert).
CANONICAL_KEYS: List[str] = ["lean", "coq", "isabelle"]


# ----------------------------------------------------------------------
# 2.  Hash helpers
# ----------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    """Compute SHA-256 of a file.  Empty file maps to the well-known
    SHA-256 of the empty string (e3b0c44...).  Reads in 1 MiB chunks
    so it works for any size.  Raises FileNotFoundError on missing
    file (caller decides how to handle that)."""
    path = Path(path)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ----------------------------------------------------------------------
# 3.  Repo-root detection  (no hardcoded paths)
# ----------------------------------------------------------------------

# Markers that uniquely identify the QECTOR proof-suite repo root.
_REPO_ROOT_MARKERS: tuple = ("pyproject.toml", ".git")


def find_repo_root(start: Optional[Path] = None) -> Optional[Path]:
    """Walk up from `start` (default: this file's parent) until a
    marker is found.  Returns the directory containing the marker,
    or `None` if no marker is found within 12 levels.

    The walk is bounded so a misconfigured environment (e.g. deeply
    nested site-packages) does not hang.  Symlinks are followed via
    `resolve()` so an installed copy can still find its source repo
    if the user has set things up that way.
    """
    if start is None:
        start = Path(__file__).resolve().parent
    else:
        start = Path(start).resolve()

    cur = start if start.is_dir() else start.parent
    for _ in range(12):
        for marker in _REPO_ROOT_MARKERS:
            if (cur / marker).exists():
                return cur
        parent = cur.parent
        if parent == cur:
            # Reached the filesystem root.
            return None
        cur = parent
    return None


# ----------------------------------------------------------------------
# 4.  Per-key artifact record
# ----------------------------------------------------------------------

def _resolve(repo_root: Path, rel: PurePosixPath) -> Path:
    """Join a repo root with a repo-relative PurePosixPath, producing
    a host-native Path.  This is the single place where POSIX
    slashes are reconciled with the host separator."""
    return repo_root / Path(str(rel))


def _find_compiled_artifact(
    repo_root: Path, candidates: Iterable[PurePosixPath],
) -> Optional[Path]:
    """Return the first existing compiled-artifact path, or None.

    We never invent a hash; missing compiled artifacts are honest
    `None` in the record.  The caller decides how to surface that.
    """
    for rel in candidates:
        full = _resolve(repo_root, rel)
        if full.exists():
            return full
    return None


def build_artifact_record(
    key: str, repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Compute the proof-artifact record for one of lean / coq /
    isabelle.  If `repo_root` is None, the repo root is auto-
    detected from this file's location.

    Returns a dict with the schema declared in BRIDGE_SCHEMA_VERSION.
    The record is always populated; missing source / compiled files
    are reported honestly (None sha, status='missing_source' /
    'source_only', pending_compile=True).
    """
    if key not in ARTIFACT_TABLE:
        raise KeyError(
            f"Unknown artifact key {key!r}; expected one of "
            f"{CANONICAL_KEYS!r}"
        )

    cfg = ARTIFACT_TABLE[key]
    rel_src = cfg["source"]
    rel_bridge = cfg["bridge"]
    candidates = cfg["compiled_candidates"]

    # Auto-detect repo root if not given.
    if repo_root is None:
        detected = find_repo_root()
        if detected is None:
            # Honest: we cannot locate the source repo.  Return a
            # record that says so without inventing any hash.
            return {
                "key": key,
                "source_file": str(rel_src),
                "source_sha256": None,
                "bridge_file": str(rel_bridge),
                "compiled_artifact": None,
                "compiled_sha256": None,
                "compilation_status": "no_repo_root",
                "pending_compile": True,
                "note": (
                    "Could not locate the QECTOR repo root from the "
                    "location of proof_hashes.py.  Pass `repo_root` "
                    "explicitly or set CWD to a directory inside the "
                    "repo."
                ),
            }
        repo_root = detected

    src = _resolve(repo_root, rel_src)
    if not src.exists():
        return {
            "key": key,
            "source_file": str(rel_src).replace("/", os.sep),
            "source_sha256": None,
            "bridge_file": str(rel_bridge).replace("/", os.sep),
            "compiled_artifact": None,
            "compiled_sha256": None,
            "compilation_status": "missing_source",
            "pending_compile": True,
            "note": (
                f"Source file not present at expected path "
                f"{src}.  Audit will flag this as a missing "
                f"obligation until the file is restored."
            ),
        }

    src_hash = sha256_file(src)
    compiled_path = _find_compiled_artifact(repo_root, candidates)
    compiled_hash = sha256_file(compiled_path) if compiled_path else None

    return {
        "key": key,
        "source_file": str(rel_src).replace("/", os.sep),
        "source_sha256": src_hash,
        "bridge_file": str(rel_bridge).replace("/", os.sep),
        "compiled_artifact": (
            str(compiled_path.relative_to(repo_root)).replace("/", os.sep)
            if compiled_path else None
        ),
        "compiled_sha256": compiled_hash,
        "compilation_status": "compiled" if compiled_hash else "source_only",
        "pending_compile": compiled_hash is None,
        "note": (
            "Source-only hash is sufficient for D1 discipline.  "
            "Compiled-artefact hash is required for D2; absent here "
            "means the interactive proof toolchain (lean / coqc / "
            "isabelle) has not been run against this workspace."
        ),
    }


# ----------------------------------------------------------------------
# 5.  Wire records into bridge JSONs
# ----------------------------------------------------------------------

# Imported lazily so that importing this module on systems where
# `certification.sidecar` is unavailable still works for read-only
# operations like `summary()` and `build_artifact_record()`.
def _import_sidecar():
    try:
        from certification.sidecar import write_json_with_sidecar
    except Exception as e:  # pragma: no cover - import-error path
        raise ImportError(
            "Could not import certification.sidecar.write_json_with_sidecar. "
            "Run this module from the QECTOR proof-suite repo, or pass an "
            "explicit JSON writer via _write_json."
        ) from e
    return write_json_with_sidecar


def _write_bridge(bridge_path: Path, record: Dict[str, Any]) -> Path:
    """Atomically update one bridge JSON.  Imports the sidecar writer
    at call time.  Raises FileNotFoundError if the bridge JSON does
    not exist (the user is expected to have run the suite at least
    once to produce the bridges)."""
    write_json_with_sidecar = _import_sidecar()
    with bridge_path.open("r", encoding="utf-8") as f:
        body = json.load(f)
    body["proof_artifact"] = record
    body["proof_artifact_schema"] = BRIDGE_SCHEMA_VERSION
    write_json_with_sidecar(bridge_path, body)
    return bridge_path


def write_all_artifact_hashes(
    repo_root: Optional[Path] = None,
    keys: Iterable[str] = CANONICAL_KEYS,
) -> Dict[str, Optional[Path]]:
    """Compute hashes for the requested keys and write each into its
    bridge JSON, creating a sidecar SHA-256 next to each one.

    Returns a map of `key -> bridge_path` (or `None` if the bridge
    JSON was not present and therefore not updated).
    """
    if repo_root is None:
        repo_root = find_repo_root()
    out: Dict[str, Optional[Path]] = {}
    for key in keys:
        if key not in ARTIFACT_TABLE:
            continue
        rec = build_artifact_record(key, repo_root=repo_root)
        bridge_rel = ARTIFACT_TABLE[key]["bridge"]
        if repo_root is None:
            out[key] = None
            continue
        bridge_path = _resolve(repo_root, bridge_rel)
        if not bridge_path.exists():
            # Bridge is optional.  Skip silently and report None.
            out[key] = None
            continue
        out[key] = _write_bridge(bridge_path, rec)
    return out


# ----------------------------------------------------------------------
# 6.  Convenience: import-friendly summary
# ----------------------------------------------------------------------

def summary(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Return a small summary of the three artifacts.  Never invents
    hashes; missing source / compiled files show up as None sha."""
    if repo_root is None:
        repo_root = find_repo_root()
    return {key: build_artifact_record(key, repo_root=repo_root)
            for key in CANONICAL_KEYS}


# ----------------------------------------------------------------------
# 7.  CLI
# ----------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m formal_verification.proof_hashes",
        description=(
            "Compute SHA-256 of Lean / Coq / Isabelle proof-assistant "
            "artifacts and (optionally) wire them into the QECTOR "
            "bridge JSONs.  No hardcoded absolute paths: the repo "
            "root is auto-detected from this file's location, or "
            "supplied via --root."
        ),
    )
    p.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Path to the QECTOR repo root.  Default: auto-detect.",
    )
    p.add_argument(
        "--key",
        action="append",
        choices=CANONICAL_KEYS,
        default=None,
        help=(
            "Restrict to one or more of {lean, coq, isabelle}.  "
            "Default: all three."
        ),
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--print",
        action="store_true",
        help="Print a JSON summary to stdout.  No files are written.",
    )
    g.add_argument(
        "--write",
        action="store_true",
        help="Write each record into the matching bridge JSON (default).",
    )
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    keys = args.key if args.key else CANONICAL_KEYS
    repo_root = args.root.resolve() if args.root else find_repo_root()
    if args.print or not args.write and not args.print:
        # Default behaviour (no flag) is also "print".
        recs = {k: build_artifact_record(k, repo_root=repo_root) for k in keys}
        json.dump(recs, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return 0
    if args.write:
        written = write_all_artifact_hashes(repo_root=repo_root, keys=keys)
        for k, p in written.items():
            if p is None:
                print(f"{k}: bridge not found, skipped", file=sys.stderr)
            else:
                print(f"{k}: wrote {p}", file=sys.stderr)
        return 0
    return 0  # unreachable; argparse's mutually_exclusive_group catches


if __name__ == "__main__":
    sys.exit(main())
