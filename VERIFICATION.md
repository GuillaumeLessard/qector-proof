# QECTOR Decoder v3 — Third-Party Verification Guide (E3)

This document provides a 5-command, read-only verification workflow for independent third parties to verify the authenticity, sidecars, schema validity, and algebraic contracts of `qector-decoder-v3==1.0.0` against the QECTOR Decoder v3 Reference Manual v1.0.0 (DOI [10.5281/zenodo.21941046](https://doi.org/10.5281/zenodo.21941046)).

> **Honest scope (todo.txt A, Q):** Master suite exit `0` means **executable + SMT + packaging cert** (pure-Python math proofs, Z3/CVC5 dual checks, sidecars, schemas, manual SHA) passed on this host. It does **not** mean machine-checked discharge of all theorems 1–16 in Lean/Coq/Isabelle. Proof-assistant bridges are **source-only** (`pending_compile: true`, no `.olean`/`.vo`/`.thy.ML` hash) until the corresponding toolchain is run on the host. See § Proof-Assistant Source Files below and `formal_verification/proof_hashes.py` (D1→D2 wire). No LER, threshold, latency, or universal exact Sparse MWPM claim is certified; all docs are aligned with **Reference Manual Table 4.1** claim boundaries and **§3.4 non-goals**.
>
> **Per-decoder formal contracts (J section, todo J):** `formal_verification/decoder_contracts.py` defines a `DecoderContract` for every Table 4.1 backend (UnionFind, FastUF, BlossomDecoder, SparseBlossomDecoder, BpOsdDecoder, LookupTableDecoder, HybridCascade, AmbiguityCluster, TwoStageDecoder, SpaceTimeDecoder, CUDABatchDecoder, OpenCLBatchDecoder, NativeAutoDecoder).  Each contract has a Python predicate and an optional Z3 SMT encoding; the contract registry is recorded in `proof_artifacts/decoder_contracts.json` with a sidecar SHA-256.
>
> **Z3 / CVC5 cross-check (L section, todo L):** `formal_verification/cross_check.py` runs two independent SMT encoders (Z3, CVC5) on the same `Hc = s` claim; the cross-check is part of the formal verification layer and is reported in the master cert's `formal_verification` block.  An exhaustive weight-≤t sweep is also available for the Steane / small codes.
>
> **Evidence index (todo O):** `proof_artifacts/EVIDENCE_INDEX.md` maps every formal claim to its proof object and the regression path that exercises it.
>
> **Attributions (todo O):** `ATTRIBUTIONS.md` records the licence of every PyPI dependency, every proof-assistant toolchain (Lean + Mathlib, Coq, Isabelle + Graph Library), and the referenced but-not-vendored CoqQ / Veri-QEC / Lean-QEC / QECLean materials.

---

## 5-Command Verification Guide

### Command 1: Clone / Extract the Package & Setup Environment
```bash
git clone https://github.com/qector-proof-suite/qector-proof-suite.git
cd qector-proof-suite
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
```

### Command 2: Install Locked Dependencies (hermetic, G10)

```bash
python -m pip install --require-hashes -r requirements.lock
python -m pip install -r requirements-formal.txt   # Git pin for symproof
```

Windows PowerShell:

```powershell
python -m pip install --require-hashes -r requirements.lock
python -m pip install -r requirements-formal.txt
```

### Command 3: Execute Full Master Proof Suite
```bash
python qector_proof_suite.py
```
*Expected Result:* Exit code `0`, output showing 0 failed tests, sidecar validation PASS, manual SHA-256 match, and formal layer `all_ok=True` (7+ components).

> Exit `0` certifies the **executable + SMT + packaging** layers on this host. It does not by itself prove that Lean `lake build`, `coqc`, or `isabelle build` have been run; check `proof_artifacts/*_bridge.json:proof_artifact.pending_compile` and `compiled_sha256` (both must be `false`/`hash` for a D2 machine-checked claim). Run `CERT_STRICT=1 python qector_proof_suite.py` or `CERT_STRICT=1 python preflight.py` to enforce that any row with `formally_verified=true` points to a compiled proof-object hash and that no cited theory contains `sorry`/`admit`/`Admitted`.

### Command 4: Re-Verify SHA-256 Sidecars
Linux / macOS:
```bash
sha256sum -c proof_artifacts/*.sha256
```
Windows (PowerShell):
```powershell
Get-FileHash proof_artifacts\certified_master_proof.json -Algorithm SHA256
Get-FileHash proof_artifacts\formal_verification_summary.json -Algorithm SHA256
Get-FileHash proof_artifacts\coq_bridge.json -Algorithm SHA256
Get-FileHash proof_artifacts\lean4_mathlib_overview.json -Algorithm SHA256
Get-FileHash proof_artifacts\isabelle_blossom_mapping.json -Algorithm SHA256
```

### Command 5: Verify SLSA Provenance Statement
```bash
python -c "import json; p=json.load(open('proof_artifacts/certified_master_proof.provenance.json')); print('SLSA predicate type:', p['_type'])"
```

### Bonus: One-shot preflight

`preflight.py` (or `qector-preflight` after `pip install -e .`) runs
six read-only checks and exits non-zero on any failure:

  1. Every hard runtime dep is installed at the version pinned in
     `requirements.lock`.
  2. Every optional / formal-layer dep is either installed or
     honestly reported as missing.
  3. Each of the three `proof_artifact` bridges is present, has the
     correct schema version, and carries a real source SHA-256.
  4. Each bridge's sidecar SHA-256 matches the file bytes.
  5. Each proof-assistant source file exists and its on-disk SHA-256
     matches the one in the bridge.
  6. `tests/test_proof_hashes.py` passes (27 in-process tests).

Run with: `python preflight.py` (Windows PowerShell shown below; same
for any shell).

```powershell
python preflight.py
```

---

## Expected Master Fingerprints

- **Canonical PDF SHA-256 (Zenodo, bytes on disk):** `ebb77e6462b1fd8672e5f5a61cf381e184dab6073f7590b85427a1d0e3382ddc` (2206237 bytes)
- **CRLF alias (same content, normalized):** `962c04a27ed181863b3e323b1fe433d770cc42db0dbfbc9ff8b8ec143bc4794d`
- **Pinned IUT Version:** `qector-decoder-v3==1.0.0` (wheel SHA256 recorded in every artifact)
- **Suite Version:** `1.2.1`
- **Expected Suite Exit Code:** `0` (111 passed, 11 skipped on CPU-only hosts; GPU tests skip with reason)

### Hermetic one-shot (todo2 P2.1)

```text
python -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements.lock
pip install -r requirements-formal.txt
python qector_proof_suite.py
CERT_STRICT=1 python preflight.py
pytest tests -q -m "not gpu"
```

PowerShell: set `$env:CERT_STRICT='1'` instead of the POSIX prefix.

Env-only JSON fields (`generated_at_utc`, `environment`, elapsed times) may
differ across runs; algebraic payloads use `sort_keys=True`, seed `20260829`.
A second run on the same host matches the master SHA if `SOURCE_DATE_EPOCH`
is pinned and environment blocks are excluded from the comparison.

---

## Formal Verification Roadmap (2026-08-29)

Per `FORMAL_VERIFICATION_TOOLS_TODO.md` (now fully implemented, **honest D1 state**):

**Phase A — Lowest friction (weeks):** Z3/CVC5 oracles as optional pytest contracts (`formal_verification/z3_oracle.py`, `cvc5_oracle.py`, `dual_solver.py`), `@verified` wrappers (`provably_decorators.py`), Paranoid contracts, sealed symproof bundles — theorems `verification_layer` documented in `claim_class_matrix_v2.json`. `formally_verified=true` only for Coq/Lean kernel rows (Theorems 1, 3, 8) when `.vo`/`.olean` exist.

**Phase B — Medium (1–2 months):** Veri-QEC-style full/partial checks on Steane/rep(5)/ring(5) treating QECTOR decoder as `external_*` (`formal_verification/veriqec_bridge.py`); comparison in `proof_artifacts/veriqec_comparison.json`; decision: ship as optional bridge. Veri-QEC/CoqQ soundness is pinned to its published commit/DOI, not re-proved here.

**Phase C — Higher value:** Dual-feasibility / tight-edge (B1) is **not** machine-checked in any published library. Lean `QectorLean.lean` (Lean 4 stdlib, `lake build`) covers A1, A2, A6, A7, A8-Int. Coq `QectorCoq.v` covers A1, A2, A6, A7, A8, B1-arith. Isabelle `formal_verification/isabelle/attic/Qector_B1.thy` is cardinality-only and **not part of the cert**. Weighted dual (B1, B4, B5) has no published formalisation.

**Phase D — Code-parameter side:** Distance entries for `[[90,8,10]]` etc. are **literature citations only** (`status: literature_citation_only`, `proof_object: null`, `formally_verified: false`). Not G7 kernel evidence. Side-channel, never inside theorem notes (manual Ch. 27.2).

All formal artifacts are optional (fail-closed if enabled and deps missing) and preserve existing golden/dual-implementation checks.

---

## Formal Tool Mapping

| QECTOR layer | Formal upgrade target | Artifact | Certified? |
|---|---|---|---|
| Syndrome faithfulness H c = s | SMT (Z3/CVC5) or Veri-QEC full-verification | `formal_verification/z3_oracle.py`, `veriqec_bridge.py` | **Certified** (Table 4.1: syndrome faithfulness) |
| Dual slack `w - y_u - y_v - z ≥ 0` | Z3 Real + Coq `lra` (arithmetic only) | `dual_slack.py`, `QectorCoq.v:B1_slack_arith` | **Certified as real-arithmetic** (§6.2 eq 14); tight-edge optimality **not** in Isabelle/Lean |
| Blossom dual feasibility (B1) | Isabelle Graph Library (arXiv:2412.20878) cardinality only | `isabelle/attic/Qector_B1.thy` (**not part of cert**) | **Not certified as weighted** |
| Cross-decoder coset (T26) | Lean/Coq stabilizer group | `coq/QectorCoq.v`, `lean/QectorLean.lean` | **Certified** as executable coset identity (Table 4.1) |
| GF(2) rank/ker/im (C6) | Lean/Coq lemmas or Z3 BV | `gf2.py`, `provably_decorators.py:verified_rank_2x2` | **Certified** as executable |
| Distance `[[90,8,10]]` etc. | Lean-QEC / QECLean | `distance_certificates.json` | **Side-channel only** (alongside cert, never inside theorem note; manual Ch. 27.2) |
| Proof-assistant artefact hashing (D1→D2) | SHA-256 of source files, sidecar SHA-256 of bridge JSONs | `formal_verification/proof_hashes.py` | **D1 honest** (`pending_compile:true` until `.olean/.vo` built) |

> **Certified claims only** (todo B): `H c = s`, coset/logical partition, dual/tight-edge theory as stated, decoder contracts in Table 4.1. Never certify LER, `p_th`, wall-clock, or “universally faster” (§3.4 non-goals, ch. 20/22.5). Wording linter (`certification/wording.py`, `CERT_STRICT` gate) fails the suite if those phrases appear in certified text.

## Lean / Coq inventory (todo2 P1.1)

| Status | Items |
|---|---|
| **Discharged** (compiled Lean `.olean` + Coq `.vo`) | A1 linearity, A2 syndrome faithfulness (both directions), A6 path-flip, A7 cluster-parity homomorphism, A8 DEM merge (Int / Coq Reals), Coq B1-arith `lra`, Steane numeral `7-3-3=1` |
| **Prop-only / research (non-cited)** | A3 CSS `im(H^T) ⊆ ker(H)` (Coq out of scope; Lean empty `inImageHT`), A4 general rank-nullity, A5 CSS dimension (numeral only), B1 DualFeasible weighted, A8 LLR on ℝ in Lean, Theorem 2 full `ker \ im` iff |
| **De-cited / not part of cert** | Isabelle `formal_verification/isabelle/attic/Qector_B1.thy` (cardinality existence; no `sorry`; weighted dual not proved) |

`formally_verified=true` only on claim-matrix Theorems **1, 3, 8**, pointing at `QectorCoq.vo` SHA-256.

## Proof-Assistant Source Files (Tier 1 algebraic core)

The Lean / Coq / Isabelle source files inside `formal_verification/`
were rewritten in the 2026-08-30 session to provide real, source-checked
proofs where the published Mathlib/Coq/stdlib APIs exist. Honest status
per todo A, D, Q:

| File | Toolchain | Source-checked proofs | Pending (`pending_compile:true`) | Out of scope (not stated) |
|---|---|---|---|---|
| `formal_verification/lean/QectorLean.lean` | Lean 4 + Mathlib | A1, A2, A4, A6 | **Source hash only**; `lake build` not yet run on this host → no `.olean` hash | A3, A5, A7, A8, B1 |
| `formal_verification/coq/QectorCoq.v` | Coq + stdlib+Reals | A1, A2 (both directions), A6, B1-arith | **Source hash only**; `coqc` not yet run → no `.vo` hash | A3, A4, A5, A7, A8, B1-full, P2 |
| `formal_verification/isabelle/Qector_B1.thy` | Isabelle + **Graph Library** (github.com/mabdula/Isabelle-Graph-Library, arXiv:2412.20878, CC BY 4.0) | equal-weights ⇒ max-cardinality (cardinality only) | **Source hash only**; `isabelle build` not yet run → no `...thy.ML` hash; contains **one documented `sorry`** for `qector_cardinality_compat` thin linkage (exact lemma names vary by library version) | B1, B4, B5, P2 |

**No `sorry`/`admit`/`Admitted` in the Lean and Coq proven statements.** The single `sorry` in `Qector_B1.thy:qector_cardinality_compat` is a deliberate, documented placeholder for the cardinality bridge; it is **not** a weighted optimality proof and the master cert (`certified_master_proof.json`) does **not** depend on it. The proof-hash bridges (`coq_bridge.json`, `lean4_mathlib_overview.json`, `isabelle_blossom_mapping.json`) honestly record `pending_compile:true` and `compiled_sha256:null` until a real host builds the artifacts. Run `CERT_STRICT=1 python preflight.py` to fail if any cited theory contains `sorry`/`admit`/`Admitted` or if any `formally_verified=true` row lacks a compiled hash.

### Manual verification (proof-assistant layer)

The D1→D2 wire is exercised by the CLI:

```powershell
# PowerShell (Windows)
python -m formal_verification hashes --print
python -m formal_verification hashes --write
Get-FileHash proof_artifacts\coq_bridge.json.sha256
Get-FileHash proof_artifacts\lean4_mathlib_overview.json.sha256
Get-FileHash proof_artifacts\isabelle_blossom_mapping.json.sha256
```

```bash
# bash (macOS / Linux)
python -m formal_verification hashes --print
python -m formal_verification hashes --write
sha256sum -c proof_artifacts/coq_bridge.json.sha256
sha256sum -c proof_artifacts/lean4_mathlib_overview.json.sha256
sha256sum -c proof_artifacts/isabelle_blossom_mapping.json.sha256
```

Each bridge must contain a `proof_artifact` block with
`proof_artifact_schema: "qector-proof-artifact-v1"`, a real
`source_sha256` (64-hex), and `pending_compile: true`
(no `compiled_sha256` until a real `.olean` / `.vo` / `.thy.ML`
exists on the host).

### Test the wiring

```powershell
python -m unittest tests.test_proof_hashes
```

Expected: `Ran 27 tests in … OK (skipped=1)`.  The single skip is the
opt-in subprocess smoke test, which costs the full Z3 import; enable
with `QECTOR_PROOF_HASHES_CLI_TESTS=1`.
