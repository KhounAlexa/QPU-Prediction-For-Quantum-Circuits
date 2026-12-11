"""Controlled idle circuits (idle-decay objectives 3 and 4): identical gates, different idle
durations and different quantum states during the idle period, on the exact Kraus model.

Single-qubit family on physical qubit q (gate list identical within a family; rz is free):
    family "x":  gates x, x            placements  pre:  delay, x, x        state |0> during idle
                                                   mid:  x, delay, x        state |1>
                                                   post: x, x, delay        state |0> (after the gates)
    family "h":  gates rz sx rz twice  (H up to phase)   pre / mid / post    states |0>, |+>, |0>
Two-qubit family on an edge (q0, q1):
    family "bell": H(q0), cx(q0, q1) ... cx, H       pre / mid / post    states |00>, (|00>+|11>)/sqrt2, |00>
Durations tau = 0, 1, 2, 5, 10, 20, 50, 100 us (rounded to 16 dt). Every circuit is transpiled
at level 0 on the device target with a trivial layout and asap scheduling, then simulated on the
density matrix with the exact model and the delay channel set to kraus / ad / pd / twirled / none
(twirled_noise.exact_noise_variant); readout errors on. The stored quantity is the probability of
the all-zero outcome on the measured qubits (the circuit is its own mirror).

Qubits per device: 6 usable qubits at the quantiles 0, .2, .4, .6, .8, 1 of T2/T1 plus the
qubit with the median min(T1, T2); edges: the 2q entries with the smallest, median and largest
error among edges whose qubits are usable.

Usage (repository root):  .venv/bin/python research/esp_investigation/scripts/run_controlled.py
Writes results/idle/controlled_rows.csv.
"""
from __future__ import annotations

import os
import time

import numpy as np
import pandas as pd
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

import _env  # noqa: F401
from calibration_data import get_backend
from filtered_target import unusable_qubits
from twirled_noise import exact_noise_variant, readout_matrices

BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg")]
TAUS_US = [0, 1, 2, 5, 10, 20, 50, 100]
IDLE_KINDS = ["kraus", "ad", "pd", "twirled", "none"]
PLACEMENTS = ["pre", "mid", "post"]
OUT = os.path.join(_env.RESULTS, "idle", "controlled_rows.csv")


def pick_qubits(T) -> list[int]:
    bad = unusable_qubits(T)
    qp = T.qubit_properties
    rows = [(q, p.t1, p.t2) for q, p in enumerate(qp) if q not in bad and p.t1 and p.t2 and np.isfinite(p.t1) and np.isfinite(p.t2)]
    df = pd.DataFrame(rows, columns=["q", "t1", "t2"])
    df["ratio"] = df.t2 / df.t1
    df["decay"] = np.minimum(df.t1, df.t2)
    chosen = []
    srt = df.sort_values("ratio").reset_index(drop=True)
    for f in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        chosen.append(int(srt.q.iloc[int(round(f * (len(srt) - 1)))]))
    med = df.iloc[(df.decay - df.decay.median()).abs().argsort().iloc[0]]
    chosen.append(int(med.q))
    return sorted(set(chosen))


def pick_edges(T) -> list[tuple[int, int]]:
    bad = unusable_qubits(T)
    name = "cx" if "cx" in T.operation_names else "ecr"
    ent = [(q, p.error) for q, p in T[name].items() if p is not None and p.error is not None and p.error < 1 and not (bad & set(q))]
    ent.sort(key=lambda x: x[1])
    return [tuple(int(i) for i in ent[k][0]) for k in (0, len(ent) // 2, len(ent) - 1)]


def controlled_circuit(T, family: str, placement: str, tau_dt: int, qubits: list[int]) -> QuantumCircuit:
    qc = QuantumCircuit(T.num_qubits, len(qubits))
    q0 = qubits[0]
    delay = lambda: [qc.delay(tau_dt, q, unit="dt") for q in qubits] if tau_dt > 0 else None  # noqa: E731
    if placement == "pre":
        delay()
    if family == "x":
        qc.x(q0); (placement == "mid") and delay(); qc.x(q0)
    elif family == "h":
        qc.rz(np.pi / 2, q0); qc.sx(q0); qc.rz(np.pi / 2, q0)
        (placement == "mid") and delay()
        qc.rz(np.pi / 2, q0); qc.sx(q0); qc.rz(np.pi / 2, q0)
    elif family == "bell":
        q1 = qubits[1]
        qc.rz(np.pi / 2, q0); qc.sx(q0); qc.rz(np.pi / 2, q0)
        qc.cx(q0, q1)
        (placement == "mid") and delay()
        qc.cx(q0, q1)
        qc.rz(np.pi / 2, q0); qc.sx(q0); qc.rz(np.pi / 2, q0)
    if placement == "post":
        delay()
    for k, q in enumerate(qubits):
        qc.measure(q, k)
    return qc


def success_probability(sched, qubits, nm) -> float:
    circ = QuantumCircuit(*sched.qregs, *sched.cregs)
    measured = set()
    for i in sched.data:
        name = i.operation.name
        qs = [sched.find_bit(q).index for q in i.qubits]
        if name == "measure":
            measured.add(qs[0]); continue
        if name == "delay" and qs[0] in measured:
            continue
        if name == "barrier":
            continue
        circ.append(i.operation, i.qubits, i.clbits)
    circ.save_probabilities_dict(qubits=list(qubits), label="p")
    res = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=1).run(circ, shots=1).result()
    p = res.data(0)["p"]
    n = len(qubits)
    vec = np.zeros(2 ** n)
    for k, v in p.items():
        vec[int(k, 16) if isinstance(k, str) and k.startswith("0x") else int(k, 2) if isinstance(k, str) else int(k)] = v
    ro = readout_matrices(nm, qubits)
    for k in range(n):
        t = vec.reshape([2] * n)
        ax = n - 1 - k
        vec = np.moveaxis(np.tensordot(t, ro[qubits[k]], axes=([ax], [0])), -1, ax).reshape(-1)
    return float(vec[0])


def main() -> None:
    rows = []
    t_start = time.perf_counter()
    for cls, folder in BACKENDS:
        b = get_backend(cls)
        T = b.target
        dt = T.dt
        qp = T.qubit_properties
        sets = [("x", [q]) for q in pick_qubits(T)] + [("h", [q]) for q in pick_qubits(T)] + [("bell", list(e)) for e in pick_edges(T)]
        for family, qubits in sets:
            for placement in PLACEMENTS:
                for tau in TAUS_US:
                    tau_dt = int(round(tau * 1e-6 / dt / 16)) * 16
                    qc = controlled_circuit(T, family, placement, tau_dt, qubits)
                    sched = transpile(qc, b, optimization_level=0, layout_method="trivial", routing_method="none",
                                      scheduling_method="asap", seed_transpiler=1)
                    gates = [i.operation.name for i in sched.data if i.operation.name not in ("delay", "barrier", "measure")]
                    for kind in IDLE_KINDS:
                        p = success_probability(sched, qubits, exact_noise_variant(cls, True, kind))
                        rows.append({"backend": folder, "family": family, "qubits": "-".join(map(str, qubits)), "placement": placement,
                                     "tau_us": tau, "tau_dt": tau_dt, "tau_actual_us": tau_dt * dt * 1e6, "idle_kind": kind, "P_success": p,
                                     "T1_us_q0": qp[qubits[0]].t1 * 1e6, "T2_us_q0": qp[qubits[0]].t2 * 1e6,
                                     "T1_us_q1": qp[qubits[1]].t1 * 1e6 if len(qubits) > 1 else np.nan,
                                     "T2_us_q1": qp[qubits[1]].t2 * 1e6 if len(qubits) > 1 else np.nan,
                                     "gate_list": "+".join(gates), "n_error_gates": sum(g != "rz" for g in gates),
                                     "sched_duration_us": sched.estimate_duration(target=T) * 1e6})
            print(f"{folder} {family} {qubits} done ({len(rows)} rows, {(time.perf_counter() - t_start) / 60:.1f} min)", flush=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print("wrote", OUT, len(rows), "rows")


if __name__ == "__main__":
    main()
