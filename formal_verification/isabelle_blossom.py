"""Isabelle/HOL blossom mapping (TODO 2.3).

Paper: arXiv:2412.20878, JAR 2026 (Abdulaziz & Mehlhorn)
First complete formal correctness proof of Edmonds' blossom shrinking.

We map Isabelle blossom invariants to QECTOR B1 checks and show how
QECTOR dual-feasibility claims derive as lemmas on top of Isabelle library.

Licensing: Isabelle HOL library is BSD; Abdulaziz & Mehlhorn AFP entry is
BSD as well — compatible with QECTOR source-available. No copyleft.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, List
import hashlib

ISABELLE_INVARIANTS = {
    "matching_invariant": "matching is a set of vertex-disjoint edges",
    "blossom_invariant": "blossom is odd cycle with base; contracted graph preserves augmenting paths",
    "dual_invariant": "forall edge (u,v): y_u + y_v + Σ z_B ≥ w_uv  (dual feasible)  <=> B1 slack ≥0",
    "tight_edge_invariant": "matching ⊆ E_tight where slack=0",
    "forest_invariant": "alternating forest with Grow/Frozen/Shrinking states; parent pointers acyclic",
}

QECTOR_B1_MAPPING = {
    "dual_slack_ge_0": "maps to dual_invariant with y_u = dual var of vertex u, z_B for blossom B",
    "tight_edge_inclusion": "maps to tight_edge_invariant: any MWPM can be chosen inside E_tight",
    "forest_invariants": "maps to forest_invariant: SparseBlossom states {Growing,Frozen,Shrinking} refine Isabelle's Grow/Match/Blossom",
    "collision_time": "maps to Isabelle's dual update step: t* = (w - y_u - y_v)/2 for both growing",
    "event_queue": "maps to Isabelle's priority queue of tight edges ordered by slack/2",
}

def mapping_document() -> Dict[str, Any]:
    return {
        "paper": "arXiv:2412.20878, Journal of Automated Reasoning 2026, Abdulaziz & Mehlhorn",
        "isabelle_invariants": ISABELLE_INVARIANTS,
        "qector_mapping": QECTOR_B1_MAPPING,
        "derivation_sketch": [
            "Attic theory Qector_B1.thy proves only: every finite graph has a cardinality-optimal matching (existence from finiteness of Pow G).",
            "It is NOT part of the cert (formal_verification/isabelle/attic/README.md).",
            "Weighted dual slack, collision t*, blossom invariants, and tight-edge MWPM (manual Thm 5–7) have no published Isabelle formalisation.",
            "No invented lemma names (tight_edges_contain_optimal_matching is not in the Graph Library).",
        ],
        "cert_status": "not_part_of_cert",
        "formally_verified": False,
        "attic": "formal_verification/isabelle/attic/Qector_B1.thy",
        "licensing": "Isabelle/HOL BSD; AFP entry BSD — reuse allowed with attribution, no viral copyleft; note in LICENSE.txt if Isabelle files vendored",
        "reuse_constraint": "If vending Isabelle theories, keep AFP BSD header; QECTOR source-available remains separate",
    }

def write_isabelle_artifacts(out_dir: Path) -> Dict[str, Path]:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    attic = Path(__file__).parent / "isabelle" / "attic" / "Qector_B1.thy"
    if attic.exists():
        (out_dir / "Qector_B1.thy").write_text(
            attic.read_text(encoding="utf-8"), encoding="utf-8"
        )
    doc = mapping_document()
    from certification.sidecar import write_json_with_sidecar
    pj = out_dir / "isabelle_blossom_mapping.json"
    write_json_with_sidecar(pj, doc)
    return {"thy": attic, "json": pj}
