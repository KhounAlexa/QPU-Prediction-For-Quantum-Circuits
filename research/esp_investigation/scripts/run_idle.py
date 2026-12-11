"""Idle-decay mechanism validation on the existing n = 4, 8, 12 circuits (approved 2026-12-11).

Every compiled (track, n, d, instance, backend) row of the pilot (n 4, 8; d 10, 30; 2 instances)
and of the extended pilot (n 8, 12; d 1, 3, 10; 5 instances), both tracks, transpiler seed 1,
is regenerated bit for bit (same circuit seeds, same filtered target, same hybrid / level-3 pass
manager, same mirror and asap schedule) and checked against the stored index (log10_ESP, gate
count). For each row:

  idle accounting (objective 2)   ESP's idle per active qubit (until the end of the circuit)
                                  against the delays actually scheduled before the qubit's
                                  measurement; log10 decay at ESP's own rate on both.
  exact density-matrix runs (objectives 1, 3) with the exact Kraus model and the relaxation
  channel on delays replaced (twirled_noise.exact_noise_variant):
      exact_full            from_backend as is (equals the stored exact_kraus_dm rows)
      exact_no_idle         no channel on delays
      exact_idle_ad         amplitude damping only (T1, T2 = 2 T1)
      exact_idle_pd         pure dephasing only (T1 = inf, T_phi)
      exact_idle_twirled    the Pauli twirl of the relaxation channel (state-averaged)
      exact_no_readout      full channel, readout errors removed
  and with the Pauli-approximated model (the one used at n >= 16) on the density matrix:
      pauli_dm_full, pauli_dm_no_idle

Rows whose scheduled circuit has more than 14 active qubits (3 at n = 12, d = 10, as in the
extended pilot) are recorded as failures and excluded. Worker processes run one Aer thread each.

Usage (repository root):
    .venv/bin/python research/esp_investigation/scripts/run_idle.py [--quick] [--workers 6] [--resume]
Writes results/idle/idle_index.csv, idle_truth.csv, idle_failures.csv.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
import multiprocessing as mp  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import _env  # noqa: E402,F401
from benchmark_circuits import circuit_seed, layered_circuit, target_string  # noqa: E402
from calibration_data import get_backend  # noqa: E402
from filtered_target import faulty_entries, filtered_target, faulty_uses  # noqa: E402
from hybrid_passmanager import nonclifford_rz  # noqa: E402
from idle_terms import decay_terms  # noqa: E402
from log_esp import calib, log_esp_circuit  # noqa: E402
from mirror import (active_qubits, build_mirror, compile_unitary, exact_probabilities, hamming_metrics,  # noqa: E402
                    mirror_checks, n2q, ngates, probs_to_hist, schedule, target_int)
from twirled_noise import exact_noise_variant, pauli_noise_variant  # noqa: E402

SOURCES = {
    "pilot": {"widths": [4, 8], "depths": [10, 30], "instances": 2, "dir": _env.RESULTS},
    "extended": {"widths": [8, 12], "depths": [1, 3, 10], "instances": 5, "dir": os.path.join(_env.RESULTS, "extended")},
}
BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg")]
EXACT_VARIANTS = [("exact_full", True, "kraus"), ("exact_no_idle", True, "none"), ("exact_idle_ad", True, "ad"),
                  ("exact_idle_pd", True, "pd"), ("exact_idle_twirled", True, "twirled"), ("exact_no_readout", False, "kraus")]
PAULI_VARIANTS = [("pauli_dm_full", True), ("pauli_dm_no_idle", False)]
CONFIG = {"seed": 1, "sim_seed": 1, "p1": 0.5, "p2": 0.5, "dm_max_qubits": 14, "exact_floor": 1e-15,
          "out_dir": os.path.join(_env.RESULTS, "idle")}
_BACK: dict[str, dict] = {}


def backend_bundle(cls: str) -> dict:
    if cls not in _BACK:
        b = get_backend(cls)
        T = b.target
        _BACK[cls] = {"backend": b, "T": T, "Tf": filtered_target(T), "faulty": faulty_entries(T)}
    return _BACK[cls]


def truth_row(base: dict, method: str, probs: np.ndarray, n: int, t_int: int, extra: dict) -> dict:
    hist = probs_to_hist(probs, n, t_int)
    m = hamming_metrics(hist)
    return {**base, "method": method, "shots": 0, **m, "hist": json.dumps([float(x) for x in hist]), **extra,
            "c": -1, "SP_lo": m["SP"], "SP_hi": m["SP"], "ABC_lo": m["ABC"], "ABC_hi": m["ABC"],
            "POL_lo": m["POL"], "POL_hi": m["POL"],
            "status": "resolved" if m["SP"] > CONFIG["exact_floor"] else "unresolved",
            "log10_SP": math.log10(m["SP"]) if m["SP"] > 0 else -math.inf}


def process(task: dict) -> dict:
    src, track, n, d, inst, cls, folder = (task[k] for k in ("source", "track", "n", "d", "instance", "cls", "backend"))
    key = {"source": src, "track": track, "n": n, "d": d, "instance": inst, "seed": CONFIG["seed"], "backend": folder}
    out = {"index": [], "truth": [], "failures": [], "log": []}
    log = out["log"].append
    bb = backend_bundle(cls)
    T, Tf, faulty, backend = bb["T"], bb["Tf"], bb["faulty"], bb["backend"]
    seed = CONFIG["seed"]
    u = layered_circuit(n, d, track, circuit_seed(track, n, d, inst), CONFIG["p1"], CONFIG["p2"])
    s = target_string(n, d, inst)
    t_int = target_int(s)

    rec = {**key, "route": "R1", "compile_ok": False}
    try:
        t0 = time.perf_counter()
        uc, phys = compile_unitary(u, Tf, track, seed)
        rec.update({"compile_ok": True, "compile_time_s": time.perf_counter() - t0, "uc_n_2q": n2q(uc),
                    "uc_gate_count": ngates(uc), "uc_depth": uc.depth(), "uc_active_qubits": len(active_qubits(uc)),
                    "faulty_uses": faulty_uses(uc, faulty), "nonclifford_rz": nonclifford_rz(uc),
                    "initial_layout": json.dumps([int(q) for q in phys]),
                    "target_bits": "s" + "".join(str(int(b)) for b in s)})
        mt = build_mirror(uc, phys, s, Tf, seed)
        chk = mirror_checks(mt, uc, phys, s, Tf, faulty, track, seed)
        rec.update(chk)
        esp = log_esp_circuit(mt, cls)
        rec.update(esp)
        stored = task.get("stored_log10_ESP")
        rec["stored_log10_ESP"] = stored
        rec["stored_gate_count"] = task.get("stored_gate_count")
        rec["matches_stored"] = bool(stored is not None and abs(esp["log10_ESP"] - stored) <= 1e-9 * max(1.0, abs(stored))
                                     and esp["gate_count"] == task.get("stored_gate_count"))
        sched = schedule(mt, backend, seed)
        rec.update({"n_delays": int(sched.count_ops().get("delay", 0)),
                    "sched_duration_us": sched.estimate_duration(target=T) * 1e6,
                    "active_qubits_sched": len(active_qubits(sched))})
        rec.update(decay_terms(mt, sched, calib(cls), T.dt))
        rec["log10_EF"] = esp["log10_EF_gates"] + esp["log10_EF_meas"]
        rec["log10_ESP_sched"] = rec["log10_EF"] + rec["log10_decay_sched"]
        out["index"].append(rec)
        if not chk["all_checks_pass"] or not rec["matches_stored"]:
            out["failures"].append({**key, "route": "R1", "stage": "mirror_checks" if not chk["all_checks_pass"] else "stored_mismatch",
                                    "error": str({k: v for k, v in chk.items() if v is False}) if not chk["all_checks_pass"]
                                    else f"log10_ESP {esp['log10_ESP']} vs stored {stored}; gates {esp['gate_count']} vs {task.get('stored_gate_count')}"})
            log("FAILED checks / stored mismatch")
            return out
    except Exception as exc:
        out["failures"].append({**key, "route": "R1", "stage": "compile/mirror", "error": f"{type(exc).__name__}: {exc}"[:300]})
        out["index"].append(rec)
        log("FAILED: " + traceback.format_exc().splitlines()[-1])
        return out

    base = {**key, "n_2q_mirror": n2q(mt), "gates_mirror": ngates(mt), "n_delays": rec["n_delays"],
            "log10_ESP": esp["log10_ESP"], "log10_EF": rec["log10_EF"], "log10_ESP_sched": rec["log10_ESP_sched"],
            "active_qubits_sched": rec["active_qubits_sched"]}
    if rec["active_qubits_sched"] > CONFIG["dm_max_qubits"]:
        out["failures"].append({**key, "route": "R1", "stage": "density_matrix",
                                "error": f"skipped: {rec['active_qubits_sched']} active qubits > dm_max_qubits {CONFIG['dm_max_qubits']}"})
        log(f"skipped: {rec['active_qubits_sched']} active qubits")
        return out
    for method, ro, idle in EXACT_VARIANTS:
        try:
            ex = exact_probabilities(sched, phys, exact_noise_variant(cls, ro, idle), seed=CONFIG["sim_seed"])
            out["truth"].append(truth_row(base, method, ex["probs"], n, t_int,
                                          {"sim_time_s": ex["sim_time_s"], "sim_qubits": ex["sim_qubits"],
                                           "sim_method": ex["sim_method"], "dropped_delays": ex["dropped_delays"]}))
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": method, "error": f"{type(exc).__name__}: {exc}"[:300]})
    for method, idle in PAULI_VARIANTS:
        try:
            with contextlib.redirect_stdout(io.StringIO()):       # cvxpy chatter from the Pauli approximation
                nm = pauli_noise_variant(cls, True, idle)
            ex = exact_probabilities(sched, phys, nm, seed=CONFIG["sim_seed"])
            out["truth"].append(truth_row(base, method, ex["probs"], n, t_int,
                                          {"sim_time_s": ex["sim_time_s"], "sim_qubits": ex["sim_qubits"],
                                           "sim_method": ex["sim_method"], "dropped_delays": ex["dropped_delays"]}))
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": method, "error": f"{type(exc).__name__}: {exc}"[:300]})
    tr = {r["method"]: r for r in out["truth"]}
    if "exact_full" in tr and "exact_no_idle" in tr:
        idle = tr["exact_full"]["log10_SP"] - tr["exact_no_idle"]["log10_SP"]
        log(f"q={rec['active_qubits_sched']} SP={tr['exact_full']['SP']:.4f} idle(exact)={idle:.4f} "
            f"decay ESP={esp['log10_decay']:.4f} sched={rec['log10_decay_sched']:.4f} "
            f"t={sum(r['sim_time_s'] for r in out['truth']):.1f}s stored_ok={rec['matches_stored']}")
    return out


def task_list(quick: bool) -> list[dict]:
    tasks = []
    for src, cfg in SOURCES.items():
        idx = pd.read_csv(os.path.join(cfg["dir"], "pilot_compiled_index.csv"))
        idx = idx[(idx.route == "R1") & idx.compile_ok]
        stored = {(r.track, int(r.n), int(r.d), int(r.instance), r.backend): (float(r.log10_ESP), int(r.gate_count)) for r in idx.itertuples()}
        for track in ("A", "B"):
            for n in cfg["widths"]:
                for d in cfg["depths"]:
                    for inst in range(cfg["instances"]):
                        for cls, folder in BACKENDS:
                            st = stored.get((track, n, d, inst, folder))
                            tasks.append({"source": src, "track": track, "n": n, "d": d, "instance": inst, "cls": cls, "backend": folder,
                                          "stored_log10_ESP": st[0] if st else None, "stored_gate_count": st[1] if st else None})
    if quick:
        tasks = [t for t in tasks if t["source"] == "extended" and t["n"] == 12 and t["d"] == 10 and t["instance"] == 0 and t["track"] == "B"]
    return sorted(tasks, key=lambda t: -(t["n"] ** 2 * t["d"]))


def write(out: dict, res: str) -> None:
    pd.DataFrame(out["index"]).to_csv(os.path.join(res, "idle_index.csv"), index=False)
    pd.DataFrame(out["truth"]).to_csv(os.path.join(res, "idle_truth.csv"), index=False)
    pd.DataFrame(out["failures"], columns=["source", "track", "n", "d", "instance", "seed", "backend", "route", "stage", "error"]
                 ).to_csv(os.path.join(res, "idle_failures.csv"), index=False)


def main(quick: bool, workers: int, resume: bool) -> None:
    res = CONFIG["out_dir"]
    os.makedirs(res, exist_ok=True)
    tasks = task_list(quick)
    out = {"index": [], "truth": [], "failures": []}
    if resume and os.path.exists(os.path.join(res, "idle_index.csv")):
        idx = pd.read_csv(os.path.join(res, "idle_index.csv"))
        gt = pd.read_csv(os.path.join(res, "idle_truth.csv"))
        fl = pd.read_csv(os.path.join(res, "idle_failures.csv"))
        out = {"index": idx.to_dict("records"), "truth": gt.to_dict("records"), "failures": fl.to_dict("records")}
        done = {(r.source, r.track, int(r.n), int(r.d), int(r.instance), r.backend) for r in idx.itertuples()}
        tasks = [t for t in tasks if (t["source"], t["track"], t["n"], t["d"], t["instance"], t["backend"]) not in done]
        print(f"resume: {len(done)} rows done, {len(tasks)} to go", flush=True)
    print(f"{len(tasks)} tasks, {workers} workers; {len(EXACT_VARIANTS)} exact + {len(PAULI_VARIANTS)} Pauli density-matrix variants per task", flush=True)
    t_start = time.perf_counter()
    n_done = 0
    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn")) as ex:
        futures = {ex.submit(process, t): t for t in tasks}
        for fut in as_completed(futures):
            t = futures[fut]
            tag = f"[{t['source']} {t['track']} n{t['n']} d{t['d']} i{t['instance']} {t['backend']}]"
            try:
                r = fut.result()
            except Exception as exc:
                out["failures"].append({"source": t["source"], "track": t["track"], "n": t["n"], "d": t["d"], "instance": t["instance"],
                                        "seed": CONFIG["seed"], "backend": t["backend"], "route": "R1", "stage": "worker",
                                        "error": f"{type(exc).__name__}: {exc}"[:300]})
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
    ap.add_argument("--quick", action="store_true", help="one (12, 10) Track B instance, four backends")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    main(a.quick, a.workers, a.resume)
