"""Circuit input: OpenQASM 2 or 3 loading, static features, device compatibility and the
small-circuit equivalence check used after compilation."""
from __future__ import annotations

import re

from qiskit import QuantumCircuit, qasm2, qasm3
from qiskit.circuit import ControlFlowOp, Gate
from qiskit.quantum_info import Operator

NON_GATE = {"barrier", "measure", "reset", "delay"}


# ----------------------------------------------------------------------------- loading
def load_circuit(path: str) -> QuantumCircuit:
    """Load an OpenQASM 2 or 3 file (version read from the OPENQASM header)."""
    with open(path) as f:
        text = f.read()
    m = re.search(r"OPENQASM\s+(\d)", text)
    if m is None:
        raise ValueError(f"{path}: no OPENQASM header")
    if m.group(1) == "2":
        return qasm2.loads(text, custom_instructions=qasm2.LEGACY_CUSTOM_INSTRUCTIONS)
    if m.group(1) == "3":
        return qasm3.loads(text)
    raise ValueError(f"{path}: unsupported OPENQASM version {m.group(1)}")


# ----------------------------------------------------------------------------- features
def circuit_features(qc: QuantumCircuit) -> dict:
    """Width (qubits touched by at least one instruction), depth and gate counts."""
    used, counts, n_1q, n_2q, n_multi, n_meas = set(), {}, 0, 0, 0, 0
    for inst in qc.data:
        name = inst.operation.name
        if name == "barrier":
            continue
        used.update(qc.find_bit(q).index for q in inst.qubits)
        if name == "measure":
            n_meas += 1
            continue
        if name in NON_GATE:
            counts[name] = counts.get(name, 0) + 1
            continue
        counts[name] = counts.get(name, 0) + 1
        k = len(inst.qubits)
        n_1q += k == 1
        n_2q += k == 2
        n_multi += k > 2
    return {"declared_qubits": qc.num_qubits, "width": len(used),
            "depth": qc.depth(filter_function=lambda i: i.operation.name not in ("barrier", "measure")),
            "gate_count": n_1q + n_2q + n_multi, "n_1q": n_1q, "n_2q": n_2q, "n_multi_qubit": n_multi,
            "n_measure": n_meas, "ops": dict(sorted(counts.items()))}


# ----------------------------------------------------------------------------- compatibility
def unsupported_operations(qc: QuantumCircuit, native_ops: set[str], allow: set[str]) -> list[str]:
    """Instruction names the compiler cannot translate for a device whose native operations are
    native_ops and which additionally accepts `allow` (measure, barrier, ...). A gate with a
    known definition or matrix is translatable; opaque gates, control flow and anything else are
    not."""
    bad = []
    for inst in qc.data:
        op, name = inst.operation, inst.operation.name
        if name in native_ops or name in allow:
            continue
        if isinstance(op, ControlFlowOp):
            bad.append(f"{name} (control flow)")
        elif isinstance(op, Gate):
            try:
                translatable = op.definition is not None or op.to_matrix() is not None
            except Exception:
                translatable = False
            if not translatable:
                bad.append(f"{name} (opaque gate, no definition)")
        else:
            bad.append(f"{name} (non-unitary instruction)")
    return sorted(set(bad))


def check_compatibility(qc: QuantumCircuit, feats: dict, prof) -> list[str]:
    """Reasons the circuit cannot be run on the profile's device; empty when compatible."""
    reasons = []
    if feats["width"] > prof.num_qubits:
        reasons.append(f"circuit uses {feats['width']} qubits, device has {prof.num_qubits}")
    allow = {"measure", "barrier"}
    if prof.technology == "superconducting":
        allow |= {"delay"}
    unsupported = unsupported_operations(qc, set(prof.native_gates), allow)
    if unsupported:
        reasons.append("unsupported operations: " + ", ".join(unsupported))
    if prof.technology == "trapped_ion" and _has_mid_circuit_measure(qc):
        reasons.append("mid-circuit measurement: support on this device is not documented in the profile")
    return reasons


def _has_mid_circuit_measure(qc: QuantumCircuit) -> bool:
    measured = set()
    for inst in qc.data:
        qs = {qc.find_bit(q).index for q in inst.qubits}
        if inst.operation.name == "measure":
            measured |= qs
        elif inst.operation.name != "barrier" and measured & qs:
            return True
    return False


# ----------------------------------------------------------------------------- equivalence
def check_equivalence(qc_in: QuantumCircuit, qc_out: QuantumCircuit, max_qubits: int = 10) -> str:
    """Unitary equivalence of a compiled circuit with its input, up to global phase and the
    compiler's qubit layout and final permutation. The compiled circuit is squeezed onto the
    physical qubits it touches, so a 127-qubit device circuit is checked on a few qubits.
    Returns 'ok', 'MISMATCH' or 'skipped: <reason>'."""
    pair = aligned_pair(qc_in, qc_out, max_qubits)
    if isinstance(pair, str):
        return pair
    ref, squeezed = pair
    return "ok" if Operator(ref).equiv(Operator(squeezed)) else "MISMATCH"


def aligned_pair(qc_in: QuantumCircuit, qc_out: QuantumCircuit, max_qubits: int = 10):
    """(reference, squeezed) circuits on the same small qubit set whose unitaries must agree up to
    global phase: the input composed on the initial layout plus swaps undoing the final
    permutation, and the compiled circuit squeezed onto the qubits it touches. Returns a
    'skipped: <reason>' string when the pair cannot be built within max_qubits."""
    a = qc_in.remove_final_measurements(inplace=False)
    b = qc_out.remove_final_measurements(inplace=False)
    for c in (a, b):
        for inst in c.data:
            if inst.operation.name != "barrier" and not isinstance(inst.operation, Gate):
                return f"skipped: non-unitary instruction '{inst.operation.name}'"
    n = a.num_qubits
    layout = qc_out.layout
    if layout is None:
        if b.num_qubits != n:
            return "skipped: no layout information and different sizes"
        init = fin = list(range(n))
    else:
        init = list(layout.initial_index_layout(filter_ancillas=False))
        fin = list(layout.final_index_layout(filter_ancillas=False))
    active = {b.find_bit(q).index for inst in b.data if inst.operation.name != "barrier" for q in inst.qubits}
    keep = sorted(active | {init[v] for v in range(n)} | {fin[v] for v in range(n)})
    if len(keep) > max_qubits:
        return f"skipped: {len(keep)} qubits > {max_qubits}"
    s = {p: i for i, p in enumerate(keep)}
    m = len(keep)
    squeezed = QuantumCircuit(m)
    for inst in b.data:
        if inst.operation.name == "barrier":
            continue
        squeezed.append(inst.operation, [s[b.find_bit(q).index] for q in inst.qubits])
    ref = QuantumCircuit(m)
    ref.compose(a, qubits=[s[init[v]] for v in range(n)], inplace=True)
    perm = list(range(m))
    for v in range(len(init)):
        if init[v] in s and fin[v] in s:
            perm[s[init[v]]] = s[fin[v]]
        elif (init[v] in s) != (fin[v] in s):
            return "skipped: the final permutation leaves the active qubit set"
    for i in range(m):                     # realise 'state at i ends at perm[i]' with swaps
        while perm[i] != i:
            j = perm[i]
            ref.swap(i, j)
            perm[i], perm[j] = perm[j], j
    return ref, squeezed
