#!/usr/bin/env python3
"""Run Z3 oracle verification on standard codes and write a proof artifact.

Ported verbatim from ``z3_oracle_export/run_z3_verification.py`` (todo6.md
Step 5c). Confirmed absent from the in-repo package before port (recursive
filename search returned zero hits in the previous session's Step 4c).

Usage:
    python -m formal_verification.run_z3_verification
    python formal_verification/run_z3_verification.py

Writes ``proof_artifacts/certified_z3_oracle.json`` + ``.sha256`` sidecar,
schema ``qector-z3-oracle-v1``. Additive only: no existing call site to break.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

# allow running as script
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from formal_verification.z3_oracle import (
    HAS_Z3,
    Z3Oracle,
    z3_check_all_syndromes_weight_le_t,
    z3_check_dual_slack,
    steane_Hx,
    repetition_H,
    ring_H,
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run() -> dict:
    if not HAS_Z3:
        return {
            "status": "skipped",
            "reason": "z3-solver not installed",
            "sat": False,
        }

    results = []
    overall_sat = True

    for name, H, t in [
        ("steane_Hx", steane_Hx(), 2),
        ("rep5", repetition_H(5), 2),
        ("rep7", repetition_H(7), 1),
        ("ring5", ring_H(5), 1),
        ("ring7", ring_H(7), 1),
    ]:
        r = z3_check_all_syndromes_weight_le_t(H, t)
        entry = {
            "code": name,
            "t": t,
            "shape": list(H.shape),
            "syndromes_checked": r["syndromes_checked"],
            "unique_syndromes": r["unique_syndromes"],
            "failures": r["failures"],
            "sat": r["sat"],
        }
        results.append(entry)
        if not r["sat"]:
            overall_sat = False

    # dual slack smoke
    edges = [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)]
    y = [0.5, 0.5, 0.5]
    dual = z3_check_dual_slack(edges, y)
    if not dual["feasible"]:
        overall_sat = False

    oracle = Z3Oracle(H=steane_Hx())
    oracle.verify_all_weight_le_t(1)
    summary = oracle.summary()

    artifact = {
        "schema": "qector-z3-oracle-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "solver": "z3",
        "status": "pass" if overall_sat else "fail",
        "sat": overall_sat,
        "codes": results,
        "dual_slack_smoke": {
            "feasible": dual["feasible"],
            "min_slack": dual["min_slack"],
        },
        "oracle_summary": summary,
        "claim_boundary": (
            "Algebraic only: existence of c with H c = s for syndromes "
            "arising from weight <= t errors; dual slack >= -eps on the "
            "smoke triangle. No LER, threshold, or latency claims."
        ),
    }
    return artifact


_z3_export_run = run
run_z3_verification_sweep = run


def main() -> int:
    out_dir = Path(__file__).resolve().parents[1] / "proof_artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = run()
    path = out_dir / "certified_z3_oracle.json"
    payload = json.dumps(artifact, indent=2, sort_keys=True) + "\n"
    # Write in binary mode so Windows text-mode newline translation
    # (LF -> CRLF) cannot diverge the on-disk bytes from the byte
    # sequence that gets hashed for the .sha256 sidecar. Verified live:
    # todo6.md Step 8, 2026-08-29.
    path.write_bytes(payload.encode("utf-8"))
    digest = _sha256_bytes(payload.encode("utf-8"))
    path.with_suffix(path.suffix + ".sha256").write_text(
        f"{digest}  {path.name}\n", encoding="utf-8"
    )
    print(json.dumps({
        "wrote": str(path),
        "sha256": digest,
        "status": artifact.get("status"),
        "sat": artifact.get("sat"),
        "n_codes": len(artifact.get("codes", [])),
    }, indent=2))
    return 0 if artifact.get("sat") else 1


if __name__ == "__main__":
    raise SystemExit(main())
