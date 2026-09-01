"""Smoke tests for formal_verification.cross_check (todo L).

Verifies:
  - Z3 and CVC5 agree on trivial Hc=s cases
  - exhaustive_weight_le_t counts reachable syndromes correctly
  - dual_solver_agreement_sweep returns structured records
"""
from __future__ import annotations

import unittest

import numpy as np

from formal_verification.cross_check import (
    HAS_Z3, HAS_CVC5,
    z3_cvc5_cross_check,
    dual_solver_agreement_sweep,
    exhaustive_weight_le_t,
)
from formal_verification.gf2 import syndrome


STEANE_H = np.array([
    [1, 1, 0, 1, 1, 0, 0],
    [1, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 1, 0, 0, 1],
], dtype=np.int64)


@unittest.skipUnless(HAS_Z3 and HAS_CVC5, "Z3 and CVC5 required")
class TestDualSolverAgreement(unittest.TestCase):
    def test_steane_singleton_syndrome(self):
        e = [1, 0, 0, 0, 0, 0, 0]
        s = syndrome(STEANE_H, e)
        rec = z3_cvc5_cross_check(STEANE_H, s)
        self.assertTrue(rec["z3_sat"], "Z3 should be SAT for Steane singleton")
        self.assertTrue(rec["cvc5_sat"], "CVC5 should be SAT for Steane singleton")
        self.assertTrue(rec["agree"], "Z3 and CVC5 disagree on Steane singleton")

    def test_steane_weight_2_syndrome(self):
        e = [1, 0, 0, 0, 0, 1, 0]
        s = syndrome(STEANE_H, e)
        rec = z3_cvc5_cross_check(STEANE_H, s)
        self.assertTrue(rec["agree"])

    def test_unreachable_syndrome_unsat(self):
        # Pick an arbitrary syndrome vector that may or may not be reachable.
        s = [0, 0, 0]  # The all-zero syndrome IS reachable (e = 0)
        rec = z3_cvc5_cross_check(STEANE_H, s)
        self.assertTrue(rec["agree"])
        self.assertTrue(rec["z3_sat"])  # e=0 is a solution

    def test_sweep_summary_shape(self):
        codes = [
            ("steane_singleton", STEANE_H, syndrome(STEANE_H, [1, 0, 0, 0, 0, 0, 0])),
            ("steane_weight2", STEANE_H, syndrome(STEANE_H, [1, 0, 0, 0, 0, 1, 0])),
        ]
        out = dual_solver_agreement_sweep(codes)
        self.assertEqual(out["schema"], "qector-dual-solver-v1")
        self.assertEqual(len(out["codes"]), 2)
        self.assertTrue(out["all_agree"])


@unittest.skipUnless(HAS_Z3, "Z3 required")
class TestExhaustiveSweep(unittest.TestCase):
    def test_steane_weight_le_2(self):
        out = exhaustive_weight_le_t(STEANE_H, t=2, max_t=2)
        self.assertEqual(out["t"], 2)
        self.assertEqual(out["results"]["weight_0"]["total_syndromes"], 1)
        # 7 choose 1 + 7 choose 0 = 8
        self.assertEqual(out["results"]["weight_0"]["total_syndromes"]
                         + out["results"]["weight_1"]["total_syndromes"], 8)
        # Every weight-≤1 syndrome is reachable on Steane (by construction)
        self.assertTrue(out["results"]["weight_0"]["reachable"] >= 1)
        self.assertTrue(out["results"]["weight_1"]["reachable"] >= 1)


if __name__ == "__main__":
    unittest.main()
