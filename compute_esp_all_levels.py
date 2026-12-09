"""Compute ESP (and EF) for every compiled circuit on every backend at optimization levels 0-3.

Reads the compiled circuits in transpiled/<backend>_level<L>/<circuit>.qasm and writes one row per
(circuit, backend, level) to esp_all_levels.csv.

The compiled files hold 2.7 billion gates in total, which qiskit's QASM 3 parser would need weeks
to read. They are written by qiskit in a fixed form (one `name(params) $q, $q;` per line, hardware
qubits, no barriers/delays/measurements), so this script reads them with a small line parser and
applies the same formulas as ef_esp_metrics.py:

    EF  = prod_gates (1 - error) * prod_active_qubits (1 - readout_error)
    ESP = EF * prod_active_qubits exp(-idle_q / min(T1_q, T2_q))
    idle_q = total_duration - active_time_q,  total_duration = ASAP critical path incl. measurement

`--check` verifies the fast path against ef_esp_metrics.py on a sample of circuits.

Usage:
    python compute_esp_all_levels.py                 # every circuit, all cores (resumable)
    python compute_esp_all_levels.py -n 20           # first 20 circuits (quick test)
    python compute_esp_all_levels.py --check -n 10   # compare fast path with ef_esp_metrics.py
    python compute_esp_all_levels.py --wide          # also write esp_all_levels_wide.csv
    python compute_esp_all_levels.py -j 4 -o out.csv # 4 workers, other output file
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import re
import time
from multiprocessing import Pool

import pandas as pd

from calibration_data import get_backend

BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"), ("FakeNighthawk", "nighthawk"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg"), ("FakeTorino", "torino"),
            ("FakeFez", "fez"), ("FakeBoston", "boston")]
LEVELS = [0, 1, 2, 3]
CIRCUITS_DIR = "circuits"
TRANSPILED_DIR = "transpiled"
OUT_CSV = "esp_all_levels.csv"
COLUMNS = ["circuit", "backend", "level", "n_qubits", "gate_count", "n_1q", "n_2q",
           "depth", "duration_us", "EF", "ESP"]

_QUBITS = re.compile(r"\$(\d+)")
_SKIP_PREFIXES = ("OPENQASM", "include", "qubit", "bit", "//", "gate ", "  ", "}", "\n")


# ----------------------------------------------------------------------------- calibration tables
def calibration_tables(backend_cls: str) -> dict:
    """Per-backend lookup tables: gate (error, duration), readout (error, duration), decay time."""
    target = get_backend(backend_cls).target
    gates: dict[tuple, tuple[float, float]] = {}
    for name in target.operation_names:
        if name in ("measure", "reset", "delay", "barrier"):
            continue
        for qargs, props in target[name].items():
            if props is not None and props.error is not None and props.duration is not None:
                gates[(name, qargs)] = (props.error, props.duration)
    measure = {q[0]: (p.error, p.duration) for q, p in target["measure"].items()}
    decay = {q: min(qp.t1, qp.t2) for q, qp in enumerate(target.qubit_properties)}
    return {"gates": gates, "measure": measure, "decay": decay}


_TABLES: dict[str, dict] = {}


def tables(backend_cls: str) -> dict:
    if backend_cls not in _TABLES:
        _TABLES[backend_cls] = calibration_tables(backend_cls)
    return _TABLES[backend_cls]


# ----------------------------------------------------------------------------- fast QASM reader
def read_gates(path: str) -> list[tuple[str, tuple[int, ...]]]:
    """(gate name, physical qubits) for every gate line of a qiskit-written compiled QASM 3 file."""
    gates = []
    with open(path) as f:
        for line in f:
            if line.startswith(_SKIP_PREFIXES):            # header, comments, gate definitions
                continue
            name = line.split("(", 1)[0].split(" ", 1)[0]
            if name in ("barrier", "delay", "measure"):
                raise ValueError(f"unexpected '{name}' in {path}")
            gates.append((name, tuple(int(q) for q in _QUBITS.findall(line))))
    return gates


def ef_esp_fast(gates, tab: dict) -> dict:
    """EF, ESP, depth and duration of a compiled gate list with measurements on active qubits."""
    log_ef = 0.0
    t_end: dict[int, float] = {}      # ASAP finish time per qubit
    active: dict[int, float] = {}     # time spent inside own gates per qubit
    n_2q = 0
    depth: dict[int, int] = {}
    for name, qargs in gates:
        try:
            err, dur = tab["gates"][(name, qargs)]
        except KeyError:
            raise KeyError(f"No calibration for '{name}' on qubits {qargs}") from None
        if err >= 1.0:
            log_ef = -math.inf
        else:
            log_ef += math.log1p(-err)
        start = max(t_end.get(q, 0.0) for q in qargs)
        layer = max(depth.get(q, 0) for q in qargs) + 1
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
            depth[q] = layer
        if len(qargs) == 2:
            n_2q += 1

    # measurements on the active qubits
    for q in active:
        err, dur = tab["measure"][q]
        log_ef += math.log1p(-err) if err < 1.0 else -math.inf
        t_end[q] += dur
        active[q] += dur
    total = max(t_end.values(), default=0.0)

    log_esp = log_ef
    for q, t_active in active.items():
        log_esp -= max(total - t_active, 0.0) / tab["decay"][q]

    ef = math.exp(log_ef) if log_ef > -math.inf else 0.0
    esp = math.exp(log_esp) if log_esp > -math.inf else 0.0
    return {"gate_count": len(gates), "n_1q": len(gates) - n_2q, "n_2q": n_2q,
            "depth": max(depth.values(), default=0), "duration_us": total * 1e6, "EF": ef, "ESP": esp}


# ----------------------------------------------------------------------------- rows
def list_circuits(n: int = 0) -> list[str]:
    names = sorted(f for f in os.listdir(CIRCUITS_DIR) if f.endswith(".qasm"))
    return names[:n] if n else names


def n_qubits_from_name(circuit: str) -> int:
    """Logical qubit count from the file name, e.g. ghz_chain_5q_...qasm -> 5."""
    for part in circuit.split("_"):
        if part.endswith("q") and part[:-1].isdigit():
            return int(part[:-1])
    return -1


def compiled_path(circuit: str, backend_folder: str, level: int) -> str:
    return os.path.join(TRANSPILED_DIR, f"{backend_folder}_level{level}", circuit)


def esp_row(circuit: str, backend_cls: str, backend_folder: str, level: int) -> dict:
    gates = read_gates(compiled_path(circuit, backend_folder, level))
    return {"circuit": circuit, "backend": backend_folder, "level": level,
            "n_qubits": n_qubits_from_name(circuit), **ef_esp_fast(gates, tables(backend_cls))}


def circuit_rows(circuit: str) -> list[dict | str]:
    """All 12 rows of one circuit; a failed row is returned as an error string."""
    out: list[dict | str] = []
    for backend_cls, folder in BACKENDS:
        for level in LEVELS:
            try:
                out.append(esp_row(circuit, backend_cls, folder, level))
            except Exception as exc:
                out.append(f"FAILED {circuit} {folder} L{level}: {exc!r}")
    return out


def run(circuits: list[str], out_csv: str = OUT_CSV, workers: int | None = None) -> None:
    """Compute every (circuit, backend, level) row not yet in out_csv and append it."""
    done: set = set()
    if os.path.exists(out_csv):
        prev = pd.read_csv(out_csv)
        done = set(zip(prev.circuit, prev.backend, prev.level))
    todo = [c for c in circuits if any((c, f, l) not in done for _, f in BACKENDS for l in LEVELS)]
    new_file = not os.path.exists(out_csv)
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(todo)} circuits to do ({len(circuits) - len(todo)} already done), {workers} workers")

    t0, n_fail = time.perf_counter(), 0
    with open(out_csv, "a", newline="") as f, Pool(workers) as pool:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new_file:
            w.writeheader()
        for k, rows in enumerate(pool.imap(circuit_rows, todo, chunksize=4), 1):
            for r in rows:
                if isinstance(r, str):
                    n_fail += 1
                    print(r, flush=True)
                elif (r["circuit"], r["backend"], r["level"]) not in done:
                    w.writerow(r)
            if k % 200 == 0:
                f.flush()
                dt = time.perf_counter() - t0
                print(f"[{k}/{len(todo)}] {dt:.0f}s, eta {dt / k * (len(todo) - k) / 60:.0f} min", flush=True)
    print(f"done: {len(todo)} circuits, {n_fail} failed rows, {time.perf_counter() - t0:.0f}s -> {out_csv}")


def to_wide(long_csv: str = OUT_CSV, wide_csv: str | None = None) -> pd.DataFrame:
    """One row per circuit, one ESP column per backend/level (e.g. ESP_hanoi_L2), plus the best."""
    df = pd.read_csv(long_csv)
    wide = df.pivot_table(index=["circuit", "n_qubits"], columns=["backend", "level"], values="ESP")
    wide.columns = [f"ESP_{b}_L{l}" for b, l in wide.columns]
    wide = wide.reset_index()
    wide["best_backend_level"] = wide.filter(like="ESP_").idxmax(axis=1).str.removeprefix("ESP_")
    if wide_csv:
        wide.to_csv(wide_csv, index=False)
    return wide


# ----------------------------------------------------------------------------- verification
def check(circuits: list[str], tol: float = 1e-9) -> bool:
    """Compare the fast path with ef_esp_metrics.py (qiskit parser) on the given circuits."""
    from qiskit import qasm3
    from ef_esp_metrics import _ensure_measurements, estimated_success_probability, expected_fidelity

    ok = True
    for c in circuits:
        for backend_cls, folder in BACKENDS:
            target = get_backend(backend_cls).target
            for level in LEVELS:
                fast = esp_row(c, backend_cls, folder, level)
                qc = _ensure_measurements(qasm3.load(compiled_path(c, folder, level)))
                ref = {"EF": expected_fidelity(qc, target), "ESP": estimated_success_probability(qc, target),
                       "duration_us": qc.estimate_duration(target=target) * 1e6,
                       "depth": qc.depth(filter_function=lambda i: i.operation.name != "measure")}
                bad = [k for k in ref if not math.isclose(fast[k], ref[k], rel_tol=tol, abs_tol=1e-300)]
                flag = "OK " if not bad else "MISMATCH"
                ok &= not bad
                print(f"{flag} {c:36s} {folder:9s} L{level} EF {fast['EF']:.6e}/{ref['EF']:.6e} "
                      f"ESP {fast['ESP']:.6e}/{ref['ESP']:.6e} dur {fast['duration_us']:.3f}/{ref['duration_us']:.3f} "
                      f"depth {fast['depth']}/{ref['depth']}" + (f"  <- {bad}" if bad else ""))
    print("ALL OK" if ok else "SOME MISMATCHES")
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=0, help="number of circuits (0 = all)")
    ap.add_argument("-o", default=OUT_CSV, help="output csv")
    ap.add_argument("-j", type=int, default=None, help="worker processes (default: cores - 1)")
    ap.add_argument("--wide", action="store_true", help="also write the wide table")
    ap.add_argument("--check", action="store_true", help="verify against ef_esp_metrics.py, no output")
    ap.add_argument("--sample", action="store_true", help="with --check: spread the sample over families/sizes")
    a = ap.parse_args()
    if a.check:
        names = list_circuits()
        if a.sample:
            names = names[:: max(1, len(names) // max(a.n, 1))][: a.n or 10]
        else:
            names = names[: a.n or 3]
        check(names)
    else:
        run(list_circuits(a.n), a.o, a.j)
        if a.wide:
            to_wide(a.o, a.o.replace(".csv", "_wide.csv"))
