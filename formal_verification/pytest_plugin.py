"""Pytest integration: Z3 oracles as optional fail-closed checks.

Usage in test:
    from formal_verification.pytest_plugin import z3_oracle_check, z3_coset_check

    def test_T1_z3(...):
        assert z3_oracle_check(H, s, c)
        assert z3_coset_check(H, e, c)

If Z3 is unsat the helpers raise AssertionError (fail-closed).
If z3-solver is missing they raise RuntimeError.

This module is a deliberate merge of the export bundle's
``z3_oracle_export/pytest_plugin.py`` (z3_available() fail-closed guard at the
integration boundary, so a missing z3-solver surfaces a clear error here
instead of from deep inside ``_require_z3()`` in z3_oracle.py) and the
in-repo ``qector-proof-suite-v1.2.0/formal_verification/pytest_plugin.py``'s
``pytest_z3_fixture`` generator helper (preserved unchanged for the
parametrized weight<=t sweep callers that depend on it -- see todo6.md
Step 1 cont. for the merge rationale).
"""
from __future__ import annotations

from typing import Optional, Sequence, Callable, Iterator, Tuple
import numpy as np

from .z3_oracle import (
    z3_check_Hc_eq_s,
    z3_check_coset_membership,
    z3_available,
)


def z3_oracle_check(H, s, c=None, msg: str = "") -> bool:
    """Fail-closed Z3 oracle check for Hc=s (with optional concrete c)."""
    if not z3_available():
        raise RuntimeError("z3-solver not installed: pip install z3-solver")
    res = z3_check_Hc_eq_s(
        np.asarray(H),
        np.asarray(s),
        None if c is None else np.asarray(c),
    )
    if not res["sat"]:
        raise AssertionError(
            f"Z3 oracle unsat (fail-closed): {msg} detail={res}"
        )
    return True


def z3_coset_check(H, e, c, msg: str = "") -> bool:
    """Fail-closed Z3 coset-identity check (e and c share a syndrome)."""
    if not z3_available():
        raise RuntimeError("z3-solver not installed: pip install z3-solver")
    res = z3_check_coset_membership(
        np.asarray(H), np.asarray(e), np.asarray(c)
    )
    if not (res["coset_equal"] and res["z3_consistent"]):
        raise AssertionError(
            f"Z3 coset check failed: {msg} detail={res}"
        )
    return True


def pytest_z3_fixture(
    H: np.ndarray,
    syndromes: Sequence[np.ndarray],
    decoder_fn: Callable[[np.ndarray], np.ndarray],
) -> Iterator[bool]:
    """Helper for parametrized weight<=t sweep: yields the result of
    ``z3_oracle_check(H, s, decoder_fn(s))`` for every syndrome in the input.

    Preserved from the in-repo pytest_plugin.py (todo6.md Step 1 cont.):
    the export's version did not have this generator, but the in-repo callers
    of pytest_z3_fixture still depend on it. Not a straight file replace.
    """
    for s in syndromes:
        yield z3_oracle_check(H, s, decoder_fn(np.asarray(s)))
