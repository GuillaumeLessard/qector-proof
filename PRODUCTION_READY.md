# Production Ready — QECTOR Proof Suite v1.2.1

**Date:** 2026-09-01  
**Host:** Windows 11, Python 3.12, `qector-decoder-v3==1.0.0`  
**Manual:** `ebb77e6462b1fd8672e5f5a61cf381e184dab6073f7590b85427a1d0e3382ddc`  
**Public label:** **algebraically green · formally executable · research Props non-cited**

Kernel objects on this host: Coq `QectorCoq.vo`, Lean `QectorLean.olean`.
Isabelle attic is **not part of the cert**. T2 full ker\im, T5–T7 weighted
dual, and Table 4.1 backends are **tested-only**. P4 binary refinement is
**not claimed**. Canonical out-of-scope: `docs/OUT_OF_SCOPE.md`.

Remaining checklist: `todo2.md` (updated as items close).

## G1–G12 Hard Gates — Last Run 2026-09-01

| ID | Gate | Criterion | Last Run | Host | Result |
|----|------|-----------|----------|------|--------|
| G1 | Version triple | `SUITE_VERSION` == pyproject == CHANGELOG latest == master == zip name `1.2.1` | 2026-09-01 | Win11 | **PASS** (constants / pyproject / CHANGELOG `[1.2.1]`) |
| G2 | Manual hash | Single SHA-256 `ebb77e…` on disk, constants, Zenodo | 2026-09-01 | Win11 | **PASS** (CRLF alias documented, not advertised as a second canonical) |
| G3 | Lockfile | Real `--hash=sha256:` for runtime + formal; no `0{16}`; Git pin for symproof | 2026-09-01 | Win11 | **PASS** (`requirements.lock`, `requirements-formal.lock`, `scripts/write_hashed_locks.py`) |
| G4 | Pytest | 0 failed; skips only optional hardware | 2026-09-01 | Win11 | **PASS locally** `pytest tests -q -m "not gpu"` exit 0 |
| G5 | Sidecars | Every JSON has matching `.sha256` | 2026-09-01 | Win11 | **PASS** suite Stage 4 |
| G6 | Strict formal | `CERT_STRICT=1`; cited theories zero `sorry`/`admit`/`Admitted` | 2026-09-01 | Win11 | **PASS** preflight + suite |
| G7 | Kernel evidence | `formally_verified=true` carries `.olean` / `.vo` hash | 2026-09-01 | Win11 | **PASS for T1/T3/T8** Coq `ce8e4374…` + Lean `.olean` |
| G8 | No false formal | no `formally_verified=true` without G7 | 2026-09-01 | Win11 | **PASS** T2/T5–T7 false; distance literature-only |
| G9 | Collection safety | `pytest --collect-only tests` exit 0 with hard deps | 2026-09-01 | Win11 | **PASS** |
| G10 | Hermetic CI | hashed lock + Git pin; matrix in `.github/workflows/ci.yml` | 2026-09-01 | Win11 | **Documented**; hosted runners not observed |
| G11 | Claim boundary | `docs/OUT_OF_SCOPE.md`; wording linter | 2026-09-01 | Win11 | **PASS** 0 banned hits |
| G12 | AIO export | `QECTOR-PROOF-SUITE-v1.2.1-AIO.zip` + `.sha256` | 2026-09-01 | Win11 | **PASS** `afe12be2dda0a56130eab93b3a1e93085e05a4d7f509ef18e0c057f011d4063f` (2,332,235 bytes) |

Until G1–G12 hold on **two OS images**, do not raise the public label.

**AIO verify:** `Get-FileHash QECTOR-PROOF-SUITE-v1.2.1-AIO.zip -Algorithm SHA256` must equal `afe12be2dda0a56130eab93b3a1e93085e05a4d7f509ef18e0c057f011d4063f`.

---
*todo2 P0–P3 implemented 2026-09-01 on Win11; P4 binary and P5 stretch remain optional. Hosted CI / second OS still open.*
