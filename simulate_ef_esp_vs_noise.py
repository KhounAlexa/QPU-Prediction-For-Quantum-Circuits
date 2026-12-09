"""Experiment: is EF or ESP a better predictor of simulated execution quality?

For 30 circuits (2-12 qubits; shallow / medium / deep) x 3 fake backends x 4 optimization
levels, reuse the compiled circuits in transpiled/, compute EF and ESP with ef_esp_metrics.py,
run an ideal and a noisy (AerSimulator.from_backend) simulation with 10,000 shots, and record
the Hellinger fidelity between the two output distributions.

Usage:
    python simulate_ef_esp_vs_noise.py --sanity            # 3 circuits x 3 backends x level 2
    python simulate_ef_esp_vs_noise.py                     # full run (resumable), writes ef_esp_simulation_results.csv
    python simulate_ef_esp_vs_noise.py --list              # just print the 30 selected circuits
"""
import argparse
import csv
import glob
import os
import re
import time

import pandas as pd
from qiskit import qasm3, transpile
from qiskit.quantum_info import hellinger_fidelity
from qiskit_aer import AerSimulator

from calibration_data import get_backend
from ef_esp_metrics import _active_qubits, _ensure_measurements, estimated_success_probability, expected_fidelity

BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"), ("FakeNighthawk", "nighthawk")]
LEVELS = [0, 1, 2, 3]
SHOTS = 10_000
SEED = 1
OUT_CSV = "ef_esp_simulation_results.csv"
COLUMNS = ["circuit", "backend", "level", "n_qubits", "tier", "o_depth", "o_gates",
           "gate_count", "n_2q", "depth", "duration_us", "EF", "ESP", "hellinger_fidelity",
           "sim_method", "sim_time_s"]

_NAME = re.compile(r"^circuit_(\d+)q_(\d+)d_(\d+)g_\d+\.qasm$")


# ----------------------------------------------------------------------------- selection
DEPTH_TARGETS = {"shallow": None, "medium": 30, "deep": 100}   # None = minimum depth available


def select_circuits(n_qubits_range=range(2, 13), drop_medium_for=(5, 7, 11)) -> list[dict]:
    """30 circuits: shallow (minimum depth) and deep (depth closest to 100) for every qubit
    count 2..12, plus medium (depth closest to 30) for 8 of the 11 counts.

    Depth 100 is the practical ceiling for 'deep': the maximum-depth circuits (~500) compile
    to 25k-190k gates on the 127-qubit backends, which a 12-qubit density-matrix simulation
    cannot finish in reasonable time (see README/limitations)."""
    pool = {}
    for p in glob.glob("circuits/circuit_*.qasm"):
        m = _NAME.match(os.path.basename(p))
        if m:
            n, d, g = map(int, m.groups())
            pool.setdefault(n, []).append((d, g, os.path.basename(p)))
    chosen = []
    for n in n_qubits_range:
        lst = sorted(pool[n])
        for tier, target in DEPTH_TARGETS.items():
            if tier == "medium" and n in drop_medium_for:
                continue
            d, g, name = lst[0] if target is None else min(lst, key=lambda t: (abs(t[0] - target), t[1]))
            chosen.append({"circuit": name, "n_qubits": n, "tier": tier, "o_depth": d, "o_gates": g})
    return chosen


# ----------------------------------------------------------------------------- simulation
_SIMS = {}


def noisy_simulator(backend_cls: str) -> AerSimulator:
    """AerSimulator carrying the fake backend's noise model (gate errors, readout, T1/T2
    relaxation on gates and on delay instructions). Cached per backend."""
    if backend_cls not in _SIMS:
        _SIMS[backend_cls] = AerSimulator.from_backend(get_backend(backend_cls), seed_simulator=SEED)
    return _SIMS[backend_cls]


def schedule_in_place(qc, backend):
    """ASAP-schedule the compiled circuit (inserts delay instructions) without changing the
    physical qubit mapping. Raises if the active qubit set or 2-qubit gate count changes."""
    before_q = _active_qubits(qc)
    before_2q = sum(1 for i in qc.data if len(i.qubits) == 2)
    sched = transpile(qc, backend, scheduling_method="asap", optimization_level=0,
                      layout_method="trivial", routing_method="none", seed_transpiler=SEED)
    after_q = _active_qubits(sched)
    after_2q = sum(1 for i in sched.data if len(i.qubits) == 2)
    if before_q != after_q or before_2q != after_2q:
        msg = f"Scheduling changed the circuit: qubits {before_q}->{after_q}, 2q {before_2q}->{after_2q}"
        raise RuntimeError(msg)
    return sched


def simulate(qc_meas, backend_cls, backend):
    """Ideal and noisy counts for the same measured, scheduled compiled circuit."""
    sched = schedule_in_place(qc_meas, backend)
    t0 = time.perf_counter()
    ideal = AerSimulator(seed_simulator=SEED).run(sched, shots=SHOTS).result().get_counts()
    noisy_res = noisy_simulator(backend_cls).run(sched, shots=SHOTS).result()
    noisy = noisy_res.get_counts()
    dt = time.perf_counter() - t0
    method = noisy_res.results[0].metadata.get("method", "?")
    return hellinger_fidelity(ideal, noisy), method, dt


# ----------------------------------------------------------------------------- one row
def evaluate(entry: dict, backend_cls: str, folder: str, level: int) -> dict:
    backend = get_backend(backend_cls)
    T = backend.target
    qc = qasm3.load(f"transpiled/{folder}_level{level}/{entry['circuit']}")
    qc_meas = _ensure_measurements(qc)               # measurements on active qubits only

    ef = expected_fidelity(qc_meas, T)
    esp = estimated_success_probability(qc_meas, T)
    hf, method, dt = simulate(qc_meas, backend_cls, backend)

    gates = [i for i in qc.data if i.operation.name not in ("barrier", "delay", "measure")]
    return {
        **entry, "backend": folder, "level": level,
        "gate_count": len(gates), "n_2q": sum(1 for i in gates if len(i.qubits) == 2),
        "depth": qc.depth(), "duration_us": qc_meas.estimate_duration(target=T) * 1e6,
        "EF": ef, "ESP": esp, "hellinger_fidelity": hf, "sim_method": method, "sim_time_s": round(dt, 2),
    }


def run(entries, backends, levels, out_csv):
    done = set()
    if os.path.exists(out_csv):
        prev = pd.read_csv(out_csv)
        done = set(zip(prev.circuit, prev.backend, prev.level))
    new_file = not os.path.exists(out_csv)
    with open(out_csv, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new_file:
            w.writeheader()
        total = len(entries) * len(backends) * len(levels)
        k = 0
        for e in entries:
            for cls, folder in backends:
                for lvl in levels:
                    k += 1
                    if (e["circuit"], folder, lvl) in done:
                        continue
                    try:
                        row = evaluate(e, cls, folder, lvl)
                    except Exception as ex:                      # record failures, keep going
                        print(f"[{k}/{total}] FAILED {e['circuit']} {folder} L{lvl}: {type(ex).__name__}: {ex}", flush=True)
                        continue
                    w.writerow(row); f.flush()
                    print(f"[{k}/{total}] {e['circuit']:<32} {folder:<10} L{lvl}  "
                          f"EF={row['EF']:.3e} ESP={row['ESP']:.3e} HF={row['hellinger_fidelity']:.4f}  "
                          f"{row['sim_method']} {row['sim_time_s']}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sanity", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("-o", "--out", default=OUT_CSV)
    args = ap.parse_args()

    entries = select_circuits()
    if args.list:
        print(pd.DataFrame(entries).to_string(index=False)); raise SystemExit

    if args.sanity:
        pick = [e for e in entries if (e["n_qubits"], e["tier"]) in [(2, "shallow"), (8, "medium"), (12, "deep")]]
        run(pick, BACKENDS, [2], "ef_esp_simulation_sanity.csv")
    else:
        run(entries, BACKENDS, LEVELS, args.out)
