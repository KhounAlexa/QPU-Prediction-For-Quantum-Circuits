"""Pilot experiment (design section 9, reduced configuration agreed after review of version 2):

    widths 4, 8; depths 10, 30; backends Hanoi, Brisbane, Sherbrooke, Strasbourg;
    2 instances per cell; transpiler seed 1; tracks A (generic, exact) and B (Clifford, sampled).

Per (track, cell, instance, backend):
  R0  compile against the original target (faulty-gate count, 2q count only)
  R1  compile against the filtered target; mirror; checks 4.2/4.3; log-space ESP + reference
      check; asap scheduling; simulations:
        exact_kraus_dm    density matrix, full Kraus model, exact probabilities with readout
        sampled_kraus_dm  (Track A) 200,000-shot sampled run of the same circuit, 8.3 acceptance
        stabilizer_pauli  (Track B) 10,000 shots, Pauli-approximated model + twirled delays
        dm_pauli          (Track B) density matrix with the Pauli model, 8.4 consistency
Writes results/pilot_circuits/, pilot_compiled_index.csv, pilot_ground_truth.csv,
pilot_failures.csv. Analysis: pilot_analysis.py.

Usage (repository root):  .venv/bin/python research/esp_investigation/scripts/run_pilot.py [--quick] [--config pilot|extended]
The extended configuration (n 8, 12; d 1, 3, 10; 5 instances) writes to results/extended/ and adds a
density-matrix qubit limit (14 active qubits) with a 10,000-shot statevector fallback (sampled_kraus_sv).
"""
from __future__ import annotations

import argparse
import json
import os
import time
import traceback

import numpy as np
import pandas as pd
from qiskit import qasm3

import _env  # noqa: F401
from benchmark_circuits import circuit_seed, layered_circuit, target_string
from calibration_data import get_backend
from filtered_target import faulty_entries, filtered_target, faulty_uses
from hybrid_passmanager import hybrid_pm, level3_pm, nonclifford_rz
from log_esp import check_reference, log_esp_circuit
from mirror import (active_qubits, bootstrap_metrics, build_mirror, compile_unitary, exact_probabilities,
                    hamming_metrics, mirror_checks, n2q, ngates, probs_to_hist, sample_histogram, schedule,
                    target_int, wilson)
from twirled_noise import exact_noise_model, pauli_noise_model

CONFIGS = {
    "pilot": {
        "widths": [4, 8], "depths": [10, 30], "instances": 2, "seed": 1, "shots": 10_000, "p1": 0.5, "p2": 0.5,
        "sim_seed": 1, "check_shots": 200_000, "check_max_n": 8, "exact_floor": 1e-15, "resolved_count": 10,
        "dm_max_qubits": 14, "fallback_shots": 10_000, "out_dir": _env.RESULTS,
    },
    "extended": {
        "widths": [8, 12], "depths": [1, 3, 10], "instances": 5, "seed": 1, "shots": 10_000, "p1": 0.5, "p2": 0.5,
        "sim_seed": 1, "check_shots": 200_000, "check_max_n": 8, "exact_floor": 1e-15, "resolved_count": 10,
        "dm_max_qubits": 14, "fallback_shots": 10_000, "out_dir": os.path.join(_env.RESULTS, "extended"),
    },
}
BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg")]
CONFIG = dict(CONFIGS["pilot"], backends=BACKENDS)
RES = CONFIG["out_dir"]
CIRC_DIR = os.path.join(RES, "pilot_circuits")
_BACK: dict[str, dict] = {}


def backend_bundle(cls: str) -> dict:
    if cls not in _BACK:
        b = get_backend(cls)
        T = b.target
        _BACK[cls] = {"backend": b, "T": T, "Tf": filtered_target(T), "faulty": faulty_entries(T)}
    return _BACK[cls]


def status_sampled(c: int, S: int, k: int) -> str:
    return "unresolved" if c == 0 else ("bounded" if c < k else "resolved")


def truth_row(base: dict, method: str, hist, shots: int, exact: bool, extra: dict) -> dict:
    """Ground-truth record from a Hamming histogram (probabilities if exact, counts if sampled)."""
    m = hamming_metrics(np.asarray(hist))
    row = {**base, "method": method, "shots": shots, **m,
           "hist": json.dumps([float(x) for x in hist]), **extra}
    if exact:
        row.update({"c": -1, "SP_lo": m["SP"], "SP_hi": m["SP"],
                    "status": "resolved" if m["SP"] > CONFIG["exact_floor"] else "unresolved",
                    "ABC_lo": m["ABC"], "ABC_hi": m["ABC"], "POL_lo": m["POL"], "POL_hi": m["POL"]})
    else:
        c = int(hist[0])
        lo, hi = wilson(c, shots)
        row.update({"c": c, "SP_lo": lo, "SP_hi": hi, "status": status_sampled(c, shots, CONFIG["resolved_count"]),
                    **bootstrap_metrics(np.asarray(hist), seed=CONFIG["sim_seed"])})
    return row


def process(track: str, n: int, d: int, inst: int, cls: str, folder: str, u, s, out: dict) -> None:
    key = {"track": track, "n": n, "d": d, "instance": inst, "backend": folder}
    bb = backend_bundle(cls)
    T, Tf, faulty, backend = bb["T"], bb["Tf"], bb["faulty"], bb["backend"]
    seed = CONFIG["seed"]
    log = lambda msg: print(f"[{track} n{n} d{d} i{inst} {folder}] {msg}", flush=True)  # noqa: E731

    # ---- R0: original target
    try:
        t0 = time.perf_counter()
        pm0 = level3_pm(T, seed) if track == "A" else hybrid_pm(T, seed)
        uc0 = pm0.run(u)
        out["index"].append({**key, "route": "R0", "compile_ok": True, "compile_time_s": time.perf_counter() - t0,
                             "uc_n_2q": n2q(uc0), "uc_gate_count": ngates(uc0), "uc_depth": uc0.depth(),
                             "uc_active_qubits": len(active_qubits(uc0)), "faulty_uses": faulty_uses(uc0, faulty),
                             "nonclifford_rz": nonclifford_rz(uc0)})
    except Exception as exc:
        out["failures"].append({**key, "route": "R0", "stage": "compile", "error": f"{type(exc).__name__}: {exc}"[:300]})
        out["index"].append({**key, "route": "R0", "compile_ok": False})

    # ---- R1: filtered target, mirror, ESP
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
        if not chk["all_checks_pass"]:
            log(f"mirror check FAILED: { {k: v for k, v in chk.items() if v is False} }")
        esp = log_esp_circuit(mt, cls)
        ref = check_reference(mt, cls, esp)
        rec.update(esp); rec.update(ref)                      # esp keys describe the mirror
        sched = schedule(mt, backend, seed)
        rec.update({"n_delays": int(sched.count_ops().get("delay", 0)),
                    "sched_duration_us": sched.estimate_duration(target=T) * 1e6})
        rec["sched_duration_rel_diff"] = abs(rec["sched_duration_us"] - esp["duration_us"]) / rec["sched_duration_us"]
        out["index"].append(rec)
        if not chk["all_checks_pass"]:
            out["failures"].append({**key, "route": "R1", "stage": "mirror_checks",
                                    "error": str({k: v for k, v in chk.items() if v is False})})
            return
    except Exception as exc:
        out["failures"].append({**key, "route": "R1", "stage": "compile/mirror", "error": f"{type(exc).__name__}: {exc}"[:300]})
        out["index"].append(rec)
        log("FAILED: " + traceback.format_exc().splitlines()[-1])
        return

    # ---- simulations
    base = {**key, "n_2q_mirror": n2q(mt), "gates_mirror": ngates(mt), "n_delays": rec["n_delays"],
            "log10_ESP": esp["log10_ESP"], "ESP": esp["ESP"]}
    t_int = target_int(s)
    nm = exact_noise_model(cls)
    n_active = len(active_qubits(sched))
    base["active_qubits_sched"] = n_active
    ex = None
    if n_active <= CONFIG["dm_max_qubits"]:
        try:
            ex = exact_probabilities(sched, phys, nm, seed=CONFIG["sim_seed"])
            out["truth"].append(truth_row(base, "exact_kraus_dm", probs_to_hist(ex["probs"], n, t_int), 0, True,
                                          {"sim_time_s": ex["sim_time_s"], "sim_qubits": ex["sim_qubits"],
                                           "sim_method": ex["sim_method"], "dropped_delays": ex["dropped_delays"]}))
            log(f"exact dm {ex['sim_time_s']:.1f}s q={ex['sim_qubits']} SP={out['truth'][-1]['SP']:.4f} "
                f"POL={out['truth'][-1]['POL']:.4f} ESP={esp['ESP']:.4f}")
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": "exact_kraus_dm", "error": f"{type(exc).__name__}: {exc}"[:300]})
    else:
        out["failures"].append({**key, "route": "R1", "stage": "exact_kraus_dm",
                                "error": f"skipped: {n_active} active qubits > dm_max_qubits {CONFIG['dm_max_qubits']}"})
        log(f"exact dm skipped ({n_active} active qubits); statevector fallback")
        try:
            sh = sample_histogram(sched, phys, nm, CONFIG["fallback_shots"], "statevector", CONFIG["sim_seed"], s)
            out["truth"].append(truth_row(base, "sampled_kraus_sv", sh["hist"], CONFIG["fallback_shots"], False,
                                          {"sim_time_s": sh["sim_time_s"], "sim_qubits": sh["sim_qubits"],
                                           "sim_method": sh["sim_method"]}))
            log(f"statevector fallback {sh['sim_time_s']:.1f}s c={int(sh['hist'][0])} SP={out['truth'][-1]['SP']:.4f}")
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": "sampled_kraus_sv", "error": f"{type(exc).__name__}: {exc}"[:300]})
    if track == "A" and ex is not None and n <= CONFIG["check_max_n"]:
        try:
            sh = sample_histogram(sched, phys, nm, CONFIG["check_shots"], "density_matrix", CONFIG["sim_seed"] + 1, s)
            # full-distribution agreement in standard deviations (8.3 acceptance)
            S = CONFIG["check_shots"]
            from qiskit_aer import AerSimulator
            r = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=CONFIG["sim_seed"] + 1).run(sched, shots=S).result()
            vec = np.zeros(2 ** n)
            for kk, c in r.get_counts().items():
                vec[int(kk.replace(" ", ""), 2)] = c / S
            sd = np.sqrt(np.maximum(ex["probs"] * (1 - ex["probs"]), 1e-12) / S)
            z = np.abs(vec - ex["probs"]) / sd
            out["truth"].append(truth_row(base, "sampled_kraus_dm", sh["hist"], S, False,
                                          {"sim_time_s": sh["sim_time_s"], "sim_qubits": sh["sim_qubits"],
                                           "sim_method": sh["sim_method"], "max_z_outcomes": float(z.max()),
                                           "n_outcomes_z_gt4": int((z > 4).sum()),
                                           "max_z_outcome": int(z.argmax()), "p_exact_at_max_z": float(ex["probs"][z.argmax()]),
                                           "p_sampled_at_max_z": float(vec[z.argmax()]),
                                           "max_abs_diff": float(np.abs(vec - ex["probs"]).max())}))
            log(f"sampled {S} shots: SP={out['truth'][-1]['SP']:.4f} max z over outcomes {z.max():.2f}")
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": "sampled_kraus_dm", "error": f"{type(exc).__name__}: {exc}"[:300]})
    if track == "B":
        try:
            nmp = pauli_noise_model(cls)
            sh = sample_histogram(sched, phys, nmp, CONFIG["shots"], "stabilizer", CONFIG["sim_seed"], s, clifford_named=True)
            out["truth"].append(truth_row(base, "stabilizer_pauli", sh["hist"], CONFIG["shots"], False,
                                          {"sim_time_s": sh["sim_time_s"], "sim_qubits": sh["sim_qubits"],
                                           "sim_method": sh["sim_method"]}))
            log(f"stabilizer {sh['sim_time_s']:.1f}s c={int(sh['hist'][0])} SP={out['truth'][-1]['SP']:.4f} "
                f"POL={out['truth'][-1]['POL']:.4f} [{out['truth'][-1]['status']}]")
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": "stabilizer_pauli", "error": f"{type(exc).__name__}: {exc}"[:300]})
        try:
            if n_active > CONFIG["dm_max_qubits"]:
                raise RuntimeError(f"skipped: {n_active} active qubits > dm_max_qubits {CONFIG['dm_max_qubits']}")
            exp = exact_probabilities(sched, phys, pauli_noise_model(cls), seed=CONFIG["sim_seed"])
            out["truth"].append(truth_row(base, "dm_pauli", probs_to_hist(exp["probs"], n, t_int), 0, True,
                                          {"sim_time_s": exp["sim_time_s"], "sim_qubits": exp["sim_qubits"],
                                           "sim_method": exp["sim_method"], "dropped_delays": exp["dropped_delays"]}))
        except Exception as exc:
            out["failures"].append({**key, "route": "R1", "stage": "dm_pauli", "error": f"{type(exc).__name__}: {exc}"[:300]})


def main(quick: bool = False, config: str = "pilot") -> None:
    global CONFIG, RES, CIRC_DIR
    CONFIG = dict(CONFIGS[config], backends=BACKENDS)
    RES = CONFIG["out_dir"]
    CIRC_DIR = os.path.join(RES, "pilot_circuits")
    os.makedirs(CIRC_DIR, exist_ok=True)
    cfg = dict(CONFIG)
    if quick:
        cfg.update({"widths": [cfg["widths"][0]], "depths": [cfg["depths"][0]], "instances": 1})
    out = {"index": [], "truth": [], "failures": [], "circuits": []}
    t_start = time.perf_counter()
    for track in ("A", "B"):
        for n in cfg["widths"]:
            for d in cfg["depths"]:
                for inst in range(cfg["instances"]):
                    seed = circuit_seed(track, n, d, inst)
                    u = layered_circuit(n, d, track, seed, cfg["p1"], cfg["p2"])
                    s = target_string(n, d, inst)
                    fname = f"{track}_n{n}_d{d}_i{inst}.qasm"
                    qasm3.dump(u, open(os.path.join(CIRC_DIR, fname), "w"))
                    out["circuits"].append({"track": track, "n": n, "d": d, "instance": inst, "file": fname,
                                            "circuit_seed": seed, "p1": cfg["p1"], "p2": cfg["p2"],
                                            "logical_depth": u.depth(), "n_1q": sum(1 for i in u.data if len(i.qubits) == 1),
                                            "n_cx": sum(1 for i in u.data if len(i.qubits) == 2),
                                            "target_bits": "s" + "".join(str(int(b)) for b in s)})
                    for cls, folder in cfg["backends"]:
                        process(track, n, d, inst, cls, folder, u, s, out)
                    write(out)
    print(f"pilot finished in {(time.perf_counter() - t_start) / 60:.1f} min; "
          f"{len(out['index'])} compiled rows, {len(out['truth'])} ground-truth rows, {len(out['failures'])} failures")


def write(out: dict) -> None:
    pd.DataFrame(out["circuits"]).to_csv(os.path.join(CIRC_DIR, "manifest.csv"), index=False)
    pd.DataFrame(out["index"]).to_csv(os.path.join(RES, "pilot_compiled_index.csv"), index=False)
    pd.DataFrame(out["truth"]).to_csv(os.path.join(RES, "pilot_ground_truth.csv"), index=False)
    pd.DataFrame(out["failures"], columns=["track", "n", "d", "instance", "backend", "route", "stage", "error"]
                 ).to_csv(os.path.join(RES, "pilot_failures.csv"), index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="one cell, one instance (smoke test)")
    ap.add_argument("--config", default="pilot", choices=sorted(CONFIGS), help="pilot (section 9) or extended")
    a = ap.parse_args()
    main(a.quick, a.config)
