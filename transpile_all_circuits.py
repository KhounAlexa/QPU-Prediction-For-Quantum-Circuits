"""Transpile the OpenQASM 3 circuits in ./circuits against IBM fake backends at every
optimization level, saving each transpiled circuit to <root>/<backend>_level<L>/<circuit>.qasm
and a metrics.csv per folder.

Usage:
    python transpile_all_circuits.py                 # first 5 circuits, all backends, levels 0-3
    python transpile_all_circuits.py -n 0            # every circuit
    python transpile_all_circuits.py -b FakeHanoiV2 -L 2 3
    python transpile_all_circuits.py -r out_dir      # change output root (default: transpiled/)
Already-transpiled circuits are skipped, so a run can be resumed.
"""
import argparse
import glob
import math
import os
import time

import pandas as pd
from qiskit import qasm3, transpile

from calibration_data import get_backend, processor_name

# The three backends used in device.py.
# Note: IBM warns that FakeNighthawk's error values are placeholders, not measured.
DEFAULT_BACKENDS = [
    "FakeHanoiV2",     # 27q  Falcon r5.11
    "FakeBrisbane",    # 127q Eagle r3
    "FakeNighthawk",   # 120q Nighthawk r1
]
DEFAULT_LEVELS = [0, 1, 2, 3]


def load_circuit(path: str):
    with open(path) as f:
        return qasm3.loads(f.read())


def folder_name(backend, level: int) -> str:
    """'fake_brisbane' + 2 -> 'brisbane_level2'."""
    return f"{backend.name.removeprefix('fake_')}_level{level}"


def circuit_metrics(qc) -> dict:
    """Depth, size, and gate counts by arity (works for custom gates like cu3, rxx)."""
    skip = {"measure", "barrier", "delay"}
    n_1q = n_2q = 0
    for inst in qc.data:
        if inst.operation.name in skip:
            continue
        if len(inst.qubits) >= 2:
            n_2q += 1
        else:
            n_1q += 1
    return {"depth": qc.depth(), "size": qc.size(), "n_2q": n_2q, "n_1q": n_1q}


def estimated_error(tqc, backend) -> float:
    """1 - prod(1 - gate_error) over all transpiled gates, using the backend's calibration.
    Gates with no reported error (e.g. rz, delay) count as 0."""
    target = backend.target
    log_success = 0.0
    for inst in tqc.data:
        name = inst.operation.name
        if name in ("barrier", "measure", "delay"):
            continue
        qargs = tuple(tqc.find_bit(q).index for q in inst.qubits)
        props = target.get(name, {}).get(qargs)
        err = getattr(props, "error", None)
        if err:
            if err >= 1.0:          # IBM flags faulty gates with error = 1.0
                return 1.0
            log_success += math.log1p(-err)
    return 1.0 - math.exp(log_success)


def transpile_one(qc, backend, optimization_level=1, seed=42):
    """Return (transpiled circuit, metrics dict)."""
    t0 = time.perf_counter()
    tqc = transpile(qc, backend, optimization_level=optimization_level, seed_transpiler=seed)
    dt = time.perf_counter() - t0

    m = circuit_metrics(tqc)
    try:
        duration_us = tqc.estimate_duration(backend.target) * 1e6
    except Exception:
        duration_us = None

    used = sorted({tqc.find_bit(q).index for inst in tqc.data for q in inst.qubits})
    return tqc, {
        "backend": backend.name,
        "processor": processor_name(backend),
        "level": optimization_level,
        "t_depth": m["depth"],
        "t_size": m["size"],
        "t_2q": m["n_2q"],
        "t_1q": m["n_1q"],
        "duration_us": duration_us,
        "est_error": estimated_error(tqc, backend),
        "phys_qubits": " ".join(map(str, used)),
        "transpile_s": round(dt, 3),
    }


def run(circuit_paths, backend_names, levels, root="transpiled", seed=42, log_every=50):
    backends = {n: get_backend(n) for n in backend_names}

    # one output folder + metrics list per (backend, level)
    jobs = []
    for b in backends.values():
        for lvl in levels:
            out_dir = os.path.join(root, folder_name(b, lvl))
            os.makedirs(out_dir, exist_ok=True)
            jobs.append((b, lvl, out_dir, []))

    t_start = time.perf_counter()
    for i, path in enumerate(circuit_paths, 1):
        fname = os.path.basename(path)
        qc = None
        for b, lvl, out_dir, rows in jobs:
            out_path = os.path.join(out_dir, fname)
            if os.path.exists(out_path):
                continue                      # resume support
            if qc is None:
                qc = load_circuit(path)
                orig = circuit_metrics(qc)
            tqc, r = transpile_one(qc, b, lvl, seed)
            with open(out_path, "w") as f:
                qasm3.dump(tqc, f)
            rows.append({"circuit": fname, "n_qubits": qc.num_qubits,
                         "o_depth": orig["depth"], "o_size": orig["size"], "o_2q": orig["n_2q"], **r})

        if i % log_every == 0 or i == len(circuit_paths):
            elapsed = time.perf_counter() - t_start
            print(f"[{i}/{len(circuit_paths)}] {elapsed:.0f}s elapsed", flush=True)
            _flush_metrics(jobs)

    _flush_metrics(jobs)
    all_rows = [r for *_, rows in jobs for r in rows]
    return pd.DataFrame(all_rows)


def _flush_metrics(jobs):
    """Append new rows to each folder's metrics.csv and clear the buffer."""
    for _, _, out_dir, rows in jobs:
        if not rows:
            continue
        csv = os.path.join(out_dir, "metrics.csv")
        pd.DataFrame(rows).to_csv(csv, mode="a", header=not os.path.exists(csv), index=False)
        rows.clear()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=5, help="number of circuits (0 = all)")
    ap.add_argument("-b", "--backends", nargs="+", default=DEFAULT_BACKENDS)
    ap.add_argument("-L", "--levels", nargs="+", type=int, default=DEFAULT_LEVELS)
    ap.add_argument("-r", "--root", default="transpiled", help="output root folder")
    args = ap.parse_args()

    paths = sorted(glob.glob("circuits/*.qasm"))
    if args.n:
        paths = paths[: args.n]

    run(paths, args.backends, args.levels, args.root)

    for b in args.backends:
        for lvl in args.levels:
            d = os.path.join(args.root, folder_name(get_backend(b), lvl))
            n = len(glob.glob(os.path.join(d, "*.qasm")))
            print(f"{d:<40} {n} circuits")
