# Out of scope — QECTOR Proof Suite v1.2.1

This is the **single canonical** out-of-scope block (todo2 P3.2 / G11).
README, VERIFICATION.md, and the master cert `out_of_scope` field quote
this list.  None of the items below is a certified claim.

1. **No LER figure** — no logical-error-rate Monte Carlo, no Wilson
   interval as a certified theorem, no screening estimate presented as
   a converged LER.
2. **No p_th / no threshold figure** — no certified \(p_{\mathrm{th}}\)
   number, no “above/below threshold” claim, no finite-size scaling
   theorem.
3. **No latency / no wall-clock figure** — no median/p99, no speedup,
   no “universally faster”.
4. **Neural / learned weights** — GNN or learned-decoder accuracy is
   not a certified contract (research-grade tests only).
5. **Asymptotic complexity** is not a certified theorem — e.g.
   Union-Find work bounds stay a structural/tested label.
6. **SparseBlossom exact MWPM on all graphs is not claimed** until a
   T7-exact compiled hash exists (`faithful=true`, `mwpm_exact=false`).
7. **GPU/OpenCL ≡ CPU** is not a universal theorem — tested
   configurations only; skip with reason when hardware is absent.
8. **Binary refinement** of `qector-decoder-v3` to the formal model
   (P4) is not claimed — specification-certified + implementation-tested
   until a wheel/extension SHA is bound to a kernel object.
9. **Isabelle weighted dual / B1** — attic theory is cardinality-only
   and **not part of the cert**.

Public label until G7 kernel objects cover a row:

> **algebraically green · formally executable · research Props non-cited · not kernel-verified**
