"""preflight.py — one-shot manual pre-flight check for qector-proof-suite.

Run from any CWD inside the repo:
    python preflight.py

This script is read-only.  It verifies, in order:

  1. Every hard runtime dep imports cleanly at the version pinned in
     `requirements.lock`.
  2. Every optional / formal-layer dep is either installed or honestly
     reported as missing (suite does not require it).
  3. The three proof_artifact bridges (`lean4_mathlib_overview.json`,
     `coq_bridge.json`, `isabelle_blossom_mapping.json`) are present
     and their `proof_artifact` block carries a real source SHA-256
     plus an honest, internally-consistent `pending_compile` flag
     (True with no compiled_sha256 for a toolchain not yet run;
     False with a real compiled_sha256 once it has been -- e.g. Coq
     on this host, see todo4.md sec.1.5/8/10).
  4. Each bridge's sidecar SHA-256 matches the file bytes.
  5. The proof-assistant source files (`*.lean`, `*.v`, `*.thy`) exist
     and the source SHA-256 in the bridge matches the on-disk bytes.
  6. The test suite (`tests/test_proof_hashes.py`) passes.

Exit code:
    0   all checks PASS (or are honestly skipped because the formal
        proof toolchain is absent on this host)
    1   at least one HARD check failed
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.metadata as md
import json
import sys
from pathlib import Path
from typing import List, Tuple


# ---------- Configuration ----------

HARD_DEPS: List[Tuple[str, str]] = [
    # (pip name, import name)
    ("qector-decoder-v3", "qector_decoder_v3"),
    ("numpy", "numpy"),
    ("sympy", "sympy"),
    ("paranoid-scientist", "paranoid"),
    ("stim", "stim"),
    ("pytest", "pytest"),
]

OPTIONAL_DEPS: List[Tuple[str, str]] = [
    ("z3-solver", "z3"),
    ("cvc5", "cvc5"),
    ("provably", "provably"),
    ("symproof", "symproof"),
]

BRIDGE_FILES = (
    "proof_artifacts/lean4_mathlib_overview.json",
    "proof_artifacts/coq_bridge.json",
    "proof_artifacts/isabelle_blossom_mapping.json",
)

EXPECTED_SCHEMA = "qector-proof-artifact-v1"

ARTIFACT_SOURCES = {
    "lean":     "formal_verification/lean/QectorLean.lean",
    "coq":      "formal_verification/coq/QectorCoq.v",
    "isabelle": "formal_verification/isabelle/attic/Qector_B1.thy",
}


# ---------- Pretty printer ----------

_GREEN = "\x1b[32m"
_RED   = "\x1b[31m"
_YEL   = "\x1b[33m"
_RST   = "\x1b[0m"

def _supports_color() -> bool:
    return sys.stdout.isatty() and (
        sys.platform != "win32" or "WT_SESSION" in __import__("os").environ
        or "ANSICON" in __import__("os").environ
    )

_COLOR = _supports_color()

def _ok(msg: str) -> str:
    return f"{_GREEN}PASS{_RST}  {msg}" if _COLOR else f"PASS  {msg}"

def _warn(msg: str) -> str:
    return f"{_YEL}WARN{_RST}  {msg}" if _COLOR else f"WARN  {msg}"

def _fail(msg: str) -> str:
    return f"{_RED}FAIL{_RST}  {msg}" if _COLOR else f"FAIL  {msg}"


# ---------- Checks ----------

def find_repo_root() -> Path:
    """Walk up from this file looking for pyproject.toml."""
    cur = Path(__file__).resolve().parent
    for _ in range(12):
        if (cur / "pyproject.toml").exists() or (cur / ".git").exists():
            return cur
        parent = cur.parent
        if parent == cur:
            return Path(__file__).resolve().parent
        cur = parent
    return Path(__file__).resolve().parent


def check_hard_deps() -> int:
    """Verify every hard dep is installed and importable.

    Note: `qector_decoder_v3` and `sympy` are slow to import on a
    cold cache (~30s and ~15s respectively on the certification
    host).  To skip the import check and only verify package
    metadata, set the env var `QECTOR_PREFLIGHT_FAST=1`.
    """
    fast = __import__("os").environ.get("QECTOR_PREFLIGHT_FAST") == "1"
    print("== Hard runtime dependencies ==")
    if fast:
        print(_warn("QECTOR_PREFLIGHT_FAST=1  (metadata-only, not import)"))
    failures = 0
    for pip_name, import_name in HARD_DEPS:
        try:
            v = md.version(pip_name)
        except md.PackageNotFoundError:
            print(_fail(f"{pip_name:30s} NOT INSTALLED"))
            failures += 1
            continue
        if fast:
            print(_ok(f"{pip_name:30s} {v}  (metadata-only)"))
            continue
        if import_name in sys.modules:
            print(_ok(f"{pip_name:30s} {v}  (already loaded)"))
            continue
        try:
            importlib.import_module(import_name)
            print(_ok(f"{pip_name:30s} {v}"))
        except ImportError as e:
            print(_fail(f"{pip_name:30s} install OK but import failed: {e}"))
            failures += 1
    return failures


def check_optional_deps() -> int:
    print()
    print("== Optional / formal-layer dependencies ==")
    warnings = 0
    for pip_name, import_name in OPTIONAL_DEPS:
        try:
            v = md.version(pip_name)
            importlib.import_module(import_name)
            print(_ok(f"{pip_name:30s} {v}"))
        except (md.PackageNotFoundError, ImportError):
            print(_warn(f"{pip_name:30s} not installed (suite still works)"))
            warnings += 1
    return 0  # warnings don't fail the preflight


def check_bridges(root: Path) -> int:
    print()
    print("== proof_artifact bridges ==")
    failures = 0
    for rel in BRIDGE_FILES:
        p = root / rel
        if not p.exists():
            print(_fail(f"{rel}: missing"))
            failures += 1
            continue
        # Sidecar check
        sc = p.with_suffix(p.suffix + ".sha256")
        if not sc.exists():
            print(_fail(f"{rel}: sidecar missing"))
            failures += 1
            continue
        with sc.open(encoding="utf-8") as f:
            recorded = f.read().split()[0]
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if recorded != actual:
            print(_fail(f"{rel}: sidecar mismatch"))
            failures += 1
            continue
        # proof_artifact block
        with p.open(encoding="utf-8") as f:
            body = json.load(f)
        pa = body.get("proof_artifact")
        if not pa:
            print(_fail(f"{rel}: proof_artifact block missing"))
            failures += 1
            continue
        if body.get("proof_artifact_schema") != EXPECTED_SCHEMA:
            print(_fail(f"{rel}: schema != {EXPECTED_SCHEMA}"))
            failures += 1
            continue
        # `pending_compile` is honestly derived from disk state by
        # proof_hashes.build_artifact_record(): False once a real
        # compiled artifact exists (.vo/.olean/.thy.ML), True until
        # then. It is NOT required to always be True -- that was only
        # ever true before any proof-assistant toolchain had been run
        # against this workspace. Check internal consistency instead
        # of a blanket constant (mirrors the same fix applied to
        # tests/test_proof_hashes.py::TestBuildArtifactRecord::test_all_keys
        # this session -- see todo4.md sec.8/10 for the real command
        # output this was verified against).
        pending = pa.get("pending_compile")
        compiled_sha = pa.get("compiled_sha256")
        if pending is True and compiled_sha is not None:
            print(_fail(f"{rel}: pending_compile=true but compiled_sha256 is set (inconsistent)"))
            failures += 1
            continue
        if pending is False and compiled_sha is None:
            print(_fail(f"{rel}: pending_compile=false but compiled_sha256 is null (inconsistent)"))
            failures += 1
            continue
        if pending not in (True, False):
            print(_fail(f"{rel}: pending_compile is not a bool ({pending!r})"))
            failures += 1
            continue
        if pa.get("source_sha256") is None:
            print(_fail(f"{rel}: source_sha256 is null"))
            failures += 1
            continue
        # Cross-check source file SHA
        key = pa["key"]
        src_rel = ARTIFACT_SOURCES.get(key)
        if not src_rel:
            print(_warn(f"{rel}: unknown key {key!r}"))
            continue
        src = root / src_rel
        if not src.exists():
            print(_fail(f"{rel}: source file missing at {src}"))
            failures += 1
            continue
        actual_src_hash = hashlib.sha256(src.read_bytes()).hexdigest()
        if pa["source_sha256"] != actual_src_hash:
            print(_fail(f"{rel}: source_sha256 mismatch"))
            failures += 1
            continue
        status_word = "pending_compile=false (compiled)" if pending is False else "pending_compile=true"
        print(_ok(f"{rel}: sidecar ok, schema {EXPECTED_SCHEMA}, "
                  f"source_hash ok, {status_word}"))
    return failures


def check_proof_assistant_sources(root: Path) -> int:
    print()
    print("== Proof-assistant source files ==")
    failures = 0
    for key, rel in ARTIFACT_SOURCES.items():
        p = root / rel
        if not p.exists():
            print(_fail(f"{key}: {rel} missing"))
            failures += 1
            continue
        size = p.stat().st_size
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        print(_ok(f"{key:10s} {rel:60s} {size:>7d} bytes  sha256={h[:16]}…"))
    return failures


def check_tests(root: Path) -> int:
    """Run the in-process proof_hashes test suite.

    Skipped if `QECTOR_PREFLIGHT_FAST=1` is set.  The full
    `unittest` invocation costs ~3-9s (Z3 import dominates), so
    users running preflight as a quick sanity check can opt out.
    """
    print()
    print("== tests/test_proof_hashes.py ==")
    if __import__("os").environ.get("QECTOR_PREFLIGHT_FAST") == "1":
        print(_warn("QECTOR_PREFLIGHT_FAST=1  (skipping unittest)"))
        return 0
    import subprocess
    r = subprocess.run(
        [sys.executable, "-m", "unittest", "tests.test_proof_hashes"],
        cwd=str(root), capture_output=True, text=True,
    )
    out = r.stdout + r.stderr
    if r.returncode == 0 and "OK" in out:
        print(_ok(f"all in-process tests passed"))
        return 0
    print(_fail(f"tests FAILED (exit {r.returncode})"))
    for line in out.strip().splitlines()[-30:]:
        print("    " + line)
    return 1


# ---------- Main ----------

def main() -> int:
    print(f"qector-proof-suite preflight  (suite v1.2.1)")
    print("=" * 50)
    root = find_repo_root()
    print(f"repo root: {root}")
    print()
    print("Tip: set QECTOR_PREFLIGHT_FAST=1 to skip the slow")
    print("     `qector_decoder_v3` / `sympy` imports and the")
    print("     unittest invocation.  Fast mode is metadata-only.")
    print()

    failures = 0
    failures += check_hard_deps()
    failures += check_optional_deps()
    failures += check_bridges(root)
    failures += check_proof_assistant_sources(root)
    failures += check_tests(root)

    # CERT_STRICT gate per todo.txt A (checked in preflight when env set)
    cert_strict = __import__("os").environ.get("CERT_STRICT", "").strip() in ("1", "true", "TRUE", "yes")
    if cert_strict:
        print()
        print("== CERT_STRICT gate (todo A, Q) ==")
        try:
            from certification.strict import scan_all_theories, check_formally_verified_rows
            from formal_verification.proof_hashes import summary as ph_summary
            hits = scan_all_theories(root)
            if hits:
                print(_fail(f"CERT_STRICT: {len(hits)} forbidden token(s) found in cited theories:"))
                for h in hits[:10]:
                    print(f"    {h['file']}:{h['line']} {h['pattern']} -> {h['snippet'][:100]}")
                failures += len(hits)
            else:
                print(_ok("CERT_STRICT: no sorry/admit/Admitted in cited theories"))
            # Check formally_verified requires compiled hash
            try:
                ph = ph_summary(root)
            except Exception:
                ph = {}
            # Load claim_class_matrix if present
            import json as _json
            matrix_path = root / "proof_artifacts" / "claim_class_matrix_v2.json"
            rows = []
            if matrix_path.exists():
                try:
                    body = _json.loads(matrix_path.read_text(encoding="utf-8"))
                    rows = body.get("rows", [])
                except Exception:
                    rows = []
            violations = check_formally_verified_rows(rows, ph)
            if violations:
                print(_fail(f"CERT_STRICT: {len(violations)} formally_verified violation(s):"))
                for v in violations[:5]:
                    print(f"    {v}")
                failures += len(violations)
            else:
                print(_ok("CERT_STRICT: formally_verified rows ok (each points to compiled hash when true)"))
        except Exception as e:
            print(_fail(f"CERT_STRICT check failed with exception: {e}"))
            failures += 1
    else:
        # In non-strict mode, still warn honestly about pending_compile
        try:
            from certification.strict import scan_all_theories
            hits = scan_all_theories(root)
            if hits:
                print()
                print(_warn(f"Theories contain {len(hits)} sorry/admit token(s) (honest D1, pending_compile=true). Set CERT_STRICT=1 to enforce gate."))
        except Exception:
            pass

    print()
    if failures == 0:
        print(_ok("preflight: all checks passed"))
        return 0
    print(_fail(f"preflight: {failures} failure(s)"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
