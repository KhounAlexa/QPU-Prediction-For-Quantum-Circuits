"""Driver: selector ranking -> Aer simulation of the selected compilation per profile -> Hellinger
fidelity against the exact ideal distribution. Writes to results/direct_esp_validation/:

    rows.csv          one row per (circuit, scorable profile): ESP, simulated fidelities, checks, times
    per_circuit.csv   one row per circuit: selector time, simulation time, shot-noise baseline
    summary.json      settings, assumptions, IonQ noise-conversion record, rejected/incompatible/unscorable
    selector/         the selector's own CSV/JSON output per circuit

Usage: python -m validation.run_validation [--circuits a.qasm ...] [--shots 10000] [--seeds 1 2 3]
       [--qpus name ...] [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import math
import os
import statistics
import time

from direct_esp_selector.circuit_io import load_circuit
from direct_esp_selector.profiles import load_all_profiles
from direct_esp_selector.select import select_qpu
from validation.equivalence import randomized_equivalence
from validation.noise_models import (ASSUMPTIONS, L10E, fidelity, ideal_probabilities, noise_model_for, prepare,
                                     sample_ideal, simulate)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIRCUITS_DIR = os.path.join(ROOT, "validation", "circuits")
OUT = os.path.join(ROOT, "results", "direct_esp_validation")

ROW_COLUMNS = ["circuit", "family", "n_qubits", "qpu", "technology", "compile_config", "esp_rank", "status", "ESP",
               "log10_ESP", "compiled_depth", "gate_count", "n_2q", "n_compact_qubits", "est_duration_s",
               "sim_duration_s", "idle_over_tau_esp", "idle_over_tau_sim", "noise_free_max_abs_diff",
               "n_t2_capped", "HF_exact", "HF_shots_mean", "HF_shots_std", "HF_shots_per_seed", "HF_rank",
               "equivalence", "compile_time_s", "esp_time_s", "prep_time_s", "sim_time_s"]


def family_of(name: str) -> str:
    return name.split("_")[0] if not name.startswith(("ghz", "qaoa")) else "_".join(name.split("_")[:2])


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--circuits", nargs="*", default=None)
    ap.add_argument("--shots", type=int, default=10_000)
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--qpus", nargs="*", default=None)
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args(argv)

    t_all = time.perf_counter()
    paths = args.circuits or sorted(glob.glob(os.path.join(CIRCUITS_DIR, "*.qasm")))
    profiles = load_all_profiles(names=args.qpus)
    os.makedirs(args.out, exist_ok=True)
    rows, per_circuit, rejected, excluded, ionq_records = [], [], [], [], {}

    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        t_c = time.perf_counter()
        res = select_qpu(path, profiles=profiles, out_dir=os.path.join(args.out, "selector"), verbose=False,
                         keep_circuits=True)
        qc = load_circuit(path)
        ideal = ideal_probabilities(qc)
        base = [fidelity(ideal, sample_ideal(ideal, args.shots, s)) for s in args.seeds]
        circuit_rows, t_sim_total = [], 0.0
        for r in res["ranking"]:
            prof = next(p for p in profiles if p.name == r["qpu"])
            compiled = res["compiled_circuits"][(r["qpu"], r["compile_config"])]
            equivalence = r["equivalence"]
            if equivalence.startswith("skipped"):          # selector's unitary check limited to 10 qubits
                equivalence = randomized_equivalence(qc, compiled, n_states=4, seed=0)
            if not equivalence.startswith("ok"):
                rejected.append({"circuit": name, "qpu": r["qpu"], "compile_config": r["compile_config"],
                                 "equivalence": equivalence})
                continue
            t0 = time.perf_counter()
            prep = prepare(compiled, prof, ideal)
            nm, rec = noise_model_for(prof, prep.phys)
            if prof.technology == "trapped_ion":
                ionq_records[prof.name] = rec
            t_prep = time.perf_counter() - t0
            runs = simulate(prep.sim, nm, args.shots, args.seeds)
            t_sim = sum(x["time_s"] for x in runs)
            t_sim_total += t_prep + t_sim
            hf = [fidelity(ideal, x["counts"]) for x in runs]
            hf_exact = fidelity(ideal, runs[0]["exact"])
            circuit_rows.append({
                "circuit": name, "family": family_of(name), "n_qubits": res["features"]["width"], "qpu": r["qpu"],
                "technology": r["technology"], "compile_config": r["compile_config"], "esp_rank": r["rank"],
                "status": r["status"], "ESP": r["ESP"], "log10_ESP": r["log10_ESP"],
                "compiled_depth": r.get("compiled_depth"), "gate_count": r.get("gate_count"), "n_2q": r.get("n_2q"),
                "n_compact_qubits": len(prep.phys), "est_duration_s": r.get("est_duration_s"),
                "sim_duration_s": prep.total_duration_s,
                "idle_over_tau_esp": -r["log10_decay"] / L10E, "idle_over_tau_sim": prep.idle_over_tau,
                "noise_free_max_abs_diff": prep.noise_free_max_abs_diff, "n_t2_capped": prep.n_t2_capped,
                "HF_exact": hf_exact, "HF_shots_mean": statistics.fmean(hf),
                "HF_shots_std": statistics.pstdev(hf) if len(hf) > 1 else 0.0,
                "HF_shots_per_seed": json.dumps([round(x, 6) for x in hf]), "equivalence": equivalence,
                "compile_time_s": r["compile_time_s"], "esp_time_s": r["esp_time_s"], "prep_time_s": t_prep,
                "sim_time_s": t_sim, "_hf_seeds": hf, "_phys": prep.phys,
            })
        for i, row in enumerate(sorted(circuit_rows, key=lambda x: -x["HF_shots_mean"]), 1):
            row["HF_rank"] = i
        rows += circuit_rows
        for e in res["incompatible"] + res["unscorable"]:
            excluded.append({"circuit": name, **e})
        per_circuit.append({
            "circuit": name, "family": family_of(name), "n_qubits": res["features"]["width"],
            "depth": res["features"]["depth"], "gate_count": res["features"]["gate_count"], "n_2q": res["features"]["n_2q"],
            "n_ideal_outcomes": len(ideal), "recommended": res["recommended"], "n_devices_simulated": len(circuit_rows),
            "HF_ideal_sampled_mean": statistics.fmean(base), "HF_ideal_sampled_per_seed": json.dumps([round(x, 6) for x in base]),
            "selection_time_s": res["selection_time_s"], "simulation_time_s": t_sim_total,
            "circuit_total_time_s": time.perf_counter() - t_c,
        })
        best_hf = max(circuit_rows, key=lambda x: x["HF_shots_mean"])["qpu"] if circuit_rows else None
        print(f"{name:<18} {res['features']['width']:>2}q  ESP top: {res['recommended']!s:<14} HF top: {best_hf!s:<14} "
              f"devices {len(circuit_rows)}  select {res['selection_time_s']:.1f}s  sim {t_sim_total:.1f}s", flush=True)

    total = time.perf_counter() - t_all
    with open(os.path.join(args.out, "rows.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ROW_COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: _cell(r.get(k)) for k in ROW_COLUMNS})
    with open(os.path.join(args.out, "per_circuit.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(per_circuit[0].keys()))
        w.writeheader()
        w.writerows(per_circuit)
    summary = {
        "run_at": dt.datetime.now().isoformat(timespec="seconds"), "shots": args.shots, "seeds": args.seeds,
        "simulator": "qiskit-aer AerSimulator(method='density_matrix')",
        "profiles": [p.name for p in profiles], "snapshot_hashes": {p.name: p.data.get("snapshot_hash") for p in profiles},
        "circuits": [p["circuit"] for p in per_circuit], "n_rows": len(rows),
        "rejected_equivalence": rejected, "excluded": excluded, "ionq_noise_conversion": ionq_records,
        "assumptions": ASSUMPTIONS, "total_time_s": total,
        "selection_time_s": sum(p["selection_time_s"] for p in per_circuit),
        "simulation_time_s": sum(p["simulation_time_s"] for p in per_circuit),
        "note": "Simulations of noise models built from the same calibration snapshots the ESP uses; not hardware.",
    }
    with open(os.path.join(args.out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)
    print(f"total {total:.1f} s; rows {len(rows)}; rejected {len(rejected)}; excluded {len(excluded)}")
    return summary


def _cell(v):
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        return str(v)
    return v


if __name__ == "__main__":
    main()
