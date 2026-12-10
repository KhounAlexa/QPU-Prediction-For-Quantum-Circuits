"""Mechanism check for the idle-decay term (large-circuit objective 5).

For one circuit per cell (instance 0, transpiler seed 1) and each backend, compares the idle
time ESP charges (sum over active qubits of total duration - active time, i.e. until the end of
the circuit) with the delay time actually present on the active qubits of the asap-scheduled
mirror before each qubit's measurement, and the share of that delay time spent before the
qubit's first non-diagonal gate (while it is still in a computational-basis state, where
dephasing has no effect on a Z-basis outcome). Also gives the decay ESP would charge if it
counted only the scheduled pre-measurement delays at its own rate 1/min(T1, T2).

Usage (repository root):  .venv/bin/python research/esp_investigation/scripts/idle_check.py
Writes results/large/large_idle_check.csv.
"""
from __future__ import annotations

import math
import os

import pandas as pd

import _env  # noqa: F401
from benchmark_circuits import circuit_seed, layered_circuit, target_string
from log_esp import calib, gate_list, log_esp_circuit
from mirror import active_qubits, build_mirror, compile_unitary, schedule
from run_large import BACKENDS, backend_bundle

L10E = math.log10(math.e)


def esp_idle_seconds(mt, tab) -> float:
    gates, measured = gate_list(mt)
    t_end: dict = {}
    active: dict = {}
    for name, qargs in gates:
        if name == "barrier":
            sync = max((t_end.get(q, 0.0) for q in qargs), default=0.0)
            for q in qargs:
                t_end[q] = sync
            continue
        _, dur = tab["gates"][(name, qargs)]
        start = max(t_end.get(q, 0.0) for q in qargs)
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
    t_end = {q: t for q, t in t_end.items() if q in active}
    for q in measured:
        _, dur = tab["measure"][q]
        t_end[q] = t_end.get(q, 0.0) + dur
        active[q] = active.get(q, 0.0) + dur
    total = max(t_end.values())
    return sum(max(total - a, 0.0) for a in active.values())


def scheduled_delays(sched, tab, dt) -> tuple[float, float, float]:
    act = set(active_qubits(sched))
    pre = pre_z = dec = 0.0
    measured: set = set()
    touched: set = set()
    for inst in sched.data:
        name = inst.operation.name
        qs = [sched.find_bit(q).index for q in inst.qubits]
        if name == "measure":
            measured.add(qs[0])
            continue
        if name == "delay":
            q = qs[0]
            if q in measured or q not in act:
                continue
            t = inst.operation.duration * dt
            pre += t
            if q not in touched:
                pre_z += t
            dec -= t / tab["decay"][q] * L10E
            continue
        if name not in ("barrier", "x", "rz"):
            touched.update(qs)
    return pre, pre_z, dec


def main() -> None:
    rows = []
    for cls, folder in BACKENDS:
        bb = backend_bundle(cls)
        tab = calib(cls)
        dt = bb["backend"].target.dt
        for n in (16, 20, 25):
            for d in (1, 3, 10):
                u = layered_circuit(n, d, "B", circuit_seed("B", n, d, 0))
                s = target_string(n, d, 0)
                try:
                    uc, phys = compile_unitary(u, bb["Tf"], "B", 1)
                except Exception as exc:
                    rows.append({"backend": folder, "n": n, "d": d, "error": f"{type(exc).__name__}"[:60]})
                    continue
                mt = build_mirror(uc, phys, s, bb["Tf"], 1)
                esp = log_esp_circuit(mt, cls)
                sched = schedule(mt, bb["backend"], 1)
                pre, pre_z, dec = scheduled_delays(sched, tab, dt)
                rows.append({"backend": folder, "n": n, "d": d, "esp_idle_us": esp_idle_seconds(mt, tab) * 1e6,
                             "sched_delay_active_pre_meas_us": pre * 1e6, "ratio_esp_over_sched": esp_idle_seconds(mt, tab) / pre if pre else float("nan"),
                             "frac_delay_before_first_nondiag_gate": pre_z / pre if pre else float("nan"),
                             "log10_decay_ESP": esp["log10_decay"], "log10_decay_sched_delays_same_rate": dec})
                print(rows[-1], flush=True)
    out = os.path.join(_env.RESULTS, "large", "large_idle_check.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
