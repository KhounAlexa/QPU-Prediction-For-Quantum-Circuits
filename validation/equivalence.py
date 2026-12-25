"""Randomized equivalence check for compilations the selector's unitary check skipped (more than
10 physical qubits involved, e.g. routing through ancilla qubits). The same aligned pair of
circuits as direct_esp_selector.circuit_io.check_equivalence is evolved on Haar-random input
states; the outputs must agree up to global phase on every state. A mismatch is certain
evidence of inequivalence; agreement on k random states is probabilistic evidence (a wrong
unitary passes with probability that vanishes exponentially in k)."""
from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector, random_statevector

from direct_esp_selector.circuit_io import aligned_pair


def randomized_equivalence(qc_in: QuantumCircuit, qc_out: QuantumCircuit, n_states: int = 4, seed: int = 0,
                           max_qubits: int = 20) -> str:
    pair = aligned_pair(qc_in, qc_out, max_qubits)
    if isinstance(pair, str):
        return pair
    ref, squeezed = pair
    rng = np.random.default_rng(seed)
    for _ in range(n_states):
        psi = random_statevector(2 ** ref.num_qubits, seed=int(rng.integers(2 ** 31)))
        if not psi.evolve(ref).equiv(psi.evolve(squeezed)):
            return "MISMATCH"
    return f"ok (randomized: {n_states} Haar-random states on {ref.num_qubits} qubits)"
