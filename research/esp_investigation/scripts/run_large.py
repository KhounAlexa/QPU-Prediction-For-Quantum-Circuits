"""Large-circuit investigation (approved after the extended pilot, 2026-12-10):

    widths 16, 20, 25; depths 1, 3, 10; 10 instances per cell; transpiler seeds 1, 2, 3;
    backends Hanoi, Brisbane, Sherbrooke, Strasbourg; Track B (Clifford) only; log-space ESP;
    stabilizer simulation with the Pauli-approximated model (NOT independently validated at
    these widths: the exact density-matrix anchor stops at n = 12, extended_pilot_report.md
    section 5).

Per (n, d, instance, seed, backend) the research-side pipeline of run_pilot.py is reused:
R1 compilation against the filtered target (hybrid pass manager), mirror construction and
checks, log-space ESP with the reference check, asap scheduling, and a 10,000-shot stabilizer
run of the scheduled mirror (stabilizer_pauli: gate errors + readout errors + twirled idle
relaxation). For transpiler seed 1 in the cells where the success probability is still
resolvable at this shot count (d <= 3 at every width, and (16, 10)) two ablated runs with the
same shots and simulator seed decompose the simulated success probability (objective 5):

    stab_gates_idle       gate errors + idle relaxation (readout errors removed)
    stab_gates_readout    gate errors + readout errors (idle relaxation removed)

Cost: the noisy stabilizer sampling is about 1.9e-6 CPU-s per (gate + delay) per shot
(single thread; the extended report's 2e-7 was wall time with 14 Aer threads), 300 s per row at
(25, 10), so the ablation is not run where every device returns zero successes anyway.
Tasks run in parallel processes (one thread each). Writes
results/large/pilot_circuits/, pilot_compiled_index.csv, pilot_ground_truth.csv,
pilot_failures.csv (same columns as the pilots plus `seed`). Analysis: large_analysis.py.

Usage (repository root):
    .venv/bin/python research/esp_investigation/scripts/run_large.py [--quick] [--workers 12] [--resume]
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")          # one thread per worker process
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
import multiprocessing as mp  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from qiskit import qasm3  # noqa: E402

import _env  # noqa: E402,F401
from benchmark_circuits import circuit_seed, layered_circuit, target_string  # noqa: E402
from calibration_data import get_backend  # noqa: E402
from filtered_target import faulty_entries, filtered_target, faulty_uses  # noqa: E402
from hybrid_passmanager import nonclifford_rz  # noqa: E402
from log_esp import check_reference, log_esp_circuit  # noqa: E402
from mirror import (active_qubits, bootstrap_metrics, build_mirror, compile_unitary, hamming_metrics,  # noqa: E402
                    mirror_checks, n2q, ngates, sample_histogram, schedule, wilson)
from twirled_noise import pauli_noise_variant  # noqa: E402

CONFIG = {
    "widths": [16, 20, 25], "depths": [1, 3, 10], "instances": 10, "seeds": [1, 2, 3], "shots": 10_000,
    "p1": 0.5, "p2": 0.5, "sim_seed": 1, "resolved_count": 10, "track": "B",
    "out_dir": os.path.join(_env.RESULTS, "large"),
}
BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg")]
VARIANTS = [("stabilizer_pauli", True, True), ("stab_gates_idle", False, True), ("stab_gates_readout", True, False)]


def ablation_cell(n: int, d: int, seed: int) -> bool:
    return seed == 1 and (d <= 3 or n == 16)
_BACK: dict[str, dict] = {}


def backend_bundle(cls: str) -> dict:
    if cls not in _BACK:
        b = get_backend(cls)
        T = b.target
        _BACK[cls] = {"backend": b, "T": T, "Tf": filtered_target(T), "faulty": faulty_entries(T)}
    return _BACK[cls]


def status_sampled(c: int, k: int) -> str:
    return "unresolved" if c == 0 else ("bounded" if c < k else "resolved")


def truth_row(base: dict, method: str, hist, shots: int, extra: dict) -> dict:
    m = hamming_metrics(np.asarray(hist))
    c = int(hist[0])
    lo, hi = wilson(c, shots)
    return {**base, "method": method, "shots": shots, **m, "hist": json.dumps([float(x) for x in hist]), **extra,
            "c": c, "SP_lo": lo, "SP_hi": hi, "status": status_sampled(c, CONFIG["resolved_count"]),
            **bootstrap_metrics(np.asarray(hist), seed=CONFIG["sim_seed"]),
            "approximation_validated": False}        # Pauli model not validated at n >= 16


def process(task: dict) -> dict:
    """One (n, d, instance, seed, backend) row; returns index / truth / failure records."""
    n, d, inst, seed, cls, folder = task["n"], task["d"], task["instance"], task["seed"], task["cls"], task["backend"]
    track = CONFIG["track"]
    key = {"track": track, "n": n, "d": d, "instance": inst, "seed": seed, "backend": folder}
    out = {"index": [], "truth": [], "failures": [], "log": []}
    log = out["log"].append
    bb = backend_bundle(cls)
    T, Tf, faulty, backend = bb["T"], bb["Tf"], bb["faulty"], bb["backend"]
    u = layered_circuit(n, d, track, circuit_seed(track, n, d, inst), CONFIG["p1"], CONFIG["p2"])
    s = target_string(n, d, inst)

    rec = {**key, "route": "R1", "compile_ok": False}
    try:
        t0 = time.perf_counter()
        uc, phys = compile_unitary(u, Tf, track, seed)
        rec.update({"compile_ok": True, "compile_time_s": time.perf_counter() - t0, "uc_n_2q": n2q(uc),
                    "uc_gate_count": ngates(uc), "uc_depth": uc.depth(), "uc_active_qubits": len(active_qubits(uc)),
                    "faulty_uses": faulty_uses(uc, faulty), "nonclifford_rz": nonclifford_rz(uc),
                    "initial_layout": json.dumps([int(q) for q in phys]),
                    "target_bits": "s" + "".join(str(int(b)) for b in s)})
        t0 = time.perf_counter()
        mt = build_mirror(uc, phys, s, Tf, seed)
        chk = mirror_checks(mt, uc, phys, s, Tf, faulty, track, seed)
        rec.update({"mirror_time_s": time.perf_counter() - t0, **chk})
        esp = log_esp_circuit(mt, cls)
        ref = check_reference(mt, cls, esp)
        rec.update(esp); rec.update(ref)
        t0 = time.perf_counter()
        sched = schedule(mt, backend, seed)
        rec.update({"schedule_time_s": time.perf_counter() - t0,
                    "n_delays": int(sched.count_ops().get("delay", 0)),
                    "sched_duration_us": sched.estimate_duration(target=T) * 1e6})
        rec["sched_duration_rel_diff"] = abs(rec["sched_duration_us"] - esp["duration_us"]) / rec["sched_duration_us"]
        rec["active_qubits_sched"] = len(active_qubits(sched))
        out["index"].append(rec)
        if not chk["all_checks_pass"]:
            out["failures"].append({**key, "route": "R1", "stage": "mirror_checks",
                                    "error": str({k: v for k, v in chk.items() if v is False})})
            log(f"mirror check FAILED {rec}")
            return out
    except Exception as exc:
        out["failures"].append({**key, "route": "R1", "stage": "compile/mirror", "error": f"{type(exc).__name__}: {exc}"[:300]})
        out["index"].append(rec)
        log("FAILED: " + traceback.format_exc().splitlines()[-1])
        return out

    base = {**key, "n_2q_mirror": n2q(mt), "gates_mirror": ngates(mt), "n_delays": rec["n_delays"],
            "log10_ESP": esp["log10_ESP"], "ESP": esp["ESP"], "active_qubits_sched": rec["active_qubits_sched"]}
    for method, ro, idle in VARIANTS:
        if method != "stabilizer_pauli" and not ablation_cell(n, d, seed):
            continue
        try:
            nm = pauli_noise_variant(cls, ro, idle)
            sh = sample_histogram(sched, phys, nm, CONFIG["shots"], "stabilizer", CONFIG["sim_seed"], s, clifford_named=True)
            out["truth"].append(truth_row(base, method, sh["hist"], CONFIG["shots"],
                                          {"sim_time_s": sh["sim_time_s"], "sim_qubits": sh["sim_qubits"], "sim_method": sh["sim_method"]}))
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": method, "error": f"{type(exc).__name__}: {exc}"[:300]})
    tr = [r for r in out["truth"] if r["method"] == "stabilizer_pauli"]
    if tr:
        log(f"2q={base['n_2q_mirror']} gates={base['gates_mirror']} compile={rec['compile_time_s']:.1f}s mirror={rec['mirror_time_s']:.1f}s "
            f"sim={tr[0]['sim_time_s']:.1f}s c={tr[0]['c']} SP={tr[0]['SP']:.4f} POL={tr[0]['POL']:.4f} log10ESP={esp['log10_ESP']:.3f} [{tr[0]['status']}]")
    return out


def task_list(cfg: dict) -> list[dict]:
    tasks = []
    for n in cfg["widths"]:
        for d in cfg["depths"]:
            for inst in range(cfg["instances"]):
                for seed in cfg["seeds"]:
                    for cls, folder in BACKENDS:
                        tasks.append({"n": n, "d": d, "instance": inst, "seed": seed, "cls": cls, "backend": folder})
    return sorted(tasks, key=lambda t: -(t["n"] * t["d"]))           # largest first for load balance


def write(out: dict, res: str) -> None:
    pd.DataFrame(out["index"]).to_csv(os.path.join(res, "pilot_compiled_index.csv"), index=False)
    pd.DataFrame(out["truth"]).to_csv(os.path.join(res, "pilot_ground_truth.csv"), index=False)
    pd.DataFrame(out["failures"], columns=["track", "n", "d", "instance", "seed", "backend", "route", "stage", "error"]
                 ).to_csv(os.path.join(res, "pilot_failures.csv"), index=False)


def main(quick: bool, workers: int, resume: bool) -> None:
    cfg = dict(CONFIG)
    res = cfg["out_dir"]
    circ_dir = os.path.join(res, "pilot_circuits")
    os.makedirs(circ_dir, exist_ok=True)
    if quick:
        cfg.update({"widths": [25], "depths": [10], "instances": 1, "seeds": [1]})
    manifest = []
    for n in cfg["widths"]:
        for d in cfg["depths"]:
            for inst in range(cfg["instances"]):
                seed = circuit_seed(cfg["track"], n, d, inst)
                u = layered_circuit(n, d, cfg["track"], seed, cfg["p1"], cfg["p2"])
                s = target_string(n, d, inst)
                fname = f"{cfg['track']}_n{n}_d{d}_i{inst}.qasm"
                qasm3.dump(u, open(os.path.join(circ_dir, fname), "w"))
                manifest.append({"track": cfg["track"], "n": n, "d": d, "instance": inst, "file": fname, "circuit_seed": seed,
                                 "p1": cfg["p1"], "p2": cfg["p2"], "logical_depth": u.depth(),
                                 "n_1q": sum(1 for i in u.data if len(i.qubits) == 1),
                                 "n_cx": sum(1 for i in u.data if len(i.qubits) == 2),
                                 "target_bits": "s" + "".join(str(int(b)) for b in s)})
    pd.DataFrame(manifest).to_csv(os.path.join(circ_dir, "manifest.csv"), index=False)

    out = {"index": [], "truth": [], "failures": []}
    tasks = task_list(cfg)
    if resume and os.path.exists(os.path.join(res, "pilot_compiled_index.csv")):
        idx = pd.read_csv(os.path.join(res, "pilot_compiled_index.csv"))
        gt = pd.read_csv(os.path.join(res, "pilot_ground_truth.csv"))
        fl = pd.read_csv(os.path.join(res, "pilot_failures.csv"))
        out = {"index": idx.to_dict("records"), "truth": gt.to_dict("records"), "failures": fl.to_dict("records")}
        done = {(int(r.n), int(r.d), int(r.instance), int(r.seed), r.backend) for r in idx.itertuples()}
        tasks = [t for t in tasks if (t["n"], t["d"], t["instance"], t["seed"], t["backend"]) not in done]
        print(f"resume: {len(done)} rows done, {len(tasks)} to go", flush=True)
    print(f"{len(tasks)} tasks, {workers} workers, {cfg['shots']} shots; ablation variants on seed 1, d <= 3 or (16, 10)", flush=True)
    t_start = time.perf_counter()
    n_done = 0
    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn")) as ex:
        futures = {ex.submit(process, t): t for t in tasks}
        for fut in as_completed(futures):
            t = futures[fut]
            tag = f"[n{t['n']} d{t['d']} i{t['instance']} s{t['seed']} {t['backend']}]"
            try:
                r = fut.result()
            except Exception as exc:                     # worker crash (e.g. memory)
                out["failures"].append({"track": cfg["track"], "n": t["n"], "d": t["d"], "instance": t["instance"], "seed": t["seed"],
                                        "backend": t["backend"], "route": "R1", "stage": "worker", "error": f"{type(exc).__name__}: {exc}"[:300]})
                print(tag, "WORKER FAILED", exc, flush=True)
                continue
            for k in ("index", "truth", "failures"):
                out[k].extend(r[k])
            for line in r["log"]:
                print(tag, line, flush=True)
            n_done += 1
            if n_done % 20 == 0 or n_done == len(tasks):
                write(out, res)
                el = (time.perf_counter() - t_start) / 60
                print(f"--- {n_done}/{len(tasks)} done, {el:.1f} min elapsed, ~{el / n_done * (len(tasks) - n_done):.1f} min left", flush=True)
    write(out, res)
    print(f"finished in {(time.perf_counter() - t_start) / 60:.1f} min; {len(out['index'])} compiled rows, "
          f"{len(out['truth'])} ground-truth rows, {len(out['failures'])} failure records", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="one (25, 10) instance, seed 1, four backends")
    ap.add_argument("--workers", type=int, default=13)
    ap.add_argument("--resume", action="store_true", help="skip rows already in the output CSVs")
    a = ap.parse_args()
    main(a.quick, a.workers, a.resume)
