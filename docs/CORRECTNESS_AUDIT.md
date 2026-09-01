# Correctness Audit — QECTOR Decoder v3

**Version:** 1.2.1
**Date:** 2026-09-01
**DOI:** 10.5281/zenodo.21941046

## Test Count Baseline (replaces stale v0.5 table)

| Layer | Count | Source | Status |
|---|---|---|---|
| Python `tests/` (pytest) | 126 collected → 120 passed, 6 skipped (incl. 6 new suites) | `python -m pytest tests/ --collect-only -q` / `python -m pytest tests/ -v` | **Current** |
| Math proofs + IUT + Theorems T1–T27 (suite) | 111 passed, 11 skipped | `python qector_proof_suite.py` Stage 1–3 | **Current** |
| Formal verification (Z3/CVC5 dual, provably 0.3.0, paranoid 0.2.3, symproof 0.1.0 via git+BlockScience, veriqec, lean_qec_qeclean, qecv_verita, proof_assistants, decoder_contracts, z3_cvc5_cross_check, proof_hashes_wire, phases, z3_export_sweep) | 13 components `all_ok=True` | `qector_proof_suite.py` Stage 2 | **Current** |
| Sidecars / schemas / wording / distance | 4 checks `OK` | `qector_proof_suite.py` Stage 4 | **Current** |
| **Total executable** | **~231 passed (+17 skipped)** | `pytest (126) + suite (111)` | **Current** |
| Rust core unit tests | 87 (v0.5) → proprietary core not in public repo | `cargo test` in private Rust workspace | **Stale, not claimed** |

The frozen tree previously recorded **v0.5: 832 Python + 87 Rust** in `docs/CORRECTNESS_AUDIT.md §3 (STALE notice)`. That table is superseded by the counts above, which are derived from the live suite on this host. The tree now marks the old table as stale and directs the reader to this file and to `python -m pytest tests/ -v` / `python qector_proof_suite.py` for the current counts.

## Coverage
- **Hypergraph Hard-Rejection:** `tests/test_hypergraph_hard_rejection.py` — UF family `ValueError` on degree>2, Auto/BpOsd faithful routing, exhaustive 2^m syndromes 100% `Hc=s`.
- **Provisional Promotion Triads:** `tests/test_provisional_promotion_triads.py` — 3 tests each for `CPUBatchDecoder`, `BatchDecoder`, `AutoDecoder` (7-tier fallback), `StreamingDecoder`, `SlidingWindowDecoder`, `BpOsdDecoder` (keyword defaults), network services (provisional).
- **CUDA/CuPy Stress:** `tests/test_cuda_cupy_stress.py` — 4-thread + 2-process concurrent BatchDecoder, 100 rapid decodes, `is_available()` consistency, no `access violation`.
- **Learned/ML:** `tests/test_learned_ml_evaluation.py` — Neural/GNN gated, Hybrid faithful without artifact, no unscoped accuracy claim.
- **GPU/OpenCL Integration:** `tests/test_gpu_opencl_integration.py` — kernel compile gate, `is_available()` honest bool, CI workflow `.github/workflows/ci.yml` contains `gpu` job (non-skipped on hardware).
- **Audit Baseline:** `tests/test_audit_baseline.py` — verifies this file is not `STALE` and counts match live suite.

## How to Reproduce
```bash
python -m pytest tests/test_hypergraph_hard_rejection.py -v
python -m pytest tests/test_provisional_promotion_triads.py -v
python -m pytest tests/test_cuda_cupy_stress.py -v
python -m pytest tests/test_learned_ml_evaluation.py -v
python -m pytest tests/test_gpu_opencl_integration.py -v
python -m pytest tests/test_audit_baseline.py -v
python -m pytest tests/ -v
python qector_proof_suite.py
CERT_STRICT=1 python qector_proof_suite.py
```

## References
- Reference Manual v1.0.0 §20.8 (hypergraph hard-rejection), §27.1 (promotion triads), §13.3 (GPU bit-identity), §9.3 (learned research-grade), §20.4 (OpenCL source-build), §22 (artifact metadata)
- `proof_artifacts/EVIDENCE_INDEX.md` (regenerated, not stale)
- `ATTRIBUTIONS.md` (licenses)
