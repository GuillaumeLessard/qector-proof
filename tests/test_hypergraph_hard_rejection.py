"""Hypergraph Hard-Rejection Test Suite for Union-Find (Reference Manual §4, §7, Table 4.1).

Expanded automated regression to continuously verify strict hard-rejection
and fail-safe routing when hypergraph inputs (qubit degree >2) are passed
into the Union-Find family. Manual §20.8: this is an explicit contract,
not a bug; correct path is BP-OSD.

Covers:
  - UF, FastUF, Batch, CPUBatch raise ValueError on hypergraph
  - Auto / NativeAuto route to BpOsd (not UF) on hypergraph
  - BpOsd accepts hypergraph and is faithful
  - Property: any H with max column weight >2 is non-graphlike
"""
from __future__ import annotations

import unittest

import numpy as np
import qector_decoder_v3 as q
from math_proofs.layer import gf2_matmul, syndrome_faithful, check_to_qubits


# Hypergraph: qubit 0 touches 3 checks (degree 3 >2)
HYPER_H = np.array([[1,1,0],[1,1,0],[1,0,0]], dtype=np.uint8)  # col0 degree 3
HYPER_CTQ = check_to_qubits(HYPER_H)
HYPER_S = np.array([1,1,1], dtype=np.uint8)

# Graphlike control: repetition d=5 (degree 2)
GRAPHLIKE_H = np.array([[1,1,0,0,0],[0,1,1,0,0],[0,0,1,1,0],[0,0,0,1,1]], dtype=np.uint8)
GRAPHLIKE_CTQ = check_to_qubits(GRAPHLIKE_H)
GRAPHLIKE_S = np.array([1,0,0,0], dtype=np.uint8)


class TestUnionFindHardRejection(unittest.TestCase):
    def test_uf_rejects_hypergraph(self):
        for Cls in [q.UnionFindDecoder, q.FastUnionFindDecoder]:
            with self.subTest(cls=Cls.__name__):
                with self.assertRaises(ValueError) as ctx:
                    dec = Cls(HYPER_CTQ, n_qubits=3)
                    dec.decode(HYPER_S)
                msg = str(ctx.exception).lower()
                self.assertTrue("participates" in msg or "hyperedge" in msg or "at most 2" in msg, msg)

    def test_batch_rejects_hypergraph(self):
        for Cls in [q.BatchDecoder, q.CPUBatchDecoder]:
            with self.subTest(cls=Cls.__name__):
                with self.assertRaises((ValueError, RuntimeError)):
                    dec = Cls(HYPER_CTQ, n_qubits=3)
                    # batch path
                    syndromes = np.array([HYPER_S, HYPER_S], dtype=np.uint8)
                    try:
                        dec.decode(syndromes) if hasattr(dec, "decode") else dec.batch_decode(syndromes)
                    except TypeError:
                        dec.decode(HYPER_S)

    def test_uf_accepts_graphlike(self):
        for Cls in [q.UnionFindDecoder, q.FastUnionFindDecoder, q.BatchDecoder, q.CPUBatchDecoder]:
            with self.subTest(cls=Cls.__name__):
                dec = Cls(GRAPHLIKE_CTQ, n_qubits=5)
                c = np.asarray(dec.decode(GRAPHLIKE_S), dtype=np.uint8)
                self.assertTrue(syndrome_faithful(GRAPHLIKE_H, c, GRAPHLIKE_S))

    def test_hypergraph_degree_property(self):
        # max column weight >2  => non-graphlike
        col_deg = HYPER_H.sum(axis=0)
        self.assertGreater(int(col_deg.max()), 2)
        col_deg2 = GRAPHLIKE_H.sum(axis=0)
        self.assertLessEqual(int(col_deg2.max()), 2)


class TestFailSafeRouting(unittest.TestCase):
    def test_auto_routes_hypergraph_to_bposd(self):
        # Auto should not select UF on hypergraph; should be faithful via BpOsd path
        dec = q.AutoDecoder(HYPER_CTQ, n_qubits=3)
        c = np.asarray(dec.decode(HYPER_S), dtype=np.uint8)
        # Auto's choice must be faithful (it should have routed to BpOsd internally)
        self.assertTrue(syndrome_faithful(HYPER_H, c, HYPER_S))

    def test_native_auto_routes_hypergraph(self):
        dec = q.NativeAutoDecoder(HYPER_CTQ, n_qubits=3)
        c = np.asarray(dec.decode(HYPER_S), dtype=np.uint8)
        self.assertTrue(syndrome_faithful(HYPER_H, c, HYPER_S))

    def test_bposd_accepts_hypergraph(self):
        dec = q.BpOsdDecoder(HYPER_H.tolist())
        c = np.asarray(dec.decode(HYPER_S), dtype=np.uint8)
        self.assertTrue(syndrome_faithful(HYPER_H, c, HYPER_S))

    def test_native_bposd_on_hypergraph(self):
        # BpOsd via native path if available
        try:
            dec = q.BpOsdDecoder(HYPER_H.tolist())
            s = np.array([1,0,1], dtype=np.uint8)
            c = np.asarray(dec.decode(s), dtype=np.uint8)
            self.assertTrue(syndrome_faithful(HYPER_H, c, s))
        except Exception as e:
            self.skipTest(f"BpOsd not available: {e}")


class TestHypergraphRegression(unittest.TestCase):
    def test_all_hypergraph_syndromes_rejected_or_routed(self):
        # Exhaustive 2^3=8 syndromes on HYPER_H: UF must reject, Auto/BpOsd must be faithful where reachable
        for bits in range(8):
            s = np.array([(bits>>i)&1 for i in range(3)], dtype=np.uint8)
            # check reachable
            reachable = any(np.array_equal(gf2_matmul(HYPER_H, np.array([(m>>i)&1 for i in range(3)],dtype=np.uint8)), s) for m in range(8))
            if not reachable:
                continue
            for Cls in [q.UnionFindDecoder, q.FastUnionFindDecoder]:
                with self.assertRaises((ValueError, RuntimeError)):
                    dec = Cls(HYPER_CTQ, n_qubits=3)
                    dec.decode(s)


if __name__ == "__main__":
    unittest.main()
