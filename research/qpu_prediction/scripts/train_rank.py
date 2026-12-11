"""Follow-up experiment: combined regression + within-circuit pairwise ranking loss for B and C.

Everything else is inherited unchanged from train_mlp.py (datasets, targets, features, split,
preprocessing, architecture, optimiser, early stopping, seeds, evaluation):

  loss = masked Huber(delta 1 decade)  +  lam * pairwise ranking loss

Pairwise ranking loss (RankNet-style logistic): for every circuit in the batch and every pair
of devices (i, j) whose two targets are finite and differ by more than TOL = 0.05 decades,
softplus(-sign(y_i - y_j) * (pred_i - pred_j)); averaged over the valid pairs of the batch.
Pairs involving a no-finite-level target and true near-ties (gap <= TOL) contribute nothing.

  B   the 7 outputs of a circuit row form the within-circuit group (21 candidate pairs)
  C   the 7 circuit-device rows of a circuit are kept together: batches are drawn by circuit
      (batch of 36 circuits = 252 rows, about the original 256-row batch), predictions are
      reshaped to (circuits, 7) before the ranking term. lam = 0 under this batching is the
      control that isolates the batching change from the loss change.

lam is swept over LAMS with 3 seeds each; the weight is selected on the validation split only
(mean over seeds of the validation strict best-device accuracy, averaged over the full7 and
no_boston candidate sets; smallest lam on ties). Early stopping uses the combined validation
loss of the run's own lam. Test metrics are computed for every run but only the selected lam
(and the lam = 0 control) are compared with the stored A / B / C results.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/train_rank.py [--seeds 3] [--epochs N] [--lams 0,0.1,...]
Writes research/qpu_prediction/models/ranking/ and research/qpu_prediction/results/ranking_loss/.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import train_mlp as tm  # noqa: E402  (chdir to repository root, loads feature sets / eval configs)

DATA, BACKENDS, CANDS, FCOLS, HWCOLS, TOL, HP = tm.DATA, tm.BACKENDS, tm.CANDS, tm.FCOLS, tm.HWCOLS, tm.TOL, tm.HP
MODELS = os.path.join("research", "qpu_prediction", "models", "ranking")
OUT = os.path.join("research", "qpu_prediction", "results", "ranking_loss")
PREV = os.path.join("research", "qpu_prediction", "results", "training")
os.makedirs(MODELS, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
K = len(BACKENDS)
LAMS = [0.0, 0.1, 0.3, 1.0, 3.0, 10.0]
C_BATCH = HP["batch"] // K          # circuits per batch for C (36 circuits = 252 rows)


def pairwise_rank_loss(pred: torch.Tensor, y: torch.Tensor, tol: float = TOL) -> torch.Tensor:
    """pred, y: (circuits, K). Logistic pairwise loss over valid, non-tied device pairs."""
    m = torch.isfinite(y)
    yz = torch.where(m, y, torch.zeros_like(y))
    dy = yz[:, :, None] - yz[:, None, :]
    dp = pred[:, :, None] - pred[:, None, :]
    iu = torch.triu(torch.ones(K, K, dtype=torch.bool), diagonal=1)
    valid = m[:, :, None] & m[:, None, :] & (dy.abs() > tol) & iu[None]
    loss = F.softplus(-torch.sign(dy) * dp)
    return (loss * valid).sum() / valid.sum().clamp(min=1)


def combined(pred, y, lam):
    h = tm.masked_huber(pred, y, HP["huber_delta"])
    r = pairwise_rank_loss(pred, y)
    return h + lam * r, h, r


def train_rank(X: dict, Y: dict, kind: str, lam: float, seed: int, out_bias, epochs=None):
    """kind 'B': X[s] (n, d), Y[s] (n, K).  kind 'C': X[s] (n*K, d) sorted circuit-major, Y[s] (n*K, 1)."""
    torch.manual_seed(seed); np.random.seed(seed)
    n_out = K if kind == "B" else 1
    model = tm.MLP(X["train"].shape[1], n_out, HP["hidden"], HP["dropout"], out_bias)
    opt = torch.optim.Adam(model.parameters(), lr=HP["lr"], weight_decay=HP["weight_decay"])

    def groups(s):          # tensors shaped (circuits, K, d) and (circuits, K)
        Xs, Ys = torch.as_tensor(X[s]), torch.as_tensor(Y[s])
        if kind == "B":
            return Xs[:, None, :].expand(-1, 1, -1), Ys          # (n,1,d), (n,K)  — one row per circuit
        return Xs.view(-1, K, Xs.shape[1]), Ys.view(-1, K)        # (n,K,d), (n,K)

    def predict(model, Xg):
        p = model(Xg.reshape(-1, Xg.shape[-1]))
        return p.view(Xg.shape[0], K)                              # B: (n,K) directly; C: (n*K,1) -> (n,K)

    Xt, Yt = groups("train"); Xv, Yv = groups("val")
    bs = HP["batch"] if kind == "B" else C_BATCH
    best, best_state, bad, curve = math.inf, None, 0, []
    g = torch.Generator().manual_seed(seed)
    t0 = time.perf_counter()
    for ep in range(epochs or HP["max_epochs"]):
        model.train()
        perm = torch.randperm(len(Xt), generator=g)
        tot = 0.0
        for i in range(0, len(Xt), bs):
            idx = perm[i:i + bs]
            opt.zero_grad()
            loss, _, _ = combined(predict(model, Xt[idx]), Yt[idx], lam)
            loss.backward()
            opt.step()
            tot += float(loss) * len(idx)
        model.eval()
        with torch.no_grad():
            vl, vh, vr = (float(v) for v in combined(predict(model, Xv), Yv, lam))
        curve.append({"epoch": ep + 1, "train_loss": tot / len(Xt), "val_loss": vl, "val_huber": vh, "val_rank": vr})
        if vl < best - 1e-6:
            best, bad = vl, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= HP["patience"]:
                break
    model.load_state_dict(best_state)
    model.eval()
    info = {"epochs_run": len(curve), "best_val_loss": best, "train_time_s": time.perf_counter() - t0,
            "best_epoch": int(min(curve, key=lambda r: r["val_loss"])["epoch"])}
    return model, pd.DataFrame(curve), info, predict, groups


def evaluate(pred: pd.DataFrame, truth: pd.DataFrame, majority: dict) -> list[dict]:
    rows = []
    for cfg, cands in CANDS.items():
        rows.append({"candidate_set": cfg, **tm.select_metrics(pred, truth, cands, majority[cfg]),
                     **tm.ranking_metrics(pred, truth, cands), **(tm.regression_mae(pred, truth) if cfg == "full7" else {})})
    return rows


def main(seeds: int, epochs: int | None, lams: list[float]) -> None:
    A = pd.read_csv(os.path.join(DATA, "dataset_A.csv"))
    B = pd.read_csv(os.path.join(DATA, "dataset_B.csv"))
    C = pd.read_csv(os.path.join(DATA, "dataset_C.csv.gz"))
    T = pd.read_csv(os.path.join(DATA, "targets.csv"))
    truth = T.pivot(index="circuit_id", columns="backend", values="y_log10_ESP")[BACKENDS]
    splits = {s: A.loc[A.split == s, "circuit_id"].values for s in ("train", "val", "test")}
    ids = {"val": splits["val"], "test": splits["test"]}
    truth_s = {s: truth.loc[ids[s]] for s in ids}
    majority = {"full7": "boston", "no_boston": A[A.split == "train"].y_best_backend_no_boston.mode()[0]}

    scaler = tm.Scaler(A.loc[A.split == "train", FCOLS].values, FCOLS)                 # identical to train_mlp.py
    XA = {s: scaler(A.loc[A.split == s, FCOLS].values) for s in splits}
    Cs = C.copy(); Cs["backend"] = pd.Categorical(Cs.backend, BACKENDS)
    Cs = Cs.sort_values(["circuit_id", "backend"]).reset_index(drop=True)
    assert (Cs.groupby("circuit_id", observed=True).size() == K).all()
    hw_scaler = tm.Scaler(Cs.loc[Cs.split == "train", HWCOLS].values, HWCOLS)
    XC = {s: np.hstack([scaler(Cs.loc[Cs.split == s, FCOLS].values), hw_scaler(Cs.loc[Cs.split == s, HWCOLS].values)]) for s in splits}
    C_ids = {s: np.asarray(Cs.loc[Cs.split == s, "circuit_id"], dtype=object)[::K] for s in splits}   # circuit order of the C blocks
    for s in splits:
        assert (np.asarray(Cs.loc[Cs.split == s, "circuit_id"], dtype=object).reshape(-1, K) == C_ids[s][:, None]).all()
    YB = {s: B.loc[B.split == s, [f"y_{d}" for d in BACKENDS]].values.astype(np.float32) for s in splits}
    YC = {s: Cs.loc[Cs.split == s, ["y_log10_ESP"]].values.astype(np.float32) for s in splits}
    B_ids = {s: splits[s] for s in splits}
    assert (np.asarray(B.loc[B.split == "val", "circuit_id"]) == np.asarray(splits["val"])).all()

    results, curves, preds_all = [], [], []
    for kind, X, Y, cid, bias in (("B", XA, YB, B_ids, np.nanmedian(YB["train"], axis=0)),
                                  ("C", XC, YC, C_ids, [np.nanmedian(YC["train"])])):
        for lam in lams:
            for seed in range(seeds):
                model, curve, info, predict, groups = train_rank(X, Y, kind, lam, seed, bias, epochs)
                tag = f"{kind}_rank_lam{lam:g}_seed{seed}"
                torch.save(model.state_dict(), os.path.join(MODELS, tag + ".pt"))
                curves.append(curve.assign(model=f"{kind}_rank", lam=lam, seed=seed))
                for s in ("val", "test"):
                    Xg, _ = groups(s)
                    t0 = time.perf_counter()
                    with torch.no_grad():
                        p = predict(model, Xg).numpy()
                    inf_ms = (time.perf_counter() - t0) * 1e3 / len(cid[s]) * 1000
                    pred = pd.DataFrame(p, index=cid[s], columns=BACKENDS).loc[ids[s]]
                    for r in evaluate(pred, truth_s[s], majority):
                        results.append({"approach": f"{kind}_rank", "lam": lam, "seed": seed, "eval_split": s, **info,
                                        "inference_ms_per_1000_circuits": inf_ms, **r})
                    if s == "test":
                        preds_all.append(pred.add_prefix("pred_").assign(model=f"{kind}_rank", lam=lam, seed=seed).rename_axis("circuit_id").reset_index())
                rv = [r for r in results if r["approach"] == f"{kind}_rank" and r["lam"] == lam and r["seed"] == seed and r["eval_split"] == "val"]
                print(f"{tag}: ep {info['epochs_run']} val acc full7 {rv[0]['accuracy']:.4f} no_boston {rv[1]['accuracy']:.4f} "
                      f"mae>-20 {rv[0]['mae_all_y_gt_-20']:.3f}  ({info['train_time_s']:.0f}s)", flush=True)

    res = pd.DataFrame(results)
    res.to_csv(os.path.join(OUT, "metrics_per_seed.csv"), index=False)
    pd.concat(curves).to_csv(os.path.join(OUT, "loss_curves.csv"), index=False)
    pd.concat(preds_all).to_csv(os.path.join(OUT, "test_predictions.csv.gz"), index=False, compression="gzip")

    # ---- lambda selection on validation only
    num = [c for c in res.columns if c not in ("approach", "lam", "seed", "eval_split", "candidate_set") and pd.api.types.is_numeric_dtype(res[c])]
    agg = res.groupby(["approach", "lam", "eval_split", "candidate_set"])[num].agg(["mean", "std"])
    agg.columns = [f"{a}_{b}" for a, b in agg.columns]
    agg = agg.reset_index()
    agg.to_csv(os.path.join(OUT, "metrics_summary.csv"), index=False)
    val = agg[agg.eval_split == "val"]
    sel_tab = (val.pivot_table(index=["approach", "lam"], columns="candidate_set", values="accuracy_mean").reset_index())
    sel_tab["val_accuracy_mean_of_sets"] = sel_tab[["full7", "no_boston"]].mean(axis=1)
    mae = val[val.candidate_set == "full7"].set_index(["approach", "lam"])[["mae_all_mean", "mae_all_y_gt_-20_mean", "spearman_per_circuit_mean_mean", "pairwise_concordance_mean", "epochs_run_mean"]]
    sel_tab = sel_tab.set_index(["approach", "lam"]).join(mae).reset_index()
    tol = val.pivot_table(index=["approach", "lam"], columns="candidate_set", values="tolerant_accuracy_mean").add_prefix("tol_").reset_index()
    sel_tab = sel_tab.merge(tol, on=["approach", "lam"])
    selected = {}
    for ap in sel_tab.approach.unique():
        t = sel_tab[sel_tab.approach == ap].sort_values(["val_accuracy_mean_of_sets", "lam"], ascending=[False, True])
        selected[ap] = float(t.iloc[0].lam)
    sel_tab["selected"] = [selected[a] == l for a, l in zip(sel_tab.approach, sel_tab.lam)]
    sel_tab.to_csv(os.path.join(OUT, "lambda_selection.csv"), index=False)
    json.dump({"hp": HP, "lams": lams, "seeds": seeds, "selected_lambda": selected, "C_batch_circuits": C_BATCH,
               "ranking_loss": "logistic pairwise (softplus(-sign(dy) * dp)) over device pairs with finite targets and |dy| > 0.05 decades, per circuit, mean over valid pairs in the batch",
               "selection_rule": "validation only: mean over seeds of strict best-device accuracy averaged over full7 and no_boston; smallest lam on ties",
               "early_stopping": "combined validation loss of the run's own lam, patience 20", "tolerance_decades": TOL, "majority": majority},
              open(os.path.join(OUT, "config.json"), "w"), indent=2)

    # ---- comparison tables
    prev = pd.read_csv(os.path.join(PREV, "metrics_summary.csv"))
    prev = prev.assign(approach=prev.approach.replace({"A_full7": "A", "A_no_boston": "A"}), lam=np.nan, eval_split="test")
    test = agg[agg.eval_split == "test"].copy()
    test["approach"] = [f"{a}(lam={l:g})" + (" *" if selected[a] == l else "") for a, l in zip(test.approach, test.lam)]
    comp = pd.concat([prev, test[[c for c in test.columns if c in prev.columns]]], ignore_index=True)
    main_cols = ["accuracy", "top2_accuracy", "tolerant_accuracy", "regret_median", "regret_p90", "regret_max", "minority_recall",
                 "spearman_per_circuit_mean", "pairwise_concordance", "mae_all", "mae_all_y_gt_-20", "inference_ms_per_1000_circuits", "epochs_run"]
    keep = comp.approach.str.contains(r"\*|lam=0\)") | comp.lam.isna()
    with open(os.path.join(OUT, "tables.md"), "w") as f:
        f.write("# Ranking-loss experiment tables (train_rank.py)\n\n")
        f.write(f"Selected lambda (validation only): {selected}\n\n")
        f.write("## Lambda sweep on the validation split (means over seeds)\n\n" + sel_tab.to_markdown(index=False, floatfmt=".4g") + "\n\n")
        for cfg in CANDS:
            sub = comp[(comp.candidate_set == cfg) & keep]
            cols = ["approach"] + [f"{c}_mean" for c in main_cols if f"{c}_mean" in sub.columns and sub[f"{c}_mean"].notna().any()]
            f.write(f"## Test split, candidate set {cfg}: stored A / B / C versus ranking-loss runs (* = selected lambda; lam=0 = control)\n\n"
                    + sub[cols].to_markdown(index=False, floatfmt=".4g") + "\n\n")
        for cfg in CANDS:
            sub = comp[comp.candidate_set == cfg]
            cols = ["approach"] + [f"{c}_mean" for c in main_cols if f"{c}_mean" in sub.columns and sub[f"{c}_mean"].notna().any()]
            f.write(f"## Appendix: full lambda sweep on the test split, {cfg} (not used for selection)\n\n" + sub[cols].to_markdown(index=False, floatfmt=".4g") + "\n\n")
        sub = comp[(comp.candidate_set == "full7") & keep]
        mae_cols = [c for c in comp.columns if c.startswith("mae_") and c.endswith("_mean") and "all" not in c]
        f.write("## Per-device MAE on the test split (decades; finite targets, and targets above -20)\n\n" + sub[["approach"] + mae_cols].dropna().to_markdown(index=False, floatfmt=".3g") + "\n\n")
        rec = [c for c in comp.columns if (c.startswith("recall_") or c.startswith("picked_")) and c.endswith("_mean")]
        f.write("## Per-device recall and picks on the test split (means over seeds)\n\n" + comp[keep][["approach", "candidate_set"] + rec].to_markdown(index=False, floatfmt=".3g") + "\n\n")
        sd = test[test.approach.str.contains(r"\*")]
        f.write("## Standard deviation over seeds, selected lambda, test split\n\n" + sd[["approach", "candidate_set"] + [f"{c}_std" for c in main_cols if f"{c}_std" in sd.columns]].to_markdown(index=False, floatfmt=".3g") + "\n")
    print(open(os.path.join(OUT, "tables.md")).read())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--lams", type=str, default=",".join(f"{l:g}" for l in LAMS))
    a = ap.parse_args()
    main(a.seeds, a.epochs, [float(x) for x in a.lams.split(",")])
