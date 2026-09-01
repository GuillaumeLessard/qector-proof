# Evidence Index — QECTOR Proof Suite v1.2.1

> Per todo O: "Evidence index: formal claim → proof object (+ optional
> regression path)".

This index maps every formal claim in the master cert to its proof
object (proof-assistant source, Z3 SMT oracle, Python regression) and
to the optional regression path that exercises it.  All proof
artifacts are source-only (D1) until the corresponding toolchain is
run on a host; the `pending_compile` and `formally_verified` columns
are honest about that.

## Notation

- `**lean**` — formal_verification/lean/QectorLean.lean
- `**coq**`  — formal_verification/coq/QectorCoq.v
- `**isa**`  — formal_verification/isabelle/Qector_B1.thy (de-cited from
               CERT_STRICT; honest source-only)
- `**z3**`   — Z3 SMT oracle in formal_verification/z3_oracle.py
- `**cvc5**` — CVC5 SMT oracle in formal_verification/cvc5_oracle.py
- `**py**`   — pure-Python regression in tests/ or theorems_v10/
- `**contract**` — formal_verification/decoder_contracts.py
- `**xc**`   — Z3/CVC5 cross-check (formal_verification/cross_check.py)

## Tier-1 algebraic core

| Claim | Statement | Lean | Coq | Z3 | Python | Regression |
|---|---|---|---|---|---|---|
| A1 | `H(c+e) = Hc + He` | ✅ `gf2_linearity` | ✅ `A1_mmul_vxor` | — | ✅ | `T1.1` |
| A2 | `Hc = He ⇒ c-e ∈ ker H` | ✅ `syndrome_faithful` | ✅ `A2_coset_forward/reverse` | — | ✅ | `T1.2` |
| A3 | `im(H_Z^T) ⊆ ker(H_X)` (CSS) | ⏳ `css_im_HT_subset_ker_stmt` (Prop shape only) | ❌ out of scope (`A3_css_commute_diag` was ill-typed and removed; see file header) | — | ✅ | `T15.1` |
| A4 | `rank(H) + dim ker(H) = n` | ❌ out of scope in this stdlib-only file (no Mathlib `finrank`; listed under "Research Prop-only" in the file header, no theorem body exists) | ❌ out of scope (needs a Gaussian-elimination library, per file header) | — | ✅ | `T_C6` |
| A5 | `dim(ker H) - dim(im H^T) = k` | ⏳ Prop shape only | ⏳ Prop shape only | — | ✅ | `T2.2`, `CSS.1` |
| A6 | `Hc1 = Hc2 ⇒ (c1+c2) ∈ ker H` | ✅ `path_flip[_mem_ker]` | ✅ `A6_path_flip` | — | ✅ | `T3.1-T3.3` |
| A7 | Cluster parity homomorphism | ✅ `cluster_parity_homomorphism` | ✅ `A7_cluster_parity_disjoint` | — | ✅ | `T8.1`, `T8.2`, `T9.1` |
| A8 | DEM parallel merge + LLR | ✅ `dem_parallel_merge`, `dem_llr_positivity` | ✅ `A8_dem_parallel_merge`, `A8_dem_llr_positive` | — | ✅ | `DEM.1`, `DEM.2` |

## Tier-2 dual / sparse blossom

| Claim | Statement | Source | Z3 | Python | Regression |
|---|---|---|---|---|---|
| B1 (arithmetic) | `w - y_u - y_v - z ≥ 0` | Coq `B1_slack_arith` (lra) | ✅ `dual_slack.py` | ✅ | `B1_full` |
| B1 (weighted) | tight-edge optimality | isa `qector_cardinality_compat` (cardinality only) | — | — | (out of cert set; §6.6) |
| T5 | collision time `t* = (w - y_u - y_v)/2` | python reals | ✅ (arithmetic) | ✅ | `T5.1`, `T5.2` |
| T6 | tight-edge restriction | python + Z3 | ✅ | ✅ | `T6.1` |
| T7 (T7-shipped) | adaptive-k faithful | isa cardinality only | ✅ | ✅ | `T7.1`, `C4_sparse_vs_blossom` |
| T7 (T7-exact) | full tight-edge automaton MWPM | (out of cert set) | — | — | (out of cert set) |

## Tier-1 decoder contracts (Table 4.1, J section)

| Decoder | Contract object | Faithfulness SMT | Cert label |
|---|---|---|---|
| UnionFind | `**contract**` `union_find_contract` | `Hc = s` | tested-only |
| FastUF | `**contract**` `fast_uf_contract` | `Hc = s` | structural |
| BlossomDecoder | `**contract**` `blossom_decoder_contract` | `Hc = s` | tested-only |
| SparseBlossomDecoder | `**contract**` `sparse_blossom_contract` | `Hc = s` | tested-only (T7-split) |
| BpOsdDecoder | `**contract**` `bposd_contract` | `Hc = s` | smt_backed |
| LookupTableDecoder | `**contract**` `lookup_table_contract` | `Hc = s` | tested-only |
| HybridCascade | `**contract**` `hybrid_cascade_contract` | `Hc = s` | structural |
| AmbiguityCluster | `**contract**` `ambiguity_cluster_contract` | `Hc = s` | tested-only |
| TwoStageDecoder | `**contract**` `two_stage_contract` | `Hc = s` | tested-only |
| SpaceTimeDecoder | `**contract**` `space_time_contract` | `Hc = s` | tested-only |
| CUDABatchDecoder | `**contract**` `cuda_batch_contract` | `Hc = s` | tested-only |
| OpenCLBatchDecoder | `**contract**` `opencl_batch_contract` | `Hc = s` | tested-only |
| NativeAutoDecoder | `**contract**` `native_auto_contract` | `Hc = s` | structural |

## Cross-check oracles (L section)

| Oracle | Source | Purpose |
|---|---|---|
| Z3 SMT | `formal_verification/z3_oracle.py` | `Hc = s` encoder |
| CVC5 SMT | `formal_verification/cvc5_oracle.py` | independent `Hc = s` |
| Z3↔CVC5 cross-check | `formal_verification/cross_check.py` | catches solver-specific bugs |
| Exhaustive weight-≤t | `formal_verification/cross_check.py` | certifies reachable syndromes |
| Veri-QEC bridge | `formal_verification/veriqec_bridge.py` | external-decoder check (Steane/rep5/ring5) |
| Provably | `formal_verification/provably_decorators.py` | `@verified` wrapper on rank/ker/im |
| Paranoid Scientist | `formal_verification/paranoid_contracts.py` | runtime contracts |
| Sympy bundles | `formal_verification/sympy_bundles.py` | sealed sympy-proof bundles |
| Lean-QEC / QECLean | `formal_verification/lean_qec.py`, `qeclean.py` | distance side-channel hashes (alongside, never inside) |

## Proof-assistant artifacts (D1 honest D2 wire)

| Bridge | Source | `pending_compile` | `compiled_sha256` | Notes |
|---|---|---|---|---|
| `proof_artifacts/lean4_mathlib_overview.json` | `formal_verification/lean/QectorLean.lean` | ✅ true | null | `lake build` not run on this host |
| `proof_artifacts/coq_bridge.json` | `formal_verification/coq/QectorCoq.v` | ✅ true | null | `coqc` not run on this host |
| `proof_artifacts/isabelle_blossom_mapping.json` | `formal_verification/isabelle/Qector_B1.thy` | ✅ true | null | `isabelle build` not run; theory is de-cited from the master cert |

## D2 follow-ups (binary 10/10, requires toolchain)

These are NOT part of the current source-only honest D1 state.  They
are documented as the path to binary 10/10 in todo.txt §R.

1. Run `lake build` against `formal_verification/lean/QectorLean.lean`
   to produce `.olean`; record compiled_sha256 in the bridge.
2. Run `coqc` against `formal_verification/coq/QectorCoq.v` to produce
   `.vo`; record compiled_sha256 in the bridge.
3. Run `isabelle build` against the installed
   `Isabelle-Graph-Library` (Abdulaziz & Mehlhorn, arXiv:2412.20878)
   to discharge `qector_cardinality_compat` and re-cite
   `Qector_B1.thy` in the master cert.
4. Discharge the remaining `A5` and `cluster_satisfiable_iff_parity_zero`
   `Prop`s in Lean.
5. T7-exact machine-checked proof (Thm 5 + Thm 6 + Edmonds
   correspondence).  This is the research follow-up.
6. T7-shipped faithfulness formalization (the adaptive-k path).
7. Distance certificates for `[[90,8,10]]`, `[[70,6,9]]`, `[[144,12,12]]`
   as compiled Lean-QEC / QECLean artifacts (D2 hashes).
8. Refinement (section N): formal model ↔ `qector-decoder-v3` decode
   API.  Required only for binary 10/10.

## Correction log

- **2026-09-01:** A3 and A4 rows were previously marked ✅ for both Lean
  and Coq. Direct inspection of `formal_verification/lean/QectorLean.lean`
  and `formal_verification/coq/QectorCoq.v` (their own header comments
  and bodies) found neither file contains a discharged A3 or A4
  theorem: both files explicitly list A3 and A4 under "out of scope" /
  "Research Prop-only", and no theorem body with those names exists in
  either file. The Coq A3 attempt (`A3_css_commute_diag`) was removed
  as ill-typed per the Coq file's own corrections log. Rows corrected
  to match the primary sources; this also matches `todo2.md`'s honest
  checklist ("A1/A2/A6/A7/A8" as the real discharged set, not
  "A1/A2/A4/A6" as one older CHANGELOG entry stated).

## Legend

- ✅ present and discharged
- ⏳ Prop shape only; the proof is research (D1 honest)
- ❌ not part of this suite (out-of-scope, no claim made)
- 🔧 follows from another already-discharged claim

# END EVIDENCE_INDEX
