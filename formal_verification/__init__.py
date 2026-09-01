"""Formal verification layer for QECTOR Proof Suite v1.2.0.

Covers § Formal Verification Tools TODO:
 - SMT oracles (Z3, CVC5) for H c = s and coset identity
 - Dual-slack feasibility (Isabelle blossom invariants)
 - GF(2) rank/ker/im lemmas
 - Veri-QEC style external-decoder checks
 - Lean-QEC / QECLean distance certificates
 - Provably / Paranoid Scientist / sympy-proof bundles
 - Lean4/Mathlib, Coq/Rocq, Isabelle bridges
 - Phase A-D adoption tracking and claim-matrix upgrade

All helpers are executable. No mocks. Fail-closed on unsat.
"""
from __future__ import annotations

from .gf2 import (
    gf2_rank,
    gf2_nullspace_basis,
    gf2_row_space_basis,
    is_in_im_HT,
    is_in_ker,
    syndrome,
    check_coset,
)
from .z3_oracle import (
    HAS_Z3,
    Z3Oracle,
    z3_available,
    z3_check_Hc_eq_s,
    z3_check_coset_membership,
    z3_check_dual_slack,
    z3_check_all_syndromes_weight_le_t,
    steane_Hx,
    repetition_H,
    ring_H,
)
from .cvc5_oracle import (
    CVC5Oracle,
    cvc5_check_Hc_eq_s,
    cvc5_check_coset_membership,
)
from .dual_slack import (
    DualSlackVerifier,
    verify_dual_feasibility,
    collision_time,
)
from .veriqec_bridge import VeriQECBridge
from .lean_qec import LeanQECBridge
from .qeclean import QECLeanBridge
from .distance_certs import DistanceCertificateStore
from .sympy_bundles import SympyProofBundle
from .decoder_contracts import (
    ALL_CONTRACTS,
    DecoderContract,
    check_faithfulness_against_z3,
    contracts_summary,
    all_contracts_have_faithfulness,
    write_contracts_artifact,
)
from .cross_check import (
    HAS_CVC5,
    z3_cvc5_cross_check,
    exhaustive_weight_le_t,
    dual_solver_agreement_sweep,
)

# Lazy import for proof_hashes (PEP 562).  Importing it eagerly at
# module load would cause a `runpy` RuntimeWarning when the user
# invokes `python -m formal_verification.proof_hashes`, because
# the submodule ends up in sys.modules via the package init before
# runpy gets a chance to treat it as __main__.  The lazy __getattr__
# keeps the public API (`from formal_verification import
# sha256_file`) intact while avoiding the warning.
_PROOF_HASHES_NAMES = frozenset({
    "sha256_file", "sha256_bytes", "find_repo_root",
    "build_artifact_record", "write_all_artifact_hashes",
    "proof_hash_summary",
    "ARTIFACT_TABLE", "BRIDGE_SCHEMA_VERSION", "CANONICAL_KEYS",
})


def __getattr__(name):
    if name in _PROOF_HASHES_NAMES:
        from . import proof_hashes as _ph
        # Cache the attribute on the module so subsequent lookups
        # don't pay the import cost.
        globals()[name] = getattr(_ph, name)
        return globals()[name]
    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )


def __dir__():
    return sorted(set(__all__) | set(globals().keys()))


__all__ = [
    "gf2_rank", "gf2_nullspace_basis", "gf2_row_space_basis",
    "is_in_im_HT", "is_in_ker", "syndrome", "check_coset",
    "HAS_Z3", "Z3Oracle", "z3_available",
    "z3_check_Hc_eq_s", "z3_check_coset_membership",
    "z3_check_dual_slack", "z3_check_all_syndromes_weight_le_t",
    "steane_Hx", "repetition_H", "ring_H",
    "CVC5Oracle", "cvc5_check_Hc_eq_s", "cvc5_check_coset_membership",
    "DualSlackVerifier", "verify_dual_feasibility", "collision_time",
    "VeriQECBridge", "LeanQECBridge", "QECLeanBridge",
    "DistanceCertificateStore", "SympyProofBundle",
    "ALL_CONTRACTS", "DecoderContract",
    "check_faithfulness_against_z3", "contracts_summary",
    "all_contracts_have_faithfulness", "write_contracts_artifact",
    "HAS_CVC5", "z3_cvc5_cross_check", "exhaustive_weight_le_t",
    "dual_solver_agreement_sweep",
    "sha256_file", "sha256_bytes", "find_repo_root",
    "build_artifact_record", "write_all_artifact_hashes",
    "proof_hash_summary",
    "ARTIFACT_TABLE", "BRIDGE_SCHEMA_VERSION", "CANONICAL_KEYS",
]
