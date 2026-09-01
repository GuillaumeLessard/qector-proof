"""Dual-solver strategy aligning Z3 + CVC5 (Veri-QEC §4.2).

Veri-QEC uses Z3 for bit-vector / quantifier-free encoding and CVC5 for
∀-quantifiers. This dispatcher runs both and requires agreement (fail-closed).
"""
from __future__ import annotations

from typing import Dict, Any, Optional, Callable
import numpy as np
from .z3_oracle import z3_check_Hc_eq_s, z3_check_all_syndromes_weight_le_t
from .cvc5_oracle import cvc5_check_Hc_eq_s, cvc5_check_all_syndromes_weight_le_t

def dual_check_Hc_eq_s(H: np.ndarray, s: np.ndarray, c: Optional[np.ndarray]=None) -> Dict[str, Any]:
    z3_res = z3_check_Hc_eq_s(np.asarray(H), np.asarray(s), None if c is None else np.asarray(c))
    cvc5_res = cvc5_check_Hc_eq_s(np.asarray(H), np.asarray(s), None if c is None else np.asarray(c))
    agree = z3_res["sat"] == cvc5_res["sat"]
    return {
        "z3": z3_res,
        "cvc5": cvc5_res,
        "agree": agree,
        "sat": z3_res["sat"] and cvc5_res["sat"] if agree else False,
        "fail_closed": not agree,  # if disagree, treat as failure
    }

def dual_check_all_weight_le_t(H: np.ndarray, t: int, decoder_fn: Optional[Callable]=None) -> Dict[str, Any]:
    z3_res = z3_check_all_syndromes_weight_le_t(np.asarray(H), t, decoder_fn)
    cvc5_res = cvc5_check_all_syndromes_weight_le_t(np.asarray(H), t, decoder_fn)
    agree = z3_res["sat"] == cvc5_res["sat"]
    return {
        "z3": z3_res,
        "cvc5": cvc5_res,
        "agree": agree,
        "sat": z3_res["sat"] and cvc5_res["sat"] if agree else False,
    }
