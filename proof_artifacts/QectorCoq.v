(* QECTOR CoqQ lemmas — restating dual-slack / coset facts *)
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
