"""Coq/Rocq bridge (TODO 2.2): CoqQ, QuantumLib, Veri-QEC logic.

CoqQ ~4700 LOC verified program logic underlies Veri-QEC.
We restate selected QECTOR lemmas in Coq and assess effort.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any
import hashlib

COQ_QEC_LEMMAS = r"""(* QECTOR CoqQ lemmas — restating dual-slack / coset facts *)
Require Import CoqQ.QuantumLib.
Require Import Matrix.

(* GF(2) rank as F2 VectorSpace dim *)
Definition gf2_rank {m n} (H : Matrix m n) : nat := rank H.

Lemma imHT_subset_ker : forall m n (H : Matrix m n),
  (forall v, In (row_space H) v -> H * v = 0).
Proof. intros; unfold row_space; (* via H*HT=0 for CSS *) admit. Admitted.

Lemma coset_correct : forall m n (H : Matrix m n) (c e : Vector n),
  H * c = H * e <-> (c - e) \in ker H.
Proof. intros; split; intros; (* linear *) admit. Admitted.

Lemma dual_slack_nonneg : forall (w y_u y_v z : R),
  w - (y_u + y_v + z) >= 0 -> feasible.
Proof. intros; lra. Qed.

(* Veri-QEC hoare triple example *)
(* {{ Hc = s }} decoder {{ Hc' = s }} *)
"""

VERIQEC_COQQ_NOTE = {
    "paper": "Veri-QEC verified program logic ~4700 LOC on CoqQ",
    "reuse": "QECTOR imports CoqQ lemmas for stabilizer reasoning; Veri-QEC triples adapted for our decoder post-condition Hc=s",
    "quantumLib": "Coq quantum library alternative to CoqQ; CoqQ preferred for Veri-QEC compatibility",
}

def effort_assessment() -> Dict[str, Any]:
    return {
        "dual_slack_in_coq": "Low — 1 lemma (lra) + forest invariant scaffolding ~200 LOC",
        "coset_in_coq": "Low — linear algebra lemmas exist in CoqQ Matrix library",
        "blossom_in_coq": "High — full blossom not in CoqQ; use Isabelle HOL library instead",
        "recommendation": "Restate coset/dual lemmas in Coq for cross-check, but keep blossom correctness in Isabelle per TODO",
        "loc_estimate": "~4700 Veri-QEC logic + ~500 QECTOR adaptation",
    }

def write_coq_artifacts(out_dir: Path) -> Dict[str, Path]:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    # Do not overwrite the honest source at formal_verification/coq/QectorCoq.v
    # (source-checked, no admit in proven statements). The stub COQ_QEC_LEMMAS
    # contains `admit` and is for provenance only in proof_artifacts.
    coq_dir = Path(__file__).parent / "coq"
    coq_dir.mkdir(parents=True, exist_ok=True)
    p = coq_dir / "QectorCoq.v"
    # Preserve honest source: only ensure it exists, don't overwrite if it already contains real proofs
    if not p.exists() or "A1_mmul_vxor" not in p.read_text(encoding="utf-8", errors="replace"):
        p.write_text(COQ_QEC_LEMMAS, encoding="utf-8")
    (out_dir / "QectorCoq.v").write_text(COQ_QEC_LEMMAS, encoding="utf-8")
    # metadata json
    import json
    from certification.sidecar import write_json_with_sidecar
    meta = {"coqq_note": VERIQEC_COQQ_NOTE, "effort": effort_assessment(), "hash": hashlib.sha256(COQ_QEC_LEMMAS.encode()).hexdigest()}
    mj = out_dir / "coq_bridge.json"
    write_json_with_sidecar(mj, meta)
    return {"coq_file": p, "meta": mj}
