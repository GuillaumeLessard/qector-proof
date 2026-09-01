import Lake
open Lake DSL

/-!
  Cited Lean library for the QECTOR proof suite.

  Mathlib is *not* a build dependency of `QectorLean.lean` (stdlib GF(2)
  core, mirroring `QectorCoq.v`).  The Mathlib revision that would be
  used for research extras (A4 field rank-nullity, ℝ LLR) is pinned
  below as documentation only:

      leanprover-community/mathlib4.git @ v4.34.0-rc2
-/

package «qector_lean» where
  -- no extra options

@[default_target]
lean_lib «QectorLean» where
  srcDir := "."
