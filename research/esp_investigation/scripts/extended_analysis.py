"""Analysis for the extended pilot (and re-analysis of the first pilot with the corrected
metrics): resolution thresholds of resolution.py, metrics_v2 of metrics.py, density-matrix
feasibility, approximation check, bias analysis across devices and cells, runtime, and the
reconciliation of the first pilot report's pair counts with its CSV files.

Usage (repository root):
    .venv/bin/python research/esp_investigation/scripts/extended_analysis.py --dir research/esp_investigation/results/extended
    .venv/bin/python research/esp_investigation/scripts/extended_analysis.py --dir research/esp_investigation/results --reconcile --prefix pilot_reanalysis
Writes <dir>/<prefix>_tables.md and <dir>/<prefix>_*.csv.
"""
from __future__ import annotations

import argparse
import math
import os

import numpy as np
import pandas as pd

import _env  # noqa: F401
from metrics import bootstrap_v2, pair_stats_v2, scale_fit, selection_v2, spearman_avg_ranks, summarise_v2
from resolution import PAIR_MIN_ABC, PAIR_MIN_DECADES, pair_resolvable, truth_entry

BACKENDS = ["hanoi", "brisbane", "sherbrooke", "strasbourg"]
KEY = ["track", "n", "d", "instance"]
MD: list[str] = []


def md(title, df=None, text="", floatfmt=".4g"):
    MD.append(f"\n### {title}\n")
    if text:
        MD.append(text + "\n")
    if df is not None:
        MD.append(df.to_markdown(index=False, floatfmt=floatfmt) + "\n")


def overlap(a: dict, b: dict) -> bool:
    """Truth intervals overlap (exact rows: closer than the pair threshold)."""
    if a["exact"] and b["exact"]:
        if a["quantity"] == "ABC":
            return abs(a["value"] - b["value"]) < PAIR_MIN_ABC
        if a["value"] <= 0 or b["value"] <= 0:
            return True
        return abs(math.log10(a["value"]) - math.log10(b["value"])) < PAIR_MIN_DECADES
    return not (a["hi"] < b["lo"] or b["hi"] < a["lo"])


def truth_table(gt: pd.DataFrame, methods: list[str], quantity: str) -> dict:
    """{(track, n, d, instance): {backend: entry}}; the first method in `methods` that has the
    row wins (e.g. exact density matrix, else the statevector fallback)."""
    out: dict = {}
    for m in methods:
        for _, r in gt[gt.method == m].iterrows():
            k = (r.track, int(r.n), int(r.d), int(r.instance))
            out.setdefault(k, {})
            if r.backend not in out[k]:
                out[k][r.backend] = truth_entry(r, quantity)
    return out


def evaluate(est: dict, truth: dict, label: str):
    per = []
    for k, tr in truth.items():
        e = {b: est[k][b] for b in tr if b in est.get(k, {})}
        if len(e) < 2:
            continue
        tr = {b: tr[b] for b in e}
        ps = pair_stats_v2(e, tr, pair_resolvable)
        sel = selection_v2(e, tr, overlap)
        per.append({"truth": label, "track": k[0], "n": k[1], "d": k[2], "instance": k[3], **ps, **sel,
                    "spearman": spearman_avg_ranks(e, tr)})
    cells = []
    keys = sorted({(r["track"], r["n"], r["d"]) for r in per})
    for (t, n, d) in keys + [("pooled", "", "")]:
        rs = per if t == "pooled" else [r for r in per if (r["track"], r["n"], r["d"]) == (t, n, d)]
        if rs:
            cells.append({"truth": label, "track": t, "n": n, "d": d, **summarise_v2(rs), **bootstrap_v2(rs)})
    return pd.DataFrame(cells), per


def bootstrap_mean_by_instance(df: pd.DataFrame, col: str, group: str, n_resample=1000, seed=0) -> pd.DataFrame:
    """Mean of `col` per `group` with a percentile interval from resampling instances (all
    devices of an instance move together)."""
    rng = np.random.default_rng(seed)
    inst = df[KEY].drop_duplicates().values.tolist()
    idx = {tuple(k): df[(df.track == k[0]) & (df.n == k[1]) & (df.d == k[2]) & (df.instance == k[3])] for k in map(tuple, inst)}
    groups = sorted(df[group].unique(), key=str)
    draws = {g: [] for g in groups}
    for _ in range(n_resample):
        pick = pd.concat([idx[tuple(inst[i])] for i in rng.integers(0, len(inst), len(inst))])
        m = pick.groupby(group)[col].mean()
        for g in groups:
            draws[g].append(m.get(g, np.nan))
    rows = []
    for g in groups:
        a = np.array([v for v in draws[g] if not np.isnan(v)])
        sub = df[df[group] == g][col]
        rows.append({group: g, "n_rows": len(sub), "mean": sub.mean(), "sd": sub.std(), "lo": np.percentile(a, 2.5) if len(a) else np.nan,
                     "hi": np.percentile(a, 97.5) if len(a) else np.nan})
    return pd.DataFrame(rows)


def permutation_device_effect(df: pd.DataFrame, col: str, n_perm=2000, seed=0) -> dict:
    """Within-instance permutation test of the device labels: statistic = between-device sum of
    squares of the device means of the instance-centred bias."""
    rng = np.random.default_rng(seed)
    d = df.reset_index(drop=True).copy()
    d["centred"] = d[col] - d.groupby(KEY)[col].transform("mean")
    def stat(values, labels):
        s = pd.Series(values).groupby(labels).agg(["mean", "size"])
        return float((s["size"] * s["mean"] ** 2).sum())
    obs = stat(d.centred.values, d.backend.values)
    groups = [g.index.values for _, g in d.groupby(KEY)]
    labels = d.backend.values.copy()
    count = 0
    for _ in range(n_perm):
        perm = labels.copy()
        for g in groups:
            perm[g] = rng.permutation(perm[g])
        if stat(d.centred.values, perm) >= obs:
            count += 1
    return {"statistic": obs, "p_value": (count + 1) / (n_perm + 1), "n_perm": n_perm}


def permutation_cell_effect(df: pd.DataFrame, col: str, n_perm=2000, seed=0) -> dict:
    """Between-instance permutation test of the cell labels (n, d) on the instance-mean bias."""
    rng = np.random.default_rng(seed)
    inst = df.groupby(KEY)[col].mean().reset_index()
    inst["cell"] = inst.n.astype(str) + "/" + inst.d.astype(str)
    def stat(values, labels):
        s = pd.Series(values).groupby(labels).agg(["mean", "size"])
        gm = values.mean()
        return float((s["size"] * (s["mean"] - gm) ** 2).sum())
    obs = stat(inst[col].values, inst.cell.values)
    count = sum(stat(inst[col].values, rng.permutation(inst.cell.values)) >= obs for _ in range(n_perm))
    return {"statistic": obs, "p_value": (count + 1) / (n_perm + 1), "n_perm": n_perm, "n_instances": len(inst)}


def paired_device_differences(df: pd.DataFrame, col: str, n_resample=1000, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    w = df.pivot_table(index=KEY, columns="backend", values=col)
    rows = []
    from itertools import combinations
    for a, b in combinations([x for x in BACKENDS if x in w.columns], 2):
        diff = (w[a] - w[b]).dropna().values
        if len(diff) == 0:
            continue
        boots = [rng.choice(diff, len(diff)).mean() for _ in range(n_resample)]
        rows.append({"pair": f"{a} - {b}", "n_instances": len(diff), "mean_diff": diff.mean(),
                     "lo": np.percentile(boots, 2.5), "hi": np.percentile(boots, 97.5),
                     "frac_positive": float((diff > 0).mean()), "excludes_0": bool(np.percentile(boots, 2.5) > 0 or np.percentile(boots, 97.5) < 0)})
    return pd.DataFrame(rows)


def main(d: str, reconcile: bool, prefix: str = "extended") -> None:
    idx = pd.read_csv(os.path.join(d, "pilot_compiled_index.csv"))
    gt = pd.read_csv(os.path.join(d, "pilot_ground_truth.csv"))
    if "active_qubits_sched" not in gt.columns:           # first pilot predates this column
        gt["active_qubits_sched"] = gt.sim_qubits
    fails = pd.read_csv(os.path.join(d, "pilot_failures.csv"))
    man = pd.read_csv(os.path.join(d, "pilot_circuits", "manifest.csv"))
    r1 = idx[(idx.route == "R1") & idx.compile_ok].copy()
    r0 = idx[(idx.route == "R0") & idx.compile_ok].copy()
    MD.clear()
    MD.append(f"# Tables for `{os.path.relpath(d)}` (extended_analysis.py, corrected metrics, resolution.py thresholds)\n")
    MD.append(f"Compiled rows: {len(idx)} ({len(r1)} R1 ok, {len(r0)} R0 ok). Ground-truth rows: {len(gt)} "
              f"({', '.join(f'{m}: {c}' for m, c in gt.method.value_counts().sort_index().items())}). Failure records: {len(fails)}.\n")

    # ---- circuits
    md("Benchmark circuits per cell (base circuits)", man.groupby(["track", "n", "d"]).agg(
        instances=("instance", "size"), logical_depth_mean=("logical_depth", "mean"), n_1q_mean=("n_1q", "mean"),
        n_cx_mean=("n_cx", "mean")).reset_index(), floatfmt=".3g")

    # ---- P1 / integrity / validation
    md("Log-space ESP vs reference and mirror integrity", pd.DataFrame([{
        "rows": len(r1), "ESP_agree_1e-9": int(r1.agree.sum()), "max_rel_diff_ESP": r1.rel_diff_ESP.max(),
        "max_sched_vs_fast_duration": r1.sched_duration_rel_diff.max(),
        "noiseless_ok": int(r1.noiseless_ok.sum()), "halves_equal_2q": int(r1.halves_equal_2q.sum()),
        "no_cross_barrier_cancellation": int(r1.no_cross_barrier_cancellation.sum()),
        "unsupported_instructions": int(r1.n_unsupported.sum()), "faulty_uses_R1": int(r1.n_faulty_uses.sum()),
        "faulty_uses_R0": int(r0.faulty_uses.sum()), "all_checks_pass": int(r1.all_checks_pass.sum())}]), floatfmt=".3g")
    md("Compiled size per cell (R1, compiled unitary U_c and mirror)", r1.groupby(["track", "n", "d"]).agg(
        rows=("uc_n_2q", "size"), uc_2q_mean=("uc_n_2q", "mean"), uc_gates_mean=("uc_gate_count", "mean"),
        uc_active_min=("uc_active_qubits", "min"), uc_active_max=("uc_active_qubits", "max"),
        mirror_gates_mean=("mirror_gates", "mean"), delays_mean=("n_delays", "mean"),
        log10_ESP_min=("log10_ESP", "min"), log10_ESP_max=("log10_ESP", "max"),
        compile_s_max=("compile_time_s", "max"), mirror_check_s_max=("mirror_time_s", "max")).reset_index(), floatfmt=".3g")

    # ---- sampled check
    samp = gt[gt.method == "sampled_kraus_dm"].merge(gt[gt.method == "exact_kraus_dm"][KEY + ["backend", "SP"]],
                                                     on=KEY + ["backend"], suffixes=("", "_exact"))
    if len(samp):
        samp["z_SP"] = (samp.SP - samp.SP_exact) / np.sqrt(samp.SP_exact * (1 - samp.SP_exact) / samp.shots)
        samp["expected_count_at_max_z"] = samp.p_exact_at_max_z * samp.shots
        samp["observed_count_at_max_z"] = samp.p_sampled_at_max_z * samp.shots
        md("Exact probabilities vs 200,000-shot sampling (rows with n <= 8)", pd.DataFrame([{
            "rows": len(samp), "max_abs_z_SP": samp.z_SP.abs().max(), "rows_abs_z_SP_gt_3": int((samp.z_SP.abs() > 3).sum()),
            "rows_with_outcome_z_gt4": int((samp.n_outcomes_z_gt4 > 0).sum()),
            "of_which_expected_count_ge_10": int(((samp.n_outcomes_z_gt4 > 0) & (samp.expected_count_at_max_z >= 10)).sum()),
            "max_abs_diff_any_outcome": samp.max_abs_diff.max()}]), floatfmt=".3g",
           text="Per-outcome z-scores are only meaningful where the expected count is large; the rows flagged with z > 4 "
                "are checked for the expected count of the flagged outcome (Poisson regime when below 10).")
        md("Sampled-check rows whose worst outcome has z > 4", samp[samp.n_outcomes_z_gt4 > 0][["n", "d", "instance", "backend", "SP_exact", "SP", "z_SP", "max_z_outcomes", "expected_count_at_max_z", "observed_count_at_max_z"]], floatfmt=".3g")

    # ---- density-matrix feasibility
    dm = gt[gt.method.isin(["exact_kraus_dm", "dm_pauli", "sampled_kraus_sv"])]
    md("Simulation cost per method, width and active qubits (scheduled circuit)", dm.groupby(["method", "n", "active_qubits_sched"]).agg(
        rows=("sim_time_s", "size"), sim_qubits=("sim_qubits", "max"), time_min_s=("sim_time_s", "min"), time_median_s=("sim_time_s", "median"),
        time_max_s=("sim_time_s", "max"), gates_mean=("gates_mirror", "mean"), gates_max=("gates_mirror", "max")).reset_index(), floatfmt=".3g")
    skipped = fails[fails.error.str.contains("dm_max_qubits", na=False)] if len(fails) else fails
    md("Rows above the density-matrix limit (fallback to 10,000-shot statevector sampling)",
       skipped[KEY + ["backend", "stage", "error"]] if len(skipped) else pd.DataFrame([{"rows_above_limit": 0}]))
    st = gt[gt.method == "stabilizer_pauli"].copy()
    st["s_per_op_shot"] = st.sim_time_s / ((st.gates_mirror + st.n_delays) * st.shots)
    md("Stabilizer cost", st.groupby(["n", "d"]).agg(rows=("sim_time_s", "size"), time_median_s=("sim_time_s", "median"), time_max_s=("sim_time_s", "max"),
                                                      ops_mean=("gates_mirror", "mean"), s_per_op_shot_median=("s_per_op_shot", "median"),
                                                      s_per_op_shot_max=("s_per_op_shot", "max")).reset_index(), floatfmt=".3g")

    # ---- resolution map with the new thresholds
    rows = []
    for _, r in gt[gt.method.isin(["exact_kraus_dm", "stabilizer_pauli", "sampled_kraus_sv"])].iterrows():
        e = {q: truth_entry(r, q) for q in ("SP", "POL", "ABC")}
        rows.append({**{k: r[k] for k in KEY + ["backend", "method", "c", "SP", "POL", "ABC", "log10_ESP"]},
                     "SP_status": e["SP"]["status"], "SP_side": e["SP"]["side"], "POL_status": e["POL"]["status"],
                     "ABC_status": e["ABC"]["status"], "p_uniform": 2.0 ** (-int(r.n))})
    rm = pd.DataFrame(rows)
    rm.to_csv(os.path.join(d, f"{prefix}_resolution_map.csv"), index=False)
    agg = rm.groupby(["track", "method", "n", "d"]).agg(rows=("SP", "size"),
                                                         SP_resolved=("SP_status", lambda s: int((s == "resolved").sum())),
                                                         SP_below_ref=("SP_side", lambda s: int((s == "below").sum())),
                                                         SP_bounded_or_at_ref=("SP_status", lambda s: int(s.isin(["bounded", "at_reference"]).sum())),
                                                         SP_unresolved=("SP_status", lambda s: int((s == "unresolved").sum())),
                                                         POL_resolved=("POL_status", lambda s: int((s == "resolved").sum())),
                                                         ABC_resolved=("ABC_status", lambda s: int((s == "resolved").sum())),
                                                         SP_min=("SP", "min"), SP_max=("SP", "max"), POL_min=("POL", "min"), POL_max=("POL", "max"),
                                                         log10_ESP_min=("log10_ESP", "min"), log10_ESP_max=("log10_ESP", "max")).reset_index()
    md("Resolution map under the resolution.py thresholds", agg, floatfmt=".3g")

    # ---- approximation check (Track B: exact vs stabilizer vs dm_pauli)
    ex = gt[(gt.track == "B") & (gt.method == "exact_kraus_dm")]
    stb = gt[(gt.track == "B") & (gt.method == "stabilizer_pauli")]
    dmp = gt[(gt.track == "B") & (gt.method == "dm_pauli")]
    ap = ex.merge(stb, on=KEY + ["backend"], suffixes=("_exact", "_stab")).merge(
        dmp[KEY + ["backend", "SP", "POL", "ABC"]].rename(columns={"SP": "SP_dmp", "POL": "POL_dmp", "ABC": "ABC_dmp"}), on=KEY + ["backend"], how="left")
    if len(ap):
        ap["bias_log10_SP"] = np.log10(ap.SP_stab.where(ap.SP_stab > 0)) - np.log10(ap.SP_exact)
        ap["bias_log10_SP_dm_pauli"] = np.log10(ap.SP_dmp.where(ap.SP_dmp > 0)) - np.log10(ap.SP_exact)
        ap["bias_POL"] = ap.POL_stab - ap.POL_exact
        ap["z_SP_stab_vs_dm_pauli"] = (ap.SP_stab - ap.SP_dmp) / np.sqrt(ap.SP_dmp * (1 - ap.SP_dmp) / ap.shots_stab)
        ap.to_csv(os.path.join(d, f"{prefix}_approximation_check.csv"), index=False)
        arows = []
        for (n, dd), g in list(ap.groupby(["n", "d"])) + [(("pooled", ""), ap)]:
            C = D = Cr = Dr = 0
            regs = []
            for _, gi in g.groupby(KEY):
                tr_ex = {r.backend: truth_entry({"n": r.n, "c": -1, "SP": r.SP_exact, "SP_lo": r.SP_exact, "SP_hi": r.SP_exact,
                                                 "POL": r.POL_exact, "POL_lo": r.POL_exact, "POL_hi": r.POL_exact,
                                                 "ABC": r.ABC_exact, "ABC_lo": r.ABC_exact, "ABC_hi": r.ABC_exact}, "SP") for r in gi.itertuples()}
                tr_st = {r.backend: truth_entry({"n": r.n, "c": r.c_stab, "SP": r.SP_stab, "SP_lo": r.SP_lo_stab, "SP_hi": r.SP_hi_stab,
                                                 "POL": r.POL_stab, "POL_lo": r.POL_lo_stab, "POL_hi": r.POL_hi_stab,
                                                 "ABC": r.ABC_stab, "ABC_lo": r.ABC_lo_stab, "ABC_hi": r.ABC_hi_stab}, "SP") for r in gi.itertuples()}
                est = {b: (math.log10(t["value"]) if t["value"] > 0 else -math.inf) for b, t in tr_st.items()}
                ps = pair_stats_v2(est, tr_ex, lambda a, b: True)
                # resolvable under the sampled intervals of the approximated instrument
                pr = pair_stats_v2(est, tr_st, pair_resolvable)
                C += ps["C"]; D += ps["D"]; Cr += pr["C_res"]; Dr += pr["D_res"]
                R = [b for b in tr_ex if tr_ex[b]["status"] == "resolved"]
                if len(R) >= 2:
                    best_ex = max(R, key=lambda b: tr_ex[b]["value"]); best_st = max(est, key=est.get)
                    regs.append(math.log10(tr_ex[best_ex]["value"]) - math.log10(tr_ex[best_st]["value"]))
            arows.append({"n": n, "d": dd, "rows": len(g), "C": C, "D": D, "concordance_resolved_pairs": C / (C + D) if C + D else np.nan,
                          "C_res": Cr, "D_res": Dr, "concordance_resolvable_pairs": Cr / (Cr + Dr) if Cr + Dr else np.nan,
                          "approx_regret_n": len(regs), "approx_regret_median": np.median(regs) if regs else np.nan,
                          "approx_regret_p90": np.percentile(regs, 90) if regs else np.nan, "approx_regret_max": max(regs) if regs else np.nan,
                          "bias_log10_SP_median": g.bias_log10_SP.median(), "bias_log10_SP_p90_abs": g.bias_log10_SP.abs().quantile(0.9),
                          "bias_log10_SP_dm_pauli_median": g.bias_log10_SP_dm_pauli.median(), "bias_log10_SP_dm_pauli_max_abs": g.bias_log10_SP_dm_pauli.abs().max(),
                          "bias_POL_median": g.bias_POL.median(), "bias_POL_max_abs": g.bias_POL.abs().max(),
                          "max_abs_z_stab_vs_dm_pauli": g.z_SP_stab_vs_dm_pauli.abs().max()})
        md("Approximation check (design 8.6) with the resolution.py thresholds: exact Kraus vs Pauli-approximated model", pd.DataFrame(arows), floatfmt=".3g",
           text="Pairs: both devices SP-resolved under the exact model (concordance_resolved_pairs); resolvable: the sampled Wilson intervals of the "
                "approximated instrument are disjoint. Regret: exact SP of the exact-best minus exact SP of the device the approximated model ranks first.")

    # ---- metrics v2
    est = {}
    for r in r1.itertuples():
        est.setdefault((r.track, int(r.n), int(r.d), int(r.instance)), {})[r.backend] = r.log10_ESP
    cells, per = [], []
    for label, track, methods, q in [("A: exact SP (+sv fallback)", "A", ["exact_kraus_dm", "sampled_kraus_sv"], "SP"),
                                     ("A: exact POL (+sv fallback)", "A", ["exact_kraus_dm", "sampled_kraus_sv"], "POL"),
                                     ("A: exact ABC (+sv fallback)", "A", ["exact_kraus_dm", "sampled_kraus_sv"], "ABC"),
                                     ("B: stabilizer SP", "B", ["stabilizer_pauli"], "SP"),
                                     ("B: stabilizer POL", "B", ["stabilizer_pauli"], "POL"),
                                     ("B: stabilizer ABC", "B", ["stabilizer_pauli"], "ABC"),
                                     ("B: exact SP (+sv fallback)", "B", ["exact_kraus_dm", "sampled_kraus_sv"], "SP"),
                                     ("B: exact POL (+sv fallback)", "B", ["exact_kraus_dm", "sampled_kraus_sv"], "POL")]:
        tr = truth_table(gt[gt.track == track], methods, q)
        c, p = evaluate(est, tr, label)
        cells.append(c); per += p
    cells = pd.concat(cells, ignore_index=True)
    cells.to_csv(os.path.join(d, f"{prefix}_metrics_by_cell.csv"), index=False)
    pd.DataFrame(per).to_csv(os.path.join(d, f"{prefix}_metrics_by_instance.csv"), index=False)
    show = ["truth", "track", "n", "d", "n_instances", "C", "D", "T", "U", "concordance", "kendall_tau_a", "unresolved_frac",
            "C_res", "D_res", "concordance_res", "unresolvable_frac", "spearman_mean", "n_spearman",
            "n_evaluable", "n_decidable", "undecidable_frac", "best_uncertain_frac", "accuracy", "tolerant_accuracy",
            "abs_regret_mean", "abs_regret_p90", "abs_regret_max", "log_regret_n", "log_regret_median", "log_regret_p90", "log_regret_max",
            "censored_n", "censored_lb_min", "concordance_lo", "concordance_hi", "accuracy_lo", "accuracy_hi"]
    md("Rank and selection metrics (corrected) per cell and pooled", cells[show], floatfmt=".3g",
       text="C/D/T/U: concordant, discordant, tied, unresolved pairs (either device not resolved, or resolved on different sides of the reference). "
            "`*_res`: resolvable pairs only. Spearman uses average ranks and needs >= 3 resolved devices. Accuracy is over decidable instances; "
            "`undecidable_frac` counts instances whose ESP choice is not resolved and cannot be placed against the best; `best_uncertain_frac` counts "
            "instances where a non-resolved device could still be the true best. Bootstrap intervals resample instances.")

    # ---- scale + bias analysis (objective 9)
    bias_rows = []
    for track, methods in [("A", ["exact_kraus_dm", "sampled_kraus_sv"]), ("B", ["exact_kraus_dm", "sampled_kraus_sv"]), ("B", ["stabilizer_pauli"])]:
        for q in ("SP", "POL"):
            tr = truth_table(gt[gt.track == track], methods, q)
            for k, devs in tr.items():
                for b, t in devs.items():
                    if t["status"] == "resolved" and t["value"] > 0 and k in est and b in est[k]:
                        bias_rows.append({"track": track, "method": methods[0], "quantity": q, "n": k[1], "d": k[2], "instance": k[3],
                                          "backend": b, "log10_truth": math.log10(t["value"]), "log10_ESP": est[k][b],
                                          "bias": est[k][b] - math.log10(t["value"]),
                                          "mirror_2q": int(r1[(r1.track == track) & (r1.n == k[1]) & (r1.d == k[2]) & (r1.instance == k[3]) & (r1.backend == b)].n_2q.iloc[0]),
                                          "mirror_gates": int(r1[(r1.track == track) & (r1.n == k[1]) & (r1.d == k[2]) & (r1.instance == k[3]) & (r1.backend == b)].mirror_gates.iloc[0])})
    bias = pd.DataFrame(bias_rows)
    bias.to_csv(os.path.join(d, f"{prefix}_bias_rows.csv"), index=False)
    sc = []
    for (track, method, q), g in bias.groupby(["track", "method", "quantity"]):
        for (n, dd), h in list(g.groupby(["n", "d"])) + [(("pooled", ""), g)]:
            f = scale_fit(h.log10_truth.values, h.log10_ESP.values)
            sc.append({"track": track, "method": method, "truth": q, "n": n, "d": dd, **f, "bias_mean": h.bias.mean(), "bias_sd": h.bias.std()})
    md("Scale agreement: log10 ESP against log10 truth on resolved rows", pd.DataFrame(sc), floatfmt=".3g")
    btab, tests = [], []
    for (track, method, q), g in bias.groupby(["track", "method", "quantity"]):
        if g[KEY].drop_duplicates().shape[0] < 4:
            continue
        lab = f"{track}:{method}:{q}"
        bd = bootstrap_mean_by_instance(g, "bias", "backend"); bd.insert(0, "truth", lab)
        g2 = g.copy(); g2["cell"] = g2.n.astype(str) + "/" + g2.d.astype(str)
        bc = bootstrap_mean_by_instance(g2, "bias", "cell"); bc.insert(0, "truth", lab)
        btab.append(("device", bd)); btab.append(("cell", bc))
        pdv = permutation_device_effect(g, "bias"); pcl = permutation_cell_effect(g, "bias")
        fit = np.polyfit(np.log10(g.mirror_gates), g.bias, 1)
        rng = np.random.default_rng(1)
        inst = g[KEY].drop_duplicates().values.tolist()
        slopes = []
        for _ in range(500):
            pick = pd.concat([g[(g.track == k[0]) & (g.n == k[1]) & (g.d == k[2]) & (g.instance == k[3])] for k in [tuple(inst[i]) for i in rng.integers(0, len(inst), len(inst))]])
            if pick.mirror_gates.nunique() > 1:
                slopes.append(np.polyfit(np.log10(pick.mirror_gates), pick.bias, 1)[0])
        tests.append({"truth": lab, "rows": len(g), "instances": len(inst), "bias_mean": g.bias.mean(),
                      "device_effect_p": pdv["p_value"], "cell_effect_p": pcl["p_value"],
                      "slope_bias_vs_log10_gates": fit[0], "slope_lo": np.percentile(slopes, 2.5) if slopes else np.nan,
                      "slope_hi": np.percentile(slopes, 97.5) if slopes else np.nan,
                      "pearson_bias_vs_log10_gates": float(np.corrcoef(np.log10(g.mirror_gates), g.bias)[0, 1]) if g.mirror_gates.nunique() > 1 else np.nan})
        pdd = paired_device_differences(g, "bias"); pdd.insert(0, "truth", lab)
        btab.append(("pairs", pdd))
    md("Bias (log10 ESP - log10 truth) per device, with instance-bootstrap intervals",
       pd.concat([t for k, t in btab if k == "device"], ignore_index=True), floatfmt=".3g")
    md("Bias per cell (n/d), with instance-bootstrap intervals", pd.concat([t for k, t in btab if k == "cell"], ignore_index=True), floatfmt=".3g")
    md("Paired device differences in bias (same instance), bootstrap intervals", pd.concat([t for k, t in btab if k == "pairs"], ignore_index=True), floatfmt=".3g")
    md("Permutation tests and complexity trend of the bias", pd.DataFrame(tests), floatfmt=".3g",
       text="device_effect_p: permutation of device labels within each instance (2,000 permutations); cell_effect_p: permutation of cell labels across "
            "instances; slope: linear fit of bias against log10 of the mirror's gate count with an instance-bootstrap interval.")
    dc = bias[bias.method == "exact_kraus_dm"].groupby(["track", "quantity", "n", "d", "backend"]).bias.mean().unstack("backend").reset_index()
    md("Device x cell mean bias (exact Kraus rows)", dc, floatfmt=".3g")

    # ---- R0 vs R1
    cmp_ = r0.merge(r1, on=KEY + ["backend"], suffixes=("_R0", "_R1"))
    md("Route R0 vs R1", cmp_.groupby(["track", "backend"]).agg(rows=("uc_n_2q_R0", "size"), R0_faulty_uses=("faulty_uses_R0", "sum"),
                                                                 n2q_R0=("uc_n_2q_R0", "sum"), n2q_R1=("uc_n_2q_R1", "sum")).reset_index())
    md("Failure records", fails if len(fails) else pd.DataFrame([{"failures": 0}]))

    # ---- reconciliation of the first pilot report
    if reconcile:
        mi = pd.read_csv(os.path.join(d, "pilot_metrics_by_instance.csv"))
        apc = pd.read_csv(os.path.join(d, "pilot_approximation_check.csv"))
        rec = []
        for label, claim in [("B:stabilizer_pauli:SP", "31/32 = 0.97"), ("B:stabilizer_pauli:POL", "31/32 = 0.97"), ("B:stabilizer_pauli:ABC", "29/30 = 0.97")]:
            g = mi[mi.truth == label]
            rec.append({"report statement (section 2.6, resolvable pairs)": f"{label}: {claim}", "CSV (pilot_metrics_by_instance.csv)": f"{int(g.C_res.sum())}/{int(g.C_res.sum() + g.D_res.sum())} = {g.C_res.sum() / (g.C_res.sum() + g.D_res.sum()):.3f}"})
        for label, claim in [("A:exact_kraus_dm:SP", "40/48 = 0.83"), ("A:exact_kraus_dm:POL", "42/48 = 0.88"), ("A:exact_kraus_dm:ABC", "37/48 = 0.77"),
                             ("B:stabilizer_pauli:SP", "39/47 = 0.83"), ("B:stabilizer_pauli:POL", "39/43 = 0.91"), ("B:stabilizer_pauli:ABC", "43/48 = 0.90"),
                             ("B:exact_kraus_dm:SP", "42/48 = 0.88")]:
            g = mi[mi.truth == label]
            rec.append({"report statement (section 2.6, resolvable pairs)": f"{label} all resolved pairs: {claim}", "CSV (pilot_metrics_by_instance.csv)": f"{int(g.C.sum())}/{int(g.C.sum() + g.D.sum())} = {g.C.sum() / (g.C.sum() + g.D.sum()):.3f}"})
        md("Reconciliation of the first pilot report's pair counts with its CSV files", pd.DataFrame(rec))

    out = os.path.join(d, f"{prefix}_tables.md")
    with open(out, "w") as f:
        f.write("\n".join(MD))
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(_env.RESULTS, "extended"))
    ap.add_argument("--reconcile", action="store_true", help="add the reconciliation table (first pilot directory)")
    ap.add_argument("--prefix", default="extended", help="output file prefix (use pilot_reanalysis for the first pilot)")
    a = ap.parse_args()
    main(a.dir, a.reconcile, a.prefix)
