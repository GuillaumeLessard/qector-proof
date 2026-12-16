"""cvc5 Python API compatibility for the CVC5 oracles.

From cvc5 1.2 on, terms and sorts are built on a TermManager and
cvc5.Solver() requires one ("__cinit__() takes exactly 1 positional
argument"). Earlier releases built them on the Solver. new_solver() returns
an object that offers both the term builders and the solver methods, so the
oracles keep one code path across cvc5 >= 1.1.
"""
from __future__ import annotations

from typing import Any

_TERM_METHODS = frozenset({
    "getBooleanSort",
    "mkConst",
    "mkTrue",
    "mkFalse",
    "mkTerm",
})


class _Cvc5Session:
    """A Solver bound to its TermManager; term builders go to the manager."""

    def __init__(self, cvc5_module: Any) -> None:
        self._tm = cvc5_module.TermManager()
        self._solver = cvc5_module.Solver(self._tm)

    def __getattr__(self, name: str) -> Any:
        if name in _TERM_METHODS:
            return getattr(self._tm, name)
        return getattr(self._solver, name)


def new_solver(cvc5_module: Any) -> Any:
    """Return a cvc5 solver usable with the pre-1.2 call style."""
    if hasattr(cvc5_module, "TermManager"):
        return _Cvc5Session(cvc5_module)
    return cvc5_module.Solver()
