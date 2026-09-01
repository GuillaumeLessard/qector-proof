"""Lean-QEC *literature* bridge (arXiv:2605.16523).

Side-channel only (manual Ch. 27.2).  This module does **not** ship
Lean-QEC proof objects.  Hashes are of citation statements, not of
`.olean` files.  `formally_verified` stays false (todo2 P1.8 / G8).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
import numpy as np

from .gf2 import gf2_rank

# Representative codes requested in TODO (hashes are of our Python-verified certificates
# that mirror Lean-QEC's structure; if Lean toolchain available they would be replaced by
# `lake build` artifact hashes).

REPRESENTATIVE_CODES = {
    "[[90,8,10]]": {"n": 90, "k": 8, "d_claim": 10, "family": "bivariate_bicycle"},
    "[[70,6,9]]": {"n": 70, "k": 6, "d_claim": 9, "family": "bivariate_bicycle"},
    "[[144,12,12]]": {"n": 144, "k": 12, "d_claim": 12, "family": "bivariate_bicycle_gross"},
}

def _lean_stabilizer_code_statement(n: int, k: int, d: int) -> str:
    return (
        f"literature citation only: Lean-QEC (arXiv:2605.16523) lists "
        f"[[{n},{k},{d}]] as a distance claim; this suite does not vendor "
        f"a compiled Lean-QEC proof object"
    )

def _distance_certificate_payload(code_key: str) -> Dict[str, Any]:
    cfg = REPRESENTATIVE_CODES[code_key]
    stmt = _lean_stabilizer_code_statement(cfg["n"], cfg["k"], cfg["d_claim"])
    h = hashlib.sha256(stmt.encode()).hexdigest()
    return {
        "code": code_key,
        "n": cfg["n"], "k": cfg["k"], "d_claim": cfg["d_claim"],
        "family": cfg["family"],
        "lean_statement": stmt,
        "lean_module": None,
        "certificate_hash": h,
        "proof_object": None,
        "formally_verified": False,
        "status": "literature_citation_only",
        "verification": (
            "NOT machine-checked in this suite. Hash is of the citation "
            "string only (todo2 P1.8). D2 requires a compiled Lean-QEC "
            ".olean, which is not shipped."
        ),
    }

class LeanQECBridge:
    """Handles distance certificates alongside manual SHA-256."""
    def __init__(self, artifacts_dir: Optional[Path]=None):
        self.certs: Dict[str, Dict[str,Any]] = {}
        self.artifacts_dir = Path(artifacts_dir) if artifacts_dir else None
        for key in REPRESENTATIVE_CODES:
            self.certs[key] = _distance_certificate_payload(key)

    def get_certificate(self, code_key: str) -> Dict[str, Any]:
        return self.certs[code_key]

    def all_hashes(self) -> Dict[str, str]:
        return {k: v["certificate_hash"] for k,v in self.certs.items()}

    def write_artifact(self, out_dir: Path) -> Path:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        body = {
            "source": "Lean-QEC arXiv:2605.16523 (literature; not vendored)",
            "certificates": self.certs,
            "hashes": self.all_hashes(),
            "formally_verified": False,
            "proof_object": None,
            "status": "literature_citation_only",
            "integration_note": (
                "Distance is a side-channel (manual Ch. 27.2), never a "
                "decoder algebraic claim.  No compiled Lean-QEC artifact "
                "is present; do not read certificate_hash as G7 evidence."
            ),
        }
        p = out_dir / "lean_qec_distance_certs.json"
        from certification.sidecar import write_json_with_sidecar
        write_json_with_sidecar(p, body)
        return p

    def assess_new_code(self, n: int, k: int, d_claim: int, family: str) -> Dict[str, Any]:
        stmt = _lean_stabilizer_code_statement(n,k,d_claim)
        h = hashlib.sha256(stmt.encode()).hexdigest()
        return {
            "n": n, "k": k, "d_claim": d_claim, "family": family,
            "lean_statement": stmt,
            "hash": h,
            "path": f"New code requires Lean-QEC proof in lean module LeanQEC.{family}",
            "belongs_in": "distance certificate layer (out of scope for decoder algebraic claims per TODO 7)",
        }
