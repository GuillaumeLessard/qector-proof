"""Pure-Python GF(2) oracles reused by Z3/CVC5 encodings (C6 layer)."""
from __future__ import annotations

import numpy as np
from typing import List

def gf2_rank(A: np.ndarray) -> int:
    M = np.asarray(A, dtype=np.uint8).copy()
    if M.size == 0:
        return 0
    rows, cols = M.shape
    rank = 0
    for c in range(cols):
        pivot = None
        for r in range(rank, rows):
            if M[r, c] & 1:
                pivot = r
                break
        if pivot is None:
            continue
        if pivot != rank:
            M[[rank, pivot]] = M[[pivot, rank]]
        for r in range(rows):
            if r != rank and M[r, c] & 1:
                M[r] ^= M[rank]
                M[r] &= 1
        rank += 1
    return rank

def gf2_nullspace_basis(H: np.ndarray) -> List[np.ndarray]:
    H = np.asarray(H, dtype=np.uint8) & 1
    m, n = H.shape
    M = H.copy()
    pivot_col = [-1]*m
    row = 0
    for col in range(n):
        if row >= m:
            break
        piv = None
        for r in range(row, m):
            if M[r, col]:
                piv = r
                break
        if piv is None:
            continue
        if piv != row:
            M[[row, piv]] = M[[piv, row]]
        for r in range(m):
            if r != row and M[r, col]:
                M[r] ^= M[row]
        pivot_col[row] = col
        row += 1
    rank = row
    pivot_set = set(c for c in pivot_col if c >= 0)
    free = [c for c in range(n) if c not in pivot_set]
    basis: List[np.ndarray] = []
    for f in free:
        v = np.zeros(n, dtype=np.uint8)
        v[f] = 1
        for r in range(rank-1, -1, -1):
            pc = pivot_col[r]
            if pc < 0:
                continue
            s = 0
            for c in range(n):
                if c != pc and M[r, c]:
                    s ^= int(v[c] & 1)
            v[pc] = s & 1
        basis.append(v & 1)
    return basis

def gf2_row_space_basis(H: np.ndarray) -> np.ndarray:
    H = np.asarray(H, dtype=np.int8) & 1
    m, n = H.shape
    A = H.copy()
    r = 0
    for c in range(n):
        piv = -1
        for i in range(r, m):
            if A[i, c] == 1:
                piv = i
                break
        if piv < 0:
            continue
        if piv != r:
            A[[r, piv]] = A[[piv, r]]
        for i in range(m):
            if i != r and A[i, c] == 1:
                A[i] ^= A[r]
        r += 1
    return A[:r]

def is_in_im_HT(H: np.ndarray, v: np.ndarray) -> bool:
    H = np.asarray(H, dtype=np.int8) & 1
    v = np.asarray(v, dtype=np.int8) & 1
    if v.shape[0] != H.shape[1]:
        return False
    rank_H = gf2_rank(H)
    Hv = np.vstack([H, v.reshape(1, -1)])
    return gf2_rank(Hv) == rank_H

def is_in_ker(H: np.ndarray, v: np.ndarray) -> bool:
    H = np.asarray(H, dtype=np.int8) & 1
    v = np.asarray(v, dtype=np.int8) & 1
    s = (H @ v) & 1
    return bool(np.all(s == 0))

def syndrome(H, c):
    H = np.asarray(H, dtype=np.int8) & 1
    c = np.asarray(c, dtype=np.int8) & 1
    return (H @ c) & 1

def check_coset(H, e, c) -> bool:
    H = np.asarray(H, dtype=np.int8) & 1
    e = np.asarray(e, dtype=np.int8) & 1
    c = np.asarray(c, dtype=np.int8) & 1
    # c+e in ker iff Hc == He
    s_e = syndrome(H, e)
    s_c = syndrome(H, c)
    return bool(np.array_equal(s_e, s_c))
