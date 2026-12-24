"""Deterministic sample circuits of different sizes and structures, written to sample_circuits/.

    bell_2q.qasm            OpenQASM 2, Bell pair with final measurements (QASM 2 path)
    ghz_chain_6q.qasm       6-qubit GHZ on a line (nearest-neighbour cx chain)
    random_layered_12q_d10  12 qubits, 10 layers of random U + cx on random matchings
                            (track A of research/esp_investigation, seed scheme reused)
    qaoa_ring_16q_p2.qasm   16-qubit ring MaxCut QAOA, 2 layers (rzz-heavy, maps well to ZZ)
    random_layered_25q_d3   25 qubits, 3 layers (wide, shallow)
    qft_8q.qasm             8-qubit QFT with swaps (all-to-all cp structure, routing-heavy)

Usage: python -m direct_esp_selector.make_sample_circuits [out_dir]
"""
from __future__ import annotations

import os
import sys

import numpy as np
from qiskit import QuantumCircuit, qasm2, qasm3
from qiskit.circuit.library import QFTGate

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_circuits")


def layered(n: int, d: int, seed: int, p1: float = 0.5, p2: float = 0.5) -> QuantumCircuit:
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n, name=f"random_layered_{n}q_d{d}")
    for _ in range(d):
        for q in range(n):
            if rng.random() < p1:
                qc.u(rng.uniform(0, np.pi), rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi), q)
        perm = rng.permutation(n)
        for i in range(0, n - 1, 2):
            if rng.random() < p2:
                qc.cx(int(perm[i]), int(perm[i + 1]))
    return qc


def qaoa_ring(n: int, p: int, seed: int) -> QuantumCircuit:
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n, name=f"qaoa_ring_{n}q_p{p}")
    qc.h(range(n))
    for _ in range(p):
        gamma, beta = rng.uniform(0, np.pi), rng.uniform(0, np.pi)
        for i in range(n):
            qc.rzz(2 * gamma, i, (i + 1) % n)
        qc.rx(2 * beta, range(n))
    qc.measure_all()
    return qc


def ghz(n: int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"ghz_chain_{n}q")
    qc.h(0)
    for i in range(n - 1):
        qc.cx(i, i + 1)
    return qc


def qft(n: int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"qft_{n}q")
    qc.append(QFTGate(n), range(n))
    return qc.decompose()


def bell() -> QuantumCircuit:
    qc = QuantumCircuit(2, 2, name="bell_2q")
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])
    return qc


def main(out: str = OUT) -> list[str]:
    os.makedirs(out, exist_ok=True)
    paths = []
    p = os.path.join(out, "bell_2q.qasm")
    qasm2.dump(bell(), p)
    paths.append(p)
    for qc in (ghz(6), layered(12, 10, seed=1_201_000), qaoa_ring(16, 2, seed=16_2), layered(25, 3, seed=2_503_000), qft(8)):
        p = os.path.join(out, qc.name + ".qasm")
        with open(p, "w") as f:
            qasm3.dump(qc, f)
        paths.append(p)
    return paths


if __name__ == "__main__":
    for p in main(sys.argv[1] if len(sys.argv) > 1 else OUT):
        print(p)
