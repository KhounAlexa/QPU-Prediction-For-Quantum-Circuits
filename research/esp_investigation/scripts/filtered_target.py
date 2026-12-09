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
