"""Veri-QEC bridge (PLDI 2025, arXiv:2504.07732).

Maps QECTOR decoder calls to Veri-QEC external decoder interface,
prototypes full vs partial verification, and documents gap analysis.

Veri-QEC artifact: https://github.com/Chesterhuang1999/Veri-qec
Zenodo: 10.5281/zenodo.15050947
Pauli-error reduction path uses Z3/CVC5 dual solver (our dual_solver.py).
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional, Callable, Tuple
import numpy as np
import hashlib
import json
from pathlib import Path

from .gf2 import syndrome, is_in_im_HT
from .z3_oracle import z3_check_Hc_eq_s
from .dual_solver import dual_check_Hc_eq_s

# ---------------------------------------------------------------------------
# Decoder interface mapping (QECTOR -> Veri-QEC external decoder)
# ---------------------------------------------------------------------------

DECODER_MAP = {
    "BlossomDecoder": "external_mwpm",
    "SparseBlossomDecoder": "external_sparse_mwpm",
    "UnionFindDecoder": "external_uf",
    "FastUnionFindDecoder": "external_uf_fast",
    "BpOsdDecoder": "external_bposd",
    "LookupTableDecoder": "external_table",
    "HybridCascadeDecoder": "external_cascade",
    "AutoDecoder": "external_auto",
    "NativeAutoDecoder": "external_auto_native",
}

def map_decoder(qector_name: str) -> str:
    return DECODER_MAP.get(qector_name, f"external_{qector_name.lower()}")

# ---------------------------------------------------------------------------
# Veri-QEC style program logic: stabilizer assertions
# ---------------------------------------------------------------------------

def stabilizer_assertion(H: np.ndarray, state: np.ndarray, syndrome_expected: np.ndarray) -> bool:
    """Veri-QEC stabilizer assertion language idea: assert H*state == syndrome_expected.

    Returns True iff assertion holds (no violation to report).
    """
    s = syndrome(H, state)
    return bool(np.array_equal(s, np.asarray(syndrome_expected) & 1))

# ---------------------------------------------------------------------------
# Full vs partial verification scenarios
# ---------------------------------------------------------------------------

def run_full_verification(H: np.ndarray, decoder_fn: Callable[[np.ndarray], np.ndarray], t: int = 1) -> Dict[str, Any]:
    """Full verification: prove ∀ error e weight ≤ t, decoder returns faithful c.

    Enumerates all e weight≤t, runs decoder, checks Hc=s via dual solver.
    """
    H = np.asarray(H, dtype=np.uint8) & 1
    m,n = H.shape
    import itertools
    failures=[]
    total=0
    for w in range(t+1):
        for combo in itertools.combinations(range(n), w):
            e=np.zeros(n,dtype=np.uint8)
            for idx in combo:
                e[idx]=1
            s = syndrome(H, e)
            total+=1
            try:
                c = np.asarray(decoder_fn(s), dtype=np.uint8) & 1
                if c.shape[0]!=n or not np.array_equal(syndrome(H,c), s):
                    failures.append({"e": e.tolist(), "s": s.tolist(), "c": c.tolist(), "reason":"Hc!=s"})
                else:
                    dual = dual_check_Hc_eq_s(H, s, c)
                    if not dual["sat"]:
                        failures.append({"e": e.tolist(), "s": s.tolist(), "reason":"dual solver unsat"})
            except Exception as exc:
                failures.append({"e": e.tolist(), "reason": f"exception {exc}"})
    return {
        "mode": "full",
        "t": t,
        "total_cases": total,
        "failures": failures,
        "verified": len(failures)==0,
        "method": "enumerative + Z3/CVC5 dual oracle (Pauli-error reduction via GF(2) SMT)",
    }

def run_partial_verification(H: np.ndarray, decoder_fn: Callable[[np.ndarray], np.ndarray], syndromes: List[np.ndarray]) -> Dict[str, Any]:
    """Partial verification: prove property for given syndrome set (e.g., Steane syndromes)."""
    H = np.asarray(H, dtype=np.uint8) & 1
    failures=[]
    for s in syndromes:
        s_arr = np.asarray(s, dtype=np.uint8) & 1
        try:
            c = np.asarray(decoder_fn(s_arr), dtype=np.uint8) & 1
            if not np.array_equal(syndrome(H,c), s_arr):
                failures.append({"s": s_arr.tolist(), "c": c.tolist(), "reason":"Hc!=s"})
        except Exception as exc:
            failures.append({"s": s_arr.tolist(), "reason": str(exc)})
    return {
        "mode": "partial",
        "cases": len(syndromes),
        "failures": failures,
        "verified": len(failures)==0,
    }

# ---------------------------------------------------------------------------
# Pauli-error reduction vs Hc=s theorems gap
# ---------------------------------------------------------------------------

def gap_analysis_veriqec_vs_pytest() -> Dict[str, Any]:
    """Document what Veri-QEC covers that pytest does not and vice versa.

    Based on arXiv:2504.07732 §3-5 and QECTOR pytest suite.
    """
    return {
        "veriqec_covers_not_pytest": [
            "Hoare-logic proof of decoder program logic (CoqQ ~4700 LOC) — pytest checks I/O not program steps",
            "Symbolic stabilizer assertions with Pauli error reduction to classical SMT",
            "Full/partial verification modes with quantifier reasoning (∀ error weight≤t)",
            "Verified compilation of syndrome extraction circuits (not applicable to QECTOR hypergraph path)",
        ],
        "pytest_covers_not_veriqec": [
            "Live wheel bit-identity across Batch/CUDA/OpenCL (Theorem 16, T22)",
            "SparseBlossom near-optimality fraction 0.99 on audited small codes (T18)",
            "DEM collapse recalibration and Stim round-trip (T19, B4)",
            "HybridCascade fallback chain and routing guard (T21, T14)",
            "Thread bit-identity and Streaming telescope (C9, B7)",
            "Manual SHA-256 and sidecar integrity gates (C7, C10)",
        ],
        "overlap": [
            "Hc=s faithfulness on Steane/rep/ring families (Theorem 1 vs Veri-QEC full verification)",
            "Pauli-error reduction to SMT (Veri-QEC) mirrors our z3/cvc5 oracles",
        ],
    }

# ---------------------------------------------------------------------------
# Bridge class
# ---------------------------------------------------------------------------

class VeriQECBridge:
    """Thin bridge treating a QECTOR decoder as Veri-QEC external call."""
    def __init__(self, H: np.ndarray, decoder_name: str = "BlossomDecoder", decoder_fn: Optional[Callable]=None):
        self.H = np.asarray(H, dtype=np.uint8) & 1
        self.decoder_name = decoder_name
        self.veriqec_symbol = map_decoder(decoder_name)
        self.decoder_fn = decoder_fn
        self.history: List[Dict[str,Any]] = []

    def verify_syndrome(self, s: np.ndarray) -> Dict[str, Any]:
        s_arr = np.asarray(s, dtype=np.uint8) & 1
        if self.decoder_fn is None:
            raise RuntimeError("decoder_fn not bound")
        c = np.asarray(self.decoder_fn(s_arr), dtype=np.uint8) & 1
        z3_res = z3_check_Hc_eq_s(self.H, s_arr, c)
        ok = bool(np.array_equal(syndrome(self.H, c), s_arr)) and z3_res["sat"]
        rec = {"syndrome": s_arr.tolist(), "correction": c.tolist(), "faithful": ok, "z3_sat": z3_res["sat"], "veriqec_symbol": self.veriqec_symbol}
        self.history.append(rec)
        return rec

    def full_suite(self, t: int = 1) -> Dict[str, Any]:
        if self.decoder_fn is None:
            raise RuntimeError("decoder_fn not bound")
        return run_full_verification(self.H, self.decoder_fn, t=t)

    def gap(self) -> Dict[str, Any]:
        return gap_analysis_veriqec_vs_pytest()
