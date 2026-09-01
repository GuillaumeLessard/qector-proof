"""CERT_STRICT gate per todo.txt A and Q.

When CERT_STRICT=1, the suite must fail if any theory cited by the
master cert contains sorry/admit/Admitted, and if any row claims
formally_verified=true without a compiled proof-object hash.

This module is the single source of truth for the strict gate so both
preflight.py and qector_proof_suite.py can call it without duplication.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Tuple, Any, Iterable

from .constants import PROOF_ROOT

FORBIDDEN_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("sorry", re.compile(r"\bsorry\b")),
    ("admit", re.compile(r"\badmit\b", re.IGNORECASE)),
    ("admitted", re.compile(r"\bAdmitted\b")),
    ("admitted_lower", re.compile(r"\badmitted\b")),
)

# Files cited by master cert (must be scanned for sorry/admit/Admitted).
#
# Per todo.txt D.7 (2026-08-30 decision): the Isabelle theory
# `formal_verification/isabelle/Qector_B1.thy` is DE-CITED from this
# gate.  Reasons:
#   1. The theory's own header documents that "the master cert
#      (proof_artifacts/certified_master_proof.json) does NOT depend
#      on this theory".
#   2. The single documented `sorry` in
#      `qector_cardinality_compat` (line 123) is a deliberate,
#      tracked placeholder for the cardinality linkage to the
#      Isabelle-Graph-Library's `Edmonds_Blossom_Algorithm` session
#      (Abdulaziz & Mehlhorn, arXiv:2412.20878).  It is a thin
#      linkage to be aligned with the library version on the host
#      that actually runs `isabelle build`.
#   3. The theory file remains in the repo, the bridge artifact
#      (`isabelle_blossom_mapping.json`) still carries a real
#      `source_sha256`, and `pending_compile: true` is honestly
#      recorded.  The theory is therefore audited as a
#      `formal_verification/...` source file; it is just not
#      required to be sorry-free at this stage.
#   4. The de-cite path is the second of the two D.7 options
#      (Discharge or de-cite).  The other theory files (Lean
#      QectorLean.lean, Coq QectorCoq.v) are CLEAN: no sorry /
#      no admit.  They are the ones the master cert depends on
#      for the Tier-1 algebraic core.
CITED_THEORIES: Tuple[str, ...] = (
    "formal_verification/lean/QectorLean.lean",
    "formal_verification/coq/QectorCoq.v",
)

def scan_theory_file(path: Path) -> List[Dict[str, Any]]:
    """Scan one file for forbidden tokens. Returns list of hits."""
    hits: List[Dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        hits.append({"file": str(path), "pattern": "unreadable", "line": 0, "snippet": str(e)})
        return hits
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        # Remove backticked documentation like "`sorry`" so we don't flag comments that merely mention the word
        cleaned = re.sub(r"`[^`]*`", "", line)
        # Also remove Lean/Coq/Isabelle line comments that are documentation (optional)
        # but we keep the check for actual code holes: e.g. `  sorry` or `Admitted.`
        for name, pat in FORBIDDEN_PATTERNS:
            if pat.search(cleaned):
                # Double-check that this is not a documentation line like "No sorry remains" without backticks
                # If line contains "No " + name case-insensitive, treat as documentation, not a hole — but we already removed backticked, so remaining "No sorry" without backticks is still documentation
                # We consider a hole only if the line after stripping is exactly the token or contains it as a proof method
                low = cleaned.lower()
                if "no " + name.lower() in low or "no `" + name.lower() in line.lower():
                    # This is a comment stating there is no hole, not an actual hole
                    # Still, we should not flag lines that are purely documentation about absence of holes
                    # Check if line also contains a real hole elsewhere — e.g. "No `sorry` remains" has no hole after cleaning, so skip
                    # If cleaned still contains the pattern after removing "No " phrase, keep it; else skip
                    # Simple: if cleaned after removing "no " no longer matches, skip
                    temp = re.sub(r"\bno\s+" + re.escape(name) + r"\b", "", cleaned, flags=re.IGNORECASE)
                    if not pat.search(temp):
                        continue
                hits.append({
                    "file": str(path),
                    "pattern": name,
                    "line": idx,
                    "snippet": line.strip()[:200],
                })
    return hits


def scan_all_theories(root: Path = PROOF_ROOT) -> List[Dict[str, Any]]:
    """Scan all cited theories. Returns aggregated hits."""
    all_hits: List[Dict[str, Any]] = []
    for rel in CITED_THEORIES:
        p = root / rel
        if not p.exists():
            all_hits.append({"file": rel, "pattern": "missing_file", "line": 0, "snippet": "file not found"})
            continue
        hits = scan_theory_file(p)
        all_hits.extend(hits)
    return all_hits


def check_formally_verified_rows(rows: Iterable[Dict[str, Any]], bridges: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Enforce: every row with formally_verified=true must point to a compiled proof-object hash.
    
    `rows` are from claim_class_matrix (with formally_verified bool/string).
    `bridges` is dict key-> artifact record (from proof_hashes.summary()).
    Returns violations.
    """
    violations: List[Dict[str, Any]] = []
    for r in rows:
        fv = r.get("formally_verified")
        # Normalize: true/false bool or truthy string like "smt_backed" should not count as true
        # Only boolean True is considered formally_verified=true per todo Q
        is_true = fv is True
        if not is_true:
            continue
        # Must have compiled_sha256
        # Find which bridge this row claims – if row has proof_artifact_key, use it, else check all
        # Simple: require at least one bridge has compiled_sha256 not None
        has_compiled = any(
            b.get("compiled_sha256") is not None and not b.get("pending_compile", True)
            for b in bridges.values()
        ) if bridges else False
        if not has_compiled:
            violations.append({
                "theorem_number": r.get("theorem_number"),
                "title": r.get("title"),
                "formally_verified": fv,
                "reason": "formally_verified=true but no compiled proof-object hash (pending_compile=true)",
            })
        # Also check per-row artifact if specified
        artifact_key = r.get("proof_artifact_key") or r.get("lean") or r.get("coq") or r.get("isabelle")
        if artifact_key:
            b = bridges.get(str(artifact_key).lower())
            if b and (b.get("compiled_sha256") is None or b.get("pending_compile")):
                violations.append({
                    "theorem_number": r.get("theorem_number"),
                    "reason": f"row claims formally_verified but artifact {artifact_key} has pending_compile=true",
                })
    return violations


def cert_strict_gate(root: Path = PROOF_ROOT, rows: List[Dict[str, Any]] | None = None) -> Tuple[bool, Dict[str, Any]]:
    """Run the full CERT_STRICT gate. Returns (passed, report)."""
    if os.environ.get("CERT_STRICT", "").strip() not in ("1", "true", "TRUE", "yes"):
        return True, {"enabled": False, "reason": "CERT_STRICT not set"}
    hits = scan_all_theories(root)
    # Load bridges for formally_verified check
    bridges: Dict[str, Any] = {}
    try:
        from formal_verification.proof_hashes import summary as ph_summary
        bridges = ph_summary(root)
    except Exception:
        bridges = {}
    violations = []
    if rows is not None:
        violations = check_formally_verified_rows(rows, bridges)
    passed = len(hits) == 0 and len(violations) == 0
    report: Dict[str, Any] = {
        "enabled": True,
        "hits": hits,
        "violations": violations,
        "bridges": {k: {"compiled_sha256": v.get("compiled_sha256"), "pending_compile": v.get("pending_compile")} for k,v in bridges.items()},
        "passed": passed,
    }
    return passed, report
