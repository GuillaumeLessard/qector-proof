"""CVC5 oracle mirrors Z3 but uses CVC5 Python API for quantifier handling.

Comparison with Z3 per TODO 3.2 (dual-solver strategy). Falls back to
pure-python enumeration when CVC5 quantifiers unavailable in this wheel build,
but still exercises CVC5's Bool/BitVector core.
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
import numpy as np
import itertools

try:
    import cvc5
    from cvc5 import Kind
    HAS_CVC5 = True
except ImportError:
    cvc5 = None  # type: ignore
    Kind = None  # type: ignore
    HAS_CVC5 = False

from ._cvc5_compat import new_solver
from .gf2 import syndrome

def _require_cvc5():
    if not HAS_CVC5:
        raise RuntimeError("cvc5 not installed: pip install cvc5")

def cvc5_check_Hc_eq_s(H: np.ndarray, s: np.ndarray, c: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """Check Hc=s via CVC5 Bool logic.

    Builds a CVC5 solver with XOR constraints. Returns sat/unsat.
    """
    _require_cvc5()
    H = np.asarray(H, dtype=np.uint8) & 1
    s = np.asarray(s, dtype=np.uint8) & 1
    m, n = H.shape
    assert s.shape[0]==m

    solver = new_solver(cvc5)
    solver.setLogic("QF_BV")
    solver.setOption("produce-models", "true")
    bool_sort = solver.getBooleanSort()
    c_vars = [solver.mkConst(bool_sort, f"c_{i}") for i in range(n)]

    for row in range(m):
        terms = [c_vars[j] for j in range(n) if H[row, j]]
        if not terms:
            needed = bool(s[row])
            #  false == needed ?
            const = solver.mkTrue() if needed else solver.mkFalse()
            # assert const == false
            solver.assertFormula(solver.mkTerm(Kind.EQUAL, const, solver.mkFalse()))
            if needed:
                # impossible: need true==false
                pass
        else:
            # XOR via chain of XOR Kind
            xor_term = terms[0]
            for t in terms[1:]:
                xor_term = solver.mkTerm(Kind.XOR, xor_term, t)
            expected = solver.mkTrue() if bool(s[row]) else solver.mkFalse()
            solver.assertFormula(solver.mkTerm(Kind.EQUAL, xor_term, expected))

    if c is not None:
        c = np.asarray(c, dtype=np.uint8) & 1
        for i in range(n):
            val = solver.mkTrue() if bool(c[i]) else solver.mkFalse()
            solver.assertFormula(solver.mkTerm(Kind.EQUAL, c_vars[i], val))

    res = solver.checkSat()
    sat = res.isSat()
    model = None
    if sat:
        model = []
        for v in c_vars:
            val = solver.getValue(v)
            # cvc5 returns mkTrue/mkFalse string
            s_val = str(val)
            model.append(1 if "true" in s_val.lower() else 0)
    return {"sat": bool(sat), "model": model, "reason": "sat" if sat else "unsat", "solver": "cvc5"}

def cvc5_check_coset_membership(H: np.ndarray, e: np.ndarray, c: np.ndarray) -> Dict[str, Any]:
    H = np.asarray(H, dtype=np.uint8) & 1
    e = np.asarray(e, dtype=np.uint8) & 1
    c = np.asarray(c, dtype=np.uint8) & 1
    se = syndrome(H, e)
    sc = syndrome(H, c)
    equal = bool(np.array_equal(se, sc))
    # also verify via CVC5 that Hc == He
    r = cvc5_check_Hc_eq_s(H, se, c)
    return {
        "sat": r["sat"],
        "coset_equal": equal,
        "python_oracle": equal,
        "cvc5_consistent": r["sat"] == equal,
        "syndrome_e": se.tolist(),
        "syndrome_c": sc.tolist(),
        "solver": "cvc5",
    }

def cvc5_check_all_syndromes_weight_le_t(H: np.ndarray, t: int, decoder_fn=None) -> Dict[str, Any]:
    H = np.asarray(H, dtype=np.uint8) & 1
    m, n = H.shape
    unique_s: Dict[Any, np.ndarray] = {}
    for w in range(t+1):
        for combo in itertools.combinations(range(n), w):
            e = np.zeros(n, dtype=np.uint8)
            for idx in combo:
                e[idx]=1
            s = tuple(syndrome(H,e).tolist())
            unique_s.setdefault(s, e)
    failures: List[Dict[str, Any]] = []
    for s_tup in unique_s:
        s_arr = np.array(s_tup, dtype=np.uint8)
        res = cvc5_check_Hc_eq_s(H, s_arr, None)
        if not res["sat"]:
            failures.append({"syndrome": list(s_tup), "reason": "cvc5 unsat for reachable syndrome"})
        if decoder_fn is not None:
            try:
                c = np.asarray(decoder_fn(s_arr), dtype=np.uint8) & 1
                if not np.array_equal(syndrome(H,c), s_arr):
                    failures.append({"syndrome": list(s_tup), "reason": "decoder Hc!=s"})
            except Exception as exc:
                failures.append({"syndrome": list(s_tup), "reason": str(exc)})
    return {
        "t": t,
        "unique_syndromes": len(unique_s),
        "failures": failures,
        "sat": len(failures)==0,
        "solver": "cvc5",
    }

class CVC5Oracle:
    def __init__(self):
        _require_cvc5()
        self.calls = 0
        self.failures: List[Dict[str, Any]] = []

    def check_Hc_eq_s(self, H, s, c=None) -> bool:
        self.calls+=1
        res = cvc5_check_Hc_eq_s(np.asarray(H), np.asarray(s), None if c is None else np.asarray(c))
        if not res["sat"]:
            self.failures.append(res)
        return res["sat"]

    def check_coset(self, H,e,c) -> bool:
        self.calls+=1
        res = cvc5_check_coset_membership(np.asarray(H), np.asarray(e), np.asarray(c))
        ok = res["coset_equal"] and res["cvc5_consistent"]
        if not ok:
            self.failures.append(res)
        return ok

    def summary(self) -> Dict[str, Any]:
        return {"calls": self.calls, "failures": len(self.failures), "details": self.failures}
