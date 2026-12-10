"""Analysis of the large-circuit run (results/large/, run_large.py) with the version-3 metrics:

  objective 1  ESP ranking reliability against width (n = 16, 20, 25, plus the extended pilot's
               n = 8, 12 stabilizer rows re-evaluated with the same metrics and thresholds)
  objective 2  device dependence of the ESP bias against complexity
  objective 3  pairwise agreement, strict / tolerant selection accuracy, regret, unresolved pairs
  objective 4  training-free baselines (hardware-only rankings, compiled gate counts)
  objective 5  gate / measurement / idle contributions to the bias and to wrong selections
  objective 6  pair resolvability from disjoint intervals, whatever the side of the reference
  objective 7  selection with every device (resolved or not) as a possible best
  objective 8  transpiler-seed variability and instance-bootstrap intervals
  objective 9  circuits where every device is noise-dominated
  objective 10 the Pauli approximation is labelled as not validated at these widths

Usage (repository root):
    .venv/bin/python research/esp_investigation/scripts/large_analysis.py [--dir research/esp_investigation/results/large]
Writes <dir>/large_tables.md and <dir>/large_*.csv.
"""
from __future__ import annotations

import argparse
import math
import os
from itertools import combinations

import numpy as np
import pandas as pd

import _env  # noqa: F401
from hw_baselines import CIRCUIT_KEYS, HW_KEYS, hardware_summary
from metrics import pair_stats_v3, scale_fit, selection_v3, spearman_v3, summarise_v3
from resolution import pair_resolvable_v3, truth_entry_v3

BACKENDS = ["hanoi", "brisbane", "sherbrooke", "strasbourg"]
KEY = ["track", "n", "d", "instance", "seed"]          # one compiled circuit (seed-specific)
INST = ["track", "n", "d", "instance"]                 # one logical circuit (all seeds)
MD: list[str] = []
OUT = ""


def md(title, df=None, text="", floatfmt=".3g"):
    MD.append(f"\n### {title}\n")
    if text:
        MD.append(text + "\n")
    if df is not None:
        MD.append(df.to_markdown(index=False, floatfmt=floatfmt) + "\n")


def save(df: pd.DataFrame, name: str) -> None:
    df.to_csv(os.path.join(OUT, f"large_{name}.csv"), index=False)


# ----------------------------------------------------------------------------- loading
def load(d: str, seed_default: int | None = None):
    idx = pd.read_csv(os.path.join(d, "pilot_compiled_index.csv"))
    gt = pd.read_csv(os.path.join(d, "pilot_ground_truth.csv"))
    fails = pd.read_csv(os.path.join(d, "pilot_failures.csv"))
    for df in (idx, gt, fails):
        if "seed" not in df.columns:
            df["seed"] = seed_default
    return idx, gt, fails


def truth_tables(gt: pd.DataFrame, method: str, quantity: str) -> dict:
    out: dict = {}
    for r in gt[gt.method == method].to_dict("records"):
        k = (r["track"], int(r["n"]), int(r["d"]), int(r["instance"]), int(r["seed"]))
        out.setdefault(k, {})[r["backend"]] = truth_entry_v3(r, quantity)
    return out


def estimates(r1: pd.DataFrame, col: str, sign: float = 1.0) -> dict:
    out: dict = {}
    for r in r1.itertuples():
        out.setdefault((r.track, int(r.n), int(r.d), int(r.instance), int(r.seed)), {})[r.backend] = sign * float(getattr(r, col))
    return out


def fixed_estimates(keys, hw: dict, col: str) -> dict:
    return {k: {b: hw[b][col] for b in BACKENDS} for k in keys}


# ----------------------------------------------------------------------------- evaluation
def evaluate(est: dict, truth: dict, label: str) -> list[dict]:
    per = []
    for k, tr in truth.items():
        e = {b: est[k][b] for b in tr if b in est.get(k, {})}
        if len(e) < 2:
            continue
        tr = {b: tr[b] for b in e}
        per.append({"estimator": label, "track": k[0], "n": k[1], "d": k[2], "instance": k[3], "seed": k[4],
                    **pair_stats_v3(e, tr, pair_resolvable_v3), **selection_v3(e, tr), "spearman": spearman_v3(e, tr)})
    return per


def bootstrap_inst(rows: list[dict], keys=("concordance_res", "strict_accuracy", "tolerant_accuracy"), n_resample=1000, seed=0) -> dict:
    """Percentile intervals from resampling logical circuits (all seeds of an instance together)."""
    rng = np.random.default_rng(seed)
    groups: dict = {}
    for r in rows:
        groups.setdefault((r["track"], r["n"], r["d"], r["instance"]), []).append(r)
    gl = list(groups.values())
    if not gl:
        return {f"{k}_{b}": float("nan") for k in keys for b in ("lo", "hi")}
    vals = {k: [] for k in keys}
    for _ in range(n_resample):
        pick = [r for i in rng.integers(0, len(gl), len(gl)) for r in gl[i]]
        s = summarise_v3(pick)
        for k in keys:
            vals[k].append(s[k])
    out = {}
    for k in keys:
        a = np.array([v for v in vals[k] if not math.isnan(v)])
        out[f"{k}_lo"] = float(np.percentile(a, 2.5)) if len(a) else float("nan")
        out[f"{k}_hi"] = float(np.percentile(a, 97.5)) if len(a) else float("nan")
    return out


def summarise_by(per: list[dict], by: list[str], boot: bool = True) -> pd.DataFrame:
    rows = []
    df = pd.DataFrame(per)
    if df.empty:
        return df
    for vals, g in df.groupby(by, sort=True):
        vals = vals if isinstance(vals, tuple) else (vals,)
        rs = g.to_dict("records")
        rows.append({**dict(zip(by, vals)), **summarise_v3(rs), **(bootstrap_inst(rs) if boot else {})})
    return pd.DataFrame(rows)


SHOW = ["n_instances", "n_evaluable", "n_pairs", "C_res", "D_res", "T_res", "U_res", "concordance_res", "concordance_res_lo", "concordance_res_hi",
        "unresolvable_frac", "C", "D", "U", "concordance", "kendall_tau_a", "C_r", "D_r", "U_r", "concordance_r", "spearman_mean", "n_spearman",
        "n_strict_decidable", "undecidable_frac", "strict_accuracy", "strict_accuracy_lo", "strict_accuracy_hi",
        "tolerant_accuracy", "tolerant_accuracy_lo", "tolerant_accuracy_hi", "point_accuracy", "n_point", "candidates_mean",
        "n_censored", "n_all_noise_dominated", "abs_regret_mean", "abs_regret_p90", "abs_regret_max", "abs_regret_lb_max",
        "n_regret_lb_positive", "log_regret_n", "log_regret_median", "log_regret_p90", "log_regret_max", "log_regret_lb_max"]


def show(df: pd.DataFrame, front: list[str]) -> pd.DataFrame:
    return df[[c for c in front + SHOW if c in df.columns]]


# ----------------------------------------------------------------------------- bias helpers
def permutation_device_effect(df: pd.DataFrame, col: str, n_perm=2000, seed=0) -> dict:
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
    spread = d.groupby("backend").centred.mean()
    return {"device_ss": obs, "device_effect_p": (count + 1) / (n_perm + 1), "n_perm": n_perm,
            "device_range": float(spread.max() - spread.min()), "n_rows": len(d), "n_circuits": len(groups)}


def permutation_cell_effect(df: pd.DataFrame, col: str, n_perm=2000, seed=0) -> dict:
    rng = np.random.default_rng(seed)
    inst = df.groupby(KEY)[col].mean().reset_index()
    inst["cell"] = inst.n.astype(str) + "/" + inst.d.astype(str)

    def stat(values, labels):
        s = pd.Series(values).groupby(labels).agg(["mean", "size"])
        return float((s["size"] * (s["mean"] - values.mean()) ** 2).sum())
    obs = stat(inst[col].values, inst.cell.values)
    count = sum(stat(inst[col].values, rng.permutation(inst.cell.values)) >= obs for _ in range(n_perm))
    return {"cell_ss": obs, "cell_effect_p": (count + 1) / (n_perm + 1), "n_circuits": len(inst)}


def paired_device_differences(df: pd.DataFrame, col: str, n_resample=1000, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    w = df.pivot_table(index=KEY, columns="backend", values=col)
    rows = []
    for a, b in combinations([x for x in BACKENDS if x in w.columns], 2):
        diff = (w[a] - w[b]).dropna().values
        if len(diff) == 0:
            continue
        boots = [rng.choice(diff, len(diff)).mean() for _ in range(n_resample)]
        lo, hi = np.percentile(boots, 2.5), np.percentile(boots, 97.5)
        rows.append({"pair": f"{a} - {b}", "n_circuits": len(diff), "mean_diff": diff.mean(), "lo": lo, "hi": hi,
                     "frac_positive": float((diff > 0).mean()), "excludes_0": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(rows)


def bias_rows(r1: pd.DataFrame, gt: pd.DataFrame, method: str, quantity: str) -> pd.DataFrame:
    tr = truth_tables(gt, method, quantity)
    est = estimates(r1, "log10_ESP")
    size = {(r.track, int(r.n), int(r.d), int(r.instance), int(r.seed), r.backend): (int(r.mirror_gates), int(r.n_2q), float(r.duration_us))
            for r in r1.itertuples()}
    rows = []
    for k, devs in tr.items():
        for b, t in devs.items():
            if t["status"] == "resolved" and t["value"] > 0 and k in est and b in est[k]:
                g, q2, dur = size[k + (b,)]
                rows.append({"method": method, "quantity": quantity, "track": k[0], "n": k[1], "d": k[2], "instance": k[3], "seed": k[4],
                             "backend": b, "log10_truth": math.log10(t["value"]), "log10_ESP": est[k][b],
                             "bias": est[k][b] - math.log10(t["value"]), "mirror_gates": g, "mirror_2q": q2, "duration_us": dur})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- main
def main(d: str) -> None:
    global OUT
    OUT = d
    idx, gt, fails = load(d)
    man = pd.read_csv(os.path.join(d, "pilot_circuits", "manifest.csv"))
    r1 = idx[(idx.route == "R1") & idx.compile_ok].copy()
    hw = hardware_summary()
    MD.clear()
    MD.append(f"# Tables for `{os.path.relpath(d)}` (large_analysis.py, version-3 metrics)\n")
    MD.append(f"Compiled rows: {len(idx)} ({len(r1)} R1 ok). Ground-truth rows: {len(gt)} "
              f"({', '.join(f'{m}: {c}' for m, c in gt.method.value_counts().sort_index().items())}). Failure records: {len(fails)}. "
              f"Every ground-truth row carries `approximation_validated = False`: the Pauli-approximated model was validated against the exact "
              f"Kraus model up to n = 12 only (extended_pilot_report.md section 5).\n")

    # ---- 1. run summary
    md("Benchmark circuits per cell", man.groupby(["track", "n", "d"]).agg(
        instances=("instance", "size"), logical_depth_mean=("logical_depth", "mean"), n_1q_mean=("n_1q", "mean"), n_cx_mean=("n_cx", "mean")).reset_index())
    md("Instrument checks", pd.DataFrame([{
        "rows": len(r1), "ESP_agree_1e-9": int(r1.agree.sum()), "max_rel_diff_ESP": r1.rel_diff_ESP.max(),
        "max_sched_vs_fast_duration": r1.sched_duration_rel_diff.max(), "noiseless_ok": int(r1.noiseless_ok.sum()),
        "halves_equal_2q": int(r1.halves_equal_2q.sum()), "no_cross_barrier_cancellation": int(r1.no_cross_barrier_cancellation.sum()),
        "unsupported_instructions": int(r1.n_unsupported.sum()), "faulty_uses_R1": int(r1.n_faulty_uses.sum()),
        "all_checks_pass": int(r1.all_checks_pass.sum()), "compile_failures": int((idx.compile_ok == False).sum())}]))  # noqa: E712
    size = r1.groupby(["n", "d"]).agg(rows=("uc_n_2q", "size"), uc_2q_mean=("uc_n_2q", "mean"), uc_2q_min=("uc_n_2q", "min"), uc_2q_max=("uc_n_2q", "max"),
                                      uc_gates_mean=("uc_gate_count", "mean"), active_min=("active_qubits_sched", "min"), active_max=("active_qubits_sched", "max"),
                                      mirror_gates_mean=("mirror_gates", "mean"), delays_mean=("n_delays", "mean"), duration_us_mean=("duration_us", "mean"),
                                      log10_ESP_min=("log10_ESP", "min"), log10_ESP_median=("log10_ESP", "median"), log10_ESP_max=("log10_ESP", "max"),
                                      compile_s_max=("compile_time_s", "max"), mirror_s_max=("mirror_time_s", "max")).reset_index()
    md("Compiled size per cell (R1, all seeds and backends)", size)
    md("Compiled size per backend", r1.groupby(["n", "d", "backend"]).agg(uc_2q_mean=("uc_n_2q", "mean"), mirror_gates_mean=("mirror_gates", "mean"),
                                                                            duration_us_mean=("duration_us", "mean"), log10_ESP_mean=("log10_ESP", "mean")).reset_index())
    md("Failure records", fails if len(fails) else pd.DataFrame([{"failures": 0}]))

    # ---- 2. resolution map and noise-dominated circuits (objective 9)
    st = gt[gt.method == "stabilizer_pauli"].copy()
    ent = []
    for r in st.to_dict("records"):
        e = {q: truth_entry_v3(r, q) for q in ("SP", "POL", "ABC")}
        ent.append({**{k: r[k] for k in KEY + ["backend", "c", "SP", "SP_lo", "SP_hi", "POL", "POL_lo", "POL_hi", "ABC", "log10_ESP"]},
                    "p_uniform": 2.0 ** (-int(r["n"])), "SP_status": e["SP"]["status"], "SP_side": e["SP"]["side"],
                    "POL_status": e["POL"]["status"], "ABC_status": e["ABC"]["status"],
                    "SP_noise_dominated": e["SP"]["noise_dominated"], "POL_noise_dominated": e["POL"]["noise_dominated"]})
    rm = pd.DataFrame(ent)
    save(rm, "resolution_map")
    md("Resolution map (stabilizer instrument, resolution.py thresholds)", rm.groupby(["n", "d"]).agg(
        rows=("SP", "size"), SP_resolved=("SP_status", lambda s: int((s == "resolved").sum())), SP_bounded=("SP_status", lambda s: int((s == "bounded").sum())),
        SP_unresolved=("SP_status", lambda s: int((s == "unresolved").sum())), SP_below_ref=("SP_side", lambda s: int((s == "below").sum())),
        POL_resolved=("POL_status", lambda s: int((s == "resolved").sum())), ABC_resolved=("ABC_status", lambda s: int((s == "resolved").sum())),
        c_median=("c", "median"), SP_min=("SP", "min"), SP_max=("SP", "max"), POL_min=("POL", "min"), POL_max=("POL", "max"),
        log10_ESP_min=("log10_ESP", "min"), log10_ESP_max=("log10_ESP", "max")).reset_index(),
       text="SP resolved: c >= 10 and the Wilson interval excludes 2^-n. At these widths 2^-n (1.5e-5 at n = 16, 3e-8 at n = 25) is far below the "
            "10,000-shot floor, so 'resolved' means SP >= about 1e-3 and 'noise-dominated' is set by the shot budget, not by the uniform reference. "
            "POL resolved: bootstrap lower end > 0.")
    nd = rm.groupby(KEY).agg(devices=("backend", "size"), SP_nd=("SP_noise_dominated", "sum"), POL_nd=("POL_noise_dominated", "sum"),
                             c_max=("c", "max"), POL_max=("POL", "max"), POL_hi_max=("POL_hi", "max"), SP_hi_max=("SP_hi", "max")).reset_index()
    nd["all_SP_noise_dominated"] = nd.SP_nd == nd.devices
    nd["all_POL_noise_dominated"] = nd.POL_nd == nd.devices
    save(nd, "noise_dominated_circuits")
    md("Circuits where every device is noise-dominated (objective 9)", nd.groupby(["n", "d"]).agg(
        circuits=("devices", "size"), all_SP_noise_dominated=("all_SP_noise_dominated", "sum"), all_POL_noise_dominated=("all_POL_noise_dominated", "sum"),
        some_SP_noise_dominated=("SP_nd", lambda s: int((s > 0).sum())), c_max=("c_max", "max"), POL_max=("POL_max", "max")).reset_index(),
       text="A circuit (n, d, instance, seed) is 'all SP noise-dominated' when no device reaches 10 successes with an interval above 2^-n, and "
            "'all POL noise-dominated' when no device's polarization interval excludes 0. The full list is in large_noise_dominated_circuits.csv.")

    # ---- 3. ESP metrics (objectives 1, 3, 6, 7)
    est_esp = estimates(r1, "log10_ESP")
    per_all = []
    cells_all = []
    for q in ("SP", "POL", "ABC"):
        tr = truth_tables(gt, "stabilizer_pauli", q)
        per = evaluate(est_esp, tr, f"ESP vs {q}")
        per_all += per
        c1 = summarise_by(per, ["estimator", "n", "d"]); c2 = summarise_by(per, ["estimator", "n"]); c3 = summarise_by(per, ["estimator"])
        c2["d"] = "all"; c3["n"] = "all"; c3["d"] = "all"
        cells_all += [c1, c2, c3]
    cells = pd.concat(cells_all, ignore_index=True)
    save(cells, "metrics_by_cell")
    save(pd.DataFrame(per_all), "metrics_by_instance")
    md("ESP rank and selection metrics per cell, per width and pooled (version-3 metrics)", show(cells, ["estimator", "n", "d"]),
       text="Pairs: `*_res` = intervals disjoint (any status, any side of the reference; the main statistic); `C/D/U` = both devices have a point "
            "estimate; `*_r` = both resolved. Strict accuracy is over strictly decidable circuits (chosen is the only possible best, or cannot be the "
            "best); tolerant accuracy over all circuits (chosen is among the possible bests); point accuracy is the uncorrected argmax comparison. "
            "Regret from point values; `*_lb` interval lower bounds (the only values when the chosen device has no success). Brackets: bootstrap over "
            "logical circuits (all seeds together).")
    per_seed = summarise_by(per_all, ["estimator", "n", "seed"], boot=False)
    md("ESP metrics per transpiler seed (objective 8)", show(per_seed, ["estimator", "n", "seed"]))

    # ---- 4. width trend with the extended pilot's n = 8, 12 (objective 1)
    ext_dir = os.path.join(os.path.dirname(d.rstrip("/")), "extended")
    trend_rows = []
    if os.path.exists(ext_dir):
        eidx, egt, _ = load(ext_dir, seed_default=1)
        er1 = eidx[(eidx.route == "R1") & eidx.compile_ok & (eidx.track == "B")].copy()
        e_est = estimates(er1, "log10_ESP")
        for q in ("SP", "POL"):
            per = evaluate(e_est, truth_tables(egt[egt.track == "B"], "stabilizer_pauli", q), f"ESP vs {q}")
            t1 = summarise_by(per, ["estimator", "n", "d"]); t1["source"] = "extended pilot (5 instances, seed 1)"
            t2 = summarise_by(per, ["estimator", "n"]); t2["d"] = "all"; t2["source"] = "extended pilot (5 instances, seed 1)"
            trend_rows += [t1, t2]
    t3 = cells[cells.estimator.isin(["ESP vs SP", "ESP vs POL"]) & (cells.n != "all")].copy(); t3["source"] = "large run (10 instances x 3 seeds)"
    trend = pd.concat(trend_rows + [t3], ignore_index=True)
    trend["n"] = trend.n.astype(int)
    trend["_d"] = trend.d.map(lambda v: 99 if v == "all" else int(v))
    trend = trend.sort_values(["estimator", "_d", "n"]).drop(columns="_d")
    save(trend, "width_trend")
    md("Width trend: ESP against the stabilizer instrument from n = 8 to 25 (objective 1)",
       trend[["estimator", "source", "n", "d", "n_instances", "C_res", "D_res", "concordance_res", "concordance_res_lo", "concordance_res_hi", "unresolvable_frac",
              "n_strict_decidable", "strict_accuracy", "tolerant_accuracy", "point_accuracy", "n_all_noise_dominated", "abs_regret_max", "log_regret_max", "spearman_mean"]],
       text="The n = 8 and 12 rows come from results/extended (Track B stabilizer rows, 5 instances, seed 1) re-evaluated with the version-3 metrics; "
            "the n = 16 to 25 rows from this run. The n <= 12 Pauli rows were validated against the exact model; n >= 16 rows are not.")

    # ---- 5. baselines (objective 4)
    keys = list(est_esp)
    base_est = {"ESP": est_esp}
    for k in HW_KEYS:
        base_est[k] = fixed_estimates(keys, hw, k)
    base_est["neg_2q"] = estimates(r1, "uc_n_2q", -1.0)
    base_est["neg_gates"] = estimates(r1, "uc_gate_count", -1.0)
    base_est["neg_duration"] = estimates(r1, "duration_us", -1.0)
    base_est["EF_gates_only"] = estimates(r1, "log10_EF_gates")
    base_est["EF_no_decay"] = estimates(r1, "log10_EF")
    md("Hardware-only device summaries (fixed rankings)", pd.DataFrame(hw).T.reset_index().rename(columns={"index": "backend"}), floatfmt=".4g")
    brows = []
    for q in ("SP", "POL"):
        tr = truth_tables(gt, "stabilizer_pauli", q)
        for name, e in base_est.items():
            per = evaluate(e, tr, name)
            b1 = summarise_by(per, ["estimator", "n"]); b1["d"] = "all"; b1["truth"] = q
            b2 = summarise_by(per, ["estimator"]); b2["n"] = "all"; b2["d"] = "all"; b2["truth"] = q
            b3 = summarise_by(per, ["estimator", "n", "d"], boot=False); b3["truth"] = q
            brows += [b1, b2, b3]
    base = pd.concat(brows, ignore_index=True)
    save(base, "baselines")
    bshow = ["truth", "estimator", "n", "d", "n_instances", "C_res", "D_res", "T_res", "concordance_res", "concordance_res_lo", "concordance_res_hi",
             "strict_accuracy", "strict_accuracy_lo", "strict_accuracy_hi", "tolerant_accuracy", "point_accuracy", "abs_regret_mean", "abs_regret_max", "log_regret_median", "log_regret_max"]
    md("Baselines against ESP, per width and pooled (objective 4)", base[base.d == "all"][bshow],
       text="hw_*: one fixed device order from the calibration tables (hw_composite: log10 of one typical 2q, 1q and readout fidelity; hw_2q: median 2q "
            "error; hw_readout: median readout error; hw_decay: median min(T1, T2)). neg_2q / neg_gates / neg_duration: fewer compiled two-qubit gates, "
            "gates, or shorter schedule is better. EF_gates_only and EF_no_decay are ESP's own components (ablations, not new scores). Ties (T_res) "
            "arise for the fixed rankings only through equal truth values.")
    md("Baselines per cell (no bootstrap)", base[base.d != "all"][["truth", "estimator", "n", "d", "C_res", "D_res", "concordance_res", "strict_accuracy", "tolerant_accuracy", "point_accuracy", "abs_regret_max"]])

    # ---- 6. seed variability (objective 8)
    piv = r1.pivot_table(index=INST + ["backend"], columns="seed", values=["log10_ESP", "uc_n_2q", "duration_us"])
    sv = pd.DataFrame({"n": [k[1] for k in piv.index], "d": [k[2] for k in piv.index], "backend": [k[4] for k in piv.index],
                       "sd_log10_ESP": piv["log10_ESP"].std(axis=1).values, "range_log10_ESP": (piv["log10_ESP"].max(axis=1) - piv["log10_ESP"].min(axis=1)).values,
                       "cv_uc_2q": (piv["uc_n_2q"].std(axis=1) / piv["uc_n_2q"].mean(axis=1)).values,
                       "range_uc_2q": (piv["uc_n_2q"].max(axis=1) - piv["uc_n_2q"].min(axis=1)).values})
    stv = st.copy()
    stv["log10_SP"] = np.log10(stv.SP.where(stv.c >= 10))
    pst = stv.pivot_table(index=INST + ["backend"], columns="seed", values="log10_SP")
    sv_sp = pd.DataFrame({"n": [k[1] for k in pst.index], "d": [k[2] for k in pst.index], "sd_log10_SP_resolved": pst.std(axis=1).values,
                          "n_seeds_resolved": pst.notna().sum(axis=1).values})
    sel = pd.DataFrame([p for p in per_all if p["estimator"] == "ESP vs SP"])
    stab = sel.groupby(INST).agg(seeds=("seed", "size"), esp_choices=("chosen", "nunique"),
                                 truth_choices=("point_best", lambda s: s.dropna().nunique()), n_truth=("point_best", lambda s: s.notna().sum())).reset_index()
    stab["esp_choice_stable"] = (stab.seeds == 3) & (stab.esp_choices == 1)
    stab["truth_best_stable"] = (stab.n_truth == 3) & (stab.truth_choices == 1)
    seedtab = sv.groupby(["n", "d"]).agg(rows=("sd_log10_ESP", "size"), sd_log10_ESP_median=("sd_log10_ESP", "median"), sd_log10_ESP_max=("sd_log10_ESP", "max"),
                                        range_log10_ESP_median=("range_log10_ESP", "median"), cv_uc_2q_median=("cv_uc_2q", "median"), range_uc_2q_max=("range_uc_2q", "max")).reset_index()
    seedtab = seedtab.merge(sv_sp[sv_sp.n_seeds_resolved == 3].groupby(["n", "d"]).agg(sd_log10_SP_median=("sd_log10_SP_resolved", "median"),
                                                                                       sd_log10_SP_max=("sd_log10_SP_resolved", "max")).reset_index(), how="left")
    seedtab = seedtab.merge(stab.groupby(["n", "d"]).agg(circuits=("seeds", "size"), esp_choice_stable=("esp_choice_stable", "sum"),
                                                         truth_best_stable=("truth_best_stable", "sum")).reset_index(), how="left")
    # device separation vs seed spread
    sep = r1.groupby(KEY).log10_ESP.agg(lambda s: s.max() - s.min()).reset_index().groupby(["n", "d"]).log10_ESP.median().rename("device_range_log10_ESP_median").reset_index()
    seedtab = seedtab.merge(sep, how="left")
    save(sv, "seed_variability_rows"); save(stab, "seed_choice_stability")
    md("Transpiler-seed variability (objective 8)", seedtab,
       text="sd over the three seeds of log10 ESP per (circuit, device); cv of the compiled two-qubit count; sd of log10 SP where all three seeds are "
            "resolved; circuits where ESP picks the same device under all three seeds, and where the point-best device is the same; median across "
            "circuits of the spread of log10 ESP between devices (for comparison with the seed spread).")

    # ---- 7. bias across devices and complexity (objective 2)
    brs = pd.concat([bias_rows(r1, gt, "stabilizer_pauli", "SP"), bias_rows(r1, gt, "stabilizer_pauli", "POL")], ignore_index=True)
    if os.path.exists(ext_dir):
        eb = pd.concat([bias_rows(er1, egt[egt.track == "B"], "stabilizer_pauli", "SP"), bias_rows(er1, egt[egt.track == "B"], "stabilizer_pauli", "POL")], ignore_index=True)
        eb["source"] = "extended"
    else:
        eb = pd.DataFrame()
    brs["source"] = "large"
    allb = pd.concat([eb, brs], ignore_index=True)
    save(allb, "bias_rows")
    btab, tests, pairs = [], [], []
    for (q, src), g in allb.groupby(["quantity", "source"]):
        for (n, dd), h in list(g.groupby(["n", "d"])) + [((nn, "all"), g[g.n == nn]) for nn in sorted(g.n.unique())] + [(("all", "all"), g)]:
            if h[KEY].drop_duplicates().shape[0] < 3 or h.backend.nunique() < 2:
                continue
            f = scale_fit(h.log10_truth.values, h.log10_ESP.values)
            dev = h.groupby("backend").bias.mean()
            row = {"quantity": q, "source": src, "n": n, "d": dd, "rows": len(h), "circuits": h[KEY].drop_duplicates().shape[0],
                   "bias_mean": h.bias.mean(), "bias_sd": h.bias.std(), **{f"bias_{b}": dev.get(b, np.nan) for b in BACKENDS},
                   "slope": f["slope"], "pearson": f["pearson"], **permutation_device_effect(h, "bias")}
            if dd == "all" and n == "all":
                row.update(permutation_cell_effect(h, "bias"))
            tests.append(row)
            if dd == "all":
                pdd = paired_device_differences(h, "bias"); pdd.insert(0, "n", n); pdd.insert(0, "source", src); pdd.insert(0, "quantity", q)
                pairs.append(pdd)
    tests = pd.DataFrame(tests)
    save(tests, "bias_tests")
    md("ESP bias (log10 ESP - log10 truth) per cell: device means, device-effect permutation test, scale (objective 2)",
       tests[["quantity", "source", "n", "d", "rows", "circuits", "bias_mean", "bias_sd"] + [f"bias_{b}" for b in BACKENDS] +
             ["device_range", "device_ss", "device_effect_p", "cell_effect_p", "slope", "pearson"]],
       text="device_effect_p: permutation of the device labels within each compiled circuit (2,000 permutations); device_range: spread of the "
            "instance-centred device means; device_ss: the test statistic (sum over devices of count x mean^2 of the centred bias). cell_effect_p: "
            "permutation of the cell labels across circuits (pooled rows only). Rows with resolved truth only; the (20, 10) and (25, 10) cells have none.")
    if pairs:
        md("Paired device differences in bias per width, bootstrap over circuits", pd.concat(pairs, ignore_index=True))

    # ---- 8. decomposition (objective 5)
    dec_rows = []
    have = {m: truth_tables(gt, m, "SP") for m in ("stabilizer_pauli", "stab_gates_idle", "stab_gates_readout")}
    havep = {m: truth_tables(gt, m, "POL") for m in have}
    comp = {(r.track, int(r.n), int(r.d), int(r.instance), int(r.seed), r.backend): (float(r.log10_EF_gates), float(r.log10_EF_meas), float(r.log10_decay))
            for r in r1.itertuples()}
    for k in have["stab_gates_idle"]:
        for b in have["stab_gates_idle"][k]:
            for q, tabs in (("SP", have), ("POL", havep)):
                try:
                    full, gi, gr = tabs["stabilizer_pauli"][k][b], tabs["stab_gates_idle"][k][b], tabs["stab_gates_readout"][k][b]
                except KeyError:
                    continue
                if not all(t["status"] == "resolved" and t["value"] > 0 for t in (full, gi, gr)):
                    continue
                lf, lgi, lgr = (math.log10(t["value"]) for t in (full, gi, gr))
                eg, em, ed = comp[k + (b,)]
                meas_t, idle_t = lf - lgi, lf - lgr
                gates_t = lf - meas_t - idle_t                    # gate errors plus interaction
                dec_rows.append({"quantity": q, "n": k[1], "d": k[2], "instance": k[3], "seed": k[4], "backend": b,
                                 "log10_truth": lf, "log10_ESP": eg + em + ed, "bias": eg + em + ed - lf,
                                 "truth_gates": gates_t, "truth_meas": meas_t, "truth_idle": idle_t,
                                 "esp_gates": eg, "esp_meas": em, "esp_idle": ed,
                                 "bias_gates": eg - gates_t, "bias_meas": em - meas_t, "bias_idle": ed - idle_t})
    dec = pd.DataFrame(dec_rows)
    save(dec, "decomposition_rows")
    if len(dec):
        cols = ["log10_truth", "log10_ESP", "bias", "truth_gates", "truth_meas", "truth_idle", "esp_gates", "esp_meas", "esp_idle", "bias_gates", "bias_meas", "bias_idle"]
        md("Decomposition of ESP and of the simulated truth into gate, measurement and idle parts (seed 1; objective 5)",
           dec.groupby(["quantity", "n", "d"]).agg(rows=("bias", "size"), **{c: (c, "mean") for c in cols}).reset_index(),
           text="truth_meas = log10 SP(full) - log10 SP(no readout errors); truth_idle = log10 SP(full) - log10 SP(no idle relaxation); truth_gates = the "
                "rest (gate errors plus interactions). esp_* are ESP's log-space terms; bias_* = esp_* - truth_*; the three bias parts sum to the bias. "
                "Rows where all three runs are resolved. POL rows use the same definitions on log10 POL.")
        md("Decomposition per device (pooled over cells)", dec.groupby(["quantity", "backend"]).agg(rows=("bias", "size"), **{c: (c, "mean") for c in cols[2:]}).reset_index())
        # attribution of wrong selections: replace one ESP component by its truth counterpart
        att = []
        for (q, n, dd, inst), g in dec.groupby(["quantity", "n", "d", "instance"]):
            if len(g) < 2:
                continue
            g = g.set_index("backend")
            chosen = g.log10_ESP.idxmax(); best = g.log10_truth.idxmax()
            row = {"quantity": q, "n": n, "d": dd, "instance": inst, "devices": len(g), "chosen": chosen, "best": best, "wrong": chosen != best,
                   "regret_decades": g.log10_truth[best] - g.log10_truth[chosen]}
            for part in ("gates", "meas", "idle"):
                fixed = g.log10_ESP - g[f"esp_{part}"] + g[f"truth_{part}"]
                row[f"fixed_{part}_correct"] = fixed.idxmax() == best
            for part in ("meas", "idle"):
                row[f"drop_{part}_correct"] = (g.log10_ESP - g[f"esp_{part}"]).idxmax() == best
            att.append(row)
        att = pd.DataFrame(att)
        save(att, "selection_attribution")
        agg = att.groupby(["quantity", "n", "d"]).agg(circuits=("wrong", "size"), wrong=("wrong", "sum"),
                                                     **{c: (c, "sum") for c in att.columns if c.endswith("_correct")}).reset_index()
        aw = att[att.wrong].groupby(["quantity", "n", "d"]).agg(wrong=("wrong", "size"), **{c: (c, "sum") for c in att.columns if c.endswith("_correct")}).reset_index()
        md("Selection attribution (seed 1, devices with all three runs resolved): correct picks after replacing one ESP term by its simulated value",
           agg, text="fixed_X_correct: ESP with term X replaced by the truth contribution picks the true best; drop_X_correct: ESP without term X does.")
        md("Same, restricted to the circuits where ESP's pick is wrong", aw)

    # ---- 9. runtime
    stt = gt[gt.method == "stabilizer_pauli"].copy()
    stt["cpu_s_per_op_shot"] = stt.sim_time_s / ((stt.gates_mirror + stt.n_delays) * stt.shots)
    rt = stt.groupby(["n", "d"]).agg(rows=("sim_time_s", "size"), ops_mean=("gates_mirror", "mean"), delays_mean=("n_delays", "mean"),
                                     sim_s_median=("sim_time_s", "median"), sim_s_max=("sim_time_s", "max"), sim_cpu_h=("sim_time_s", lambda s: s.sum() / 3600),
                                     s_per_op_shot_median=("cpu_s_per_op_shot", "median")).reset_index()
    ct = r1.groupby(["n", "d"]).agg(compile_s_median=("compile_time_s", "median"), compile_s_max=("compile_time_s", "max"), mirror_s_max=("mirror_time_s", "max"),
                                    schedule_s_max=("schedule_time_s", "max")).reset_index()
    rt = rt.merge(ct)
    abl = gt[gt.method != "stabilizer_pauli"].groupby(["n", "d"]).sim_time_s.sum().rename("ablation_cpu_s").reset_index()
    rt = rt.merge(abl, how="left")
    save(rt, "runtime")
    md("Runtime (single-thread CPU seconds)", rt, text=f"Total stabilizer CPU time {stt.sim_time_s.sum() / 3600:.1f} h, ablation runs "
       f"{gt[gt.method != 'stabilizer_pauli'].sim_time_s.sum() / 3600:.1f} h, compilation + mirror checks {(r1.compile_time_s + r1.mirror_time_s + r1.schedule_time_s).sum() / 3600:.2f} h.")

    out = os.path.join(d, "large_tables.md")
    with open(out, "w") as f:
        f.write("\n".join(MD))
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(_env.RESULTS, "large"))
    a = ap.parse_args()
    main(a.dir)
