# Attributions and Licenses — QECTOR Proof Suite v1.2.1

> Per todo2 P3.3 / todo O.

## This suite (QECTOR Proof Suite v1.2.1)

- **License**: Source-available (PolyForm Noncommercial 1.0.0).  See `LICENSE.txt`.
- **Author**: Guillaume Lessard / iD01t Productions
- **ORCID**: [0009-0000-3465-3753](https://orcid.org/0009-0000-3465-3753)
- **Contact**: admin@qector.store
- **Website**: https://www.qector.store
- **DOI**: [10.5281/zenodo.21941046](https://doi.org/10.5281/zenodo.21941046)

## Implementation under test (IUT)

### `qector-decoder-v3==1.0.0`

- **PyPI**: https://pypi.org/project/qector-decoder-v3/
- **Author**: Guillaume Lessard / iD01t Productions
- **License (wheel / IUT):** PolyForm Noncommercial 1.0.0 for academic,
  personal, and non-commercial research. Commercial use of the IUT wheel
  requires a separate licence (https://qector.store/pricing). The proof
  suite itself is PolyForm Noncommercial 1.0.0 and does not re-license
  the wheel.
- **SHA-256** (recorded in `proof_artifacts/certified_master_proof.provenance.json`):
  `62c6569b656c584344168a4478e91912866a015542d06d6fb8d327deb6e377cd`

## Pure-Python runtime dependencies (PyPI)

| Package | Version | License | Notes |
|---|---|---|---|
| `numpy` | ≥1.21, <3.0 | BSD-3-Clause | Numerical core |
| `sympy` | ≥1.12, <2.0 | BSD-3-Clause | Symbolic algebra, used in `math_proofs` and `formal_verification/sympy_bundles.py` |
| `paranoid-scientist` | ≥0.2, <1.0 | BSD-3-Clause | Runtime contracts (import name: `paranoid`) |
| `stim` | ≥1.13, <2.0 | Apache-2.0 | Stim round-trip and DEM parsing |
| `pytest` | ≥7.0, <10.0 | MIT | Test framework |
| `nox` | (dev) | MIT | Test automation |
| `setuptools` | ≥68 | MIT | Build backend |

## Optional / formal-layer dependencies (PyPI)

| Package | Version | License | Notes |
|---|---|---|---|
| `z3-solver` | ≥4.12, <5.0 | MIT | Z3 SMT solver Python bindings |
| `cvc5` | ≥1.1, <2.0 | BSD-3-Clause | CVC5 SMT solver Python bindings (independent cross-check) |
| `provably` | ≥0.2, <1.0 | MIT | `@verified` decorator for Python |
| `symproof` | Git pin `2244e0d34a0b1588993abe91d5ba1aac5975ad6e` (BlockScience/sympy-proof) | MIT | Sealed sympy-proof bundles. **Not on PyPI**; Git is required until a PyPI release. See `requirements-formal.txt`. |

## Proof-assistant toolchains (NOT vendored; installed externally)

### Lean 4 + Mathlib 4

- **Toolchain**: `leanprover/lean4:v4.34.0-rc2` (`formal_verification/lean/lean-toolchain`)
- **License**: Apache-2.0
- **Mathlib pin (optional extras, not required to build QectorLean.lean)**: `leanprover-community/mathlib4.git @ v4.34.0-rc2`
- **Mathlib license**: BSD-3-Clause
- **Used in**: `formal_verification/lean/QectorLean.lean` (stdlib core)
- **Build**: `cd formal_verification/lean && lake build`

### Coq / Rocq (Coq 8.18+)

- **Toolchain**: `coqc`
- **License**: LGPL-2.1
- **Used in**: `formal_verification/coq/QectorCoq.v`
- **Build**: `coqc QectorCoq.v`

### Isabelle / Isabelle-Graph-Library

- **Toolchain**: `isabelle` (Isabelle 2024+)
- **License (Isabelle)**: BSD-3-Clause
- **Isabelle-Graph-Library**: CC BY 4.0 (Abdulaziz & Mehlhorn, JAR 2026,
  arXiv:[2412.20878](https://arxiv.org/abs/2412.20878))
- **Repository**: https://github.com/mabdula/Isabelle-Graph-Library
- **Used in**: `formal_verification/isabelle/attic/Qector_B1.thy` (**not part of cert**)
- **Session name in the Graph Library**: `Edmonds_Blossom_Algorithm`
- **Build**:
  ```
  isabelle components -u <path-to-Isabelle-Graph-Library>
  isabelle build -D <path-to-Isabelle-Graph-Library>
  isabelle build -D <directory-containing-this-theory>
  ```

## Referenced but not vendored materials

### CoqQ / Veri-QEC

- **Veri-QEC**: Verified program logic for quantum error correction on
  CoqQ (~4700 LOC).  Pin: published commit / DOI on the Veri-QEC
  project page.  **Not vendored in this suite**; the bridge
  (`formal_verification/veriqec_bridge.py`) imports the runtime
  shim, but full instantiation requires the external CoqQ + Veri-QEC
  source.  License: see Veri-QEC's published terms.
- **Veri-QEC note**: per todo K, the Veri-QEC soundness is pinned to
  its published commit / DOI, not re-proved here.  The bridge is
  optional (`pip install -e .[formal]`).

### Lean-QEC and QECLean (distance side-channel)

- **Lean-QEC**: https://github.com/yale-phys-qec/Lean-QEC  (research project)
- **QECLean**: https://github.com/oliverleach/...  (research project)
- **Use in this suite**: side-channel only, in
  `proof_artifacts/distance_certificates.json`.  Hashes are recorded
  **alongside** the cert, never inside theorem notes (per todo M and
  Reference Manual Ch. 27.2).

### AFP (Archimedean Families of Problems, used historically)

- **AFP**: https://devel.isa-afp.org/
- **Note**: this suite does NOT import any AFP entry.  In particular
  the previous fictional reference to `AFP/Edmonds_Blossom.Correctness`
  has been removed; the real session in the Graph Library is
  `Edmonds_Blossom_Algorithm`.  See `CHANGELOG.md` 2026-08-30 entry.

## Reference manual

- **QECTOR Decoder v3 Reference Manual v1.0.0** (bundled as
  `QectorDecoder_v3_Reference_Manual_v1.0.0.pdf`)
- **DOI**: [10.5281/zenodo.21941046](https://doi.org/10.5281/zenodo.21941046)
- **SHA-256** (bytes on disk, LF): `ebb77e6462b1fd8672e5f5a61cf381e184dab6073f7590b85427a1d0e3382ddc`
- **SHA-256** (CRLF alias): `962c04a27ed181863b3e323b1fe433d770cc42db0dbfbc9ff8b8ec143bc4794d`
- **License**: matches the QECTOR Proof Suite license (PolyForm
  Noncommercial 1.0.0).

## Reuse / contribution notes

- The Isabelle-Graph-Library's `Edmonds_Blossom_Algorithm` session is
  linked from `formal_verification/isabelle/Qector_B1.thy` under the
  library's CC BY 4.0 licence; attribution is recorded in the theory
  header.
- `formal_verification/lean/QectorLean.lean` imports Mathlib modules
  under their BSD-3-Clause licence; no code is copied from Mathlib.
- `formal_verification/coq/QectorCoq.v` uses only the Coq stdlib and
  Reals / Lra; no code is copied from external CoqQ / Veri-QEC.

# END ATTRIBUTIONS
