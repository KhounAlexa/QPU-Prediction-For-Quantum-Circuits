"""EF and ESP metrics for an already-compiled circuit on a device Target:

    EF  = prod_gates (1 - error_gate)                      expected fidelity
    ESP = EF * prod_q exp(-t_idle_q / min(T1_q, T2_q))     estimated success probability

Trimmed and corrected from mqt.predictor reward.py. The circuit must already be mapped to
the device's physical qubits (e.g. loaded from the transpiled/ folders). Measurements are
added automatically on the active qubits if the circuit has none.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from qiskit import ClassicalRegister

if TYPE_CHECKING:
    from qiskit import QuantumCircuit
    from qiskit.transpiler import Target

# Instructions that are neither gates nor measurements: no error, no active time.
_SKIP = frozenset({"barrier", "delay"})


def _active_qubits(qc: QuantumCircuit) -> list[int]:
    """Physical qubit indices that carry at least one gate or measurement."""
    return sorted({qc.find_bit(q).index for instr in qc.data
                   if instr.operation.name not in _SKIP for q in instr.qubits})


def _ensure_measurements(qc: QuantumCircuit) -> QuantumCircuit:
    """Return the circuit with a measurement on every active qubit.

    Compiled circuits loaded from disk have no measurements and are declared on all physical
    qubits up to the highest one used. Measuring only the active qubits avoids charging readout
    error and idle decay to qubits the circuit never touches. A circuit that already contains
    measurements is returned unchanged.
    """
    if any(instr.operation.name == "measure" for instr in qc.data):
        return qc
    used = _active_qubits(qc)
    qc = qc.copy()
    creg = ClassicalRegister(len(used), "meas")
    qc.add_register(creg)
    for k, q in enumerate(used):
        qc.measure(q, creg[k])
    return qc


def _gate_props(device: Target, gate: str, qargs: tuple[int, ...]):
    """Calibration (error, duration) for a gate on given qubits, validated."""
    try:
        props = device[gate][qargs]
    except KeyError:
        msg = f"No calibration for '{gate}' on qubits {qargs} in device {device.description}."
        raise KeyError(msg) from None
    if props is None or props.error is None or not 0.0 <= props.error <= 1.0:
        msg = f"Invalid error {getattr(props, 'error', None)!r} for '{gate}' on qubits {qargs}."
        raise ValueError(msg)
    if props.duration is None or props.duration < 0:
        msg = f"Invalid duration {getattr(props, 'duration', None)!r} for '{gate}' on qubits {qargs}."
        raise ValueError(msg)
    return props


def _qubit_decay_time(device: Target, q: int) -> float:
    """min(T1, T2) of a physical qubit, validated."""
    qp = device.qubit_properties[q] if device.qubit_properties is not None else None
    if qp is None or qp.t1 is None or qp.t2 is None or qp.t1 <= 0 or qp.t2 <= 0:
        msg = f"Missing or invalid T1/T2 for qubit {q} on device {device.description}."
        raise ValueError(msg)
    return min(qp.t1, qp.t2)


def _fidelity_and_active_time(qc: QuantumCircuit, device: Target) -> tuple[float, dict[int, float]]:
    """Shared loop: product of (1 - error) over all gates and measurements, and the time each
    physical qubit spends inside its own instructions. 'id' counts as a gate in both."""
    fidelity = 1.0
    active_time: dict[int, float] = {}
    for instr in qc.data:
        gate = instr.operation.name
        if gate in _SKIP:
            continue
        if len(instr.qubits) not in (1, 2):
            msg = f"Unsupported {len(instr.qubits)}-qubit instruction '{gate}'; expected a compiled circuit."
            raise ValueError(msg)
        qargs = tuple(qc.find_bit(q).index for q in instr.qubits)
        props = _gate_props(device, gate, qargs)
        fidelity *= 1.0 - props.error
        for q in qargs:
            active_time[q] = active_time.get(q, 0.0) + props.duration
    return fidelity, active_time


def expected_fidelity(qc: QuantumCircuit, device: Target, precision: int | None = None) -> float:
    """Expected fidelity: product of (1 - error) over every gate and measurement.

    Arguments:
        qc: The compiled circuit, mapped to the device's physical qubits.
        device: The device Target holding calibration data.
        precision: Optional number of decimals to round to. Default None keeps full precision.
    """
    qc = _ensure_measurements(qc)
    ef, _ = _fidelity_and_active_time(qc, device)
    if not 0.0 <= ef <= 1.0:
        msg = f"EF out of range: {ef!r}"
        raise ValueError(msg)
    return float(np.round(ef, precision)) if precision is not None else float(ef)


def estimated_success_probability(qc: QuantumCircuit, device: Target, precision: int | None = None) -> float:
    """Estimated success probability: EF times an idle-time decay factor per active qubit.

    The idle time of a qubit is the total circuit duration minus the time it spends in its own
    gates and measurement. The decay factor is exp(-t_idle / min(T1, T2)).

    Arguments:
        qc: The compiled circuit, mapped to the device's physical qubits.
        device: The device Target holding calibration data.
        precision: Optional number of decimals to round to. Default None keeps full precision.
    """
    qc = _ensure_measurements(qc)
    ef, active_time = _fidelity_and_active_time(qc, device)
    total = qc.estimate_duration(target=device)

    esp = ef
    for q, t_active in active_time.items():
        idle = total - t_active
        if idle < -1e-12:
            msg = f"Negative idle time {idle!r} on qubit {q}: active {t_active!r} > total {total!r}."
            raise ValueError(msg)
        idle = max(idle, 0.0)
        esp *= float(np.exp(-idle / _qubit_decay_time(device, q)))

    if not 0.0 <= esp <= ef <= 1.0:
        msg = f"Expected 0 <= ESP <= EF <= 1, got ESP={esp!r}, EF={ef!r}"
        raise ValueError(msg)
    return float(np.round(esp, precision)) if precision is not None else float(esp)
