"""QECLean bridge (https://github.com/Stavan-Jain/QECLean).

Toric-code family distance exactly L for every L≥2, IBM gross code [[144,12,12]].
Compares methodology with Lean-QEC.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, Any

class QECLeanBridge:
    """Mirrors QECLean verified statements for QECTOR integration."""
    def toric_code_lemma(self, L: int) -> Dict[str, Any]:
        assert L >= 2
        stmt = (
            f"literature citation only: QECLean states toric distance = {L} "
            f"for L>=2; this suite does not vendor a compiled QECLean proof object"
        )
        h = hashlib.sha256(f"{stmt}_{L}".encode()).hexdigest()
        return {
            "family": "toric",
            "L": L,
            "lean_statement": stmt,
            "instantiated_hash": h,
            "proof_object": None,
            "formally_verified": False,
            "status": "literature_citation_only",
            "paper": "QECLean toric family formalization (not vendored)",
            "comparison": "Literature pointer only. Not G7 kernel evidence.",
        }

    def gross_code_certificate(self) -> Dict[str, Any]:
        stmt = (
            "literature citation only: QECLean lists IBM gross [[144,12,12]]; "
            "this suite does not vendor a compiled QECLean proof object"
        )
        h = hashlib.sha256(stmt.encode()).hexdigest()
        return {
            "code": "[[144,12,12]]",
            "family": "bivariate_bicycle_gross",
            "lean_statement": stmt,
            "hash": h,
            "proof_object": None,
            "formally_verified": False,
            "status": "literature_citation_only",
            "note": "Literature pointer only. Not G7 kernel evidence.",
        }

    def compare_with_lean_qec(self) -> Dict[str, Any]:
        return {
            "lean_qec": "General: stabilizer theory, binary symplectic, CSS + Bicycle families; distance certificates for 90/70/144 qubit codes via automated tactic",
            "qeclean": "Specialized: toric L exact + gross 144; Lean 4 proofs via explicit homology and polynomial ring reasoning",
            "use_for_qector": "If adding surface/toric: QECLean lemma directly gives distance L; if adding qLDPC/bicycle: Lean-QEC's automated distance tactic is more general. Keep both hashes and choose per family.",
            "recommendation": "Use Lean-QEC for new bicycle codes, QECLean for toric/surface; record both hashes side-by-side per TODO Phase D",
        }

    def usefulness_for_qector(self) -> Dict[str, Any]:
        return {
            "surface_toric": "High — toric distance L proof reusable; surface d=5/7 already in QECTOR can be tagged with QECLean hash",
            "bicycle": "Medium — prefer Lean-QEC for bicycle automation",
            "gross_144": "Future — if gross code ingested, QECLean gives certified [[144,12,12]]",
        }

    def write_artifact(self, out_dir: Path) -> Path:
        out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "source": "QECLean https://github.com/Stavan-Jain/QECLean",
            "toric_L3": self.toric_code_lemma(3),
            "toric_L5": self.toric_code_lemma(5),
            "gross": self.gross_code_certificate(),
            "comparison": self.compare_with_lean_qec(),
            "usefulness": self.usefulness_for_qector(),
        }
        from certification.sidecar import write_json_with_sidecar
        p = out_dir / "qeclean_bridge.json"
        write_json_with_sidecar(p, data)
        return p
