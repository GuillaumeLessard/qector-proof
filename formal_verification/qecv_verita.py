"""QECV / VERITA bridge and other QEC verification work.

- QECV arXiv:2111.13728 (conceptual ancestor of Veri-QEC)
- QuantumSE (Fang & Ying 2024) symbolic execution
- Fault-tolerance symbolic execution (2025)
- Stim baselines kept complementary

Extracts stabilizer assertion language ideas still relevant.
"""
from __future__ import annotations

from typing import Dict, Any, List
import numpy as np
from .gf2 import syndrome

def qecv_assertion_language() -> Dict[str, Any]:
    return {
        "paper": "arXiv:2111.13728 QECV",
        "relationship_to_veriqec": "QECV introduced stabilizer assertions + verified decoder logic; Veri-QEC extends with Pauli-error reduction and SMT automation",
        "still_relevant_ideas": [
            "gstab assertion: `assert g in Stab`  (stabilizer group membership)",
            "syndrome assertion: `assert Hc == s` as loop invariant",
            "decoder post-condition: `ensures Hc==s` for matching decoders",
            "degeneracy handling via coset quantification",
        ],
        "qector_mapping": {
            "gstab": "is_in_im_HT(H, c+e) check in math_proofs/layer.py:prove_T2",
            "syndrome_assertion": "syndrome_faithful(H,c,s) with Z3 oracle",
            "post_condition": "CertificationArtifact.record with Hc=s",
        }
    }

def quantumse_notes() -> Dict[str, Any]:
    return {
        "tool": "QuantumSE (Fang & Ying 2024) — symbolic execution for QEC bug finding",
        "use_for_qector": "Complementary bug-finding on decoder control flow; not a proof but finds corner-case where Hc!=s",
        "status": "Monitor; run symbolic execution on SparseBlossom edge-case where w ties cause degeneracy",
    }

def fault_tolerance_notes() -> Dict[str, Any]:
    return {
        "tool": "Fault-tolerance symbolic execution (2025) for logical ops on surface/toric",
        "use_for_qector": "Future when logical Clifford gates added; tracks logical error propagation through code deformations",
        "status": "Out of scope for current algebraic decoder contracts; keep as watcher",
    }

def stim_complementarity() -> Dict[str, Any]:
    return {
        "role": "Stim simulation baselines already in QECTOR goldens — kept as complementary, not formal",
        "rationale": "Stim gives statistical LER samples; SMT gives proof for weight≤t. Both needed, distinct claim boundaries (TODO 7)",
        "integration": "B4 Stim DEM round-trip validates Stim->QECTOR graph conversion but does not claim formal verification",
    }

def write_artifact_qecv_verita(out_dir) -> Any:
    from pathlib import Path
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "qecv": qecv_assertion_language(),
        "quantumse": quantumse_notes(),
        "fault_tolerance": fault_tolerance_notes(),
        "stim": stim_complementarity(),
    }
    from certification.sidecar import write_json_with_sidecar
    p = out_dir / "qecv_verita_other.json"
    write_json_with_sidecar(p, data)
    return p

write_artifact = write_artifact_qecv_verita

