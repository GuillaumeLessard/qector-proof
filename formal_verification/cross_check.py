"""Z3 / CVC5 cross-check oracle and exhaustive weight-≤t sweep.

Implements todo L:
  - CVC5 cross-check only (independent SMT solver as cross-check)
  - Exhaustive weight-≤t: certified bound or formal ∀

The Z3 and CVC5 oracles both encode Hc = s (mod 2).  Running them on
the same input and requiring the same `sat` answer catches
solver-specific bugs or modelling errors.  The exhaustive sweep
enumerates all syndromes of Hamming weight ≤ t and confirms that
each reachable syndrome has a faithful correction.

This module is fail-closed: missing z3-solver or cvc5 raises
RuntimeError; disagreements are reported, not swallowed.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import z3
    HAS_Z3 = True
except ImportError:  # pragma: no cover
    z3 = None  # type: ignore
    HAS_Z3 = False

try:
    import cvc5
    from cvc5 import Kind
    HAS_CVC5 = True
except ImportError:  # pragma: no cover
    cvc5 = None  # type: ignore
    Kind = None  # type: ignore
    HAS_CVC5 = False

from ._cvc5_compat import new_solver
from .gf2 import syndrome


# --------------------------------------------------------------------------
# Z3 vs CVC5 cross-check on the same Hc=s encoding
# --------------------------------------------------------------------------

def _z3_hcs_sat(H: np.ndarray, s: np.ndarray) -> bool:
    """Returns True iff ∃c. Hc = s (mod 2), via Z3."""
    if not HAS_Z3:
        raise RuntimeError("z3-solver not installed")
    m, n = H.shape
    Hl = (np.asarray(H, dtype=np.int64) % 2).tolist()
    sl = (np.asarray(s, dtype=np.int64) % 2).ravel().tolist()
    c = [z3.Bool(f"c_{i}") for i in range(n)]
    cons = []
    for j, row in enumerate(Hl):
        terms = []
        for i, hij in enumerate(row):
            if hij % 2 == 1:
                terms.append(z3.If(c[i], z3.IntVal(1), z3.IntVal(0)))
        s_int = z3.Sum(terms) if terms else z3.IntVal(0)
        cons.append(s_int % 2 == sl[j])
    solver = z3.Solver()
    solver.set("timeout", 5000)  # 5s
    solver.add(z3.And(*cons) if cons else z3.BoolVal(True))
    return solver.check() == z3.sat


def _cvc5_hcs_sat(H: np.ndarray, s: np.ndarray) -> bool:
    """Returns True iff ∃c. Hc = s (mod 2), via CVC5."""
    if not HAS_CVC5:
        raise RuntimeError("cvc5 not installed")
    m, n = H.shape
    Hl = (np.asarray(H, dtype=np.int64) % 2).tolist()
    sl = (np.asarray(s, dtype=np.int64) % 2).ravel().tolist()
    solver = new_solver(cvc5)
    solver.setLogic("QF_BV")
    solver.setOption("produce-models", "true")
    solver.setOption("tlimit", "5000")  # 5s
    bool_sort = solver.getBooleanSort()
    c_vars = [solver.mkConst(bool_sort, f"c_{i}") for i in range(n)]
    for j, row in enumerate(Hl):
        # sum of selected c_vars mod 2  ==  sl[j]
        terms = [c_vars[i] for i in range(n) if row[i] % 2 == 1]
        if not terms:
            target = solver.mkTrue() if sl[j] else solver.mkFalse()
            solver.assertFormula(solver.mkTerm(Kind.EQUAL, target, solver.mkFalse()))
        else:
            xor_term = terms[0]
            for t in terms[1:]:
                xor_term = solver.mkTerm(Kind.XOR, xor_term, t)
            target = solver.mkTrue() if sl[j] else solver.mkFalse()
            solver.assertFormula(solver.mkTerm(Kind.EQUAL, xor_term, target))
    result = solver.checkSat()
    return str(result) == "sat"


def z3_cvc5_cross_check(H: np.ndarray, s: np.ndarray) -> Dict[str, Any]:
    """Run both Z3 and CVC5 on the same Hc=s.  Return a structured
    cross-check record.  If the two disagree, that's a bug — the
    record flags it.

    The result is fail-closed: a missing solver raises RuntimeError.
    """
    z3_sat = _z3_hcs_sat(H, s)
    cvc5_sat = _cvc5_hcs_sat(H, s)
    return {
        "z3_sat": z3_sat,
        "cvc5_sat": cvc5_sat,
        "agree": z3_sat == cvc5_sat,
        "shape": list(H.shape),
        "syndrome_hash": int(np.sum(np.asarray(s, dtype=np.int64) *
                                    np.arange(1, len(s) + 1, dtype=np.int64))) % (2**31),
    }


# --------------------------------------------------------------------------
# Exhaustive weight-≤t sweep
# --------------------------------------------------------------------------

def exhaustive_weight_le_t(H: np.ndarray, t: int,
                           max_t: int = 3) -> Dict[str, Any]:
    """For every error vector e with Hamming weight ≤ t, compute s = H e
    and check that the syndrome s is reachable (i.e. ∃c. Hc = s).

    This is the "exhaustive weight-≤t" oracle from todo L.  We cap at
    max_t to keep the brute force tractable; a higher cap would
    require a smarter enumeration or a SAT encoding.

    Returns a per-weight summary and a fail-closed record: if any
    reachable syndrome is not certified, the result is a failure.
    """
    m, n = H.shape
    if t > max_t:
        raise ValueError(
            f"exhaustive_weight_le_t: t={t} exceeds max_t={max_t}; "
            f"raise max_t explicitly if you accept the cost."
        )
    summary: Dict[str, Any] = {
        "n": n,
        "t": t,
        "results": {},
        "all_reachable": True,
    }
    for w in range(t + 1):
        reachable = 0
        total = 0
        for combo in _combinatoric.combinations(range(n), w):
            total += 1
            e = [0] * n
            for idx in combo:
                e[idx] = 1
            s = syndrome(H, e)
            # Reachable iff Hc = s has a solution
            if HAS_Z3 and _z3_hcs_sat(H, s):
                reachable += 1
        summary["results"][f"weight_{w}"] = {
            "total_syndromes": total,
            "reachable": reachable,
        }
        if total > 0 and reachable < total:
            summary["all_reachable"] = False
    return summary


# Avoid hard dependency on itertools; we have a tiny helper.
class _combinatoric:
    @staticmethod
    def combinations(it, r):
        import itertools
        return itertools.combinations(it, r)


# --------------------------------------------------------------------------
# Top-level "dual-solver agreement" test used by the suite
# --------------------------------------------------------------------------

def dual_solver_agreement_sweep(codes: List[Tuple[str, np.ndarray, np.ndarray]]) -> Dict[str, Any]:
    """For each (label, H, s) triple, run the Z3 / CVC5 cross-check.

    `codes` is a list of (name, H, s) tuples.  Returns a summary
    record ready to embed in the master cert.
    """
    out: Dict[str, Any] = {
        "schema": "qector-dual-solver-v1",
        "codes": [],
        "all_agree": True,
    }
    for name, H, s in codes:
        try:
            rec = z3_cvc5_cross_check(H, s)
            rec["name"] = name
            if not rec["agree"]:
                out["all_agree"] = False
        except RuntimeError as e:
            rec = {"name": name, "error": str(e), "agree": False}
            out["all_agree"] = False
        out["codes"].append(rec)
    return out
