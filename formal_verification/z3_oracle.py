"""Z3 oracle for Hc=s, coset identity, dual-slack, and weight-bounded sweeps.

Implements formal_verification TODO Section 3.1 and upgrade items P1.28-P1.30:
  - z3_check_Hc_eq_s(H, s, c=None)
  - z3_check_coset_membership(H, e, c)
  - z3_check_dual_slack(edges, y, z_blossom=None, eps=...)
  - z3_check_all_syndromes_weight_le_t(H, t, decoder_fn=None)
  - Z3Oracle class (H bound at construction; fail-closed helpers)

Fail-closed: missing z3-solver raises RuntimeError; unsat results surface as
sat=False / AssertionError via pytest helpers.

Merged 2026-08-29 (todo6.md Step 1/4) from z3_oracle_export/z3_oracle.py, replacing
a weaker in-repo z3_check_dual_slack whose own docstring called it "simplified" and
whose Z3 verification step compared two Z3 constants against each other (a tautology
that could never fail) instead of symbolically encoding edges against per-vertex Z3
Real dual variables. The Z3Oracle class methods below use dual-dispatch on argument
count (not the export's straight H-first-keyword reorder) specifically so the one
existing call site in qector_proof_suite.py (`z3o.check_Hc_eq_s(H, s, None)`, three
positional args) keeps working unchanged, while the new bound-H convenience
(`Z3Oracle(H=...); oracle.check_Hc_eq_s(s)`) from tests/test_z3_oracle.py also works.
See todo6.md Steps 4a/4b for the full reasoning -- a naive verbatim swap of either
source file's Z3Oracle would have silently corrupted one of these two call patterns.
"""
from __future__ import annotations

import itertools
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

try:
    import z3
    HAS_Z3 = True
except ImportError:  # pragma: no cover
    z3 = None  # type: ignore
    HAS_Z3 = False

from .gf2 import syndrome


def _require_z3() -> None:
    if not HAS_Z3:
        raise RuntimeError(
            "z3-solver not installed. Install with: pip install z3-solver"
        )


def z3_available() -> bool:
    return bool(HAS_Z3)


def _xor_reduce(terms: List[Any]) -> Any:
    if not terms:
        return z3.BoolVal(False)
    expr = terms[0]
    for t in terms[1:]:
        expr = z3.Xor(expr, t)
    return expr


def _build_Hc_eq_s_solver(H: np.ndarray, s: np.ndarray) -> Tuple[Any, List[Any]]:
    _require_z3()
    H = np.asarray(H, dtype=np.uint8) & 1
    s = np.asarray(s, dtype=np.uint8).ravel() & 1
    m, n = H.shape
    if s.shape[0] != m:
        raise ValueError(f"syndrome length {s.shape[0]} != H rows {m}")
    c_vars = [z3.Bool(f"c_{i}") for i in range(n)]
    solver = z3.Solver()
    for row in range(m):
        terms = [c_vars[j] for j in range(n) if H[row, j]]
        solver.add(_xor_reduce(terms) == z3.BoolVal(bool(s[row])))
    return solver, c_vars


def _model_to_bits(model: Any, c_vars: List[Any]) -> List[int]:
    out: List[int] = []
    for v in c_vars:
        val = model[v]
        if val is None:
            out.append(0)
        else:
            out.append(1 if z3.is_true(val) else 0)
    return out


def z3_check_Hc_eq_s(
    H: np.ndarray,
    s: np.ndarray,
    c: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """Check existence (and optional concrete verification) of c solving H c = s."""
    _require_z3()
    H = np.asarray(H, dtype=np.uint8) & 1
    s = np.asarray(s, dtype=np.uint8).ravel() & 1
    solver, c_vars = _build_Hc_eq_s_solver(H, s)
    if c is not None:
        c = np.asarray(c, dtype=np.uint8).ravel() & 1
        if c.shape[0] != H.shape[1]:
            raise ValueError(f"c length {c.shape[0]} != H columns {H.shape[1]}")
        for i in range(H.shape[1]):
            solver.add(c_vars[i] == z3.BoolVal(bool(c[i])))
    res = solver.check()
    if res == z3.sat:
        return {
            "sat": True,
            "model": _model_to_bits(solver.model(), c_vars),
            "reason": "sat",
            "solver": "z3",
        }
    if res == z3.unsat:
        return {"sat": False, "model": None, "reason": "unsat", "solver": "z3"}
    return {"sat": False, "model": None, "reason": "unknown", "solver": "z3"}


def z3_check_coset_membership(
    H: np.ndarray, e: np.ndarray, c: np.ndarray
) -> Dict[str, Any]:
    """Check that c and e produce the same syndrome (same coset of ker H)."""
    _require_z3()
    H = np.asarray(H, dtype=np.uint8) & 1
    e = np.asarray(e, dtype=np.uint8).ravel() & 1
    c = np.asarray(c, dtype=np.uint8).ravel() & 1
    se = syndrome(H, e)
    sc = syndrome(H, c)
    equal = bool(np.array_equal(se, sc))
    r1 = z3_check_Hc_eq_s(H, se, c)
    return {
        "sat": r1["sat"],
        "coset_equal": equal,
        "python_oracle": equal,
        "z3_consistent": r1["sat"] == equal,
        "syndrome_e": se.tolist(),
        "syndrome_c": sc.tolist(),
        "solver": "z3",
    }


def z3_check_dual_slack(
    edges: Sequence[Tuple[int, int, float]],
    y: Sequence[float],
    z_blossom: Optional[Sequence[Tuple[Sequence[int], float]]] = None,
    eps: float = 1e-9,
) -> Dict[str, Any]:
    """Verify dual feasibility: slack(u,v) = w_uv - y_u - y_v - sum z_B >= -eps.

    Real fix (todo6.md Step 1): symbolically encodes each edge's slack as a Z3
    Real expression against Real-typed dual variables y_u/y_v/z_B and asks a
    genuine SMT feasibility query per edge, rather than comparing two Z3
    constants (which the prior in-repo version did, a tautology that could
    never surface an infeasible instance from the Z3 side).
    """
    _require_z3()
    y = list(y)
    z_blossom = list(z_blossom) if z_blossom else []
    slacks: List[float] = []
    z3_ok = True
    solver = z3.Solver()
    y_vars = [z3.Real(f"y_{i}") for i in range(len(y))]
    for i, yi in enumerate(y):
        solver.add(y_vars[i] == z3.RealVal(str(float(yi))))
    z_vars = []
    for bi, (odd_set, zv) in enumerate(z_blossom):
        zv_r = z3.Real(f"z_{bi}")
        solver.add(zv_r == z3.RealVal(str(float(zv))))
        z_vars.append((set(int(x) for x in odd_set), zv_r, float(zv)))

    for u, v, w in edges:
        u, v = int(u), int(v)
        blossom_sum_py = 0.0
        blossom_sum_z3 = z3.RealVal("0")
        for odd_set, zv_r, zv_py in z_vars:
            if u in odd_set and v in odd_set:
                blossom_sum_py += zv_py
                blossom_sum_z3 = blossom_sum_z3 + zv_r
        slack_py = float(w) - float(y[u]) - float(y[v]) - blossom_sum_py
        slacks.append(slack_py)
        slack_expr = (
            z3.RealVal(str(float(w))) - y_vars[u] - y_vars[v] - blossom_sum_z3
        )
        solver.push()
        solver.add(slack_expr < z3.RealVal(str(-float(eps))))
        if solver.check() == z3.sat:
            z3_ok = False
        solver.pop()

    feasible_py = all(s >= -eps for s in slacks)
    return {
        "feasible": bool(feasible_py and z3_ok),
        "slacks": slacks,
        "min_slack": min(slacks) if slacks else None,
        "solver": "z3",
        "eps": eps,
        "n_edges": len(edges),
    }


def z3_check_all_syndromes_weight_le_t(
    H: np.ndarray,
    t: int,
    decoder_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
) -> Dict[str, Any]:
    """For every syndrome from weight <= t errors, check exists c: H c = s."""
    _require_z3()
    H = np.asarray(H, dtype=np.uint8) & 1
    m, n = H.shape
    if t < 0:
        raise ValueError("t must be >= 0")
    t = min(t, n)

    unique_s: Dict[Tuple[int, ...], np.ndarray] = {}
    for w in range(t + 1):
        for combo in itertools.combinations(range(n), w):
            e = np.zeros(n, dtype=np.uint8)
            for idx in combo:
                e[idx] = 1
            s = tuple(int(x) for x in syndrome(H, e).tolist())
            unique_s.setdefault(s, e)

    failures: List[Dict[str, Any]] = []
    syndromes_checked = 0
    for s_tup, e_rep in unique_s.items():
        s_arr = np.array(s_tup, dtype=np.uint8)
        res = z3_check_Hc_eq_s(H, s_arr, None)
        syndromes_checked += 1
        if not res["sat"]:
            failures.append({"syndrome": list(s_tup), "reason": "no solution for syndrome"})
            continue
        model = np.array(res["model"], dtype=np.uint8)
        if not np.array_equal(syndrome(H, model), s_arr):
            failures.append({
                "syndrome": list(s_tup),
                "reason": "z3 model failed python syndrome check",
                "model": model.tolist(),
            })
        if decoder_fn is not None:
            try:
                c = np.asarray(decoder_fn(s_arr), dtype=np.uint8).ravel() & 1
                if c.shape[0] != n:
                    failures.append({"syndrome": list(s_tup), "reason": "decoder length mismatch"})
                elif not np.array_equal(syndrome(H, c), s_arr):
                    failures.append({
                        "syndrome": list(s_tup),
                        "decoder_c": c.tolist(),
                        "reason": "Hc!=s",
                    })
            except Exception as exc:  # noqa: BLE001
                failures.append({"syndrome": list(s_tup), "reason": f"decoder exception: {exc}"})

    return {
        "t": t,
        "syndromes_checked": syndromes_checked,
        "unique_syndromes": len(unique_s),
        "failures": failures,
        "sat": len(failures) == 0,
        "solver": "z3",
    }


class Z3Oracle:
    """Fail-closed Z3 oracle with H optionally bound at construction.

    check_Hc_eq_s dispatches on positional argument count so both real call
    patterns in this codebase keep working (todo6.md Steps 4a/4b):
      - z3o.check_Hc_eq_s(H, s, c=None)   -- unbound H, 2-3 positional args
        (qector_proof_suite.py's _z3_checks(), Z3Oracle() with no H)
      - oracle.check_Hc_eq_s(s, c=...)    -- H bound at construction, 1
        positional arg (tests/test_z3_oracle.py's test_oracle_bound_H)
    check_coset / check_dual_feasibility / verify_all_weight_le_t are only
    ever called in the bound-H convenience form in this codebase (confirmed
    by grep before merge; see todo6.md Step 4b), so they take the simpler
    single-signature form without dual dispatch.
    """

    def __init__(self, H: Optional[np.ndarray] = None, eps: float = 1e-9) -> None:
        _require_z3()
        self.H = None if H is None else (np.asarray(H, dtype=np.uint8) & 1)
        self.eps = float(eps)
        self.calls = 0
        self.failures: List[Dict[str, Any]] = []

    def _resolve_H(self, H: Optional[np.ndarray]) -> np.ndarray:
        if H is not None:
            return np.asarray(H, dtype=np.uint8) & 1
        if self.H is None:
            raise ValueError("H not provided and not bound on Z3Oracle")
        return self.H

    def check_Hc_eq_s(self, *args: Any, c: Optional[np.ndarray] = None) -> bool:
        self.calls += 1
        if len(args) >= 2:
            # Unbound-H call: check_Hc_eq_s(H, s, c=None)
            H_arg, s_arg = args[0], args[1]
            c_arg = args[2] if len(args) >= 3 else c
        elif len(args) == 1:
            # Bound-H call: check_Hc_eq_s(s, c=...) with self.H already set
            H_arg, s_arg, c_arg = self.H, args[0], c
        else:
            raise TypeError("check_Hc_eq_s requires at least a syndrome argument")
        res = z3_check_Hc_eq_s(self._resolve_H(H_arg), np.asarray(s_arg), c_arg)
        if not res["sat"]:
            self.failures.append(res)
        return bool(res["sat"])

    def check_coset(
        self,
        e: np.ndarray,
        c: np.ndarray,
        H: Optional[np.ndarray] = None,
    ) -> bool:
        self.calls += 1
        res = z3_check_coset_membership(self._resolve_H(H), e, c)
        ok = bool(res["coset_equal"] and res["z3_consistent"])
        if not ok:
            self.failures.append(res)
        return ok

    def check_dual_feasibility(
        self,
        edges: Sequence[Tuple[int, int, float]],
        y: Sequence[float],
        z_blossom: Optional[Sequence[Tuple[Sequence[int], float]]] = None,
    ) -> bool:
        self.calls += 1
        res = z3_check_dual_slack(edges, y, z_blossom, eps=self.eps)
        if not res["feasible"]:
            self.failures.append(res)
        return bool(res["feasible"])

    def verify_all_weight_le_t(
        self,
        t: int,
        decoder_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
        H: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        self.calls += 1
        res = z3_check_all_syndromes_weight_le_t(self._resolve_H(H), t, decoder_fn)
        if not res["sat"]:
            self.failures.append(res)
        return res

    def summary(self) -> Dict[str, Any]:
        return {
            "calls": self.calls,
            "failures": len(self.failures),
            "details": self.failures,
            "has_H": self.H is not None,
            "solver": "z3",
            "available": HAS_Z3,
        }


def steane_Hx() -> np.ndarray:
    return np.array(
        [
            [1, 0, 1, 0, 1, 0, 1],
            [0, 1, 1, 0, 0, 1, 1],
            [0, 0, 0, 1, 1, 1, 1],
        ],
        dtype=np.uint8,
    )


def repetition_H(d: int) -> np.ndarray:
    H = np.zeros((d - 1, d), dtype=np.uint8)
    for i in range(d - 1):
        H[i, i] = 1
        H[i, i + 1] = 1
    return H


def ring_H(n: int) -> np.ndarray:
    H = np.zeros((n, n), dtype=np.uint8)
    for i in range(n):
        H[i, i] = 1
        H[i, (i + 1) % n] = 1
    return H
