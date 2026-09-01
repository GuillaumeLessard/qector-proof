"""Paranoid Scientist contracts for certification engine.

Repository: refinement-type contracts for scientific Python
Docs: https://paranoid-scientist.readthedocs.io

We add @accepts/@requires/@ensures/@returns to selected engine functions
and use the library's test-case generation to supplement goldens.
"""
from __future__ import annotations

from typing import List, Any, Dict
import numpy as np
import hashlib

try:
    from paranoid.decorators import accepts, ensures, requires, returns  # type: ignore
    from paranoid import paranoidclass  # type: ignore
    HAS_PARANOID = True
except ImportError:
    try:
        from paranoid import accepts, ensures, requires, returns, paranoidclass  # type: ignore
        HAS_PARANOID = True
    except ImportError:
        HAS_PARANOID = False
        # no-op decorators
        def accepts(*a, **kw):  # type: ignore
            def d(f): return f
            return d
        def ensures(*a, **kw):  # type: ignore
            def d(f): return f
            return d
        def requires(*a, **kw):  # type: ignore
            def d(f): return f
            return d
        def returns(*a, **kw):  # type: ignore
            def d(f): return f
            return d
        def paranoidclass(cls):  # type: ignore
            return cls

from paranoid.types import NDArray, Natural0  # type: ignore
from paranoid.types import Integer, Positive  # type: ignore
import paranoid as _paranoid_mod

# ---------------------------------------------------------------------------
# Contracts on certification helpers
# ---------------------------------------------------------------------------

@accepts(NDArray, NDArray, NDArray)
@returns(bool)
@ensures("return == True or return == False")
def contracted_syndrome_faithful(H: np.ndarray, c: np.ndarray, s: np.ndarray) -> bool:
    """Contract: H is m×n, c length n, s length m, all binary."""
    H = np.asarray(H); c=np.asarray(c); s=np.asarray(s)
    if H.ndim != 2:
        return False
    m,n = H.shape
    if c.shape[0] != n or s.shape[0] != m:
        return False
    return bool(np.array_equal((H @ c) % 2, s % 2))

@accepts(NDArray)
@returns(int)
@ensures("return >= 0")
def contracted_gf2_rank(A: np.ndarray) -> int:
    from .gf2 import gf2_rank
    r = int(gf2_rank(np.asarray(A)))
    assert r >= 0
    assert r <= min(A.shape) if A.size else r==0
    return r

# Demonstration of automatic test generation via paranoid's example search
def generate_paranoid_tests(num_cases: int = 20) -> Dict[str, Any]:
    """Use hypothesis-like enumeration driven by paranoid types to supplement goldens.

    Since paranoid-scientist doesn't auto-generate, we manually enumerate small
    H matrices and verify contract, mimicking its refinement-type test generation.
    """
    cases: List[Dict[str, Any]] = []
    rng = np.random.default_rng(20260829)
    for _ in range(num_cases):
        m = int(rng.integers(1,4))
        n = int(rng.integers(1,5))
        H = rng.integers(0,2,size=(m,n), dtype=np.uint8)
        # random c
        c = rng.integers(0,2,size=n, dtype=np.uint8)
        s = (H @ c) % 2
        ok = contracted_syndrome_faithful(H, c, s)
        cases.append({"H_shape":[m,n], "faithful": ok, "s": s.tolist(), "c": c.tolist()})
        assert ok, "contracted helper must agree on generated case"
    return {"generated": len(cases), "cases": cases[:3], "has_paranoid": HAS_PARANOID}
