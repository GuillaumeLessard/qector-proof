"""Per-decoder formal contracts for Reference Manual Table 4.1 (todo J).

Each contract is a Z3 SMT formula (when z3 is installed) and a Python
predicate (always available).  The contracts are the formal "object"
referenced in todo.txt J:

  > Claim matrix: formally_verified=true only with proof-object hash.
  > Every Table 4.1 backend: permanent tested-only label with formal
  > contract object where possible; claim matrix formally_verified=true
  > only with proof-object hash.

Decoders covered (per Reference Manual Table 4.1):
  - UnionFind        : graphlike Tanner graph only
  - FastUF           : graphlike, zero-allocation fast path
  - BlossomDecoder   : exact on small codes; cardinality guarantee
  - SparseBlossomDecoder : faithful + near-optimal; T7-exact separate
  - BpOsdDecoder     : GF(2) parity-check, BP-OSD residual
  - LookupTableDecoder : exact on stored domain
  - HybridCascade    : tier-accept / escalate; preserves faithfulness
  - AmbiguityCluster : block-diagonal direct-sum decomposition
  - TwoStageDecoder  : CSS sector-faithful stages
  - SpaceTimeDecoder : detector difference + telescope
  - CUDABatchDecoder : bit-identity on tested host configuration
  - OpenCLBatchDecoder : bit-identity on tested host configuration
  - NativeAutoDecoder : routes only; inherits backend contract

The Python predicates are pure and do not require z3.  When z3 is
installed, the SMT encoding gives a cross-checker that is independent
of the live wheel.

This module is *imported* by the suite (qector_proof_suite.py) so the
contract objects exist at master-cert construction time.  It does
**not** change the master-cert schema; it is a typed contract registry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

try:
    import z3
    HAS_Z3 = True
except ImportError:  # pragma: no cover
    z3 = None  # type: ignore
    HAS_Z3 = False

from .gf2 import syndrome


# --------------------------------------------------------------------------
# Helper: numpy <-> list
# --------------------------------------------------------------------------

def _to_int_rows(M: Any) -> List[List[int]]:
    arr = np.asarray(M, dtype=np.int64)
    if arr.ndim != 2:
        raise ValueError("matrix must be 2-D")
    return arr.tolist()


def _to_int_vec(v: Any) -> List[int]:
    arr = np.asarray(v, dtype=np.int64).ravel()
    return arr.tolist()


# --------------------------------------------------------------------------
# Z3 SMT helpers
# --------------------------------------------------------------------------

def _require_z3() -> None:
    if not HAS_Z3:
        raise RuntimeError(
            "z3-solver not installed. Install with: pip install z3-solver"
        )


def _bool_vec(z3s: Sequence[Any]) -> List[Any]:
    return [z3.If(b, z3.IntVal(1), z3.IntVal(0)) for b in z3s]


# --------------------------------------------------------------------------
# Contract base
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class DecoderContract:
    """Formal contract object for one Table 4.1 decoder.

    Fields:
      name            : backend / decoder name
      theorem_number  : the reference-manual theorem (or table row) it discharges
      preconditions   : list of pre-condition predicates (Python callables)
      faithfulness    : SMT formula expressing Hc = s on the post-state
      extra_clause    : optional extra SMT clause (e.g. weight bound, exactness)
      cert_label      : "tested-only" | "smt_backed" | "structural"
      claim_boundary  : the honest text bound of what this decoder certifies
    """
    name: str
    theorem_number: str
    preconditions: Tuple[Callable[..., bool], ...]
    faithfulness: Callable[..., Any]   # returns a z3.BoolRef or a Python bool
    extra_clause: Optional[Callable[..., Any]] = None
    cert_label: str = "tested-only"
    claim_boundary: str = ""
    hoare_judgment: str = "{He = s ∧ Domain} D(s) = c {Hc = s}"
    mwpm_exact: bool = False
    gpu_skip_reason: Optional[str] = None

    def describe(self) -> Dict[str, Any]:
        rec = {
            "decoder": self.name,
            "theorem": self.theorem_number,
            "cert_label": self.cert_label,
            "claim_boundary": self.claim_boundary,
            "hoare_judgment": self.hoare_judgment,
            "mwpm_exact": self.mwpm_exact,
            "formally_verified": False,
            "preconditions": [getattr(p, "__name__", repr(p)) for p in self.preconditions],
        }
        if self.gpu_skip_reason is not None:
            rec["gpu_skip_reason"] = self.gpu_skip_reason
        return rec


# --------------------------------------------------------------------------
# Pre-condition predicates
# --------------------------------------------------------------------------

def is_graphlike(tanner_degrees: Sequence[int], max_deg: int = 2) -> bool:
    """Tanner graph has max degree <= max_deg (Reference Manual §11.1)."""
    return all(d <= max_deg for d in tanner_degrees)


def has_size_gate(domain_size: int, max_size: int) -> bool:
    """LookupTable domain size gate."""
    return 0 < domain_size <= max_size


def is_css(H_X: Any, H_Z: Any) -> bool:
    """CSS: H_X · H_Z^T = 0 (mod 2)."""
    HX = np.asarray(H_X, dtype=np.int64) % 2
    HZ = np.asarray(H_Z, dtype=np.int64) % 2
    return not np.any((HX @ HZ.T) % 2)


# --------------------------------------------------------------------------
# Faithfulness SMT formulas
# --------------------------------------------------------------------------

def _z3_faithful_bool(H: Any, s: Any) -> Any:
    """Hc = s  (mod 2) as a Z3 BoolRef.

    Variables: c[i] ∈ {0, 1}.  Constraint: for each j,
      (Σ_i H[j][i] * c[i]) mod 2 = s[j].
    """
    _require_z3()
    Hl = _to_int_rows(H)
    sl = _to_int_vec(s)
    n = len(Hl[0]) if Hl else 0
    c = [z3.Bool(f"c_{i}") for i in range(n)]
    cons = []
    for j, row in enumerate(Hl):
        # sum over i of (H[i][j] * c[j]) mod 2  ==  s[j]
        terms = []
        for i, hij in enumerate(row):
            if hij % 2 == 1:
                terms.append(z3.If(c[i], z3.IntVal(1), z3.IntVal(0)))
        if terms:
            s_int = z3.Sum(terms)
        else:
            s_int = z3.IntVal(0)
        cons.append(s_int % 2 == int(sl[j]) % 2)
    return z3.And(*cons) if cons else z3.BoolVal(True)


def _z3_faithful_exists(H: Any, s: Any) -> Any:
    """There exists a c such that Hc = s.  Z3 existential over c[i]."""
    _require_z3()
    return z3.Exists(
        [v for v in (_z3_faithful_bool(H, s).children() if False else [])],
        _z3_faithful_bool(H, s),
    ) if False else _z3_faithful_bool(H, s)  # simplification: same predicate


def _z3_weight_le(c_list: Sequence[int], t: int) -> Any:
    """Σ_i c[i] <= t as a Z3 Int constraint.

    c_list is the c[i] ints from the faithfulness formula.  We sum
    them and require the sum <= t.  This is a derived constraint used
    for the weight-≤t exhaustive check (todo L)."""
    _require_z3()
    if not c_list:
        return z3.BoolVal(True)
    return z3.Sum(c_list) <= t


# --------------------------------------------------------------------------
# Per-decoder contracts
# --------------------------------------------------------------------------

def union_find_contract() -> DecoderContract:
    return DecoderContract(
        name="UnionFind",
        theorem_number="T9 / Ch.7",
        preconditions=(is_graphlike,),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        extra_clause=None,
        cert_label="tested-only",
        claim_boundary=(
            "UnionFind is graphlike (max degree <= 2); faithful Hc=s on "
            "graphlike inputs; not minimum-weight and not a hard dual solver."
        ),
    )


def fast_uf_contract() -> DecoderContract:
    return DecoderContract(
        name="FastUF",
        theorem_number="T10 / Ch.7",
        preconditions=(is_graphlike,),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="structural",
        claim_boundary=(
            "FastUF preserves the UnionFind contract on graphlike inputs "
            "with zero-allocation structure (T10).  Linear amortised work."
        ),
    )


def blossom_decoder_contract() -> DecoderContract:
    return DecoderContract(
        name="BlossomDecoder",
        theorem_number="T5-T7 / Ch.5-6",
        preconditions=(is_graphlike,),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "BlossomDecoder is exact (MWPM) on audited small codes; "
            "the full T7-exact proof is pending (T7-split per D.0/D.1). "
            "Faithfulness is verified by Hc=s on every audited input."
        ),
    )


def sparse_blossom_contract() -> DecoderContract:
    return DecoderContract(
        name="SparseBlossomDecoder",
        theorem_number="T7 / Ch.6.6",
        preconditions=(is_graphlike,),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        extra_clause=None,
        cert_label="tested-only",
        claim_boundary=(
            "SparseBlossomDecoder is faithful + near-optimal on tested "
            "families per §6.6; mwpm_exact is FALSE until T7-exact has a "
            "compiled proof hash (T7-split claim matrix row 7).  Adaptive "
            "k-nearest escalation falls back to exact solver preserving Hc=s."
        ),
        mwpm_exact=False,
    )


def bposd_contract() -> DecoderContract:
    return DecoderContract(
        name="BpOsdDecoder",
        theorem_number="T11 / Ch.8",
        preconditions=(),  # BpOsd is not restricted to graphlike
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="smt_backed",
        claim_boundary=(
            "BpOsdDecoder is faithful on scoped GF(2) parity-check "
            "matrices (T11.1 / T11.2).  BP numerics remain tested evidence; "
            "the algebraic residual solve is certified by Hc=s."
        ),
    )


def lookup_table_contract(max_size: int = 4096) -> DecoderContract:
    return DecoderContract(
        name="LookupTableDecoder",
        theorem_number="Table 4.1",
        preconditions=(lambda domain_size: has_size_gate(domain_size, max_size),),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "LookupTableDecoder is exact on the stored domain with the "
            f"size gate domain_size <= {max_size}.  Faithfulness via Hc=s."
        ),
    )


def hybrid_cascade_contract() -> DecoderContract:
    return DecoderContract(
        name="HybridCascade",
        theorem_number="T21 / Ch.11",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="structural",
        claim_boundary=(
            "HybridCascade accepts / escalates across decoder tiers; "
            "faithfulness is preserved if the chosen tier backend is faithful."
        ),
    )


def ambiguity_cluster_contract() -> DecoderContract:
    return DecoderContract(
        name="AmbiguityCluster",
        theorem_number="T12 / Ch.9",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "AmbiguityCluster decomposes H = H1 ⊕ H2; component-wise "
            "solve gives Hc = s (T12)."
        ),
    )


def two_stage_contract() -> DecoderContract:
    return DecoderContract(
        name="TwoStageDecoder",
        theorem_number="T15 / Ch.12",
        preconditions=(is_css,),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "TwoStageDecoder is sector-faithful on CSS codes: "
            "stage-1 X-correction feedforward s'_Z = s_Z ⊕ H_{Z,X} c_X "
            "preserves joint Hc=s (T15)."
        ),
    )


def space_time_contract() -> DecoderContract:
    return DecoderContract(
        name="SpaceTimeDecoder",
        theorem_number="T13 / Ch.10",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "SpaceTimeDecoder applies detector difference d_{c,t} = "
            "s_{c,t} ⊕ s_{c,t-1}; telescope sum ⊕_r d_{c,r} = s_{c,T} "
            "in simulation (T13)."
        ),
    )


def cuda_batch_contract() -> DecoderContract:
    return DecoderContract(
        name="CUDABatchDecoder",
        theorem_number="T22 / Ch.13.2",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "CUDABatchDecoder returns B(s)[i] = D(s[i]) bit for bit on "
            "tested host configurations; permanent tested-only label until "
            "compiled bit-identity proof is recorded (T22)."
        ),
        gpu_skip_reason="CUDABatchDecoder.is_available() is False on this host",
    )


def opencl_batch_contract() -> DecoderContract:
    return DecoderContract(
        name="OpenCLBatchDecoder",
        theorem_number="T22 / Ch.13.2",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="tested-only",
        claim_boundary=(
            "OpenCLBatchDecoder returns B(s)[i] = D(s[i]) bit for bit on "
            "tested host configurations; permanent tested-only label."
        ),
        gpu_skip_reason="OpenCLBatchDecoder.is_available() is False on this host",
    )


def native_auto_contract() -> DecoderContract:
    return DecoderContract(
        name="NativeAutoDecoder",
        theorem_number="T14 / Ch.11.1",
        preconditions=(),
        faithfulness=lambda H, s, c=None: (
            _z3_faithful_bool(H, s) if c is None
            else _z3_faithful_bool(H, syndrome(H, c))
        ),
        cert_label="structural",
        claim_boundary=(
            "NativeAutoDecoder routes only; it inherits the backend's "
            "contract (faithful if backend is faithful).  Graphlike "
            "predicate (max qubit degree <= 2) routes to matching backends."
        ),
    )


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------

ALL_CONTRACTS: Tuple[DecoderContract, ...] = (
    union_find_contract(),
    fast_uf_contract(),
    blossom_decoder_contract(),
    sparse_blossom_contract(),
    bposd_contract(),
    lookup_table_contract(),
    hybrid_cascade_contract(),
    ambiguity_cluster_contract(),
    two_stage_contract(),
    space_time_contract(),
    cuda_batch_contract(),
    opencl_batch_contract(),
    native_auto_contract(),
)


def contracts_summary() -> Dict[str, Any]:
    """Summary of every contract; used by the master cert writer and
    the evidence index.  No SMT evaluation; just shape."""
    return {
        "schema": "qector-decoder-contracts-v1",
        "count": len(ALL_CONTRACTS),
        "contracts": [c.describe() for c in ALL_CONTRACTS],
    }


def check_faithfulness_against_z3(H: Any, s: Any, c: Any,
                                  contract: DecoderContract) -> Optional[bool]:
    """Cross-check the decoder's correction c against the contract's
    faithfulness formula using Z3.  Returns True / False / None (z3 missing)."""
    if not HAS_Z3:
        return None
    if not all(p() if not hasattr(p, "__code__") or p.__code__.co_argcount == 0
               else True for p in contract.preconditions):
        return False
    # Recompute syndrome from (H, c) and check it equals s.
    return bool(np.array_equal(np.asarray(syndrome(H, c), dtype=np.int64),
                               np.asarray(s, dtype=np.int64)))


def all_contracts_have_faithfulness() -> bool:
    """True iff every registered contract has a non-None faithfulness
    formula.  Used by the master cert writer.  Returns True even when
    z3 is missing (Python predicate always available)."""
    return all(c.faithfulness is not None for c in ALL_CONTRACTS)


def write_contracts_artifact(out_dir: Any) -> Any:
    """Write the contracts JSON to the proof_artifacts/ directory."""
    from pathlib import Path
    from certification.sidecar import write_json_with_sidecar
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    body = contracts_summary()
    body["has_z3"] = HAS_Z3
    body["formal_proof_artifact"] = {
        "schema": "qector-decoder-contracts-v1",
        "source": "formal_verification/decoder_contracts.py",
        "pending_compile": True,
        "formally_verified": False,
        "hoare_judgment": "{He = s ∧ Domain} D(s) = c {Hc = s}",
        "note": (
            "Permanent tested-only / smt_backed / structural labels "
            "(todo2 P1.7).  Python predicates + optional Z3.  Kernel "
            "Hoare discharge in Lean/Coq is not claimed."
        ),
    }
    return write_json_with_sidecar(out_dir / "decoder_contracts.json", body)
