"""Ranking agreement between the selector's ESP and the simulated Hellinger fidelity.

Reads results/direct_esp_validation/rows.csv and per_circuit.csv, writes metrics.json and
tables.md (markdown tables used in validation_report.md).

Per circuit, over the simulated profiles:
    top-1 agreement       ESP's best profile is also the best by mean sampled Hellinger fidelity
                          (and, separately, by the exact noisy distribution)
    Spearman rho          rank correlation of log10 ESP with the mean sampled fidelity
    Kendall tau           pairwise ranking correlation (concordant minus discordant pairs)
    pairwise agreement    fraction of profile pairs ordered the same way by both
The same metrics restricted to the IBM profiles (same-technology, per-qubit snapshots).

Usage: python -m validation.analyze [--dir results/direct_esp_validation]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
from itertools import combinations

from scipy.stats import kendalltau, pearsonr, spearmanr

DEFAULT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "direct_esp_validation")


def _f(v):
    if v in ("", None):
        return None
    return float(v)


def load(d: str):
    with open(os.path.join(d, "rows.csv")) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("ESP", "log10_ESP", "HF_exact", "HF_shots_mean", "HF_shots_std", "idle_over_tau_esp",
                  "idle_over_tau_sim", "noise_free_max_abs_diff", "est_duration_s", "sim_duration_s",
                  "prep_time_s", "sim_time_s", "compile_time_s"):
            r[k] = _f(r[k])
        r["HF_seeds"] = json.loads(r["HF_shots_per_seed"])
        r["n_qubits"] = int(r["n_qubits"])
    with open(os.path.join(d, "per_circuit.csv")) as f:
        per = list(csv.DictReader(f))
    for p in per:
        p["HF_ideal_sampled_mean"] = float(p["HF_ideal_sampled_mean"])
    return rows, per


def rank_metrics(rows: list[dict], hf_key: str = "HF_shots_mean") -> dict | None:
    if len(rows) < 2:
        return None
    esp = [r["log10_ESP"] for r in rows]
    hf = [r[hf_key] for r in rows]
    best_esp = max(rows, key=lambda r: r["log10_ESP"])
    best_hf = max(rows, key=lambda r: r[hf_key])
    pairs = list(combinations(range(len(rows)), 2))
    agree = sum((esp[i] - esp[j]) * (hf[i] - hf[j]) > 0 for i, j in pairs)
    finite = [e if math.isfinite(e) else -1e9 for e in esp]     # calibration zeros rank last
    rho = spearmanr(finite, hf).statistic if len(rows) > 2 else float("nan")
    tau = kendalltau(finite, hf).statistic
    # the gap of ESP's choice to the best simulated fidelity, in units of the shot-to-shot spread
    gap = best_hf[hf_key] - best_esp[hf_key]
    spread = max(best_hf.get("HF_shots_std") or 0.0, 1e-9)
    return {"n": len(rows), "esp_top": best_esp["qpu"], "hf_top": best_hf["qpu"], "top1": best_esp is best_hf,
            "spearman": rho, "kendall": tau, "pairwise_agreement": agree / len(pairs),
            "hf_gap_of_esp_choice": gap, "hf_gap_in_shot_std": gap / spread if hf_key == "HF_shots_mean" else None}


def analyze(d: str = DEFAULT_DIR) -> dict:
    rows, per = load(d)
    circuits = [p["circuit"] for p in per]
    out = {"per_circuit": [], "overall": {}, "checks": {}}
    for p in per:
        rs = [r for r in rows if r["circuit"] == p["circuit"]]
        ibm = [r for r in rs if r["technology"] == "superconducting"]
        m_all = rank_metrics(rs)
        m_exact = rank_metrics(rs, "HF_exact")
        m_ibm = rank_metrics(ibm)
        m_ibm_exact = rank_metrics(ibm, "HF_exact")
        seeds_top = []
        for k in range(len(rs[0]["HF_seeds"])):
            seeds_top.append(max(rs, key=lambda r: r["HF_seeds"][k])["qpu"])
        out["per_circuit"].append({
            "circuit": p["circuit"], "family": p["family"], "n_qubits": int(p["n_qubits"]),
            "n_simulated": len(rs), "ideal_sampled_HF": p["HF_ideal_sampled_mean"],
            "all": m_all, "all_exact": m_exact, "ibm": m_ibm, "ibm_exact": m_ibm_exact,
            "hf_top_per_seed": seeds_top, "hf_top_stable_across_seeds": len(set(seeds_top)) == 1,
            "esp_top_technology": next(r["technology"] for r in rs if r["qpu"] == m_all["esp_top"]),
            "hf_top_technology": next(r["technology"] for r in rs if r["qpu"] == m_all["hf_top"]),
            "calibration_zero": [r["qpu"] for r in rs if r["status"] == "calibration_zero"],
            "selection_time_s": float(p["selection_time_s"]), "simulation_time_s": float(p["simulation_time_s"]),
        })
    pc = out["per_circuit"]

    def agg(key, sub):
        vals = [c[sub][key] for c in pc if c[sub]]
        return {"mean": statistics.fmean(vals), "median": statistics.median(vals), "min": min(vals), "max": max(vals)}

    o = out["overall"]
    o["n_circuits"] = len(pc)
    o["n_rows"] = len(rows)
    for sub in ("all", "all_exact", "ibm", "ibm_exact"):
        n = sum(1 for c in pc if c[sub])
        o[sub] = {"top1_agreement": sum(c[sub]["top1"] for c in pc if c[sub]) / n, "n_circuits": n,
                  "spearman": agg("spearman", sub), "kendall": agg("kendall", sub),
                  "pairwise_agreement": agg("pairwise_agreement", sub),
                  "hf_gap_of_esp_choice": agg("hf_gap_of_esp_choice", sub)}
    o["top1_within_2_shot_std"] = sum(1 for c in pc if abs(c["all"]["hf_gap_in_shot_std"]) <= 2) / len(pc)
    o["hf_top_stable_across_seeds"] = sum(c["hf_top_stable_across_seeds"] for c in pc) / len(pc)
    o["esp_top_technology_counts"] = _counts(c["esp_top_technology"] for c in pc)
    o["hf_top_technology_counts"] = _counts(c["hf_top_technology"] for c in pc)
    o["same_top_technology"] = sum(c["esp_top_technology"] == c["hf_top_technology"] for c in pc) / len(pc)
    fin = [r for r in rows if r["log10_ESP"] is not None and math.isfinite(r["log10_ESP"]) and r["HF_exact"] > 0]
    o["pooled_log10ESP_vs_log10HF_exact"] = {
        "pearson": pearsonr([r["log10_ESP"] for r in fin], [math.log10(r["HF_exact"]) for r in fin]).statistic,
        "spearman": spearmanr([r["log10_ESP"] for r in fin], [r["HF_exact"] for r in fin]).statistic, "n": len(fin)}
    o["ESP_minus_HF_exact"] = {"mean": statistics.fmean(r["ESP"] - r["HF_exact"] for r in fin),
                               "min": min(r["ESP"] - r["HF_exact"] for r in fin), "max": max(r["ESP"] - r["HF_exact"] for r in fin)}
    by_fam = {}
    for c in pc:
        by_fam.setdefault(c["family"], []).append(c)
    o["by_family"] = {f: {"n": len(cs), "top1": sum(c["all"]["top1"] for c in cs) / len(cs),
                          "kendall_mean": statistics.fmean(c["all"]["kendall"] for c in cs),
                          "ibm_top1": sum(c["ibm"]["top1"] for c in cs) / len(cs),
                          "ibm_kendall_mean": statistics.fmean(c["ibm"]["kendall"] for c in cs)} for f, cs in by_fam.items()}
    per_dev = {}
    for r in rows:
        per_dev.setdefault(r["qpu"], []).append(r)
    o["per_device"] = {q: {"n": len(rs), "esp_rank_mean": statistics.fmean(int(r["esp_rank"]) for r in rs),
                           "hf_rank_mean": statistics.fmean(int(r["HF_rank"]) for r in rs),
                           "ESP_mean": statistics.fmean(r["ESP"] for r in rs),
                           "HF_exact_mean": statistics.fmean(r["HF_exact"] for r in rs),
                           "technology": rs[0]["technology"]} for q, rs in sorted(per_dev.items())}
    ch = out["checks"]
    ch["max_duration_rel_diff"] = max(abs(r["sim_duration_s"] - r["est_duration_s"]) / max(r["est_duration_s"], 1e-30) for r in rows)
    ch["max_idle_over_tau_abs_diff"] = max(abs(r["idle_over_tau_sim"] - r["idle_over_tau_esp"]) for r in rows)
    ch["max_noise_free_abs_diff"] = max(r["noise_free_max_abs_diff"] for r in rows)
    ch["n_t2_capped_rows"] = sum(1 for r in rows if int(r["n_t2_capped"]) > 0)
    ch["all_equivalence_ok"] = all(r["equivalence"].startswith("ok") for r in rows)
    ch["n_randomized_equivalence_rows"] = sum(1 for r in rows if "randomized" in r["equivalence"])
    ch["shots_HF_below_exact_rows"] = sum(1 for r in rows if r["HF_shots_mean"] < r["HF_exact"])
    o["time"] = {"selection_s": sum(c["selection_time_s"] for c in pc), "simulation_s": sum(c["simulation_time_s"] for c in pc),
                 "sim_per_row_mean_s": statistics.fmean(r["prep_time_s"] + r["sim_time_s"] for r in rows),
                 "sim_per_row_max_s": max(r["prep_time_s"] + r["sim_time_s"] for r in rows)}
    with open(os.path.join(d, "metrics.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    with open(os.path.join(d, "tables.md"), "w") as f:
        f.write(tables(out, rows))
    return out


def _counts(it):
    c = {}
    for x in it:
        c[x] = c.get(x, 0) + 1
    return c


def tables(out: dict, rows: list[dict]) -> str:
    L = []
    o = out["overall"]
    L.append("## Per-circuit agreement (all simulated profiles)\n")
    L.append("| circuit | q | ESP top | HF top | top-1 | HF gap of ESP choice | Spearman | Kendall | pairwise | IBM top-1 | IBM Kendall | ideal sampled HF |")
    L.append("|---|---:|---|---|:---:|---:|---:|---:|---:|:---:|---:|---:|")
    for c in out["per_circuit"]:
        a, b = c["all"], c["ibm"]
        L.append(f"| {c['circuit']} | {c['n_qubits']} | {a['esp_top']} | {a['hf_top']} | {'yes' if a['top1'] else 'no'} | "
                 f"{a['hf_gap_of_esp_choice']:+.4f} ({a['hf_gap_in_shot_std']:+.1f} sd) | {a['spearman']:.2f} | {a['kendall']:.2f} | "
                 f"{a['pairwise_agreement']:.2f} | {'yes' if b['top1'] else 'no'} | {b['kendall']:.2f} | {c['ideal_sampled_HF']:.4f} |")
    L.append("\n## Overall\n")
    L.append("| metric | all profiles (sampled HF) | all profiles (exact HF) | IBM only (sampled) | IBM only (exact) |")
    L.append("|---|---:|---:|---:|---:|")
    for k, lab in (("top1_agreement", "top-1 agreement"),):
        L.append(f"| {lab} | {o['all'][k]:.3f} | {o['all_exact'][k]:.3f} | {o['ibm'][k]:.3f} | {o['ibm_exact'][k]:.3f} |")
    for k, lab in (("spearman", "Spearman rho, mean"), ("kendall", "Kendall tau, mean"), ("pairwise_agreement", "pairwise agreement, mean")):
        L.append(f"| {lab} | {o['all'][k]['mean']:.3f} | {o['all_exact'][k]['mean']:.3f} | {o['ibm'][k]['mean']:.3f} | {o['ibm_exact'][k]['mean']:.3f} |")
    for k, lab in (("kendall", "Kendall tau, min"), ("pairwise_agreement", "pairwise agreement, min")):
        L.append(f"| {lab} | {o['all'][k]['min']:.3f} | {o['all_exact'][k]['min']:.3f} | {o['ibm'][k]['min']:.3f} | {o['ibm_exact'][k]['min']:.3f} |")
    L.append(f"| HF gap of ESP's choice, mean (max) | {o['all']['hf_gap_of_esp_choice']['mean']:.4f} ({o['all']['hf_gap_of_esp_choice']['max']:.4f}) | "
             f"{o['all_exact']['hf_gap_of_esp_choice']['mean']:.4f} ({o['all_exact']['hf_gap_of_esp_choice']['max']:.4f}) | "
             f"{o['ibm']['hf_gap_of_esp_choice']['mean']:.4f} ({o['ibm']['hf_gap_of_esp_choice']['max']:.4f}) | "
             f"{o['ibm_exact']['hf_gap_of_esp_choice']['mean']:.4f} ({o['ibm_exact']['hf_gap_of_esp_choice']['max']:.4f}) |")
    L.append("\n## By family\n")
    L.append("| family | circuits | top-1 (all) | Kendall (all) | top-1 (IBM) | Kendall (IBM) |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for f, v in o["by_family"].items():
        L.append(f"| {f} | {v['n']} | {v['top1']:.2f} | {v['kendall_mean']:.2f} | {v['ibm_top1']:.2f} | {v['ibm_kendall_mean']:.2f} |")
    L.append("\n## Per device (mean over circuits)\n")
    L.append("| profile | technology | mean ESP rank | mean HF rank | mean ESP | mean exact HF |")
    L.append("|---|---|---:|---:|---:|---:|")
    for q, v in o["per_device"].items():
        L.append(f"| {q} | {v['technology']} | {v['esp_rank_mean']:.2f} | {v['hf_rank_mean']:.2f} | {v['ESP_mean']:.4f} | {v['HF_exact_mean']:.4f} |")
    L.append("\n## Per-circuit device tables\n")
    for c in out["per_circuit"]:
        rs = sorted([r for r in rows if r["circuit"] == c["circuit"]], key=lambda r: int(r["esp_rank"]))
        L.append(f"\n### {c['circuit']} ({c['n_qubits']} qubits; ideal distribution sampled with the same shots: HF {c['ideal_sampled_HF']:.4f})\n")
        L.append("| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |")
        L.append("|---:|---|---|---|---:|---:|---:|---:|---:|---:|")
        for r in rs:
            l10 = r["log10_ESP"]
            L.append(f"| {r['esp_rank']} | {r['qpu']} | {r['compile_config'].replace('qiskit_', '').replace('_seed42', '')} | {r['status']} | "
                     f"{r['ESP']:.4f} | {l10:.3f} | {r['n_2q']} | {r['HF_exact']:.4f} | {r['HF_shots_mean']:.4f} +- {r['HF_shots_std']:.4f} | {r['HF_rank']} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=DEFAULT_DIR)
    a = ap.parse_args()
    res = analyze(a.dir)
    print(json.dumps(res["overall"], indent=1, default=str))
    print(json.dumps(res["checks"], indent=1, default=str))
