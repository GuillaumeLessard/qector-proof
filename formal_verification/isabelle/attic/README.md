# Isabelle attic — not part of the cert

This directory holds `Qector_B1.thy` **outside** `CITED_THEORIES`.

It is **not** part of the master cert, `CERT_STRICT`, or any
`formally_verified=true` row.

## What the theory is

Standalone Isabelle/HOL (session `Qector_B1` on vanilla `HOL-Library`)
proving that every finite graph has a cardinality-optimal matching.
That is an existence consequence of finiteness of `Pow(G)`, not a
weighted blossom dual and not Edmonds' algorithm.

Weighted dual feasibility, collision time \(t^\star\), blossom
invariants, and “tight edges contain an MWPM” (manual Theorems 5–7)
are **not** proved here.  No published formalisation of the weighted
dual exists in the Graph Library (Abdulaziz & Mehlhorn, arXiv:2412.20878,
cardinality only).

## What this theory is not

- Not in `certification.strict:CITED_THEORIES`
- Not a T7-exact proof (`mwpm_exact` stays `false`)
- Not a substitute for Coq/Lean A1/A2/A6 kernel objects
- Contains **no** `sorry` / `admit`; B1 is a `definition` Prop shape

## Build (optional, not required for suite exit 0)

```text
isabelle build -D formal_verification/isabelle/attic
```

On this host the Isabelle 2025-2 tree is at
`C:\Users\Admin\Desktop\Isabelle2025-2`.  A compiled session hash is
recorded in `proof_artifacts/isabelle_blossom_mapping.json` only when
the heap actually exists; otherwise `pending_compile: true`.
