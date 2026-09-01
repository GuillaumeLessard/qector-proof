"""Distance certificate store (Lean-QEC / QECLean) for Phase D.

Records hashes next to manual SHA-256 and wheel SHA-256 per TODO.
Keeps distance claims separated from algebraic decoder contracts.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

from certification.constants import CANONICAL_MANUAL_SHA256, PINNED_QECTOR_VERSION

class DistanceCertificateStore:
    """Stores distance certificate hashes for each code family."""
    def __init__(self):
        self.certs: Dict[str, Dict[str, Any]] = {}
        self._populate_defaults()

    def _populate_defaults(self):
        # Entries from Lean-QEC / QECLean
        for key, cfg in [
            ("[[90,8,10]]", {"n":90,"k":8,"d":10,"family":"bivariate_bicycle","source":"Lean-QEC"}),
            ("[[70,6,9]]", {"n":70,"k":6,"d":9,"family":"bivariate_bicycle","source":"Lean-QEC"}),
            ("[[144,12,12]]-gross", {"n":144,"k":12,"d":12,"family":"gross","source":"QECLean"}),
            ("toric_L3", {"n":9,"k":2,"d":3,"family":"toric","source":"QECLean"}),
            ("toric_L5", {"n":25,"k":2,"d":5,"family":"toric","source":"QECLean"}),
            ("surface_d3", {"n":9,"k":1,"d":3,"family":"surface","source":"QECLean"}),
        ]:
            stmt = (
                f"literature citation only: {cfg['source']} lists {key} "
                f"n={cfg['n']} k={cfg['k']} d={cfg['d']} ({cfg['family']}); "
                f"this suite does not vendor a compiled distance proof object"
            )
            h = hashlib.sha256(stmt.encode()).hexdigest()
            self.certs[key] = {
                "code": key, **cfg,
                "certificate_hash": h,
                "statement": stmt,
                "proof_object": None,
                "formally_verified": False,
                "status": "literature_citation_only",
                "separation_note": (
                    "Distance is a side-channel (manual Ch. 27.2), never mixed "
                    "into Hc=s / dual claims. Hash is of the citation string; "
                    "D2 requires a compiled .olean/.vo which is not shipped."
                ),
            }

    def add_code(self, code_id: str, n: int, k: int, d: int, family: str, source: str, lean_hash: Optional[str]=None) -> Dict[str,Any]:
        stmt = f"{code_id} n={n} k={k} d={d} family={family} source={source}"
        h = lean_hash or hashlib.sha256(stmt.encode()).hexdigest()
        rec = {"code": code_id, "n":n,"k":k,"d":d,"family":family,"source":source,"certificate_hash":h,"statement":stmt}
        self.certs[code_id]=rec
        return rec

    def record_next_to_manual(self) -> Dict[str, Any]:
        return {
            "manual_sha256": CANONICAL_MANUAL_SHA256,
            "wheel_version": PINNED_QECTOR_VERSION,
            "distance_hashes": {k: v["certificate_hash"] for k,v in self.certs.items()},
            "discipline": "Distance claims are out-of-scope for decoder algebraic contracts (TODO 7); stored side-by-side, not mixed",
        }

    def write(self, out_dir: Path) -> Path:
        out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
        body = {
            "schema": "qector-distance-certs-v1",
            "certificates": self.certs,
            "alongside": self.record_next_to_manual(),
        }
        from certification.sidecar import write_json_with_sidecar
        p = out_dir / "distance_certificates.json"
        write_json_with_sidecar(p, body)
        return p
