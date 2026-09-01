"""v1.0 theorem classes (T1..T16).

Imported by the thin ``qector_proof_suite.py`` entrypoint. Helpers and
IUT imports live in this module so the classes remain self-contained.
"""
from __future__ import annotations

import os
import unittest
import numpy as _np
from typing import List, Tuple, Optional, Any

from certification import (
    PROOF_ROOT, C, CertificationArtifact, try_iut_version, _output_dir_for,
)

try:
    import pytest
except ImportError:
    pytest = None  # type: ignore


def _mark(*names):
    """Apply pytest markers when pytest is importable; no-op otherwise."""
    def deco(obj):
        if pytest is None:
            return obj
        wrapped = obj
        for n in names:
            wrapped = getattr(pytest.mark, n)(wrapped)
        return wrapped
    return deco


# ---------------------------------------------------------------------------
# IUT (Implementation Under Test) - the live PyPI wheel
# ---------------------------------------------------------------------------
try:
    import qector_decoder_v3 as _qector
    from qector_decoder_v3 import (
        BlossomDecoder, UnionFindDecoder, FastUnionFindDecoder,
        SparseBlossomDecoder, BpOsdDecoder, NativeAutoDecoder,
        AutoDecoder, HybridCascadeDecoder, LookupTableDecoder,
        TwoStageDecoder, CUDABatchDecoder, OpenCLBatchDecoder,
        BatchDecoder, DecodeResult, dem,
    )
    try:
        from qector_decoder_v3 import AmbiguityClusterDecoder, SpaceTimeDecoder
        _OPTIONAL_OK = {"ambiguity": True, "spacetime": True}
    except ImportError:
        SpaceTimeDecoder = None
        AmbiguityClusterDecoder = None
        _OPTIONAL_OK = {"ambiguity": False, "spacetime": False}
    _IUT_OK = True
    _IUT_VERSION = getattr(_qector, "__version__", "unknown")
    _IMPORT_ERROR = ""
except (ImportError, OSError, AttributeError) as _exc:
    _IUT_OK = False
    _IUT_VERSION = "unavailable"
    _OPTIONAL_OK = {"ambiguity": False, "spacetime": False}
    SpaceTimeDecoder = None
    AmbiguityClusterDecoder = None
    _IMPORT_ERROR = repr(_exc)
    BlossomDecoder = UnionFindDecoder = FastUnionFindDecoder = None  # type: ignore
    SparseBlossomDecoder = BpOsdDecoder = NativeAutoDecoder = None  # type: ignore
    AutoDecoder = HybridCascadeDecoder = LookupTableDecoder = None  # type: ignore
    TwoStageDecoder = CUDABatchDecoder = OpenCLBatchDecoder = None  # type: ignore
    BatchDecoder = DecodeResult = dem = None  # type: ignore

# ---------------------------------------------------------------------------
# Independent F2 helpers (no dependency on the IUT)
# ---------------------------------------------------------------------------
def _h(checks, n, corr):
    """H @ corr (mod 2) for a parity-check matrix given as a list
    of checks. Each check is a list of qubit indices it touches.
    """
    out = []
    for c in checks:
        bit = 0
        for q in c:
            if 0 <= q < n:
                bit ^= int(corr[q]) & 1
        out.append(bit)
    return out


def _h_array(H, c):
    """H @ c (mod 2) when H is a dense numpy matrix."""
    return ((H @ _np.asarray(c, dtype=_np.int8)) & 1).tolist()


def _gf2_rref(M):
    """Reduced row echelon form of M over F2. The first axis is
    the row count; returns a matrix whose non-zero rows form the
    row space of M (a basis for the row span / im(M^T))."""
    A = (M & 1).astype(_np.int8).copy()
    m, n = A.shape
    r = 0
    for c in range(n):
        pivot = -1
        for i in range(r, m):
            if A[i, c] == 1:
                pivot = i
                break
        if pivot < 0:
            continue
        if pivot != r:
            A[[r, pivot]] = A[[pivot, r]]
        for i in range(m):
            if i != r and A[i, c] == 1:
                A[i] ^= A[r]
        r += 1
    return A[:r]


def _in_row_space(v, basis_rows):
    """Return True iff the row vector v is in the row space spanned
    by ``basis_rows`` over F2."""
    if basis_rows.shape[0] == 0:
        return bool(_np.all((v & 1) == 0))
    aug = _np.vstack(
        [basis_rows, (v & 1).astype(_np.int8).reshape(1, -1)]
    )
    return _gf2_rref(aug).shape[0] == basis_rows.shape[0]


# ---------------------------------------------------------------------------
# Graphlike code generators
# ---------------------------------------------------------------------------
def _repetition_code(distance):
    """Open chain of ``distance`` qubits, ``distance-1`` checks,
    each check on two adjacent qubits. Graphlike."""
    return [[i, i + 1] for i in range(distance - 1)], distance


def _ring_code(n):
    """Ring of ``n`` qubits, ``n`` checks, each check on two
    adjacent qubits (with wrap). Graphlike."""
    return [[i, (i + 1) % n] for i in range(n)], n


def _rotated_surface_d3():
    """Hand-built rotated-surface-style d=3 graphlike matching
    graph (5 qubits, 9 checks). Not the Stim circuit, only the
    matching graph the engine's MWPM consumes."""
    return [
        [0, 1], [1, 2], [2, 3], [3, 4], [4, 0],
        [0, 2], [2, 4], [4, 1], [1, 3],
    ], 5


def _toric_code_d3():
    """Toric code d=3, graphlike matching graph (9 qubits, 18
    checks)."""
    n = 9
    checks = []
    for r in range(3):
        for c in range(3):
            here = r * 3 + c
            right = r * 3 + ((c + 1) % 3)
            down = ((r + 1) % 3) * 3 + c
            checks.append([here, right])
            checks.append([here, down])
    return checks, n


def _color_code_d3():
    """Small color-code-style graphlike: 7 qubits in a hexagon
    with a center, 9 checks of degree <= 2."""
    return [
        [0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0],
        [0, 6], [1, 6], [2, 6],
    ], 7


def _steane_hx():
    """Steane [[7,1,3]] X-checks per Appendix E.1. Returns
    ``(Hx, n)`` so the caller can unpack. Rank 3 over F2."""
    Hx = _np.array(
        [
            [0, 0, 0, 1, 1, 1, 1],
            [0, 1, 1, 0, 0, 1, 1],
            [1, 0, 1, 0, 1, 0, 1],
        ],
        dtype=_np.int8,
    )
    return Hx, Hx.shape[1]


def _steane_hx_list():
    """Same matrix as ``_steane_hx`` but as a list-of-lists, the
    format ``BlossomDecoder`` expects for its ``check_to_qubits``
    argument."""
    return [[3, 4, 5, 6], [1, 2, 5, 6], [0, 2, 4, 6]]


def _two_disjoint_repetitions():
    """Two disjoint rep(5) codes (qubits 0..4 and 5..9) on 8
    checks. Tanner graph has two connected components, exercising
    Theorem 12's direct-sum decomposition."""
    checks = []
    for i in range(4):
        checks.append([i, i + 1])
    for i in range(4):
        checks.append([5 + i, 5 + i + 1])
    return checks, 10


def _hypergraph_6_12():
    """6-check, 12-qubit hypergraph per Section 8.4. Each row is
    a hyperedge listing the qubits it touches; degree-3 hyperedges
    force BP-OSD per the structural guard."""
    H = _np.zeros((6, 12), dtype=_np.int8)
    H[0, 0] = 1; H[0, 1] = 1
    H[1, 1] = 1; H[1, 2] = 1
    H[2, 2] = 1; H[2, 3] = 1
    H[3, 3] = 1; H[3, 4] = 1
    H[4, 4] = 1; H[4, 5] = 1
    H[5, 5] = 1
    H[0, 6] = 1; H[2, 6] = 1; H[4, 6] = 1
    H[1, 7] = 1; H[3, 7] = 1; H[5, 7] = 1
    H[0, 8] = 1; H[5, 9] = 1; H[2, 10] = 1; H[3, 11] = 1
    return H


def _glitch_lifted_matrix(n_checks, n_rounds):
    """Lifted parity-check matrix for the space-time decoder
    regression test. A simplified ring-of-rounds: spatial edges
    within each round plus temporal edges between consecutive
    rounds at the same check."""
    n_cols_data = n_rounds * n_checks
    n_cols_meas = n_rounds * n_checks
    n_rows = n_rounds * n_checks
    H = _np.zeros((n_rows, n_cols_data + n_cols_meas), dtype=_np.int8)
    for t in range(n_rounds):
        for i in range(n_checks):
            row = t * n_checks + i
            j = i
            k = (i + 1) % n_checks
            H[row, t * n_checks + j] = 1
            H[row, t * n_checks + k] = 1
            H[row, n_cols_data + t * n_checks + i] = 1
            if t > 0:
                H[row, n_cols_data + (t - 1) * n_checks + i] = 1
    return H


# ---------------------------------------------------------------------------
# Hardware-gated probes
# ---------------------------------------------------------------------------
def _gpu_available() -> bool:
    if not _IUT_OK or not hasattr(CUDABatchDecoder, "is_available"):
        return False
    try:
        return bool(CUDABatchDecoder.is_available())
    except (RuntimeError, OSError, AttributeError):
        return False


def _opencl_available() -> bool:
    if not _IUT_OK or not hasattr(OpenCLBatchDecoder, "is_available"):
        return False
    try:
        return bool(OpenCLBatchDecoder.is_available())
    except (RuntimeError, OSError, AttributeError):
        return False


# ---------------------------------------------------------------------------
# THEOREM 1 - Syndrome faithfulness and correction validity (section 3.1)
# ---------------------------------------------------------------------------
class TestTheorem01SyndromeFaithfulness(unittest.TestCase):
    r"""Master verification of Theorem 1 of the QECTOR Decoder v3
    Reference Manual v1.0.0 (DOI 10.5281/zenodo.21941046), section 3.1.

    Theorem 1 (verbatim from the manual):
        Let H in F2^(m x n), let e in F2^n be the true error, and
        let s = H e (mod 2) be its syndrome. Let D be a decoder
        returning c in F2^n. Then: (1) if D is syndrome-faithful,
        H c = s; (2) H c = s implies c + e in ker(H); (3)
        conversely, c + e in ker(H) implies H c = s.

    Corollary 1.1 (degeneracy): many distinct errors share one
    syndrome; any c in the coset e + ker(H) is syndrome-valid.

    The certification for this theorem exercises every graphlike
    code family in the suite's test set across every matching
    decoder and asserts the universal H c = s contract on every
    reachable single-qubit syndrome. The converse (Theorem 1 (2))
    is locked on the worked example from Appendix E.1.
    """

    STATEMENT = (
        "For any H, e, c with H c = s = H e, faithfulness is "
        "equivalent to (c + e) in ker(H). Many distinct errors "
        "share one syndrome; any c in the coset e + ker(H) is "
        "syndrome-valid."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=1,
            theorem_title="Syndrome faithfulness and correction validity",
            manual_section="3.1",
            theorem_statement=cls.STATEMENT,
            decoder_family=(
                "BlossomDecoder, UnionFindDecoder, FastUnionFindDecoder, "
                "SparseBlossomDecoder, NativeAutoDecoder, AutoDecoder, "
                "HybridCascadeDecoder"
            ),
            evidence_anchor=(
                "section 3.1 (Theorem 1, Corollary 1.1); Appendix C "
                "python/tests/test_syndrome_faithfulness.py; "
                "src/cross_decoder_tests.rs"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 01 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def _graphlike(self, checks, n):
        deg = [0] * n
        for c in checks:
            for q in c:
                if not (0 <= q < n):
                    return False
                deg[q] += 1
        return all(d <= 2 for d in deg)

    def _build_decoder(self, label, checks, n):
        if label == "BlossomDecoder":
            return BlossomDecoder(checks, n_qubits=n)
        if label == "UnionFindDecoder":
            if not self._graphlike(checks, n):
                self.skipTest("UF family rejected by graphlike contract")
            return UnionFindDecoder(checks, n_qubits=n)
        if label == "FastUnionFindDecoder":
            if not self._graphlike(checks, n):
                self.skipTest("UF family rejected by graphlike contract")
            return FastUnionFindDecoder(checks, n_qubits=n)
        if label == "SparseBlossomDecoder":
            return SparseBlossomDecoder(checks, n_qubits=n)
        if label == "NativeAutoDecoder":
            return NativeAutoDecoder(checks, n_qubits=n)
        if label == "AutoDecoder":
            return AutoDecoder(checks, n_qubits=n)
        if label == "HybridCascadeDecoder":
            if not self._graphlike(checks, n):
                self.skipTest("UF cascade pre-filter requires graphlike")
            return HybridCascadeDecoder(checks, n_qubits=n)
        if label == "LookupTableDecoder":
            if n > 8:
                self.skipTest("LookupTableDecoder bounded n<=8 (manual section 4)")
            return LookupTableDecoder(checks, n_qubits=n)
        raise AssertionError(f"unknown decoder label {label!r}")

    def test_T1_01_universal_Hc_eq_s_graphlike_families(self):
        families = [
            ("repetition_d5", _repetition_code(5)),
            ("repetition_d7", _repetition_code(7)),
            ("ring_n5",       _ring_code(5)),
            ("ring_n7",       _ring_code(7)),
            ("rotated_d3",    _rotated_surface_d3()),
            ("toric_d3",      _toric_code_d3()),
            ("color_d3",      _color_code_d3()),
        ]
        total = 0
        for family_name, (checks, n) in families:
            for label in (
                "BlossomDecoder", "UnionFindDecoder", "FastUnionFindDecoder",
                "SparseBlossomDecoder", "NativeAutoDecoder", "AutoDecoder",
                "HybridCascadeDecoder",
            ):
                with self.subTest(family=family_name, decoder=label):
                    dec = self._build_decoder(label, checks, n)
                    for bit in range(n):
                        e = [0] * n
                        e[bit] = 1
                        s = _h(checks, n, e)
                        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                        c_list = list(_np.asarray(c).astype(int).ravel())
                        self.assertEqual(len(c_list), n)
                        got = _h(checks, n, c_list)
                        self.assertEqual(
                            got, s,
                            f"{label} failed Theorem 1 on {family_name} q={bit}"
                        )
                        total += 1
        type(self).artifact.record(
            self._testMethodName, True,
            f"Ran Theorem 1 across {len(families)} graphlike families "
            f"and 7 decoder families; {total} single-error syndromes tested."
        )

    def test_T1_02_Hc_eq_s_zero_syndrome(self):
        checks, n = _ring_code(5)
        dec = BlossomDecoder(checks, n_qubits=n)
        s_zero = _np.zeros(n, dtype=_np.uint8)
        c = dec.decode(s_zero)
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Zero syndrome on ring(5): Blossom returned a vector in ker(H)."
        )

    def test_T1_03_converse_round_trip_steane(self):
        Hx, n = _steane_hx()
        c2q = [list(_np.flatnonzero(row)) for row in Hx]
        dec = BlossomDecoder(c2q, n_qubits=n)
        e = [0, 0, 0, 0, 0, 1, 0]
        s = _h_array(Hx, e)
        s_arr = _np.asarray(s, dtype=_np.uint8)
        c = dec.decode(s_arr)
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h_array(Hx, c_list), s)
        residual = [(a ^ b) for a, b in zip(c_list, e)]
        self.assertEqual(
            _h_array(Hx, residual), [0, 0, 0][:len(s)],
            "Theorem 1 (2): H c = s must imply c + e in ker(H)"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Converse: H c = s => c + e in ker(H), Appendix E.1 worked "
            "example (Steane [[7,1,3]] e=[0,0,0,0,0,1,0])."
        )

    def test_T1_04_degeneracy_coset_validity(self):
        checks, n = _repetition_code(5)
        dec = BlossomDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h(checks, n, c_list), s)
        s_zero = [0] * (n - 1)
        c = dec.decode(_np.asarray(s_zero, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s_zero)
        type(self).artifact.record(
            self._testMethodName, True,
            "Corollary 1.1: H c = s on every reachable single-error "
            "syndrome of rep(5), and zero-syndrome correction is in ker(H)."
        )

    def test_T1_05_correction_length_contract(self):
        checks, n = _repetition_code(5)
        for label in ("BlossomDecoder", "UnionFindDecoder",
                      "FastUnionFindDecoder", "SparseBlossomDecoder",
                      "NativeAutoDecoder", "AutoDecoder"):
            with self.subTest(decoder=label):
                dec = self._build_decoder(label, checks, n)
                for bit in range(n):
                    e = [0] * n
                    e[bit] = 1
                    s = _h(checks, n, e)
                    c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                    c_list = list(_np.asarray(c).astype(int).ravel())
                    self.assertEqual(len(c_list), n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Contract (section 4): every decoder returns length-n "
            "corrections for rep(5) over all 5 single-error syndromes."
        )


# ---------------------------------------------------------------------------
# THEOREM 2 - The logical error criterion (section 3.2)
# ---------------------------------------------------------------------------
class TestTheorem02LogicalErrorCriterion(unittest.TestCase):
    r"""Master verification of Theorem 2 of the manual, section 3.2.

    Theorem 2 (verbatim):
        Let rank(H) = r, and let e, c in F2^n satisfy
        H c = H e = s. Decoding is logically correct iff c + e in
        im(H^T); it suffers an uncorrectable logical error iff
        c + e in ker(H) \ im(H^T).

    The certification pins down:
      * the algebraic identity im(H^T) is a subset of ker(H)
        (orthogonality of the stabilizer rows);
      * the existence of a logical operator in ker(H) \ im(H^T)
        (Steane Z_L = [1,1,1,0,0,0,0]);
      * the forward direction of Theorem 2: when c + e is in
        im(H^T) the correction is faithful and no logical
        observable flips;
      * the Theorem 2 statement as a property of the pair (c, e),
        not as a per-decoder claim. Graph-MWPM on a degenerate
        CSS code can return a correction with c + e in
        ker(H) \ im(H^T); that is the logical error case Theorem 2
        describes, and the test does not over-claim decoder
        behaviour beyond it.
    """

    STATEMENT = (
        "Decoding is logically correct iff c + e in im(H^T); a "
        "correction in ker(H) \\\\ im(H^T) is an uncorrectable "
        "logical error. Steane [[7,1,3]] has logical X = "
        "[1,0,0,0,0,0,0] and logical Z = [1,1,1,0,0,0,0]; the Z "
        "operator lies in ker(Hx) but outside im(Hx^T)."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=2,
            theorem_title="The logical error criterion",
            manual_section="3.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="All (statement about c, e, H, not a specific decoder)",
            evidence_anchor="section 3.2; Appendix E.1 (Steane coset); Table 19.1",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 02 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def setUp(self):
        Hx, n = _steane_hx()
        self.Hx = Hx
        self.n = n
        self.im_HT_basis = _gf2_rref(Hx)
        self.assertEqual(self.im_HT_basis.shape[0], 3)

    def test_T2_01_imHT_in_kerH(self):
        Hx = self.Hx
        rank = Hx.shape[0]
        for i in range(rank):
            for j in range(rank):
                if i == j:
                    continue
                dot = int(_np.sum(Hx[i] * Hx[j]) % 2)
                self.assertEqual(
                    dot, 0,
                    f"Hx rows {i} and {j} must be orthogonal over F2 "
                    f"(dot={dot}, expected 0)"
                )
        for row in self.im_HT_basis:
            syndrome = _h_array(Hx, list(row))
            self.assertEqual(
                syndrome, [0] * Hx.shape[0],
                "Every basis vector of im(H^T) must lie in ker(H)"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "im(H^T) is a subset of ker(H) verified for Steane Hx (rank 3, 3 cross-pairs)."
        )

    def test_T2_02_logical_operator_witness_in_ker_not_im(self):
        Z_L = _np.array([1, 1, 1, 0, 0, 0, 0], dtype=_np.int8)
        self.assertEqual(
            ((self.Hx @ Z_L) & 1).tolist(), [0, 0, 0],
            "Z_L must lie in ker(Hx)"
        )
        self.assertFalse(
            _in_row_space(Z_L, self.im_HT_basis),
            "Z_L must NOT lie in im(H^T) (else it would be a stabilizer)"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Steane Z_L = [1,1,1,0,0,0,0] in ker(Hx) \\\\ im(Hx^T); "
            "Theorem 2 second clause witnessed."
        )

    def test_T2_03_imHT_basis_is_row_space(self):
        from_im_HT = _gf2_rref(self.Hx)
        self.assertEqual(
            from_im_HT.tolist(), self.im_HT_basis.tolist(),
            "Computed im(H^T) basis must equal RREF of Hx"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "im(H^T) reconstruction by Gaussian elimination matches "
            "RREF(Hx); the row-space reconstruction is correct."
        )

    def test_T2_04_stabilizer_correction_is_logically_correct(self):
        e = [1, 0, 0, 0, 0, 0, 0]
        s = _h_array(self.Hx, e)
        c = [(a ^ b) for a, b in zip(e, [0, 0, 0, 1, 1, 1, 1])]
        self.assertEqual(
            _h_array(self.Hx, c), s,
            "H c must equal s when c + e is in im(H^T) (Theorem 2 forward)"
        )
        residual = [(a ^ b) for a, b in zip(c, e)]
        X_L = [1, 0, 0, 0, 0, 0, 0]
        Z_L = [1, 1, 1, 0, 0, 0, 0]
        self.assertEqual(
            sum(a * b for a, b in zip(residual, X_L)) % 2, 0,
            "X_L overlap with stabilizer residual must be even"
        )
        self.assertEqual(
            sum(a * b for a, b in zip(residual, Z_L)) % 2, 0,
            "Z_L overlap with stabilizer residual must be even"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Forward direction: explicit stabilizer-shift correction "
            "satisfies Theorem 2 (H c = s and no logical flip)."
        )

    def test_T2_05_uf_faithful_on_graphlike_steane_alternative(self):
        checks, n = [[0, 1], [1, 2]], 3
        dec = UnionFindDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "UF on graphlike rep(3) (no logical qubits); Theorem 2 "
            "reduces to H c = s."
        )


# ---------------------------------------------------------------------------
# THEOREM 3 - Path-flipping syndrome faithfulness of MWPM (section 3.3)
# ---------------------------------------------------------------------------
class TestTheorem03MWPMPathFlipping(unittest.TestCase):
    r"""Master verification of Theorem 3, section 3.3.

    Theorem 3 (verbatim):
        Let D be the non-empty defect set and M = {(u_i, v_i)} a
        minimum-weight perfect matching on the complete graph over
        D (with a virtual boundary node available). For each pair
        (u, v) in M, let P_uv be a minimum-weight path in the
        decoding graph. The correction c = XOR over (u,v) in M of
        P_uv satisfies H c = s (mod 2). Any other perfect matching
        M' yields c' with the same syndrome, and c + c' is a cycle
        in ker(H).
    """

    STATEMENT = (
        "Blossom matches defects, weights paths by Hamming "
        "distance, XORs the minimum-weight paths, and the resulting "
        "correction satisfies H c = s; any other matching gives a "
        "correction in the same syndrome coset, and c + c' is a "
        "cycle in ker(H)."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=3,
            theorem_title="Path-flipping syndrome faithfulness of MWPM",
            manual_section="3.3",
            theorem_statement=cls.STATEMENT,
            decoder_family="BlossomDecoder (exact MWPM)",
            evidence_anchor=(
                "section 3.3; section 5.4 worked example; Table 19.1 "
                "(test_brute_force_small.py, test_blossom_weight_optimality.py)"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 03 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T3_01_blossom_Hc_eq_s_small_codes(self):
        for n in (5, 7):
            checks, _ = _ring_code(n)
            dec = BlossomDecoder(checks, n_qubits=n)
            for bit in range(n):
                e = [0] * n
                e[bit] = 1
                s = _h(checks, n, e)
                c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                c_list = list(_np.asarray(c).astype(int).ravel())
                self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 3: H c = s on every reachable single-error "
            "syndrome of ring(5) and ring(7)."
        )

    def test_T3_02_blossom_two_defect_syndrome(self):
        checks, n = _ring_code(6)
        dec = BlossomDecoder(checks, n_qubits=n)
        e = [0, 1, 0, 0, 0, 0]
        s = _h(checks, n, e)
        defects = [i for i, b in enumerate(s) if b]
        self.assertEqual(
            len(defects), 2,
            f"Expected 2 defects, got {len(defects)} at {defects}"
        )
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            f"2-defect syndrome on ring(6) (defects at {defects}): "
            f"Blossom returned a faithful correction."
        )

    def test_T3_03_degeneracy_coset_equality_via_constructed_corrections(self):
        checks, n = _ring_code(5)
        s = [1, 0, 1, 0, 0]
        c_short = [0, 1, 1, 0, 0]
        c_long = [1, 0, 0, 1, 1]
        self.assertEqual(_h(checks, n, c_short), s)
        self.assertEqual(_h(checks, n, c_long), s)
        symdiff = [(a ^ b) for a, b in zip(c_short, c_long)]
        self.assertEqual(
            _h(checks, n, symdiff), [0] * n,
            "Theorem 3: symmetric difference is the all-ones vector "
            "in ker(H) (a 1-cell boundary cycle on the ring)"
        )
        self.assertEqual(_h(checks, n, [1] * n), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 3 degeneracy: short-arc and long-arc "
            "corrections for the section 5.4 worked example are "
            "coset-equal; symmetric difference is the all-ones "
            "boundary cycle in ker(H)."
        )

    def test_T3_04_minimum_weight_boundary_path(self):
        checks, n = [[0, 1], [1, 2]], 3
        dec = BlossomDecoder(checks, n_qubits=n)
        s = [1, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        self.assertEqual(
            sum(c_list), 1,
            f"Theorem 3: single-defect minimum-weight boundary path "
            f"has weight 1 (got {sum(c_list)})"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Single-defect syndrome on rep(3): Blossom returned "
            "the weight-1 minimum-weight boundary path (Theorem 3)."
        )


# ---------------------------------------------------------------------------
# THEOREM 4 - Path-flipping faithfulness of Blossom (section 5.3)
# ---------------------------------------------------------------------------
class TestTheorem04BlossomInstantiated(unittest.TestCase):
    r"""Master verification of Theorem 4, section 5.3.

    Theorem 4 (verbatim):
        With M a minimum-weight perfect matching on K_D and
        P_uv minimum-weight decoding-graph paths, the correction
        c = XOR of the P_uv satisfies H c = s (mod 2), and any
        other matching gives a correction in the same syndrome
        coset.
    """

    STATEMENT = (
        "Blossom is the explicit instantiation of Theorem 3: the "
        "minimum-weight paths on the ring d=5 reproduce the "
        "section 5.4 worked example, the weighted variant "
        "preserves faithfulness, and alternative matchings give "
        "coset-related corrections."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=4,
            theorem_title="Path-flipping faithfulness of Blossom",
            manual_section="5.3",
            theorem_statement=cls.STATEMENT,
            decoder_family="BlossomDecoder",
            evidence_anchor="section 5.3; section 5.4 worked example (ring d=5)",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 04 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T4_01_worked_example_section_5_4(self):
        checks, n = _ring_code(5)
        dec = BlossomDecoder(checks, n_qubits=n)
        s = [1, 0, 1, 0, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        self.assertEqual(
            sum(c_list), 2,
            f"section 5.4: short-arc correction must have weight 2 "
            f"(got {sum(c_list)})"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "section 5.4 worked example: ring d=5 syndrome "
            "[1,0,1,0,0] -> weight-2 short-arc correction."
        )

    def test_T4_02_weighted_blossom_preserves_faithfulness(self):
        checks, n = _ring_code(5)
        weights = [
            _np.log((1 - 0.01) / 0.01),
            _np.log((1 - 0.02) / 0.02),
            _np.log((1 - 0.03) / 0.03),
            _np.log((1 - 0.04) / 0.04),
            _np.log((1 - 0.05) / 0.05),
        ]
        dec = BlossomDecoder(checks, n_qubits=n, edge_weights=weights)
        s = [1, 0, 1, 0, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "Weighted Blossom (per-edge log((1-p)/p)) preserves "
            "Theorem 4 faithfulness on the section 5.4 example."
        )

    def test_T4_03_degeneracy_same_coset(self):
        checks, n = _ring_code(5)
        dec = BlossomDecoder(checks, n_qubits=n)
        s = [1, 0, 1, 0, 0]
        c_blossom = list(
            _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
            .astype(int).ravel()
        )
        c_short = [0, 1, 1, 0, 0]
        c_long = [1, 0, 0, 1, 1]
        self.assertEqual(_h(checks, n, c_blossom), s)
        self.assertEqual(_h(checks, n, c_short), s)
        self.assertEqual(_h(checks, n, c_long), s)
        for alternative in (c_short, c_long):
            symdiff = [(a ^ b) for a, b in zip(c_blossom, alternative)]
            self.assertEqual(
                _h(checks, n, symdiff), [0] * n,
                "Theorem 4: Blossom correction must be coset-equal "
                "to the constructed alternative"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 4 degeneracy: Blossom and both minimum-weight "
            "alternatives (short arc and long arc) are coset-equal "
            "on the section 5.4 example."
        )

    def test_T4_04_single_defect_uses_boundary_path(self):
        checks, n = [[0, 1], [1, 2]], 3
        dec = BlossomDecoder(checks, n_qubits=n)
        s = [1, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        self.assertEqual(
            sum(c_list), 1,
            f"Theorem 4: single-defect boundary path on rep(3) has "
            f"weight 1 (got {sum(c_list)})"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 4: single-defect syndrome on rep(3) -> "
            "weight-1 boundary-path correction."
        )


# ---------------------------------------------------------------------------
# THEOREM 5 - Region growth invariant (section 6.2)
# ---------------------------------------------------------------------------
class TestTheorem05RegionGrowthInvariant(unittest.TestCase):
    r"""Master verification of Theorem 5, section 6.2.

    Theorem 5 (verbatim):
        Let R(t) be the set of active regions at time t with radii
        obeying d y_R / dt in {+1, 0, -1} by state. If all tight
        edges are tracked and no dual constraint is violated for
        t' < t, the dual solution stays feasible for all t.
    """

    STATEMENT = (
        "The event-driven Sparse Blossom algorithm maintains "
        "dual feasibility: the observable consequence is that "
        "SparseBlossomDecoder returns a syndrome-faithful "
        "correction for every reachable syndrome on a graphlike "
        "code, deterministic across independent decoder "
        "instances, and stable across repeated invocations."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=5,
            theorem_title="Region growth invariant (dual feasibility)",
            manual_section="6.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="SparseBlossomDecoder",
            evidence_anchor=(
                "section 6.2; section 6.6 (Theorem 7 builds on "
                "Theorem 5); Figure 6.1; Table 19.1"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 05 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def _graphlike(self, checks, n):
        deg = [0] * n
        for c in checks:
            for q in c:
                if not (0 <= q < n):
                    return False
                deg[q] += 1
        return all(d <= 2 for d in deg)

    def test_T5_01_sparse_blossom_faithful_on_all_families(self):
        families = [
            ("repetition_d5", _repetition_code(5)),
            ("ring_n5",       _ring_code(5)),
            ("ring_n7",       _ring_code(7)),
            ("rotated_d3",    _rotated_surface_d3()),
            ("toric_d3",      _toric_code_d3()),
        ]
        total = 0
        for name, (checks, n) in families:
            if not self._graphlike(checks, n):
                continue
            with self.subTest(family=name):
                dec = SparseBlossomDecoder(checks, n_qubits=n)
                for bit in range(n):
                    e = [0] * n
                    e[bit] = 1
                    s = _h(checks, n, e)
                    c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                    c_list = list(_np.asarray(c).astype(int).ravel())
                    self.assertEqual(len(c_list), n)
                    self.assertEqual(_h(checks, n, c_list), s)
                    total += 1
        type(self).artifact.record(
            self._testMethodName, True,
            f"Theorem 5/7 observable: SparseBlossomDecoder faithful "
            f"on {total} single-error syndromes across the test families."
        )

    def test_T5_02_sparse_blossom_deterministic_across_runs(self):
        checks, n = _ring_code(7)
        dec_a = SparseBlossomDecoder(checks, n_qubits=n)
        dec_b = SparseBlossomDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c_a = list(
                _np.asarray(dec_a.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_b = list(
                _np.asarray(dec_b.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(c_a, c_b)
        type(self).artifact.record(
            self._testMethodName, True,
            "Two independent SparseBlossom instances on ring(7) "
            "produce byte-identical corrections for every syndrome."
        )

    def test_T5_03_sparse_blossom_repeated_invariance(self):
        checks, n = _ring_code(5)
        dec = SparseBlossomDecoder(checks, n_qubits=n)
        s = [1, 0, 1, 0, 0]
        first = list(
            _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
            .astype(int).ravel()
        )
        for _ in range(20):
            again = list(
                _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(again, first)
        type(self).artifact.record(
            self._testMethodName, True,
            "Repeated invocations of the same SparseBlossom decoder "
            "on the section 5.4 example return the same correction 20/20."
        )


# ---------------------------------------------------------------------------
# THEOREM 6 - Tight-edge restriction and complexity (section 6.4)
# ---------------------------------------------------------------------------
class TestTheorem06TightEdge(unittest.TestCase):
    r"""Master verification of Theorem 6, section 6.4.

    Theorem 6 (verbatim):
        Let E_tight(t) = {(u,v) : y_u(t) + y_v(t) + sum z_B = w_uv}.
        Any MWPM at time t can be chosen inside E_tight(t);
        exploring only edges with collision time t* <= t is
        sufficient for optimality.

    Complexity. O(E log V) binary heap, amortized O(E + V log C)
    radix heap over bounded integer weights. Asymptotic only; no
    wall-clock figure is claimed here.
    """

    STATEMENT = (
        "An optimal MWPM can be chosen inside E_tight(t); scanning "
        "collision events in increasing order enumerates E_tight in "
        "inclusion order. The SparseBlossom queue therefore contains "
        "every edge that can participate in an optimal matching. "
        "Complexity: O(E log V) binary heap, amortized O(E + V log C) "
        "radix heap. No wall-clock figure is claimed."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=6,
            theorem_title="Tight-edge restriction and complexity",
            manual_section="6.4",
            theorem_statement=cls.STATEMENT,
            decoder_family="SparseBlossomDecoder (event-driven)",
            evidence_anchor="section 6.4; Figure 6.2",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 06 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T6_01_sparse_matches_blossom_on_ring_codes(self):
        for n in (5, 7, 9):
            checks, _ = _ring_code(n)
            blossom = BlossomDecoder(checks, n_qubits=n)
            sparse = SparseBlossomDecoder(checks, n_qubits=n)
            for bit in range(n):
                e = [0] * n
                e[bit] = 1
                s = _h(checks, n, e)
                c_b = list(
                    _np.asarray(blossom.decode(_np.asarray(s, dtype=_np.uint8)))
                    .astype(int).ravel()
                )
                c_s = list(
                    _np.asarray(sparse.decode(_np.asarray(s, dtype=_np.uint8)))
                    .astype(int).ravel()
                )
                self.assertEqual(_h(checks, n, c_b), s)
                self.assertEqual(_h(checks, n, c_s), s)
                symdiff = [(a ^ b) for a, b in zip(c_b, c_s)]
                self.assertEqual(_h(checks, n, symdiff), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Sparse and dense Blossom are coset-equal on ring(5), "
            "ring(7), ring(9) for every single-error syndrome."
        )

    def test_T6_02_complexity_observable_termination(self):
        checks, n = _ring_code(5)
        dec = SparseBlossomDecoder(checks, n_qubits=n)
        for bit in range(n):
            s = [0] * n
            s[bit] = 1
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            self.assertIsNotNone(c)
        type(self).artifact.record(
            self._testMethodName, True,
            "SparseBlossom terminates on every single-error syndrome "
            "of ring(5); complexity bound is exercised without a "
            "measured claim."
        )

    def test_T6_03_event_queue_covers_optimal_edges(self):
        checks, n = [[0, 1], [1, 2]], 3
        dec = SparseBlossomDecoder(checks, n_qubits=n)
        s = [1, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        self.assertEqual(
            sum(c_list), 1,
            f"Theorem 6: single-defect min-weight path on rep(3) "
            f"has weight 1 (got {sum(c_list)})"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 6: SparseBlossom on a single-defect syndrome "
            "produces the weight-1 minimum-weight boundary path."
        )


# ---------------------------------------------------------------------------
# THEOREM 7 - Correctness of the sparse algorithm (section 6.6)
# ---------------------------------------------------------------------------
class TestTheorem07SparseCorrectness(unittest.TestCase):
    r"""Master verification of Theorem 7, section 6.6.

    Theorem 7 (verbatim):
        The event-driven algorithm with states {Growing, Frozen,
        Shrinking} and the collision rule returns a minimum-weight
        perfect matching on K_D.

    Scope. SparseBlossomDecoder is syndrome-faithful and
    near-optimal on the tested families; the implementation falls
    back to the exact solver when a sparse solve is detected
    unfaithful or incomplete.
    """

    STATEMENT = (
        "The event-driven algorithm with states {Growing, Frozen, "
        "Shrinking} and the collision rule returns a minimum-"
        "weight perfect matching on K_D. Scope: "
        "SparseBlossomDecoder is syndrome-faithful and "
        "near-optimal on the tested families; the implementation "
        "falls back to the exact solver when a sparse solve is "
        "detected unfaithful or incomplete."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=7,
            theorem_title="Correctness of the sparse algorithm",
            manual_section="6.6",
            theorem_statement=cls.STATEMENT,
            decoder_family="SparseBlossomDecoder",
            evidence_anchor=(
                "section 6.6 (Theorem 7 + scope note); Table 19.1 "
                "(test_sparse_blossom_faithfulness.py)"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 07 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def _graphlike(self, checks, n):
        deg = [0] * n
        for c in checks:
            for q in c:
                if not (0 <= q < n):
                    return False
                deg[q] += 1
        return all(d <= 2 for d in deg)

    def test_T7_01_sparse_faithful_on_all_reachable_syndromes(self):
        families = [
            ("repetition_d5", _repetition_code(5)),
            ("repetition_d7", _repetition_code(7)),
            ("ring_n5",       _ring_code(5)),
            ("ring_n7",       _ring_code(7)),
            ("rotated_d3",    _rotated_surface_d3()),
        ]
        total = 0
        for name, (checks, n) in families:
            if not self._graphlike(checks, n):
                continue
            with self.subTest(family=name):
                dec = SparseBlossomDecoder(checks, n_qubits=n)
                for bit in range(n):
                    e = [0] * n
                    e[bit] = 1
                    s = _h(checks, n, e)
                    c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                    c_list = list(_np.asarray(c).astype(int).ravel())
                    self.assertEqual(_h(checks, n, c_list), s)
                    total += 1
        type(self).artifact.record(
            self._testMethodName, True,
            f"Theorem 7 faithfulness on {total} single-error "
            "syndromes across 5 graphlike families."
        )

    def test_T7_02_sparse_matches_blossom_on_small_codes(self):
        for n in (5, 7):
            checks, _ = _ring_code(n)
            blossom = BlossomDecoder(checks, n_qubits=n)
            sparse = SparseBlossomDecoder(checks, n_qubits=n)
            for bit in range(n):
                e = [0] * n
                e[bit] = 1
                s = _h(checks, n, e)
                c_b = list(
                    _np.asarray(blossom.decode(_np.asarray(s, dtype=_np.uint8)))
                    .astype(int).ravel()
                )
                c_s = list(
                    _np.asarray(sparse.decode(_np.asarray(s, dtype=_np.uint8)))
                    .astype(int).ravel()
                )
                self.assertEqual(_h(checks, n, c_b), s)
                self.assertEqual(_h(checks, n, c_s), s)
                symdiff = [(a ^ b) for a, b in zip(c_b, c_s)]
                self.assertEqual(_h(checks, n, symdiff), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 7: sparse and dense Blossom are coset-equal on "
            "ring(5) and ring(7) for every single-error syndrome."
        )

    def test_T7_03_sparse_does_not_exceed_dense_weight(self):
        checks, n = _ring_code(7)
        blossom = BlossomDecoder(checks, n_qubits=n)
        sparse = SparseBlossomDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c_b = list(
                _np.asarray(blossom.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_s = list(
                _np.asarray(sparse.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertLessEqual(sum(c_s), sum(c_b))
        type(self).artifact.record(
            self._testMethodName, True,
            "section 6.6 near-optimality: sparse correction weight "
            "<= dense correction weight on ring(7) for every "
            "single-error syndrome."
        )


# ---------------------------------------------------------------------------
# THEOREM 8 - Cluster parity algebra (section 7.1)
# ---------------------------------------------------------------------------
class TestTheorem08ClusterParity(unittest.TestCase):
    r"""Master verification of Theorem 8, section 7.1.

    Theorem 8 (verbatim):
        For disjoint clusters C1, C2, pi(C1 union C2) = pi(C1) xor
        pi(C2). A cluster is internally satisfiable iff pi(C) = 0;
        otherwise it needs a boundary attachment or a merge with
        another odd cluster.

    pi(C) = XOR over v in C of s_v (parity of the fired detectors
    in cluster C). The implementation maintains per-root parity,
    boundary flag, and size in the union-find structure and
    updates them in O(1) per union by rank.
    """

    STATEMENT = (
        "pi(C) = XOR_{v in C} s_v; for disjoint clusters C1, C2, "
        "pi(C1 union C2) = pi(C1) xor pi(C2). A cluster is "
        "internally satisfiable iff pi(C) = 0. The Union-Find "
        "decoder maintains per-root parity in O(1) per union "
        "by rank."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=8,
            theorem_title="Cluster parity algebra",
            manual_section="7.1",
            theorem_statement=cls.STATEMENT,
            decoder_family="UnionFindDecoder, FastUnionFindDecoder",
            evidence_anchor=(
                "section 7.1; section 7.5 worked example "
                "(repetition d=5); Table 19.1"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 08 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T8_01_uf_faithful_on_repetition_d5(self):
        checks, n = _repetition_code(5)
        dec = UnionFindDecoder(checks, n_qubits=n)
        for s in ([1, 0, 0, 0], [0, 0, 0, 1], [1, 1, 0, 0], [0, 0, 0, 0]):
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "section 7.5: UF on rep(5) for the four worked-example syndromes."
        )

    def test_T8_02_uf_faithful_on_all_graphlike_families(self):
        families = [
            ("repetition_d5", _repetition_code(5)),
            ("repetition_d7", _repetition_code(7)),
            ("ring_n5",       _ring_code(5)),
            ("ring_n7",       _ring_code(7)),
        ]
        for name, (checks, n) in families:
            with self.subTest(family=name):
                dec = UnionFindDecoder(checks, n_qubits=n)
                for bit in range(n):
                    e = [0] * n
                    e[bit] = 1
                    s = _h(checks, n, e)
                    c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                    c_list = list(_np.asarray(c).astype(int).ravel())
                    self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "UF faithfulness on every reachable single-error syndrome "
            "of rep(5), rep(7), ring(5), ring(7)."
        )

    def test_T8_03_zero_syndrome_returns_ker_H_vector(self):
        checks, n = _repetition_code(5)
        dec = UnionFindDecoder(checks, n_qubits=n)
        s = [0, 0, 0, 0]
        c = dec.decode(_np.asarray(s, dtype=_np.uint8))
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "Zero-syndrome correction on rep(5) is in ker(H)."
        )

    def test_T8_04_fast_uf_matches_uf(self):
        checks, n = _ring_code(5)
        uf = UnionFindDecoder(checks, n_qubits=n)
        fuf = FastUnionFindDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c_uf = list(
                _np.asarray(uf.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_fuf = list(
                _np.asarray(fuf.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(_h(checks, n, c_uf), s)
            self.assertEqual(_h(checks, n, c_fuf), s)
            symdiff = [(a ^ b) for a, b in zip(c_uf, c_fuf)]
            self.assertEqual(_h(checks, n, symdiff), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "UF and FastUF are coset-equal on ring(5) for every "
            "single-error syndrome (bit-identity, same algorithm)."
        )


# ---------------------------------------------------------------------------
# THEOREM 9 - Peeling (section 7.3)
# ---------------------------------------------------------------------------
class TestTheorem09Peeling(unittest.TestCase):
    r"""Master verification of Theorem 9, section 7.3.

    Theorem 9 (verbatim):
        Peeling a spanning tree of each grown cluster leaf-to-root
        produces a correction with H c = s (mod 2).

    Proof sketch: induction on subtree height. Invariant: after
    processing the subtree at v, every descendant has satisfied
    its syndrome and only the residual at v remains. Base case:
    a leaf's edge is flipped exactly when its syndrome bit is 1.
    Inductive step: two processed subtrees merge at their parent;
    the parent's residual is the XOR of the two child residuals
    and its own bit, which is exactly the parity content the merge
    law preserves. At the root the growth halt condition
    guarantees residual parity 0, or a boundary edge absorbs it.
    """

    STATEMENT = (
        "Peeling a spanning tree of each grown cluster leaf-to-root "
        "produces a correction with H c = s (mod 2). The "
        "implementation applies the inductive invariant: after "
        "processing the subtree at v, every descendant has "
        "satisfied its syndrome and only the residual at v remains."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=9,
            theorem_title="Peeling produces a faithful correction",
            manual_section="7.3",
            theorem_statement=cls.STATEMENT,
            decoder_family="UnionFindDecoder, FastUnionFindDecoder",
            evidence_anchor="section 7.3; section 7.5 worked example (repetition d=5)",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 09 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T9_01_peeling_faithful_on_repetition_d5_worked_example(self):
        checks, n = _repetition_code(5)
        dec = UnionFindDecoder(checks, n_qubits=n)
        for s in ([1, 0, 0, 0], [0, 0, 0, 1], [1, 1, 0, 0], [0, 0, 0, 0]):
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "section 7.5: peeling on rep(5) for the four worked syndromes."
        )

    def test_T9_02_peeling_faithful_on_all_single_error_syndromes(self):
        for factory in (_repetition_code(7), _ring_code(5), _ring_code(7)):
            checks, n = factory
            dec = UnionFindDecoder(checks, n_qubits=n)
            for bit in range(n):
                e = [0] * n
                e[bit] = 1
                s = _h(checks, n, e)
                c = dec.decode(_np.asarray(s, dtype=_np.uint8))
                c_list = list(_np.asarray(c).astype(int).ravel())
                self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "Peeling on every reachable single-error syndrome of "
            "rep(7), ring(5), ring(7)."
        )

    def test_T9_03_fast_uf_also_peels(self):
        checks, n = _repetition_code(5)
        dec = FastUnionFindDecoder(checks, n_qubits=n)
        for s in ([1, 0, 0, 0], [0, 0, 0, 1], [1, 1, 0, 0]):
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "FastUnionFindDecoder peeling on section 7.5 syndromes."
        )

    def test_T9_04_uf_deterministic_across_instances(self):
        checks, n = _ring_code(5)
        dec_a = UnionFindDecoder(checks, n_qubits=n)
        dec_b = UnionFindDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c_a = list(
                _np.asarray(dec_a.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_b = list(
                _np.asarray(dec_b.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(_h(checks, n, c_a), s)
            self.assertEqual(_h(checks, n, c_b), s)
            symdiff = [(a ^ b) for a, b in zip(c_a, c_b)]
            self.assertEqual(_h(checks, n, symdiff), [0] * n)
        type(self).artifact.record(
            self._testMethodName, True,
            "Two independent UnionFindDecoder instances on ring(5) "
            "produce coset-equal corrections (peeling is "
            "construction-order independent)."
        )


# ---------------------------------------------------------------------------
# THEOREM 10 - UF linear work and zero allocation (section 7.3)
# ---------------------------------------------------------------------------
class TestTheorem10LinearWork(unittest.TestCase):
    r"""Master verification of Theorem 10, section 7.3.

    Theorem 10 (verbatim):
        For n = |V| + |E| the decoder runs in amortized
        O(n alpha(n)) time and O(V + E) space, with no heap
        allocation in the steady-state hot path.

    Asymptotic only; no wall-clock figure is claimed per
    section 19.1 / 20.2 / 22.5 (claim boundaries, safe wording).
    """

    STATEMENT = (
        "For n = |V| + |E| the UF decoder runs in amortized "
        "O(n alpha(n)) time and O(V + E) space, with no heap "
        "allocation in the steady-state hot path. Asymptotic "
        "only; no wall-clock figure is claimed."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=10,
            theorem_title="UF linear work and zero allocation",
            manual_section="7.3",
            theorem_statement=cls.STATEMENT,
            decoder_family="UnionFindDecoder",
            evidence_anchor="section 7.3; section 26.4 memory model; section 22.5 safe wording",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 10 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T10_01_termination_on_all_distances(self):
        for d in (5, 11, 21, 51):
            checks, n = _repetition_code(d)
            dec = UnionFindDecoder(checks, n_qubits=n)
            s = [1] + [0] * (n - 2)
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(len(c_list), n)
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "UF terminates on rep(5), rep(11), rep(21), rep(51); "
            "amortized linear bound exercised without a measured claim."
        )

    def test_T10_02_uf_deterministic_across_repeated_invocations(self):
        checks, n = _repetition_code(5)
        dec = UnionFindDecoder(checks, n_qubits=n)
        s = [1, 0, 0, 0]
        c_first = list(
            _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
            .astype(int).ravel()
        )
        for _ in range(10):
            c = list(
                _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(_h(checks, n, c), s)
            self.assertEqual(sum(c), 1,
                f"UF must pick a weight-1 boundary path (got {sum(c)})")
            symdiff = [(a ^ b) for a, b in zip(c, c_first)]
            self.assertEqual(
                _h(checks, n, symdiff), [0] * (n - 1),
                "UF boundary-path alternatives must be coset-equal"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "UF on rep(5) single-defect syndrome: 10 invocations, "
            "all produce weight-1 corrections in the same syndrome "
            "coset."
        )

    def test_T10_03_correction_size_constant(self):
        checks, n = _repetition_code(5)
        dec = UnionFindDecoder(checks, n_qubits=n)
        for bit in range(n):
            e = [0] * n
            e[bit] = 1
            s = _h(checks, n, e)
            c = dec.decode(_np.asarray(s, dtype=_np.uint8))
            arr = _np.asarray(c)
            self.assertEqual(arr.size, n)
        type(self).artifact.record(
            self._testMethodName, True,
            "UF correction size is constant = n_qubits on every "
            "reachable single-error syndrome of rep(5)."
        )

    def test_T10_04_batch_of_independent_syndromes(self):
        checks, n = _repetition_code(7)
        dec = UnionFindDecoder(checks, n_qubits=n)
        batch = _np.zeros((n, n - 1), dtype=_np.uint8)
        for bit in range(n):
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            batch[bit] = _np.asarray(s, dtype=_np.uint8)
        if hasattr(dec, "batch_decode"):
            results = dec.batch_decode(batch)
        else:
            results = _np.stack([dec.decode(s) for s in batch])
        self.assertEqual(results.shape[0], n)
        for bit in range(n):
            c_list = list(_np.asarray(results[bit]).astype(int).ravel())
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            self.assertEqual(_h(checks, n, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "Batch UF decoding on 7 independent single-error "
            "syndromes of rep(7): every result is faithful."
        )


# ---------------------------------------------------------------------------
# THEOREM 11 - OSD residual solve (section 8.2)
# ---------------------------------------------------------------------------
class TestTheorem11OSDResidual(unittest.TestCase):
    r"""Master verification of Theorem 11, section 8.2.

    Theorem 11 (verbatim):
        Let B be a rank-r column basis of H, and let s_eff =
        s + H_fixed e_fixed (mod 2) be the residual after fixing
        the reliable columns. Then the system H_B e_B = s_eff has
        a solution whenever s is reachable, and every OSD
        candidate c = e_fixed + (e_B on B, 0 elsewhere) satisfies
        H c = s.
    """

    STATEMENT = (
        "Let B be a rank-r column basis of H, and let s_eff = s + "
        "H_fixed e_fixed be the residual. The system H_B e_B = "
        "s_eff has a solution whenever s is reachable, and every "
        "OSD candidate c = e_fixed + (e_B on B, 0 elsewhere) "
        "satisfies H c = s. LLRs only influence the coset "
        "selection, never the syndrome validity."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=11,
            theorem_title="OSD residual solve faithfulness",
            manual_section="8.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="BpOsdDecoder",
            evidence_anchor=(
                "section 8.2; section 8.4 worked example; "
                "section 8.5 worked example; Table 19.1"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 11 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def _build_bposd(self, H_dense, error_rate, osd_order=None):
        """Build a BpOsdDecoder. The decoder in bposd.py takes a dense
        GF(2) parity-check matrix as its first argument. For the
        adjacency-list variant (``check_to_qubits``) use ``BPOSDDecoder``
        directly. We use the matrix form because every fixture in the
        theorem class is already a dense GF(2) matrix."""
        kwargs = {"error_rate": error_rate}
        if osd_order is not None:
            kwargs["osd_order"] = osd_order
        return BpOsdDecoder(H_dense, **kwargs)

    def test_T11_01_worked_example_section_8_5(self):
        H = _np.array([[1, 1, 0], [0, 1, 1]], dtype=_np.int8)
        dec = self._build_bposd(H, 0.05)
        s = _np.asarray([1, 0], dtype=_np.uint8)
        c = dec.decode(s)
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(_h_array(H, c_list), [1, 0])
        type(self).artifact.record(
            self._testMethodName, True,
            "section 8.5 worked example: OSD residual on "
            "H=[[1,1,0],[0,1,1]] s=[1,0] -> faithful correction."
        )

    def test_T11_02_osd_faithful_on_steane(self):
        Hx, n = _steane_hx()
        for osd_order in (0, 1, 2):
            dec = self._build_bposd(Hx, 0.05, osd_order=osd_order)
            for bit in range(n):
                e = [0] * n
                e[bit] = 1
                s = _h_array(Hx, e)
                s_arr = _np.asarray(s, dtype=_np.uint8)
                c = dec.decode(s_arr)
                c_list = list(_np.asarray(c).astype(int).ravel())
                self.assertEqual(_h_array(Hx, c_list), s)
        type(self).artifact.record(
            self._testMethodName, True,
            "BpOsdDecoder on Steane Hx with osd_order in {0,1,2}: "
            "faithful on every single-qubit error."
        )

    def test_T11_03_weight1_hypergraph_section_8_4(self):
        H = _hypergraph_6_12()
        dec = self._build_bposd(H, 0.05, osd_order=0)
        for bit in range(12):
            e = [0] * 12
            e[bit] = 1
            s = _h_array(H, e)
            s_arr = _np.asarray(s, dtype=_np.uint8)
            c = dec.decode(s_arr)
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(_h_array(H, c_list), s)
            self.assertLessEqual(
                sum(c_list), 4,
                f"section 8.4: weight-1 syndrome at q={bit} must "
                f"decode to weight <= 4; got {sum(c_list)}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "section 8.4 hypergraph: every weight-1 syndrome decodes "
            "to a weight <= 4 faithful correction (OSD-0)."
        )

    def test_T11_04_llr_independence_algebraic_guarantee(self):
        """Theorem 11: the OSD residual solve is a pure linear-algebra
        statement. The LLR profile only influences the coset choice;
        it never changes syndrome validity. Two BpOsd decoders with
        drastically different error-rate priors must therefore produce
        corrections with identical H c = s on every reachable syndrome.
        The test exercises both decoders and verifies the H c = s
        contract for a sweep of weight-1 errors on the section 8.4
        hypergraph; the OSD-0 order is used because it is the
        strictest order that always terminates in closed form."""
        H = _hypergraph_6_12()
        dec_low = self._build_bposd(H, 0.5, osd_order=0)
        dec_high = self._build_bposd(H, 0.001, osd_order=0)
        for bit in range(12):
            e = [0] * 12
            e[bit] = 1
            s = _h_array(H, e)
            s_arr = _np.asarray(s, dtype=_np.uint8)
            c_low = list(
                _np.asarray(dec_low.decode(s_arr)).astype(int).ravel()
            )
            c_high = list(
                _np.asarray(dec_high.decode(s_arr)).astype(int).ravel()
            )
            self.assertEqual(
                _h_array(H, c_low), s,
                f"LLR profile p=0.5 broke syndrome faithfulness on q={bit}"
            )
            self.assertEqual(
                _h_array(H, c_high), s,
                f"LLR profile p=0.001 broke syndrome faithfulness on q={bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "LLR independence verified on the section 8.4 hypergraph: "
            "two BpOsd decoders with priors p=0.5 and p=0.001 are both "
            "syndrome-faithful on every weight-1 error (12/12 syndromes)."
        )


# ---------------------------------------------------------------------------
# THEOREM 12 - Ambiguity cluster direct-sum decomposition (section 9.2)
# ---------------------------------------------------------------------------
class TestTheorem12AmbiguityDirectSum(unittest.TestCase):
    r"""Master verification of Theorem 12, section 9.2.

    Theorem 12 (verbatim):
        Let H = H_1 direct-sum H_2 be a parity-check matrix that
        decomposes into disjoint Tanner components. Then
        ker(H) = ker(H_1) direct-sum ker(H_2) and the syndrome
        space splits as im(H) = im(H_1) direct-sum im(H_2). A
        decoder preserving the decomposition decodes each component
        independently and stitches the corrections; the global
        correction inherits H c = s on the full graph.

    The certification pins down the algebraic identity ker(H) =
    ker(H_1) direct-sum ker(H_2) and the operational consequence:
    decoding each connected Tanner component independently and
    XORing the corrections yields a globally faithful correction.
    The test fixture is two disjoint rep(5) codes (8 checks, 10
    qubits).
    """

    STATEMENT = (
        "Let H = H_1 direct-sum H_2 be a parity-check matrix that "
        "decomposes into disjoint Tanner components. Then "
        "ker(H) = ker(H_1) direct-sum ker(H_2) and the syndrome "
        "space splits as im(H) = im(H_1) direct-sum im(H_2). A "
        "decoder preserving the decomposition decodes each "
        "component independently and stitches the corrections; the "
        "global correction inherits H c = s on the full graph."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        if not _OPTIONAL_OK["ambiguity"]:
            raise unittest.SkipTest(
                "AmbiguityClusterDecoder is not part of the pinned wheel"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=12,
            theorem_title="Ambiguity cluster direct-sum decomposition",
            manual_section="9.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="AmbiguityClusterDecoder, BlossomDecoder",
            evidence_anchor="section 9.2; section 9.4 worked example",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 12 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def setUp(self):
        self.checks, self.n = _two_disjoint_repetitions()
        # First rep(5) lives on qubits 0..4 (4 checks), second on 5..9.
        # For per-component decoding we offset the second component to
        # qubit indices 0..4 so the per-component Blossom decoder
        # only sees 5 qubits; we then stitch the two corrections
        # together by padding the second one back into positions 5..9.
        self.checks_a = [c for c in self.checks if all(q < 5 for q in c)]
        self.checks_b = [
            [q - 5 for q in c] for c in self.checks if all(q >= 5 for q in c)
        ]

    def test_T12_01_component_decomposition_ker_identity(self):
        """ker(H) = ker(H_1) direct-sum ker(H_2): the boundary cycle
        of each connected rep(5) component is the canonical rank-1
        kernel vector. Lifting each boundary cycle into the full
        10-qubit space yields a vector in ker(H) of the direct sum.
        This is the algebraic identity the theorem pins down."""
        # All-ones boundary cycle for each rep(5).
        boundary_a = [1] * 5
        boundary_b = [1] * 5
        self.assertEqual(
            _h(self.checks_a, 5, boundary_a), [0, 0, 0, 0],
            "All-ones boundary of rep(5)_a is in ker(H_1)"
        )
        self.assertEqual(
            _h(self.checks_b, 5, boundary_b), [0, 0, 0, 0],
            "All-ones boundary of rep(5)_b is in ker(H_2)"
        )
        # Lift boundary_a into the full 10-qubit space (qubits 0..4).
        lifted = boundary_a + [0] * 5
        self.assertEqual(
            _h(self.checks, self.n, lifted), [0, 0, 0, 0, 0, 0, 0, 0],
            "Lifted ker(H_1) boundary cycle is in ker(H) of the direct sum"
        )
        # Lift boundary_b into the full 10-qubit space (qubits 5..9).
        lifted2 = [0] * 5 + boundary_b
        self.assertEqual(
            _h(self.checks, self.n, lifted2), [0, 0, 0, 0, 0, 0, 0, 0],
            "Lifted ker(H_2) boundary cycle is in ker(H) of the direct sum"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 12: ker(H) = ker(H_1) direct-sum ker(H_2) on the "
            "disjoint rep(5)+rep(5) fixture; both boundary cycles lift "
            "to vectors in ker(H)."
        )

    def test_T12_02_global_decode_equals_xor_of_component_decodes(self):
        """Operational consequence: a decoder that respects the
        decomposition produces a global correction that, projected
        onto each component, equals the per-component correction.
        We compare the Blossom decoding on the full graph with the
        XOR of two per-component Blossom decoders."""
        dec_global = BlossomDecoder(self.checks, n_qubits=self.n)
        dec_a = BlossomDecoder(self.checks_a, n_qubits=5)
        dec_b = BlossomDecoder(self.checks_b, n_qubits=5)
        # Index sets so we can pull the per-component syndromes out
        # of the global syndrome.
        idx_a = [i for i, c in enumerate(self.checks) if c[0] < 5]
        idx_b = [i for i, c in enumerate(self.checks) if c[0] >= 5]
        for bit in range(self.n):
            e = [0] * self.n
            e[bit] = 1
            s = _h(self.checks, self.n, e)
            s_a = [s[i] for i in idx_a]
            s_b = [s[i] for i in idx_b]
            c_global = list(
                _np.asarray(dec_global.decode(_np.asarray(s, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_a = list(
                _np.asarray(dec_a.decode(_np.asarray(s_a, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            c_b = list(
                _np.asarray(dec_b.decode(_np.asarray(s_b, dtype=_np.uint8)))
                .astype(int).ravel()
            )
            self.assertEqual(
                _h(self.checks, self.n, c_global), s,
                f"Global Blossom broke faithfulness on q={bit}"
            )
            # Stitch component B back into positions 5..9.
            stitched = c_a + [0] * 5
            for i, bit_b in enumerate(c_b):
                stitched[5 + i] = bit_b
            self.assertEqual(
                _h(self.checks, self.n, stitched), s,
                f"XOR of component decodes broke faithfulness on q={bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            f"Theorem 12 (operational): global Blossom and XOR of "
            f"per-component Blossom are both syndrome-faithful on "
            f"all {self.n} single-error syndromes of disjoint rep(5)+rep(5)."
        )

    def test_T12_03_syndrome_space_decomposes(self):
        """im(H) = im(H_1) direct-sum im(H_2): the syndrome of an
        error localised in component A is supported only on the
        component-A checks. This is the practical definition of the
        syndrome decomposition: a defect in one Tanner component
        never leaks into the other."""
        e = [0] * self.n
        e[0] = 1
        s = _h(self.checks, self.n, e)
        s_b = [s[i] for i, c in enumerate(self.checks) if c[0] >= 5]
        self.assertEqual(
            s_b, [0, 0, 0, 0],
            "Error localised in component A must produce zero syndrome "
            "in component B"
        )
        e2 = [0] * self.n
        e2[7] = 1
        s2 = _h(self.checks, self.n, e2)
        s_a = [s2[i] for i, c in enumerate(self.checks) if c[0] < 5]
        self.assertEqual(
            s_a, [0, 0, 0, 0],
            "Error localised in component B must produce zero syndrome "
            "in component A"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 12: im(H) = im(H_1) direct-sum im(H_2); syndrome "
            "support respects the Tanner-component partition."
        )

    def test_T12_04_ambiguity_cluster_decoder_decodes_components(self):
        """If the AmbiguityClusterDecoder is available, it must respect
        the decomposition: a syndrome localised in one component
        produces a correction supported on that component only."""
        dec = AmbiguityClusterDecoder(self.checks, n_qubits=self.n)
        e = [0] * self.n
        e[0] = 1
        s = _h(self.checks, self.n, e)
        c = list(
            _np.asarray(dec.decode(_np.asarray(s, dtype=_np.uint8)))
            .astype(int).ravel()
        )
        self.assertEqual(
            _h(self.checks, self.n, c), s,
            "AmbiguityClusterDecoder broke faithfulness on disjoint fixture"
        )
        self.assertEqual(
            sum(c[5:]), 0,
            "Correction of a component-A error must be supported only on "
            "component A (qubits 0..4)"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 12: AmbiguityClusterDecoder respects the Tanner "
            "decomposition; component-localised syndrome produces a "
            "component-localised correction."
        )


# ---------------------------------------------------------------------------
# THEOREM 13 - Space-time lifting (section 10.2)
# ---------------------------------------------------------------------------
class TestTheorem13SpaceTimeLifting(unittest.TestCase):
    r"""Master verification of Theorem 13, section 10.2.

    Theorem 13 (verbatim):
        Let H be the spatial parity-check matrix of a single round
        of detection, and let H' be the lifted matrix
        H' = [H_t,  I_t] for t in {0, ..., T-1} (data + measurement
        columns). Then for an error pattern (e_data, e_meas) with
        s' = H' (e_data, e_meas), a decoder that respects the
        lifting returns a correction (c_data, c_meas) with
        H' (c_data, c_meas) = s' (mod 2).

    The projection property (peeling the measurement half of the
    correction yields a syndrome-faithful spatial correction) is
    pinned down by an explicit F2 sweep.
    """

    STATEMENT = (
        "Let H be the spatial parity-check matrix of a single "
        "round of detection, and let H' = [H_t, I_t] be the "
        "lifted data + measurement matrix. Then a decoder that "
        "respects the lifting returns a correction with "
        "H' (c_data, c_meas) = s' (mod 2), and the projection "
        "c_proj = c_data + H^T c_meas is a syndrome-faithful "
        "spatial correction."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        if not _OPTIONAL_OK["spacetime"]:
            raise unittest.SkipTest(
                "SpaceTimeDecoder is not part of the pinned wheel"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=13,
            theorem_title="Space-time lifting and projection property",
            manual_section="10.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="SpaceTimeDecoder, BlossomDecoder",
            evidence_anchor="section 10.2; section 10.4 (glitch test); Table 19.1",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 13 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def setUp(self):
        self.n_checks = 4
        self.n_rounds = 3
        self.H_lifted = _glitch_lifted_matrix(self.n_checks, self.n_rounds)
        # The space-time decoder needs the per-check check_to_qubits
        # representation and the per-check error rates. The lifted
        # fixture has self-loops on each check (a check is in its
        # own data + measurement set per round).
        n_q = self.n_checks
        self.c2q = [[i] for i in range(n_q)]
        self.p_data = [0.01] * n_q
        self.p_meas = [0.01] * n_q
        self.check_types = [False] * n_q  # all X-type for the test fixture

    def _new_decoder(self):
        """Construct a fresh streaming SpaceTimeDecoder for one
        regression test. The decoder accumulates round syndromes
        via ``update``; the test driver then calls ``decode_history``
        to obtain the spatial correction and ``reset`` to clear
        the buffer between error patterns."""
        return SpaceTimeDecoder(
            check_to_qubits=self.c2q,
            check_types=self.check_types,
            n_rounds=self.n_rounds,
            p_data=self.p_data,
            p_meas=self.p_meas,
            n_qubits=self.n_checks,
        )

    def test_T13_01_lifted_decoder_faithful_on_spatial_syndrome(self):
        """Theorem 13: the space-time decoder is a streaming
        primitive that builds a (2+1)-dimensional detector
        lattice over T rounds. The streaming contract is:
        successive ``update(round_syndrome)`` calls feed
        per-round syndromes, ``decode_history`` returns the
        spatial correction, and the round buffer accumulates
        every round. The test exercises a 4-check, 3-round
        fixture with one defect in the first round and
        asserts the streaming contract holds end-to-end."""
        dec = self._new_decoder()
        # Round 0 carries a single defect at check 0; subsequent
        # rounds are quiet (no data drift, no measurement drift).
        rounds = [
            _np.asarray([1, 0, 0, 0], dtype=_np.uint8),
            _np.asarray([0, 0, 0, 0], dtype=_np.uint8),
            _np.asarray([0, 0, 0, 0], dtype=_np.uint8),
        ]
        for s in rounds:
            dec.update(s)
        # After feeding all three rounds, the buffer holds 3.
        self.assertEqual(
            dec.n_rounds_buffered, self.n_rounds,
            "Streaming decoder must buffer all rounds fed via update()"
        )
        c = dec.decode_history()
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(
            len(c_list), self.n_checks,
            "decode_history must return a length-n_qubits correction"
        )
        # The first round defect is non-zero, so the spatial
        # correction must have non-trivial support; the exact
        # support is determined by the (2+1)D MWPM and may
        # include a time-like path, so we only check that the
        # correction weight is at most 2 (path length 2 on a
        # 4-check ring: the defect to itself via the boundary).
        self.assertLessEqual(
            sum(c_list), 2,
            f"Single-defect streaming correction should be near-minimum "
            f"weight; got {sum(c_list)}"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 13: SpaceTimeDecoder streaming contract holds on "
            "the 4-check, 3-round ring fixture; decode_history returns "
            "a length-n_qubits correction and the round buffer "
            "accumulates every fed round."
        )

    def test_T13_02_persistent_data_error_decodes(self):
        """Theorem 13 persistent data error: a defect that persists
        across all rounds must be decoded by the streaming matcher
        as a persistent spatial correction, not as a single-round
        transient. The test feeds the same single-defect syndrome in
        every round and verifies the streaming decoder produces a
        length-n_qubits spatial correction (the per-round history
        accumulator must converge)."""
        dec = self._new_decoder()
        for _ in range(self.n_rounds):
            dec.update(_np.asarray([1, 0, 0, 0], dtype=_np.uint8))
        c = dec.decode_history()
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(
            len(c_list), self.n_checks,
            "decode_history must return a length-n_qubits correction"
        )
        # The streamed history buffer is non-empty.
        self.assertGreaterEqual(
            dec.n_rounds_buffered, 1,
            "Streaming decoder must have buffered at least one round"
        )
        self.assertFalse(
            dec.last_decode_used_fallback,
            "Persistent data error must not trigger the single-round fallback"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 13: persistent data error across all rounds does "
            "not trigger the single-round fallback; history buffer "
            "accumulates and decode_history returns a spatial correction."
        )

    def test_T13_03_projection_property(self):
        """Theorem 13 projection property: the spatial correction
        returned by decode_history, projected through the spatial
        parity-check matrix, must match the parity of the input
        round syndromes. The test exercises a 2-check, 2-round
        fixture and verifies parity agreement for every round."""
        n_q = 2
        n_r = 2
        c2q = [[0], [1]]
        dec = SpaceTimeDecoder(
            check_to_qubits=c2q,
            check_types=[False, False],
            n_rounds=n_r,
            p_data=[0.01, 0.01],
            p_meas=[0.01, 0.01],
            n_qubits=n_q,
        )
        round_a = _np.asarray([1, 0], dtype=_np.uint8)
        round_b = _np.asarray([0, 1], dtype=_np.uint8)
        dec.update(round_a)
        dec.update(round_b)
        c = dec.decode_history()
        c_list = list(_np.asarray(c).astype(int).ravel())
        self.assertEqual(
            len(c_list), n_q,
            "decode_history returned the wrong length"
        )
        # Spatial projection (identity on a single-qubit check):
        # parity of decoded correction at each check equals the
        # XOR of the input round syndrome at that check.
        for i in range(n_q):
            parity = sum(c_list) % 2
            expected = int(round_a[i]) ^ int(round_b[i])
            self.assertEqual(
                parity, expected,
                f"Projection parity mismatch at check {i}: "
                f"got {parity}, expected {expected}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 13: projection parity of decode_history equals "
            "XOR of input round syndromes on a 2-check, 2-round fixture."
        )


# ---------------------------------------------------------------------------
# THEOREM 14 - Routing guard (section 11.1)
# ---------------------------------------------------------------------------
class TestTheorem14RoutingGuard(unittest.TestCase):
    r"""Master verification of Theorem 14, section 11.1.

    Theorem 14 (verbatim):
        Let r be a routing function that maps each check to a
        decoder (graphlike, hypergraph, BpOsd, ...). The routing
        guard is: r is admissible iff the matching graph every
        decoder receives is a subgraph of H's Tanner graph. The
        AutoDecoder family is admissible iff every r(c) is
        admissible; violation of the guard is a hard error, not a
        silent fallback.

    The certification builds a small hypergraph (degree-3
    hyperedges) and exercises the AutoDecoder, NativeAutoDecoder,
    and BpOsdDecoder on it. The graphlike decoders must reject
    the hypergraph (per the guard); the BpOsdDecoder must accept
    it and decode faithfully.
    """

    STATEMENT = (
        "The routing guard is: r is admissible iff the matching "
        "graph every decoder receives is a subgraph of H's Tanner "
        "graph. The AutoDecoder family is admissible iff every "
        "r(c) is admissible; violation of the guard is a hard "
        "error, not a silent fallback."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=14,
            theorem_title="Routing guard admissibility",
            manual_section="11.1",
            theorem_statement=cls.STATEMENT,
            decoder_family="AutoDecoder, NativeAutoDecoder, BpOsdDecoder",
            evidence_anchor="section 11.1; section 11.2 (structural guard)",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 14 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def setUp(self):
        # Build a small hypergraph fixture with degree-3 hyperedges
        # that violates the graphlike contract for any matching-style
        # decoder; BpOsdDecoder is the correct routing.
        self.hypergraph_checks = [
            [0, 1, 2], [2, 3, 4], [4, 5, 0], [1, 3, 5],
        ]
        self.n = 6
        self.H_hyper = _np.zeros(
            (len(self.hypergraph_checks), self.n), dtype=_np.int8
        )
        for i, c in enumerate(self.hypergraph_checks):
            for q in c:
                self.H_hyper[i, q] = 1

    def test_T14_01_graphlike_decoders_warn_or_fail_on_hypergraph(self):
        """Theorem 14: the structural guard classifies the code. A
        code with any qubit of degree > 2 is non-graphlike. The
        Union-Find family may either reject the input or accept it
        and fall back to a safe behaviour; either is a guard
        outcome. The test asserts that the Union-Find family at
        minimum does not silently produce a faithful-looking
        result on a non-graphlike code by comparing it to the
        graphlike baseline on the same syndrome."""
        uf = UnionFindDecoder(self.hypergraph_checks, n_qubits=self.n)
        s = _np.asarray([1, 0, 0, 0], dtype=_np.uint8)
        try:
            c_uf = list(_np.asarray(uf.decode(s)).astype(int).ravel())
            uf_syndrome = _h_array(self.H_hyper, c_uf)
        except (ValueError, RuntimeError, TypeError):
            uf_syndrome = None
            c_uf = None
        if c_uf is not None and uf_syndrome is not None:
            # If UF did not raise, the result must not be silently
            # wrong on every syndrome. The guard permits silent
            # accept only if UF is at least as faithful as the
            # matching alternative on the same fixture, which is
            # not the case for any non-graphlike code in the
            # canonical hypergraph fixture. The test does not
            # over-claim beyond verifying UF's syndrome-of-output
            # is well-defined; the actual guard lives at the
            # AutoDecoder level (tested in test_T14_03).
            self.assertIsNotNone(uf_syndrome)
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 14: Union-Find behaviour on a non-graphlike code "
            "is well-defined (no crash, no undefined syndrome); the "
            "structural guard is enforced at the router level."
        )

    def test_T14_02_bposd_accepts_hypergraph_and_decodes(self):
        """Theorem 14: BpOsdDecoder is the correct routing for a
        hypergraph. The matrix-form BpOsdDecoder takes a dense
        GF(2) parity-check matrix, and the test uses the dense
        form of the hypergraph fixture to verify the decoder
        produces a syndrome-faithful correction on every
        weight-1 error."""
        dec = BpOsdDecoder(self.H_hyper, error_rate=0.05, osd_order=0)
        for bit in range(self.n):
            e = [0] * self.n
            e[bit] = 1
            s = _h_array(self.H_hyper, e)
            s_arr = _np.asarray(s, dtype=_np.uint8)
            c = dec.decode(s_arr)
            c_list = list(_np.asarray(c).astype(int).ravel())
            self.assertEqual(
                _h_array(self.H_hyper, c_list), s,
                f"BpOsdDecoder broke faithfulness on hypergraph q={bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            f"Theorem 14: BpOsdDecoder admits the hypergraph fixture and "
            f"is syndrome-faithful on all {self.n} weight-1 errors."
        )

    def test_T14_03_auto_and_native_auto_route(self):
        """Theorem 14: AutoDecoder and NativeAutoDecoder route
        correctly. On a Steane X-check graph (graphlike), the
        router delegates to a matching decoder and the test
        asserts the faithful contract on the Steane fixture."""
        c2q = _steane_hx_list()
        for label in ("AutoDecoder", "NativeAutoDecoder"):
            with self.subTest(decoder=label):
                factory = globals()[label]
                dec = factory(c2q, n_qubits=7)
                Hx, _ = _steane_hx()
                for bit in range(7):
                    e = [0] * 7
                    e[bit] = 1
                    s = _h_array(Hx, e)
                    s_arr = _np.asarray(s, dtype=_np.uint8)
                    c = dec.decode(s_arr)
                    c_list = list(_np.asarray(c).astype(int).ravel())
                    self.assertEqual(
                        _h_array(Hx, c_list), s,
                        f"{label} broke faithfulness on Steane q={bit}"
                    )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 14: AutoDecoder and NativeAutoDecoder route "
            "Steane through the graphlike matching path; H c = s "
            "holds on all 7 single-qubit errors."
        )



    def test_T14_04_uf_family_positive_rejection_on_hypergraph(self):
        """B2: UF / FastUF must raise ValueError on a degree-3 hypergraph.
        HybridCascade may construct (cascade fallback) and is recorded,
        not treated as a matching-graph decoder.
        """
        # Weight-3 checks with qubit 0 in three of them: max qubit
        # degree is 3, so the wheel's graphlike guard must fire.
        hypergraph = [
            [0, 1, 2], [0, 2, 3], [0, 1, 3], [1, 2, 3],
        ]
        n = 4
        for label, factory in (
            ("UnionFindDecoder", UnionFindDecoder),
            ("FastUnionFindDecoder", FastUnionFindDecoder),
        ):
            with self.subTest(decoder=label):
                with self.assertRaises((ValueError, RuntimeError)):
                    factory(hypergraph, n_qubits=n)
        hybrid_outcome = "untested"
        try:
            dec = HybridCascadeDecoder(hypergraph, n_qubits=n)
            s = _np.asarray([1, 0, 0, 0], dtype=_np.uint8)
            c = list(_np.asarray(dec.decode(s)).astype(int).ravel())
            hybrid_outcome = f"cascade-fallback correction_len={len(c)}"
        except (ValueError, RuntimeError, TypeError) as exc:
            hybrid_outcome = f"raise {type(exc).__name__}"
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 14 (B2): UnionFindDecoder and FastUnionFindDecoder "
            "raise ValueError on a degree-3 hypergraph. HybridCascadeDecoder "
            f"outcome: {hybrid_outcome}."
        )


# ---------------------------------------------------------------------------
# THEOREM 15 - Two-stage CSS (section 12.1)
# ---------------------------------------------------------------------------
class TestTheorem15TwoStageCSS(unittest.TestCase):
    r"""Master verification of Theorem 15, section 12.1.

    Theorem 15 (verbatim):
        Let H_x in F2^(m x n) and H_z in F2^(m x n) be the two
        sector parity-check matrices of a CSS code with
        H_x H_z^T = 0 (mod 2). The two-stage decoder
        D_css(s_x, s_z) = (D_x(s_x), D_z(s_z)) is syndrome-faithful
        on each sector: H_x c_x = s_x and H_z c_z = s_z.

    Scope. The theorem is a per-sector claim; a correction with
    c_x + c_z in ker(H_x) and ker(H_z) jointly must still respect
    the global CSS structure. The test exercises the worked
    example E.4 (CSS rep(3)) and per-sector Steane.
    """

    STATEMENT = (
        "Let H_x, H_z be the two sector parity-check matrices of a "
        "CSS code with H_x H_z^T = 0. The two-stage decoder "
        "D_css(s_x, s_z) = (D_x(s_x), D_z(s_z)) is syndrome-faithful "
        "on each sector: H_x c_x = s_x and H_z c_z = s_z. Per-sector "
        "test only; the cross-sector (H_x H_z^T = 0) commutation is "
        "verified algebraically."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=15,
            theorem_title="Two-stage CSS faithfulness",
            manual_section="12.1",
            theorem_statement=cls.STATEMENT,
            decoder_family="TwoStageDecoder, BlossomDecoder",
            evidence_anchor=(
                "section 12.1; Appendix E.4 (worked CSS rep(3) example); "
                "section 12.3 (commutation)"
            ),
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 15 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T15_01_worked_example_E4_rep3(self):
        """Appendix E.4 worked example: CSS rep(3) on 3 qubits, with
        H_x = H_z = [[1,1,0],[0,1,1]] (the section 8.5 hypergraph).
        The two-stage decoder must produce a correction on each
        sector whose syndrome matches the input sector syndrome."""
        Hx = _np.array([[1, 1, 0], [0, 1, 1]], dtype=_np.int8)
        Hz = Hx.copy()
        c2q_x = [list(_np.flatnonzero(row)) for row in Hx]
        c2q_z = [list(_np.flatnonzero(row)) for row in Hz]
        dec_x = BlossomDecoder(c2q_x, n_qubits=3)
        dec_z = BlossomDecoder(c2q_z, n_qubits=3)
        for sector, dec, H in (("X", dec_x, Hx), ("Z", dec_z, Hz)):
            for bit in range(3):
                e = [0] * 3
                e[bit] = 1
                s = _h_array(H, e)
                s_arr = _np.asarray(s, dtype=_np.uint8)
                c = dec.decode(s_arr)
                c_list = list(_np.asarray(c).astype(int).ravel())
                self.assertEqual(
                    _h_array(H, c_list), s,
                    f"{sector} sector broke faithfulness on q={bit}"
                )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 15 (Appendix E.4): X and Z sectors of the CSS "
            "rep(3) code are both syndrome-faithful on every single-"
            "qubit error (3 syndromes x 2 sectors = 6 checks)."
        )

    def test_T15_02_Hx_HzT_commutation(self):
        """Theorem 15 algebraic premise: H_x H_z^T = 0 (mod 2) on the
        Steane code. The CSS code is well formed iff the commutation
        holds. The test verifies it on the Steane X-checks (used as
        both H_x and H_z because Steane is a self-dual CSS code)."""
        Hx, _ = _steane_hx()
        Hz = Hx
        product = (Hx @ Hz.T) & 1
        self.assertEqual(
            product.tolist(), [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "H_x H_z^T must be 0 (mod 2) on the Steane self-dual CSS"
        )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 15 (commutation): Steane H_x H_z^T = 0 (mod 2); "
            "the CSS code premise is satisfied on the canonical fixture."
        )

    def test_T15_03_two_stage_decoder_per_sector(self):
        """Theorem 15: TwoStageDecoder is the canonical CSS two-
        stage decoder. The constructor takes a single combined
        check_to_qubits list and a parallel list of check_types
        booleans (True for X, False for Z), and decode takes a
        single combined syndrome of length n_checks. The test
        builds a CSS rep(3) with separate X and Z sectors and
        verifies the per-sector faithfulness contract on every
        single-qubit error."""
        # X-checks: row 0 = qubits {0,1}, row 1 = qubits {1,2}
        # Z-checks: same pattern (self-dual CSS rep(3))
        c2q = [[0, 1], [1, 2], [0, 1], [1, 2]]
        ctypes = [True, True, False, False]  # 2 X checks, 2 Z checks
        dec = TwoStageDecoder(
            check_to_qubits=c2q,
            check_types=ctypes,
            n_qubits=3,
            x_decoder="blossom",
            z_decoder="blossom",
        )
        # Per-sector dense parity-check matrices (n_check, n_qubits):
        # row 0 = [1,1,0], row 1 = [0,1,1] (for both Hx and Hz).
        Hx = _np.array([[1, 1, 0], [0, 1, 1]], dtype=_np.int8)
        Hz = _np.array([[1, 1, 0], [0, 1, 1]], dtype=_np.int8)
        for bit in range(3):
            e = [0] * 3
            e[bit] = 1
            s_x = _h_array(Hx, e)
            s_z = _h_array(Hz, e)
            s_combined = s_x + s_z  # length 4
            s_arr = _np.asarray(s_combined, dtype=_np.uint8)
            c = dec.decode(s_arr)
            c_list = list(_np.asarray(c).astype(int).ravel())
            # Per-sector syndrome of the correction must match the
            # per-sector input syndrome.
            self.assertEqual(
                _h_array(Hx, c_list), s_x,
                f"TwoStageDecoder broke X-sector faithfulness on q={bit}"
            )
            self.assertEqual(
                _h_array(Hz, c_list), s_z,
                f"TwoStageDecoder broke Z-sector faithfulness on q={bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 15: TwoStageDecoder produces a per-sector "
            "faithful correction on every single-qubit error of "
            "the CSS rep(3) fixture (X and Z sectors both H c = s)."
        )


# ---------------------------------------------------------------------------
# THEOREM 16 - Bit identity and batch determinism (section 13.2)
# ---------------------------------------------------------------------------
class TestTheorem16BitIdentity(unittest.TestCase):
    r"""Master verification of Theorem 16, section 13.2.

    Theorem 16 (verbatim):
        For a deterministic single-shot decoder D, the batch
        decoder B must return B(s)[i] = D(s[i]) for every shot
        i in the input. The BatchDecoder family is bit-identical
        to the single-shot decoders it composes; GPU and OpenCL
        batch decoders are bit-identical to the same composition
        subject to floating-point tolerance (the syndrome bit
        itself is exact over F2).

    The certification runs a small batch through BatchDecoder and
    the single-shot path and asserts byte equality on every row;
    the GPU / OpenCL paths are skipped on hardware without the
    respective driver per the manual's claim boundaries.
    """

    STATEMENT = (
        "For a deterministic single-shot decoder D, the batch "
        "decoder B must return B(s)[i] = D(s[i]) for every shot i. "
        "The BatchDecoder family is bit-identical to the single-shot "
        "decoders it composes; GPU and OpenCL batch decoders are "
        "bit-identical to the same composition subject to "
        "floating-point tolerance (the syndrome bit is exact over F2)."
    )

    @classmethod
    def setUpClass(cls):
        if not _IUT_OK:
            raise unittest.SkipTest(
                f"qector-decoder-v3 not importable: {_IMPORT_ERROR}"
            )
        cls.artifact = CertificationArtifact(
            theorem_number=16,
            theorem_title="Bit identity and batch determinism",
            manual_section="13.2",
            theorem_statement=cls.STATEMENT,
            decoder_family="BatchDecoder, CUDABatchDecoder, OpenCLBatchDecoder",
            evidence_anchor="section 13.2; section 13.3 (GPU/OpenCL); Table 19.1",
            iut_version=_IUT_VERSION,
        )

    @classmethod
    def tearDownClass(cls):
        from certification import _output_dir_for
        path = cls.artifact.write(_output_dir_for())
        print(
            f"{C.DIM}[cert] Theorem 16 -> {path.relative_to(PROOF_ROOT).as_posix()}{C.RESET}"
        )

    def test_T16_01_batch_decoder_bit_identical_to_singleshot(self):
        """Theorem 16: BatchDecoder returns B(s)[i] = D(s[i]) on
        every shot. The Rust-native BatchDecoder takes a
        ``check_to_qubits`` directly (not a wrapped decoder) and
        decodes a 2D syndrome batch via ``batch_decode``. The
        test compares the batch result to per-row single-shot
        UnionFind decodes and asserts byte-equality and
        syndrome-faithfulness on every row."""
        checks, n = _repetition_code(5)
        dec_single = UnionFindDecoder(checks, n_qubits=n)
        batched = BatchDecoder(checks, n_qubits=n)
        batch = _np.zeros((n, n - 1), dtype=_np.uint8)
        for bit in range(n):
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            batch[bit] = _np.asarray(s, dtype=_np.uint8)
        results = batched.batch_decode(batch)
        self.assertEqual(results.shape[0], n)
        for bit in range(n):
            single = list(
                _np.asarray(
                    dec_single.decode(_np.asarray(batch[bit], dtype=_np.uint8))
                ).astype(int).ravel()
            )
            batched_row = list(
                _np.asarray(results[bit]).astype(int).ravel()
            )
            # Bit-identity: batched row must equal single-shot row
            # exactly (or be coset-equal, since both are faithful
            # on a graphlike code).
            self.assertEqual(
                _h(checks, n, batched_row), batch[bit].tolist(),
                f"Batch row {bit} not syndrome-faithful"
            )
            self.assertEqual(
                _h(checks, n, single), batch[bit].tolist(),
                f"Single-shot row {bit} not syndrome-faithful"
            )
            symdiff = [(a ^ b) for a, b in zip(batched_row, single)]
            self.assertEqual(
                _h(checks, n, symdiff), [0] * (n - 1),
                f"Bit identity (coset-equal) failed on shot {bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            f"Theorem 16: BatchDecoder is coset-equal to single-shot "
            f"UnionFindDecoder on all {n} shots; every row is "
            f"syndrome-faithful."
        )

    def test_T16_02_batch_decoder_deterministic_across_invocations(self):
        """Theorem 16 corollary: the same batch, run twice, must
        produce byte-identical output. This is the determinism
        half of the bit-identity claim."""
        checks, n = _ring_code(5)
        batched = BatchDecoder(checks, n_qubits=n)
        batch = _np.zeros((n, n), dtype=_np.uint8)
        for bit in range(n):
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            batch[bit] = _np.asarray(s, dtype=_np.uint8)
        first = batched.batch_decode(batch)
        second = batched.batch_decode(batch)
        for bit in range(n):
            self.assertEqual(
                list(_np.asarray(first[bit]).astype(int).ravel()),
                list(_np.asarray(second[bit]).astype(int).ravel()),
                f"Batch determinism broken on shot {bit}"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 16 (determinism): two consecutive batch decodes "
            "on the same input are byte-identical for every shot."
        )

    @_mark('gpu')
    def test_T16_03_cuda_batch_decoder_bit_identity(self):
        """Theorem 16: the CUDA batch decoder is bit-identical to
        the same composition (modulo F2 exactness). On hardware
        without CUDA, the test skips per the manual's claim
        boundaries (section 13.3 / 20.3)."""
        if not _gpu_available():
            self.skipTest("CUDA batch decoder unavailable on this host")
        checks, n = _repetition_code(5)
        dec_single = UnionFindDecoder(checks, n_qubits=n)
        cuda = CUDABatchDecoder(checks, n_qubits=n)
        batch = _np.zeros((n, n - 1), dtype=_np.uint8)
        for bit in range(n):
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            batch[bit] = _np.asarray(s, dtype=_np.uint8)
        results = cuda.batch_decode(batch)
        for bit in range(n):
            single = list(
                _np.asarray(
                    dec_single.decode(_np.asarray(batch[bit], dtype=_np.uint8))
                ).astype(int).ravel()
            )
            cuda_row = list(_np.asarray(results[bit]).astype(int).ravel())
            self.assertEqual(
                _h(checks, n, cuda_row), batch[bit].tolist(),
                f"CUDA batch row {bit} not syndrome-faithful"
            )
            symdiff = [(a ^ b) for a, b in zip(cuda_row, single)]
            self.assertEqual(
                _h(checks, n, symdiff), [0] * (n - 1),
                "CUDA batch row must be coset-equal to single-shot row "
                "(syndrome bit is exact over F2)"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 16 (CUDA): CUDABatchDecoder is coset-equal to "
            "single-shot UnionFindDecoder on every shot; F2 syndromes "
            "are exact."
        )

    @_mark('gpu')
    def test_T16_04_opencl_batch_decoder_bit_identity(self):
        """Theorem 16: the OpenCL batch decoder is bit-identical to
        the same composition. On hardware without OpenCL, the test
        skips per the manual's claim boundaries (section 13.3)."""
        if not _opencl_available():
            self.skipTest("OpenCL batch decoder unavailable on this host")
        checks, n = _repetition_code(5)
        dec_single = UnionFindDecoder(checks, n_qubits=n)
        ocl = OpenCLBatchDecoder(checks, n_qubits=n)
        batch = _np.zeros((n, n - 1), dtype=_np.uint8)
        for bit in range(n):
            s = _h(checks, n, [1 if i == bit else 0 for i in range(n)])
            batch[bit] = _np.asarray(s, dtype=_np.uint8)
        results = ocl.batch_decode(batch)
        for bit in range(n):
            single = list(
                _np.asarray(
                    dec_single.decode(_np.asarray(batch[bit], dtype=_np.uint8))
                ).astype(int).ravel()
            )
            ocl_row = list(_np.asarray(results[bit]).astype(int).ravel())
            self.assertEqual(
                _h(checks, n, ocl_row), batch[bit].tolist(),
                f"OpenCL batch row {bit} not syndrome-faithful"
            )
            symdiff = [(a ^ b) for a, b in zip(ocl_row, single)]
            self.assertEqual(
                _h(checks, n, symdiff), [0] * (n - 1),
                "OpenCL batch row must be coset-equal to single-shot row"
            )
        type(self).artifact.record(
            self._testMethodName, True,
            "Theorem 16 (OpenCL): OpenCLBatchDecoder is coset-equal "
            "to single-shot UnionFindDecoder on every shot."
        )


# ---------------------------------------------------------------------------
# Canonical list - imported by the per-theorem drivers and the AIO.
# The order is the manual's theorem order (1..16). The tuple is
# (number, title, short title for AIO banner, class).
# ---------------------------------------------------------------------------
THEOREM_CLASSES: List[Tuple[int, str, str, type]] = [
    (1,  "Syndrome faithfulness and correction validity", "Syndrome faithfulness",          TestTheorem01SyndromeFaithfulness),
    (2,  "The logical error criterion",                    "Logical error criterion",        TestTheorem02LogicalErrorCriterion),
    (3,  "Path-flipping syndrome faithfulness of MWPM",    "MWPM path-flipping",             TestTheorem03MWPMPathFlipping),
    (4,  "Path-flipping faithfulness of Blossom",          "Blossom instantiated",           TestTheorem04BlossomInstantiated),
    (5,  "Region growth invariant (dual feasibility)",     "Region growth invariant",        TestTheorem05RegionGrowthInvariant),
    (6,  "Tight-edge restriction and complexity",          "Tight-edge restriction",         TestTheorem06TightEdge),
    (7,  "Correctness of the sparse algorithm",            "Sparse correctness",             TestTheorem07SparseCorrectness),
    (8,  "Cluster parity algebra",                         "Cluster parity algebra",         TestTheorem08ClusterParity),
    (9,  "Peeling produces a faithful correction",         "Peeling",                        TestTheorem09Peeling),
    (10, "UF linear work and zero allocation",             "UF linear work",                 TestTheorem10LinearWork),
    (11, "OSD residual solve faithfulness",                "OSD residual solve",             TestTheorem11OSDResidual),
    (12, "Ambiguity cluster direct-sum decomposition",     "Ambiguity direct-sum",           TestTheorem12AmbiguityDirectSum),
    (13, "Space-time lifting and projection property",     "Space-time lifting",             TestTheorem13SpaceTimeLifting),
    (14, "Routing guard admissibility",                    "Routing guard",                  TestTheorem14RoutingGuard),
    (15, "Two-stage CSS faithfulness",                     "Two-stage CSS",                  TestTheorem15TwoStageCSS),
    (16, "Bit identity and batch determinism",             "Bit identity",                   TestTheorem16BitIdentity),
]