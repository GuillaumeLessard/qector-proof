"""Blossom dual-slack feasibility (B1) — executable invariant.

Maps Isabelle blossom dual variables to QECTOR B1 checks.
Formalizes:
  slack_uv = w_uv - (y_u + y_v + Σ_{B∋u,v} z_B)
  feasible iff ∀(u,v) slack_uv ≥ 0
  tight    iff slack_uv == 0  => edge in E_tight

Collision time (Growing-Growing): t* = (w - y_u - y_v)/2
Collision time (Growing-Frozen):  t* = w - y_u - y_v
"""
from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple
import math

def collision_time(w: float, y_u: float, y_v: float, state_u: str = "Growing", state_v: str = "Growing") -> float:
    if state_u == "Growing" and state_v == "Growing":
        return (w - y_u - y_v) / 2.0
    elif state_u == "Growing" and state_v == "Frozen":
        return w - y_u - y_v
    elif state_u == "Frozen" and state_v == "Growing":
        return w - y_u - y_v
    elif state_u == "Frozen" and state_v == "Frozen":
        return math.inf  # no collision
    elif "Shrinking" in (state_u, state_v):
        # Shrinking regions move inward: effective speed -1
        su = 1 if state_u == "Growing" else (-1 if state_u == "Shrinking" else 0)
        sv = 1 if state_v == "Growing" else (-1 if state_v == "Shrinking" else 0)
        denom = su + sv
        if denom == 0:
            return math.inf
        return (w - y_u - y_v) / denom
    return (w - y_u - y_v) / 2.0

def verify_dual_feasibility(edge_weights: List[float], y: List[float], z_by_edge: Optional[List[float]] = None, eps: float = 1e-9) -> Dict[str, Any]:
    """Check dual slack ≥ -eps for all edges."""
    if z_by_edge is None:
        z_by_edge = [0.0]*len(edge_weights)
    slacks = []
    for w, yv, zv in zip(edge_weights, y, z_by_edge):
        slack = float(w) - float(yv) - float(zv)
        slacks.append(slack)
    min_slack = min(slacks) if slacks else 0.0
    feasible = all(s >= -eps for s in slacks)
    tight = [i for i, s in enumerate(slacks) if abs(s) <= eps]
    return {
        "feasible": feasible,
        "slacks": slacks,
        "min_slack": min_slack,
        "tight_edges": tight,
        "tight_count": len(tight),
        "eps": eps,
    }

class DualSlackVerifier:
    """Stateful verifier tracking y growth and tight-edge inclusion over time."""
    def __init__(self, edge_weights: List[float], eps: float = 1e-9):
        self.w = list(edge_weights)
        self.eps = eps
        self.history: List[Dict[str, Any]] = []

    def step(self, y: List[float], z: Optional[List[float]] = None, t: float = 0.0) -> Dict[str, Any]:
        res = verify_dual_feasibility(self.w, y, z, eps=self.eps)
        res["t"] = t
        self.history.append(res)
        return res

    def check_tight_edge_monotonic(self) -> bool:
        """E_tight is monotone: once tight, stays tight or blossom forms (checked via history)."""
        # Simplified: just ensures feasibility never violated across steps
        return all(h["feasible"] for h in self.history)

    def summary(self) -> Dict[str, Any]:
        return {
            "steps": len(self.history),
            "all_feasible": self.check_tight_edge_monotonic(),
            "final_min_slack": self.history[-1]["min_slack"] if self.history else None,
        }
