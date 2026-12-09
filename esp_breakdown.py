"""Debug the ESP calculation step by step for a compiled circuit.

Usage:
    python esp_breakdown.py transpiled/hanoi_level2/circuit_10q_100d_585g_3069.qasm FakeHanoiV2
    python esp_breakdown.py <qasm> <FakeBackend> [--all]   # --all also prints the 1-qubit gate list

Method 1 = idle time as the sum of padded delay instructions on each qubit (per-delay loop).
Method 2 = idle time as total circuit duration minus the qubit's active gate time (final block).
"""
import sys

import numpy as np
from qiskit import ClassicalRegister, qasm3, transpile

from calibration_data import get_backend
from ef_esp_metrics import estimated_success_probability, expected_fidelity


def measure_active(qc):
    """Add measurements only on qubits that carry at least one gate."""
    used = sorted({qc.find_bit(q).index for i in qc.data if i.operation.name != "barrier" for q in i.qubits})
    qc = qc.copy()
    qc.add_register(ClassicalRegister(len(used), "c"))
    for k, q in enumerate(used):
        qc.measure(q, k)
    return qc, used


def debug_esp(qasm_path, backend_name, show_gates=False):
    T = get_backend(backend_name).target
    qc, used = measure_active(qasm3.load(qasm_path))
    sched = transpile(qc, target=T, scheduling_method="asap", optimization_level=0)
    total = sched.estimate_duration(target=T)

    # --- gate and readout success, active time, delay time per qubit ---
    gate_success = readout_success = 1.0
    active = {q: 0.0 for q in used}
    delay = {q: 0.0 for q in used}
    for inst in sched.data:
        n = inst.operation.name
        qs = tuple(sched.find_bit(q).index for q in inst.qubits)
        if n == "barrier" or n == "id":
            continue
        if n == "delay":
            if qs[0] in delay:
                delay[qs[0]] += inst.operation.duration * T.dt
            continue
        err, dur = T[n][qs].error, T[n][qs].duration
        if n == "measure":
            readout_success *= 1 - err
        else:
            gate_success *= 1 - err
        for q in qs:
            active[q] += dur

    # --- idle time and decay by both methods ---
    rows, decay1, decay2 = [], 1.0, 1.0
    for q in used:
        qp = T.qubit_properties[q]
        tmin = min(qp.t1, qp.t2)
        idle1 = delay[q]
        idle2 = total - active[q]
        f1, f2 = np.exp(-idle1 / tmin), np.exp(-idle2 / tmin)
        decay1 *= f1
        decay2 *= f2
        rows.append((q, qp.t1 * 1e6, qp.t2 * 1e6, active[q] * 1e6, idle1 * 1e6, idle2 * 1e6, f1, f2))

    esp_before = gate_success * readout_success * decay1 * decay2
    esp_after = gate_success * readout_success * decay2

    print(f"\n=== {qasm_path}  on  {backend_name} ===")
    print(f"physical qubits used        : {used}")
    print(f"gate success factor         : {gate_success:.10f}")
    print(f"readout success factor      : {readout_success:.10f}")
    print(f"expected fidelity (EF)      : {gate_success * readout_success:.10f}   "
          f"[ef_esp_metrics.expected_fidelity = {expected_fidelity(qc, T, 15):.10f}]")
    print(f"total circuit duration      : {total * 1e6:.3f} us")
    print(f"\n{'qubit':>5} {'T1_us':>8} {'T2_us':>8} {'active_us':>10} {'idle1_us':>9} {'idle2_us':>9} "
          f"{'decay1':>12} {'decay2':>12}")
    for q, t1, t2, act, i1, i2, f1, f2 in rows:
        print(f"{q:>5} {t1:>8.1f} {t2:>8.1f} {act:>10.2f} {i1:>9.2f} {i2:>9.2f} {f1:>12.6e} {f2:>12.6e}")
    print(f"\nidle decay factor, method 1 : {decay1:.6e}   (sum of padded delays per qubit)")
    print(f"idle decay factor, method 2 : {decay2:.6e}   (total duration - active time)")
    print(f"ESP before fix (x both)     : {esp_before:.6e}")
    print(f"ESP after fix  (method 2)   : {esp_after:.6e}   "
          f"[ef_esp_metrics.estimated_success_probability = {estimated_success_probability(qc, T, 20):.6e}]")

    if show_gates:
        print("\n1-qubit gate list (name, qubit, error):")
        for inst in sched.data:
            if len(inst.qubits) == 1 and inst.operation.name not in ("delay", "barrier", "measure"):
                q = sched.find_bit(inst.qubits[0]).index
                print(f"  {inst.operation.name:<4} q{q:<4} {T[inst.operation.name][(q,)].error}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    debug_esp(sys.argv[1], sys.argv[2], show_gates="--all" in sys.argv)
