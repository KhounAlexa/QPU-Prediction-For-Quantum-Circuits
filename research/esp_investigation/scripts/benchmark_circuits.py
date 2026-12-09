"""Controlled benchmark circuits (design section 3.2): d layers, each with a single-qubit gate
on every qubit with probability p1 followed by cx on a random perfect matching, each pair used
with probability p2. Track A: random U(theta, phi, lambda). Track B: random single-qubit
Clifford. Everything is derived from one integer seed per (track, n, d, instance)."""
from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import random_clifford

import _env  # noqa: F401


def circuit_seed(track: str, n: int, d: int, instance: int) -> int:
    return (1 if track == "A" else 2) * 10_000_000 + n * 100_000 + d * 100 + instance


def target_seed(n: int, d: int, instance: int) -> int:
    """The target string is shared by both tracks and all backends of an instance."""
    return 5_000_000 + n * 100_000 + d * 100 + instance


def layered_circuit(n: int, d: int, track: str, seed: int, p1: float = 0.5, p2: float = 0.5) -> QuantumCircuit:
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n, name=f"{track}_n{n}_d{d}_s{seed}")
    for _ in range(d):
        for q in range(n):
            if rng.random() < p1:
                if track == "A":
                    th, ph, la = rng.uniform(0, np.pi), rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi)
                    qc.u(th, ph, la, q)
                else:
                    cl = random_clifford(1, seed=int(rng.integers(2 ** 31 - 1))).to_circuit()
                    qc.compose(cl, [q], inplace=True)
        perm = rng.permutation(n)
        for i in range(0, n - 1, 2):
            if rng.random() < p2:
                qc.cx(int(perm[i]), int(perm[i + 1]))
    return qc


def target_string(n: int, d: int, instance: int) -> np.ndarray:
    """Random logical target bits s_k, k = 0..n-1 (not all zero: resampled if so)."""
    rng = np.random.default_rng(target_seed(n, d, instance))
    s = rng.integers(0, 2, n)
    while not s.any():
        s = rng.integers(0, 2, n)
    return s
