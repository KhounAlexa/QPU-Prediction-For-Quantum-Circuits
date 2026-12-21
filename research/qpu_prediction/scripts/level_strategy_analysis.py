"""Optimisation-level strategy analysis on the existing per-level ESP table (2026-12-21).

Question: how much QPU-selection quality is lost if, instead of compiling every circuit at all
four optimisation levels on every QPU and taking the best, only a subset of levels is compiled?

Strategies (level set compiled per QPU; the QPU is then chosen as the argmax of the best log10 ESP
over the compiled levels, exactly as in the baseline):
  all    levels 0-3 on every QPU (baseline, 28 compilations per circuit; its choice is the ground truth)
  o2     level 2 only (7 compilations)
  o3     level 3 only (7)
  o23    levels 2 and 3 (14)
  dev    one level per QPU: the level that most often gives the best log10 ESP for that QPU on the
         TRAINING circuits (strict argmax; ties broken towards the lower level) (7)

Data: esp_all_levels.csv through the existing log-space helper (dataset_audit.logspace_table:
log10(ESP), underflow recovered from zero_rows_logspace.csv, calibration zeros = -inf); the shared
train / val / test split of research/qpu_prediction/data/circuits.csv (evaluation on the test
circuits only; the device-specific levels use the training circuits only); transpile times per
(circuit, backend, level) from transpiled/<backend>_level<l>/metrics.csv (recorded by
transpile_all_circuits.py), aggregated once into results/level_strategy/transpile_times.csv.gz
so the analysis can be re-run without the transpiled directory.

Metrics on the test circuits, for the full 7-QPU candidate set and (diagnostic) without Boston:
  agreement            strategy's QPU == baseline's QPU
  tie-aware agreement  the strategy's QPU is within TOL = 0.05 decades of the best QPU (at its own best level)
  loss                 log10 ESP of the baseline's choice minus log10 ESP actually obtained by the strategy
                       (its QPU at its compiled levels); split into device loss and level loss;
                       median / p90 / max over circuits with a finite outcome; invalid cases counted
  compilations, runtime  number of transpilations and summed transpile seconds for the test circuits
Also by QPU (level-restriction loss per device, recall of the true-best QPU) and by circuit size.

No model is trained, no ESP value is changed, nothing is recompiled.
Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/level_strategy_analysis.py
Writes research/qpu_prediction/results/level_strategy/ (tables.md and csv files).
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dataset_audit as da  # noqa: E402  (chdir to repository root; log-space helper; BACKENDS; QLAB)

B = da.BACKENDS
NB = [b for b in B if b != "boston"]
LEVELS = [0, 1, 2, 3]
TOL = 0.05
OUT = os.path.join("research", "qpu_prediction", "results", "level_strategy")
os.makedirs(OUT, exist_ok=True)
SPLIT = os.path.join("research", "qpu_prediction", "data", "circuits.csv")
TT = os.path.join(OUT, "transpile_times.csv.gz")
MD: list[str] = []


def md(title, df=None, text="", floatfmt=".3g"):
    MD.append(f"\n## {title}\n")
    if text:
        MD.append(text + "\n")
    if df is not None:
        MD.append(df.to_markdown(index=False, floatfmt=floatfmt) + "\n")


def transpile_times() -> pd.DataFrame:
    if os.path.exists(TT):
        return pd.read_csv(TT)
    rows = []
    for b in B:
        for l in LEVELS:
            m = pd.read_csv(os.path.join("transpiled", f"{b}_level{l}", "metrics.csv"), usecols=["circuit", "level", "transpile_s"])
            rows.append(m.assign(backend=b))
    t = pd.concat(rows)[["circuit", "backend", "level", "transpile_s"]]
    t.to_csv(TT, index=False, compression="gzip")
    return t


def main() -> None:
    e = da.logspace_table()[["circuit", "backend", "level", "n_qubits", "log10_ESP", "zero_kind"]]
    sp = pd.read_csv(SPLIT, usecols=["circuit_id", "family", "num_qubits", "qbin", "split"]).rename(columns={"circuit_id": "circuit"})
    e = e.merge(sp, on="circuit", how="inner")
    assert e.groupby(["circuit", "backend"]).size().eq(4).all()
    tt = transpile_times()
    e = e.merge(tt, on=["circuit", "backend", "level"], how="left")
    assert e.transpile_s.notna().all()

    # value cube: V[circuit, backend, level] of log10 ESP (-inf = calibration zero)
    circ = sp.sort_values("circuit").circuit.values
    ci = {c: i for i, c in enumerate(circ)}
    V = np.full((len(circ), len(B), 4), -np.inf)
    Tm = np.zeros_like(V)
    V[[ci[c] for c in e.circuit], [B.index(b) for b in e.backend], e.level.values] = e.log10_ESP.values
    Tm[[ci[c] for c in e.circuit], [B.index(b) for b in e.backend], e.level.values] = e.transpile_s.values
    meta = sp.set_index("circuit").loc[circ]
    train = (meta.split == "train").values
    test = (meta.split == "test").values

    # ---- level win frequencies (strict argmax; ties to the lower level) and tie-aware shares
    def win_table(mask, label):
        rows = []
        for j, b in enumerate(B):
            v = V[mask, j, :]
            fin = np.isfinite(v).any(axis=1)
            v = v[fin]
            best = v.max(axis=1, keepdims=True)
            strict = np.bincount(v.argmax(axis=1), minlength=4)
            tie = (v >= best - TOL).sum(axis=0)
            rows.append({"backend": b, "pairs": int(fin.sum()), **{f"wins_L{l}": int(strict[l]) for l in LEVELS},
                         **{f"share_L{l}": strict[l] / fin.sum() for l in LEVELS}, **{f"within_tol_L{l}": tie[l] / fin.sum() for l in LEVELS}})
        return pd.DataFrame(rows)

    wt = win_table(train, "train")
    dev_level = {b: int(np.argmax([wt.loc[wt.backend == b, f"wins_L{l}"].iloc[0] for l in LEVELS])) for b in B}
    wt["device_specific_level"] = [dev_level[b] for b in wt.backend]
    wt.to_csv(os.path.join(OUT, "level_wins_train.csv"), index=False)
    wte = win_table(test, "test"); wte.to_csv(os.path.join(OUT, "level_wins_test.csv"), index=False)
    md("Best-level frequency per QPU on the TRAINING circuits (strict argmax of log10 ESP over levels; pairs with no finite level excluded)",
       wt[["backend", "pairs"] + [f"share_L{l}" for l in LEVELS] + ["device_specific_level"]],
       f"The device-specific strategy compiles each QPU at the level in the last column. TOL = {TOL} decades.")
    md("Share of training pairs in which each level is within 0.05 decades of the pair's best level",
       wt[["backend"] + [f"within_tol_L{l}" for l in LEVELS]])
    md("Best-level frequency per QPU on the TEST circuits (reference only, not used for any decision)",
       wte[["backend", "pairs"] + [f"share_L{l}" for l in LEVELS]])

    STRAT = {"all (O0-O3, baseline)": {b: LEVELS for b in B}, "O2 only": {b: [2] for b in B}, "O3 only": {b: [3] for b in B},
             "O2+O3": {b: [2, 3] for b in B}, "device-specific": {b: [dev_level[b]] for b in B}}

    def score(levels: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """per (circuit, backend): best log10 ESP over the compiled levels, number of compilations, transpile seconds"""
        S = np.full(V.shape[:2], -np.inf); n = np.zeros(len(B)); T = np.zeros(V.shape[:2])
        for j, b in enumerate(B):
            S[:, j] = V[:, j, levels[b]].max(axis=1); n[j] = len(levels[b]); T[:, j] = Tm[:, j, levels[b]].sum(axis=1)
        return S, n, T

    base_S, _, _ = score(STRAT["all (O0-O3, baseline)"])

    def evaluate(levels, cands, mask):
        cj = [B.index(c) for c in cands]
        S, n, T = score(levels)
        S, T, bS = S[mask][:, cj], T[mask][:, cj], base_S[mask][:, cj]
        chosen = S.argmax(axis=1); true = bS.argmax(axis=1)
        r = np.arange(len(S))
        best = bS[r, true]
        obtained = S[r, chosen]                           # value the strategy actually gets (its QPU, its levels)
        dev_best = bS[r, chosen]                          # best over all levels on the strategy's QPU
        loss = best - obtained; dloss = best - dev_best; lloss = dev_best - obtained
        fin = np.isfinite(loss)
        out = {"agreement": float((chosen == true).mean()), "tie_aware_agreement": float((dloss <= TOL).mean()),
               "loss_median": float(np.median(loss[fin])), "loss_p90": float(np.quantile(loss[fin], 0.9)), "loss_max": float(loss[fin].max()),
               "loss_gt_0.05_share": float((loss[fin] > TOL).mean()), "loss_gt_1_share": float((loss[fin] > 1).mean()),
               "device_loss_median": float(np.median(dloss[fin])), "device_loss_p90": float(np.quantile(dloss[fin], 0.9)), "device_loss_max": float(dloss[fin].max()),
               "level_loss_median": float(np.median(lloss[fin])), "level_loss_p90": float(np.quantile(lloss[fin], 0.9)), "level_loss_max": float(lloss[fin].max()),
               "invalid_outcomes": int((~fin).sum()),                                  # chosen pair has no finite compiled level
               "invalid_pairs": int((~np.isfinite(S) & np.isfinite(bS)).sum()),          # pair finite at some level but not at the compiled ones
               "compilations_per_circuit": int(n[cj].sum()), "compilations_total": int(n[cj].sum() * mask.sum()),
               "transpile_s_total": float(T.sum()), "transpile_s_per_circuit": float(T.sum() / mask.sum())}
        return out, chosen, true, loss, dloss

    rows, per_q, per_dev = [], [], []
    for cfg, cands in (("full7", B), ("no_boston", NB)):
        base = None
        for name, lv in STRAT.items():
            o, chosen, true, loss, dloss = evaluate(lv, cands, test)
            if base is None:
                base = o
            o["compilation_reduction"] = 1 - o["compilations_total"] / base["compilations_total"]
            o["transpile_time_reduction"] = 1 - o["transpile_s_total"] / base["transpile_s_total"]
            rows.append({"candidate_set": cfg, "strategy": name, **o})
            # by circuit size
            qb = meta.qbin.values[test]
            for q in da.QLAB:
                m = qb == q
                fin = np.isfinite(loss[m])
                per_q.append({"candidate_set": cfg, "strategy": name, "qbin": q, "n": int(m.sum()), "agreement": float((chosen[m] == true[m]).mean()),
                              "tie_aware_agreement": float((dloss[m] <= TOL).mean()), "loss_median": float(np.median(loss[m][fin])),
                              "loss_p90": float(np.quantile(loss[m][fin], 0.9)), "loss_max": float(loss[m][fin].max()), "invalid_outcomes": int((~fin).sum())})
            # by QPU: recall of the true-best QPU and picks
            for k, c in enumerate(cands):
                m = true == k
                per_dev.append({"candidate_set": cfg, "strategy": name, "backend": c, "n_true_best": int(m.sum()),
                                "recall": float((chosen[m] == k).mean()) if m.any() else np.nan, "picked": int((chosen == k).sum())})
    R = pd.DataFrame(rows); R.to_csv(os.path.join(OUT, "strategy_metrics.csv"), index=False)
    Q = pd.DataFrame(per_q); Q.to_csv(os.path.join(OUT, "strategy_by_qbin.csv"), index=False)
    D = pd.DataFrame(per_dev); D.to_csv(os.path.join(OUT, "strategy_by_true_device.csv"), index=False)

    # ---- per-QPU level-restriction loss (independent of QPU selection): best over all levels minus best over compiled levels
    pl = []
    for name, lv in STRAT.items():
        S, _, T = score(lv)
        for j, b in enumerate(B):
            l = base_S[test, j] - S[test, j]
            fin = np.isfinite(l)
            pl.append({"strategy": name, "backend": b, "levels": "".join(map(str, lv[b])), "n": int(test.sum()),
                       "loss_median": float(np.median(l[fin])), "loss_p90": float(np.quantile(l[fin], 0.9)), "loss_max": float(l[fin].max()),
                       "loss_gt_0.05_share": float((l[fin] > TOL).mean()), "loss_gt_1_share": float((l[fin] > 1).mean()),
                       "invalid_pairs": int((~np.isfinite(S[test, j]) & np.isfinite(base_S[test, j])).sum()),
                       "no_finite_level_pairs": int((~np.isfinite(base_S[test, j])).sum()),
                       "transpile_s_total": float(T[test, j].sum())})
    PL = pd.DataFrame(pl); PL.to_csv(os.path.join(OUT, "level_loss_by_qpu.csv"), index=False)

    # ---- tables
    main_cols = ["strategy", "compilations_per_circuit", "compilation_reduction", "transpile_s_total", "transpile_time_reduction", "agreement", "tie_aware_agreement",
                 "loss_median", "loss_p90", "loss_max", "loss_gt_0.05_share", "loss_gt_1_share", "invalid_outcomes", "invalid_pairs"]
    for cfg, label in (("full7", "all seven QPUs"), ("no_boston", "Boston unavailable (diagnostic)")):
        md(f"Strategy comparison on the {int(test.sum()):,} test circuits, {label}", R[R.candidate_set == cfg][main_cols], floatfmt=".4g")
        md(f"Loss decomposition ({label}): device loss = best QPU minus the strategy's QPU at its own best level; level loss = that QPU's best level minus its compiled levels",
           R[R.candidate_set == cfg][["strategy", "device_loss_median", "device_loss_p90", "device_loss_max", "level_loss_median", "level_loss_p90", "level_loss_max"]], floatfmt=".4g")
        rp = D[D.candidate_set == cfg].pivot(index="strategy", columns="backend", values=["recall", "picked"]).reindex(list(STRAT))
        rp.columns = [f"{a}_{b}" for a, b in rp.columns]
        rp = rp[[c for c in rp.columns if c.startswith("recall_") and rp[c].notna().any()] + [c for c in rp.columns if c.startswith("picked_")]]
        md(f"Recall of the true-best QPU (only QPUs that are ever the true best) and number of picks per QPU ({label})", rp.reset_index(), floatfmt=".3g")
        md(f"By circuit size ({label})", Q[Q.candidate_set == cfg][["strategy", "qbin", "n", "agreement", "tie_aware_agreement", "loss_median", "loss_p90", "loss_max", "invalid_outcomes"]], floatfmt=".4g")
    md("Per-QPU level-restriction loss on the test circuits (best over O0-O3 minus best over the compiled levels; decades)",
       PL[["strategy", "backend", "levels", "loss_median", "loss_p90", "loss_max", "loss_gt_0.05_share", "loss_gt_1_share", "invalid_pairs", "no_finite_level_pairs", "transpile_s_total"]], floatfmt=".4g")
    with open(os.path.join(OUT, "tables.md"), "w") as f:
        f.write("# Optimisation-level strategy tables (level_strategy_analysis.py)\n" + "".join(MD))
    print("".join(MD))


if __name__ == "__main__":
    main()
