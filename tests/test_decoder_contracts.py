"""Smoke tests for formal_verification.decoder_contracts (todo J).

Per Table 4.1 contract objects.  These are NOT the machine-checked
discharge of each decoder's contract; they are the formal Python
object + optional Z3 SMT encoding that the master cert references.
"""
from __future__ import annotations

import unittest

import numpy as np

from formal_verification.decoder_contracts import (
    ALL_CONTRACTS,
    DecoderContract,
    check_faithfulness_against_z3,
    contracts_summary,
    is_graphlike,
    is_css,
)
from formal_verification.gf2 import syndrome


# Steane [[7,1,3]] parity check (X) — 3x7 matrix over GF(2).
STEANE_H = [
    [1, 1, 0, 1, 1, 0, 0],
    [1, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 1, 0, 0, 1],
]
STEANE_DEG = [4, 4, 4, 4, 2, 2, 2]


class TestContractRegistry(unittest.TestCase):
    def test_every_table_4_1_decoder_has_contract(self):
        names = {c.name for c in ALL_CONTRACTS}
        expected = {
            "UnionFind", "FastUF", "BlossomDecoder", "SparseBlossomDecoder",
            "BpOsdDecoder", "LookupTableDecoder", "HybridCascade",
            "AmbiguityCluster", "TwoStageDecoder", "SpaceTimeDecoder",
            "CUDABatchDecoder", "OpenCLBatchDecoder", "NativeAutoDecoder",
        }
        missing = expected - names
        self.assertFalse(missing, f"missing contracts: {missing}")

    def test_every_contract_has_faithfulness(self):
        for c in ALL_CONTRACTS:
            self.assertIsNotNone(c.faithfulness, f"{c.name} has no faithfulness")
            self.assertTrue(c.claim_boundary, f"{c.name} has empty claim_boundary")

    def test_sparse_blossom_claim_boundary_forbids_exact_mwpm(self):
        # The T7-split: sparse is faithful + near-optimal, NOT exact MWPM
        # without a T7-exact proof.  This is the wording linter rule.
        for c in ALL_CONTRACTS:
            if c.name == "SparseBlossomDecoder":
                self.assertIn("mwpm_exact", c.claim_boundary)
                self.assertIn("T7", c.claim_boundary)
                self.assertNotIn("exact MWPM", c.claim_boundary.replace("not exact MWPM", "").replace("not claimed", "").replace("T7-exact not", ""))
                return
        self.fail("SparseBlossomDecoder contract not found")


class TestFaithfulnessZ3(unittest.TestCase):
    """Cross-check the contract's faithfulness formula against the
    concrete (H, s, c) triple using the live wheel's GF(2) syndrome
    function.  This is a Python sanity check, not a full SMT
    discharge.  Z3 is used as a sanity oracle when available."""

    def test_steane_faithful_correction_passes_syndromes(self):
        # H e where e = single-bit error on qubit 0
        e = [1, 0, 0, 0, 0, 0, 0]
        s = syndrome(STEANE_H, e)
        # The faithful correction is e itself (Hc = s)
        ok = check_faithfulness_against_z3(STEANE_H, s, e, ALL_CONTRACTS[2])
        self.assertTrue(ok, "Steane single-qubit error correction is not faithful")

    def test_all_contracts_pass_for_steane_singleton(self):
        e = [1, 0, 0, 0, 0, 0, 0]
        s = syndrome(STEANE_H, e)
        for c in ALL_CONTRACTS:
            ok = check_faithfulness_against_z3(STEANE_H, s, e, c)
            self.assertIsNotNone(ok, f"{c.name}: z3 missing")
            self.assertTrue(ok, f"{c.name}: not faithful on Steane singleton")

    def test_unfaithful_correction_is_rejected(self):
        e = [1, 0, 0, 0, 0, 0, 0]
        s = syndrome(STEANE_H, e)
        bad = [0, 0, 0, 0, 0, 0, 0]  # H * 0 = 0 != s
        for c in ALL_CONTRACTS:
            ok = check_faithfulness_against_z3(STEANE_H, s, bad, c)
            self.assertFalse(ok, f"{c.name}: accepted unfaithful correction")


class TestPreconditionPredicates(unittest.TestCase):
    def test_graphlike_predicate(self):
        self.assertTrue(is_graphlike(STEANE_DEG, max_deg=4))
        self.assertFalse(is_graphlike([5, 1, 1, 1, 1, 1, 1], max_deg=4))
        self.assertTrue(is_graphlike([2, 2, 2, 2, 2, 2, 2], max_deg=2))

    def test_css_predicate(self):
        # Steane H_X = H_Z = STEANE_H; CSS because H_X * H_Z^T = 0 mod 2
        self.assertTrue(is_css(STEANE_H, STEANE_H))
        # Non-CSS random matrix
        H_bad = [[1, 0, 1], [0, 1, 0]]
        H_z = [[1, 0, 0], [0, 1, 0]]
        self.assertFalse(is_css(H_bad, H_z))


class TestContractsSummary(unittest.TestCase):
    def test_summary_shape(self):
        s = contracts_summary()
        self.assertEqual(s["schema"], "qector-decoder-contracts-v1")
        self.assertEqual(s["count"], len(ALL_CONTRACTS))
        self.assertEqual(len(s["contracts"]), len(ALL_CONTRACTS))
        for entry in s["contracts"]:
            self.assertIn("decoder", entry)
            self.assertIn("cert_label", entry)
            self.assertIn("claim_boundary", entry)


if __name__ == "__main__":
    unittest.main()
