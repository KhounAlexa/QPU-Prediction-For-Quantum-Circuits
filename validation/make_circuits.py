"""Representative 2-10 qubit circuits for the validation experiment, written as OpenQASM 3 to
validation/circuits/. Every circuit measures all of its qubits at the end (one classical
register 'meas'), so the compiled circuits carry explicit measurements and the simulated bit
strings are the original qubit order.

    ghz_chain_n   H + nearest-neighbour CX chain (local)
    ghz_star_n    H + CX from qubit 0 to every other qubit (nonlocal)
    qft_n         inverse QFT (QFTGate decomposed: all-to-all controlled phases + swaps, nonlocal)
                  applied to the Fourier state of a fixed integer x, prepared by one layer of H and
                  phase gates; the ideal output is the single bit string x. (A QFT on |0..0> has a
                  uniform output distribution that noise cannot change, so it would not test anything.)
    qaoa_ring_n   ring MaxCut QAOA, p layers (local, rzz-heavy)
    qaoa_3reg_n   MaxCut QAOA on a random 3-regular graph (nonlocal)
    random_n_dD   D layers of random U gates + CX on random pairs (nonlocal)

Usage: python -m validation.make_circuits [out_dir]
"""
from __future__ import annotations

import os
import sys

import numpy as np
from qiskit import QuantumCircuit, qasm3
from qiskit.circuit.library import QFTGate

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "circuits")


def ghz_chain(n: int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"ghz_chain_{n}q")
    qc.h(0)
    for i in range(n - 1):
        qc.cx(i, i + 1)
    return qc


def ghz_star(n: int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"ghz_star_{n}q")
    qc.h(0)
    for i in range(1, n):
        qc.cx(0, i)
    return qc


def qft(n: int) -> QuantumCircuit:
    """Fourier state of x = (2**n) // 3 (a bit string without long runs) followed by the inverse QFT."""
    x = (2 ** n) // 3
    qc = QuantumCircuit(n, name=f"qft_{n}q")
    for k in range(n):                                   # |F(x)> = (1/sqrt N) sum_y exp(2 pi i x y / N) |y>
        qc.h(k)
        qc.p(2 * np.pi * x / 2 ** (n - k), k)          # qubit k is bit k of y (little endian)
    qc.append(QFTGate(n).inverse(), range(n))
    return qc.decompose()


def qaoa(edges: list[tuple[int, int]], n: int, p: int, seed: int, name: str) -> QuantumCircuit:
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n, name=name)
    qc.h(range(n))
    for _ in range(p):
        gamma, beta = rng.uniform(0, np.pi), rng.uniform(0, np.pi)
        for i, j in edges:
            qc.rzz(2 * gamma, i, j)
        qc.rx(2 * beta, range(n))
    return qc


def qaoa_ring(n: int, p: int, seed: int) -> QuantumCircuit:
    return qaoa([(i, (i + 1) % n) for i in range(n)], n, p, seed, f"qaoa_ring_{n}q_p{p}")


def random_3_regular(n: int, seed: int) -> list[tuple[int, int]]:
    """Random 3-regular simple graph by the pairing model with rejection (n even, n >= 4)."""
    rng = np.random.default_rng(seed)
    while True:
        stubs = np.repeat(np.arange(n), 3)
        rng.shuffle(stubs)
        edges = {tuple(sorted((int(a), int(b)))) for a, b in zip(stubs[::2], stubs[1::2])}
        if len(edges) == 3 * n // 2 and all(a != b for a, b in edges):
            return sorted(edges)


def qaoa_3reg(n: int, p: int, seed: int) -> QuantumCircuit:
    return qaoa(random_3_regular(n, seed), n, p, seed, f"qaoa_3reg_{n}q_p{p}")


def random_layered(n: int, d: int, seed: int, p1: float = 0.6, p2: float = 0.7) -> QuantumCircuit:
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n, name=f"random_{n}q_d{d}")
    for _ in range(d):
        for q in range(n):
            if rng.random() < p1:
                qc.u(rng.uniform(0, np.pi), rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi), q)
        perm = rng.permutation(n)
        for i in range(0, n - 1, 2):
            if rng.random() < p2:
                qc.cx(int(perm[i]), int(perm[i + 1]))
    return qc


CIRCUITS = [
    ghz_chain(2), ghz_chain(5), ghz_chain(8), ghz_star(4), ghz_star(7), ghz_star(10),
    qft(3), qft(5), qft(8),
    qaoa_ring(4, 1, seed=41), qaoa_ring(8, 2, seed=82), qaoa_3reg(6, 1, seed=61), qaoa_3reg(8, 1, seed=81),
    qaoa_3reg(10, 1, seed=101),
    random_layered(3, 6, seed=306), random_layered(6, 8, seed=608), random_layered(8, 5, seed=805),
    random_layered(10, 4, seed=1004),
]


def main(out: str = OUT) -> list[str]:
    os.makedirs(out, exist_ok=True)
    paths = []
    for qc in CIRCUITS:
        qc = qc.copy()
        qc.measure_all()
        p = os.path.join(out, qc.name + ".qasm")
        with open(p, "w") as f:
            qasm3.dump(qc, f)
        paths.append(p)
    return paths


if __name__ == "__main__":
    for p in main(sys.argv[1] if len(sys.argv) > 1 else OUT):
        print(p)
