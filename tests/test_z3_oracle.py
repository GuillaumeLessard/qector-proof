"""Pytest suite for the Z3 oracle (formal_verification Section 3.1).

Ported verbatim from ``z3_oracle_export/tests/test_z3_oracle.py`` (todo6.md
Step 5b) into ``qector-proof-suite-v1.2.0/tests/``. The 26 test functions
cover Hc=s, coset identity, weight<=t sweeps, dual-slack feasibility (with
the bug-fix-validating ``test_dual_slack_infeasible`` and
``test_dual_slack_with_blossom``), the Z3Oracle class (bound-H convenience,
unbound-H ValueError), and the pytest_plugin fail-closed helpers.

This file's imports (``formal_verification.z3_oracle.*``,
``formal_verification.gf2.syndrome``, ``formal_verification.pytest_plugin.*``)
all resolve to the merged in-repo modules live-verified in todo6.md
Steps 1, 4, 5a, 5d.
"""
from __future__ import annotations

import numpy as np
import pytest

from formal_verification.z3_oracle import (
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
from formal_verification.gf2 import syndrome
from formal_verification.pytest_plugin import z3_oracle_check, z3_coset_check

pytestmark = pytest.mark.skipif(not HAS_Z3, reason="z3-solver not installed")


# ---------------------------------------------------------------------------
# Fixtures / matrices
# ---------------------------------------------------------------------------

@pytest.fixture
def Hx_steane():
    return steane_Hx()


@pytest.fixture
def H_rep5():
    return repetition_H(5)


@pytest.fixture
def H_ring5():
    return ring_H(5)


# ---------------------------------------------------------------------------
# Availability
# ---------------------------------------------------------------------------

def test_z3_available():
    assert z3_available() is True
    assert HAS_Z3 is True


# ---------------------------------------------------------------------------
# Hc = s
# ---------------------------------------------------------------------------

def test_Hc_eq_s_existence_steane(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    res = z3_check_Hc_eq_s(H, s, None)
    assert res["sat"] is True
    assert res["solver"] == "z3"
    model = np.array(res["model"], dtype=np.uint8)
    assert np.array_equal(syndrome(H, model), s)


def test_Hc_eq_s_concrete_correct(Hx_steane):
    H = Hx_steane
    e = np.array([0, 1, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    res = z3_check_Hc_eq_s(H, s, e)
    assert res["sat"] is True
    assert res["model"] == e.tolist()


def test_Hc_eq_s_concrete_wrong_unsat(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    wrong = np.array([0, 1, 0, 0, 0, 0, 0], dtype=np.uint8)
    # wrong has different syndrome
    assert not np.array_equal(syndrome(H, wrong), s)
    res = z3_check_Hc_eq_s(H, s, wrong)
    assert res["sat"] is False
    assert res["reason"] == "unsat"


def test_Hc_eq_s_zero_syndrome(Hx_steane):
    H = Hx_steane
    s = np.zeros(H.shape[0], dtype=np.uint8)
    res = z3_check_Hc_eq_s(H, s, None)
    assert res["sat"] is True
    model = np.array(res["model"], dtype=np.uint8)
    assert np.array_equal(syndrome(H, model), s)


def test_Hc_eq_s_length_mismatch_raises(Hx_steane):
    H = Hx_steane
    s = np.zeros(H.shape[0], dtype=np.uint8)
    with pytest.raises(ValueError):
        z3_check_Hc_eq_s(H, s, np.zeros(3, dtype=np.uint8))


# ---------------------------------------------------------------------------
# Coset
# ---------------------------------------------------------------------------

def test_coset_same_error(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 1, 0, 0, 0, 0], dtype=np.uint8)
    res = z3_check_coset_membership(H, e, e)
    assert res["coset_equal"] is True
    assert res["z3_consistent"] is True
    assert res["sat"] is True


def test_coset_equivalent_corrections(Hx_steane):
    """Two corrections that differ by a stabilizer share the same syndrome."""
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    # any other solution from Z3
    res = z3_check_Hc_eq_s(H, s, None)
    c = np.array(res["model"], dtype=np.uint8)
    cos = z3_check_coset_membership(H, e, c)
    assert cos["coset_equal"] is True
    assert cos["z3_consistent"] is True


def test_coset_different_syndromes(Hx_steane):
    H = Hx_steane
    e1 = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    e2 = np.array([0, 1, 0, 0, 0, 0, 0], dtype=np.uint8)
    if np.array_equal(syndrome(H, e1), syndrome(H, e2)):
        pytest.skip("same syndrome by chance")
    res = z3_check_coset_membership(H, e1, e2)
    assert res["coset_equal"] is False
    assert res["z3_consistent"] is True  # python and z3 agree on mismatch


# ---------------------------------------------------------------------------
# Weight-bounded sweep
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("t", [0, 1, 2])
def test_weight_le_t_steane(Hx_steane, t):
    res = z3_check_all_syndromes_weight_le_t(Hx_steane, t)
    assert res["sat"] is True, res["failures"]
    assert res["failures"] == []
    assert res["syndromes_checked"] == res["unique_syndromes"]
    assert res["syndromes_checked"] > 0


def test_weight_le_1_rep5(H_rep5):
    res = z3_check_all_syndromes_weight_le_t(H_rep5, 1)
    assert res["sat"] is True, res["failures"]
    # weight 0 + 5 single-bit errors, all syndromes distinct for rep code
    assert res["unique_syndromes"] == 6


def test_weight_le_1_ring5(H_ring5):
    res = z3_check_all_syndromes_weight_le_t(H_ring5, 1)
    assert res["sat"] is True, res["failures"]


def test_weight_le_t_with_faithful_decoder(Hx_steane):
    H = Hx_steane

    def decoder(s):
        # return any Z3 solution
        r = z3_check_Hc_eq_s(H, s, None)
        assert r["sat"]
        return np.array(r["model"], dtype=np.uint8)

    res = z3_check_all_syndromes_weight_le_t(H, 1, decoder_fn=decoder)
    assert res["sat"] is True, res["failures"]


def test_weight_le_t_with_bad_decoder(Hx_steane):
    H = Hx_steane

    def bad_decoder(s):
        return np.zeros(H.shape[1], dtype=np.uint8)  # only correct for s=0

    res = z3_check_all_syndromes_weight_le_t(H, 1, decoder_fn=bad_decoder)
    assert res["sat"] is False
    assert any(f.get("reason") == "Hc!=s" for f in res["failures"])


# ---------------------------------------------------------------------------
# Dual slack
# ---------------------------------------------------------------------------

def test_dual_slack_feasible_triangle():
    # triangle with unit weights, y=0.5 each vertex -> slack 0
    edges = [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)]
    y = [0.5, 0.5, 0.5]
    res = z3_check_dual_slack(edges, y, eps=1e-9)
    assert res["feasible"] is True
    assert abs(res["min_slack"]) < 1e-8


def test_dual_slack_infeasible():
    edges = [(0, 1, 1.0)]
    y = [0.9, 0.9]  # y_u+y_v = 1.8 > w
    res = z3_check_dual_slack(edges, y, eps=1e-9)
    assert res["feasible"] is False
    assert res["min_slack"] < 0


def test_dual_slack_with_blossom():
    edges = [(0, 1, 2.0), (1, 2, 2.0), (0, 2, 2.0)]
    y = [0.5, 0.5, 0.5]
    # blossom on {0,1,2} with z=0.5 -> slack = 2 - 0.5 - 0.5 - 0.5 = 0.5
    z_blossom = [([0, 1, 2], 0.5)]
    res = z3_check_dual_slack(edges, y, z_blossom=z_blossom)
    assert res["feasible"] is True
    assert res["min_slack"] == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# Z3Oracle class
# ---------------------------------------------------------------------------

def test_oracle_bound_H(Hx_steane):
    oracle = Z3Oracle(H=Hx_steane)
    e = np.array([0, 0, 1, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(Hx_steane, e)
    assert oracle.check_Hc_eq_s(s) is True
    assert oracle.check_Hc_eq_s(s, c=e) is True
    assert oracle.check_coset(e, e) is True
    summary = oracle.summary()
    assert summary["calls"] >= 3
    assert summary["failures"] == 0
    assert summary["has_H"] is True


def test_oracle_weight_sweep(Hx_steane):
    oracle = Z3Oracle(H=Hx_steane)
    res = oracle.verify_all_weight_le_t(1)
    assert res["sat"] is True
    assert oracle.summary()["failures"] == 0


def test_oracle_requires_H():
    oracle = Z3Oracle()
    with pytest.raises(ValueError):
        oracle.check_Hc_eq_s(np.array([1, 0, 0]))


# ---------------------------------------------------------------------------
# pytest_plugin helpers
# ---------------------------------------------------------------------------

def test_plugin_oracle_check_pass(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    assert z3_oracle_check(H, s, e) is True


def test_plugin_oracle_check_fail(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    s = syndrome(H, e)
    wrong = np.array([0, 1, 0, 0, 0, 0, 0], dtype=np.uint8)
    with pytest.raises(AssertionError):
        z3_oracle_check(H, s, wrong, msg="expected fail")


def test_plugin_coset_check(Hx_steane):
    H = Hx_steane
    e = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    assert z3_coset_check(H, e, e) is True


# ---------------------------------------------------------------------------
# Cross-check: Z3 model vs pure-Python syndrome for all weight-1 Steane
# ---------------------------------------------------------------------------

def test_exhaustive_weight1_model_matches_python(Hx_steane):
    H = Hx_steane
    n = H.shape[1]
    for i in range(n):
        e = np.zeros(n, dtype=np.uint8)
        e[i] = 1
        s = syndrome(H, e)
        res = z3_check_Hc_eq_s(H, s, None)
        assert res["sat"]
        model = np.array(res["model"], dtype=np.uint8)
        assert np.array_equal(syndrome(H, model), s)
        # concrete e also accepted
        assert z3_check_Hc_eq_s(H, s, e)["sat"] is True
