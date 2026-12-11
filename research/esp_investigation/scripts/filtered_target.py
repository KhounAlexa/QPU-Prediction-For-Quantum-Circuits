"""Route R1 (design section 2): a Target rebuilt from the backend Target with every entry whose
calibration error >= 1 removed and all other values untouched, so the compiler cannot emit a
faulty gate. Plus the instruction-support and faulty-use assertions of section 4.3."""
from __future__ import annotations

from qiskit.transpiler import Target

import _env  # noqa: F401

NON_GATES = ("measure", "reset", "delay", "barrier")


def faulty_entries(T: Target) -> set[tuple[str, tuple[int, ...]]]:
    """(name, qargs) of every entry of T with error >= 1 (gates and measurements)."""
    out = set()
    for name in T.operation_names:
        for qargs, props in T[name].items():
            if qargs is not None and props is not None and props.error is not None and props.error >= 1:
                out.add((name, tuple(qargs)))
    return out


def filtered_target(T: Target) -> Target:
    new = Target(description=f"{T.description}-filtered", num_qubits=T.num_qubits, dt=T.dt,
                 granularity=T.granularity, min_length=T.min_length,
                 pulse_alignment=T.pulse_alignment, acquire_alignment=T.acquire_alignment,
                 qubit_properties=T.qubit_properties,
                 concurrent_measurements=T.concurrent_measurements)
    for name in T.operation_names:
        op, entries = T.operation_from_name(name), T[name]
        if None in entries:                                   # global instruction, no properties
            new.add_instruction(op, name=name)
            continue
        keep = {q: p for q, p in entries.items()
                if not (p is not None and p.error is not None and p.error >= 1)}
        new.add_instruction(op, keep, name=name)
    return new


def validate_circuit(qc, Tf: Target, faulty: set) -> dict:
    """Section 4.3: every non-barrier instruction supported by the filtered target, and no
    (name, qargs) from the faulty set of the original target."""
    unsupported, hits = [], []
    for inst in qc.data:
        name = inst.operation.name
        if name == "barrier":
            continue
        qargs = tuple(qc.find_bit(q).index for q in inst.qubits)
        if not Tf.instruction_supported(name, qargs):
            unsupported.append((name, qargs))
        if (name, qargs) in faulty:
            hits.append((name, qargs))
    return {"n_instructions": sum(1 for i in qc.data if i.operation.name != "barrier"),
            "n_unsupported": len(unsupported), "n_faulty_uses": len(hits),
            "unsupported_examples": str(unsupported[:3]), "faulty_examples": str(hits[:3])}


def faulty_uses(qc, faulty: set) -> int:
    return sum(1 for i in qc.data
               if (i.operation.name, tuple(qc.find_bit(q).index for q in i.qubits)) in faulty)


# ----------------------------------------------------------------------------- version 2 (idle-decay investigation)
DIAGONAL_1Q = ("rz", "id", "delay")


def unusable_qubits(T: Target) -> set[int]:
    """Qubits with no usable single-qubit gate: every 1-qubit gate that is not diagonal (rz) or
    the identity has error >= 1 or no calibration. The compiler cannot translate any
    single-qubit rotation on such a qubit, so it must not be laid out or routed through
    (Strasbourg qubit 72: x, sx, id all at error 1.0, rz and the ecr edges kept by version 1)."""
    usable: set[int] = set()
    for name in T.operation_names:
        if name in NON_GATES or name in DIAGONAL_1Q:
            continue
        for qargs, props in T[name].items():
            if qargs is not None and len(qargs) == 1 and props is not None and props.error is not None and props.error < 1:
                usable.add(qargs[0])
    return set(range(T.num_qubits)) - usable


def filtered_target_v2(T: Target) -> Target:
    """filtered_target plus: every entry (any instruction, any arity, either direction) that
    touches a qubit of unusable_qubits(T) is removed, so the qubit is isolated and has no
    instruction at all; the compiler can neither route through it nor place a logical qubit on it
    (any gate there would be unsupported). Global (None-keyed) instructions are kept."""
    bad = unusable_qubits(T)
    new = Target(description=f"{T.description}-filtered-v2", num_qubits=T.num_qubits, dt=T.dt,
                 granularity=T.granularity, min_length=T.min_length,
                 pulse_alignment=T.pulse_alignment, acquire_alignment=T.acquire_alignment,
                 qubit_properties=T.qubit_properties,
                 concurrent_measurements=T.concurrent_measurements)
    for name in T.operation_names:
        op, entries = T.operation_from_name(name), T[name]
        if None in entries:
            new.add_instruction(op, name=name)
            continue
        keep = {q: p for q, p in entries.items()
                if not (p is not None and p.error is not None and p.error >= 1)
                and not (bad & set(q))}
        if keep:
            new.add_instruction(op, keep, name=name)
    return new
