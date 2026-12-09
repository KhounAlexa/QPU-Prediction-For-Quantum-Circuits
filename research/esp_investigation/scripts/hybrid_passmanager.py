"""Compilation for the two tracks (design sections 4.5 and 6).

Track A: preset level 3. Track B: hybrid pass manager = level-3 layout and routing stages with
level-0 init/translation/optimisation/scheduling stages, which keeps every rz at an exact
multiple of pi/2 so the compiled circuit stays Clifford gate by gate."""
from __future__ import annotations

import math

from qiskit import QuantumCircuit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

import _env  # noqa: F401


def level3_pm(target, seed: int):
    return generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=seed)


def hybrid_pm(target, seed: int):
    pm3 = generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=seed)
    pm = generate_preset_pass_manager(optimization_level=0, target=target, seed_transpiler=seed)
    pm.layout, pm.routing = pm3.layout, pm3.routing
    return pm


def nonclifford_rz(qc, tol: float = 1e-9) -> int:
    """Number of rz gates whose angle is not an integer multiple of pi/2."""
    n = 0
    for inst in qc.data:
        if inst.operation.name == "rz":
            k = float(inst.operation.params[0]) / (math.pi / 2)
            if abs(k - round(k)) > tol:
                n += 1
    return n


def to_named_clifford(qc) -> QuantumCircuit:
    """rz(k*pi/2) -> s / z / sdg (identity dropped); everything else copied. For the stabilizer
    method, which does not accept rz. Raises on a non-Clifford angle."""
    out = QuantumCircuit(*qc.qregs, *qc.cregs, name=qc.name)
    for inst in qc.data:
        if inst.operation.name == "rz":
            k = float(inst.operation.params[0]) / (math.pi / 2)
            if abs(k - round(k)) > 1e-9:
                raise ValueError(f"non-Clifford rz angle {inst.operation.params[0]}")
            k = round(k) % 4
            q = inst.qubits[0]
            if k == 1:
                out.s(q)
            elif k == 2:
                out.z(q)
            elif k == 3:
                out.sdg(q)
        else:
            out.append(inst.operation, inst.qubits, inst.clbits)
    return out
