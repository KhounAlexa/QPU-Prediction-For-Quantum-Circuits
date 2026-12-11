"""Initial training experiment: one MLP family for Approaches A, B and C (approved 2026-12-11).

  A   classification of the best device from the 50 circuit features (cross-entropy);
      A_full7 (7 classes) and a separate A_no_boston (6 classes) baseline
  B   multi-output regression of the 7 best log10 ESP values (masked Huber, delta = 1 decade)
  C   circuit-device regression of log10 ESP from 50 circuit + 28 hardware features
      (masked Huber); 7 rows per circuit, argmax over the candidate set at inference

Shared: split from data/circuits.csv (train / val / test, never re-drawn); preprocessing fitted
on the training split only (log1p on count-like features with training max > 50, then
standardisation); targets are the raw log-space ESP values (no clipping, no rescaling; the
output bias is initialised at the training median); MLP 2 x 256 ReLU, dropout 0.1, Adam 1e-3,
batch 256, early stopping on the validation loss (patience 20, max 300 epochs); 3 seeds.
Evaluation on the test split for the candidate sets full7 and no_boston of
data/eval_configs.json, against the majority-device baselines; no validity mask at inference.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/train_mlp.py [--seeds 3] [--epochs 300]
Writes research/qpu_prediction/models/ (state dicts, configs, loss curves) and
research/qpu_prediction/results/training/ (metrics, predictions, tables).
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
import torch.nn as nn
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
os.chdir(ROOT)
DATA = os.path.join("research", "qpu_prediction", "data")
MODELS = os.path.join("research", "qpu_prediction", "models")
OUT = os.path.join("research", "qpu_prediction", "results", "training")
os.makedirs(MODELS, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
torch.set_num_threads(8)

FS = json.load(open(os.path.join(DATA, "feature_sets.json")))
EC = json.load(open(os.path.join(DATA, "eval_configs.json")))
BACKENDS = EC["candidate_sets"]["full7"]
CANDS = EC["candidate_sets"]
FCOLS, HWCOLS = FS["circuit_features"], FS["hardware_features"]
TOL = 0.05
HP = {"hidden": [256, 256], "dropout": 0.1, "lr": 1e-3, "batch": 256, "max_epochs": 300, "patience": 20, "huber_delta": 1.0,
      "weight_decay": 0.0}


# ----------------------------------------------------------------------------- preprocessing (train only)
class Scaler:
    def __init__(self, X_train: np.ndarray, cols: list[str]):
        self.cols = cols
        self.log_mask = (X_train.min(axis=0) >= 0) & (X_train.max(axis=0) > 50)
        Z = self.transform_raw(X_train)
        self.mean, self.std = Z.mean(axis=0), Z.std(axis=0)
        self.std[self.std == 0] = 1.0

    def transform_raw(self, X):
        Z = X.astype(np.float64).copy()
        Z[:, self.log_mask] = np.log1p(Z[:, self.log_mask])
        return Z

    def __call__(self, X) -> np.ndarray:
        return ((self.transform_raw(X) - self.mean) / self.std).astype(np.float32)

    def to_dict(self):
        return {"cols": self.cols, "log1p": [c for c, m in zip(self.cols, self.log_mask) if m],
                "mean": self.mean.tolist(), "std": self.std.tolist()}


# ----------------------------------------------------------------------------- model
class MLP(nn.Module):
    def __init__(self, n_in: int, n_out: int, hidden, dropout, out_bias=None):
        super().__init__()
        layers, d = [], n_in
        for h in hidden:
            layers += [nn.Linear(d, h), nn.ReLU(), nn.Dropout(dropout)]
            d = h
        self.body = nn.Sequential(*layers)
        self.head = nn.Linear(d, n_out)
        if out_bias is not None:
            with torch.no_grad():
                self.head.bias.copy_(torch.as_tensor(out_bias, dtype=torch.float32))

    def forward(self, x):
        return self.head(self.body(x))


def masked_huber(pred, y, delta):
    m = torch.isfinite(y)
    diff = (pred - torch.where(m, y, torch.zeros_like(y))).abs()
    loss = torch.where(diff <= delta, 0.5 * diff ** 2, delta * (diff - 0.5 * delta))
    return (loss * m).sum() / m.sum().clamp(min=1)


def train(name: str, X: dict, Y: dict, kind: str, n_out: int, seed: int, out_bias=None, epochs=None) -> tuple[MLP, pd.DataFrame, dict]:
    torch.manual_seed(seed); np.random.seed(seed)
    model = MLP(X["train"].shape[1], n_out, HP["hidden"], HP["dropout"], out_bias)
    opt = torch.optim.Adam(model.parameters(), lr=HP["lr"], weight_decay=HP["weight_decay"])
    ce = nn.CrossEntropyLoss()
    Xt, Yt = torch.as_tensor(X["train"]), torch.as_tensor(Y["train"])
    Xv, Yv = torch.as_tensor(X["val"]), torch.as_tensor(Y["val"])
    loss_fn = (lambda p, y: ce(p, y)) if kind == "cls" else (lambda p, y: masked_huber(p, y, HP["huber_delta"]))
    best, best_state, bad, curve = math.inf, None, 0, []
    g = torch.Generator().manual_seed(seed)
    t0 = time.perf_counter()
    for ep in range(epochs or HP["max_epochs"]):
        model.train()
        perm = torch.randperm(len(Xt), generator=g)
        tot = 0.0
        for i in range(0, len(Xt), HP["batch"]):
            idx = perm[i:i + HP["batch"]]
            opt.zero_grad()
            loss = loss_fn(model(Xt[idx]), Yt[idx])
            loss.backward()
            opt.step()
            tot += float(loss) * len(idx)
        model.eval()
        with torch.no_grad():
            vl = float(loss_fn(model(Xv), Yv))
        curve.append({"epoch": ep + 1, "train_loss": tot / len(Xt), "val_loss": vl})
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
    return model, pd.DataFrame(curve), info


# ----------------------------------------------------------------------------- evaluation
def select_metrics(score: pd.DataFrame, truth: pd.DataFrame, cands: list[str], majority: str) -> dict:
    """score / truth: index circuit_id, columns = devices (truth NaN = no_finite_level).
    Selection = argmax of score over cands (no validity mask)."""
    s, t = score[cands].values, truth[cands].values
    order = np.argsort(-s, axis=1)
    chosen, second = order[:, 0], order[:, 1]
    tf = np.where(np.isfinite(t), t, -np.inf)
    true_best = tf.argmax(axis=1)
    ybest = tf[np.arange(len(t)), true_best]
    ych = tf[np.arange(len(t)), chosen]
    regret = ybest - ych                                     # +inf when the chosen pair has no finite level
    fin = np.isfinite(regret)
    maj = cands.index(majority)
    minority = true_best != maj
    out = {"n": len(t), "accuracy": float((chosen == true_best).mean()),
           "top2_accuracy": float(((chosen == true_best) | (second == true_best)).mean()),
           "tolerant_accuracy": float((regret <= TOL).mean()),
           "regret_inf_share": float((~fin).mean()),
           "regret_mean": float(regret[fin].mean()), "regret_median": float(np.median(regret[fin])),
           "regret_p90": float(np.quantile(regret[fin], 0.9)), "regret_max": float(regret[fin].max()),
           "abs_regret_mean_bestESP_ge_0.01": float(np.mean((10 ** ybest - 10 ** ych)[(ybest >= -2) & fin])) if ((ybest >= -2) & fin).any() else float("nan"),
           "n_minority": int(minority.sum()),
           "minority_recall": float((chosen[minority] == true_best[minority]).mean()) if minority.any() else float("nan"),
           "minority_regret_mean": float(regret[minority & fin].mean()) if (minority & fin).any() else float("nan"),
           "majority_pick_share": float((chosen == maj).mean())}
    for k, d in enumerate(cands):
        m = true_best == k
        out[f"recall_{d}"] = float((chosen[m] == k).mean()) if m.any() else float("nan")
        out[f"picked_{d}"] = int((chosen == k).sum())
    return out


def ranking_metrics(score: pd.DataFrame, truth: pd.DataFrame, cands: list[str]) -> dict:
    s, t = score[cands].values, truth[cands].values
    rhos, C, D = [], 0, 0
    for i in range(len(t)):
        m = np.isfinite(t[i])
        if m.sum() >= 3 and len(set(s[i, m])) > 1 and len(set(t[i, m])) > 1:
            rhos.append(spearmanr(s[i, m], t[i, m]).statistic)
        ti, si = t[i, m], s[i, m]
        dt = np.sign(ti[:, None] - ti[None, :]); ds = np.sign(si[:, None] - si[None, :])
        iu = np.triu_indices(len(ti), 1)
        C += int(((dt * ds)[iu] > 0).sum()); D += int(((dt * ds)[iu] < 0).sum())
    return {"spearman_per_circuit_mean": float(np.mean(rhos)) if rhos else float("nan"),
            "pairwise_concordance": C / (C + D) if C + D else float("nan")}


def regression_mae(pred: pd.DataFrame, truth: pd.DataFrame) -> dict:
    out = {}
    for d in BACKENDS:
        m = np.isfinite(truth[d].values)
        err = np.abs(pred[d].values[m] - truth[d].values[m])
        out[f"mae_{d}"] = float(err.mean())
        out[f"mae_{d}_y_gt_-20"] = float(err[truth[d].values[m] > -20].mean())
    out["mae_all"] = float(np.mean([out[f"mae_{d}"] for d in BACKENDS]))
    out["mae_all_y_gt_-20"] = float(np.mean([out[f"mae_{d}_y_gt_-20"] for d in BACKENDS]))
    return out


# ----------------------------------------------------------------------------- main
def main(seeds: int, epochs: int | None) -> None:
    A = pd.read_csv(os.path.join(DATA, "dataset_A.csv"))
    B = pd.read_csv(os.path.join(DATA, "dataset_B.csv"))
    C = pd.read_csv(os.path.join(DATA, "dataset_C.csv.gz"))
    T = pd.read_csv(os.path.join(DATA, "targets.csv"))
    truth = T.pivot(index="circuit_id", columns="backend", values="y_log10_ESP")[BACKENDS]
    splits = {s: A.loc[A.split == s, "circuit_id"].values for s in ("train", "val", "test")}
    test_ids = splits["test"]
    truth_test = truth.loc[test_ids]
    majority = {"full7": "boston", "no_boston": A[A.split == "train"].y_best_backend_no_boston.mode()[0]}
    print("majority:", majority, flush=True)

    scaler = Scaler(A.loc[A.split == "train", FCOLS].values, FCOLS)
    XA = {s: scaler(A.loc[A.split == s, FCOLS].values) for s in splits}
    Cs = C.sort_values(["circuit_id", "backend"]).reset_index(drop=True)
    Cs["backend"] = pd.Categorical(Cs.backend, BACKENDS)
    Cs = Cs.sort_values(["circuit_id", "backend"]).reset_index(drop=True)
    hw_scaler = Scaler(Cs.loc[Cs.split == "train", HWCOLS].values, HWCOLS)
    XC = {s: np.hstack([scaler(Cs.loc[Cs.split == s, FCOLS].values), hw_scaler(Cs.loc[Cs.split == s, HWCOLS].values)]) for s in splits}
    json.dump({"circuit": scaler.to_dict(), "hardware": hw_scaler.to_dict(), "hp": HP, "tolerance_decades": TOL},
              open(os.path.join(MODELS, "preprocessing.json"), "w"), indent=2)

    results, curves, preds_all = [], [], []
    for seed in range(seeds):
        # ---- A: two classifiers
        for cfg, col, cands in (("full7", "y_best_backend", CANDS["full7"]), ("no_boston", "y_best_backend_no_boston", CANDS["no_boston"])):
            cls_idx = {d: k for k, d in enumerate(cands)}
            YA = {s: np.array([cls_idx[v] for v in A.loc[A.split == s, col]], dtype=np.int64) for s in splits}
            model, curve, info = train(f"A_{cfg}", XA, YA, "cls", len(cands), seed, epochs=epochs)
            t0 = time.perf_counter()
            with torch.no_grad():
                logits = model(torch.as_tensor(XA["test"])).numpy()
            inf_ms = (time.perf_counter() - t0) * 1e3 / len(test_ids) * 1000
            prob = np.exp(logits - logits.max(axis=1, keepdims=True)); prob /= prob.sum(axis=1, keepdims=True)
            score = pd.DataFrame(prob, index=test_ids, columns=cands)
            r = {"approach": f"A_{cfg}", "candidate_set": cfg, "seed": seed, **info, "inference_ms_per_1000_circuits": inf_ms,
                 **select_metrics(score, truth_test, cands, majority[cfg]), **ranking_metrics(score, truth_test, cands)}
            results.append(r); curves.append(curve.assign(model=f"A_{cfg}", seed=seed))
            torch.save(model.state_dict(), os.path.join(MODELS, f"A_{cfg}_seed{seed}.pt"))
            preds_all.append(score.add_prefix("prob_").assign(model=f"A_{cfg}", seed=seed).reset_index())
            print(f"seed {seed} A_{cfg}: acc {r['accuracy']:.4f} tol {r['tolerant_accuracy']:.4f} regret_med {r['regret_median']:.3f} ep {info['epochs_run']}", flush=True)

        # ---- B: multi-output regression
        YB = {s: B.loc[B.split == s, [f"y_{d}" for d in BACKENDS]].values.astype(np.float32) for s in splits}
        bias = np.nanmedian(YB["train"], axis=0)
        model, curve, info = train("B", XA, YB, "reg", len(BACKENDS), seed, out_bias=bias, epochs=epochs)
        t0 = time.perf_counter()
        with torch.no_grad():
            pb = model(torch.as_tensor(XA["test"])).numpy()
        inf_ms = (time.perf_counter() - t0) * 1e3 / len(test_ids) * 1000
        predB = pd.DataFrame(pb, index=test_ids, columns=BACKENDS)
        torch.save(model.state_dict(), os.path.join(MODELS, f"B_seed{seed}.pt"))
        curves.append(curve.assign(model="B", seed=seed))
        preds_all.append(predB.add_prefix("pred_").assign(model="B", seed=seed).reset_index())
        for cfg, cands in CANDS.items():
            r = {"approach": "B", "candidate_set": cfg, "seed": seed, **info, "inference_ms_per_1000_circuits": inf_ms,
                 **select_metrics(predB, truth_test, cands, majority[cfg]), **ranking_metrics(predB, truth_test, cands),
                 **(regression_mae(predB, truth_test) if cfg == "full7" else {})}
            results.append(r)
            print(f"seed {seed} B/{cfg}: acc {r['accuracy']:.4f} tol {r['tolerant_accuracy']:.4f} regret_med {r['regret_median']:.3f} ep {info['epochs_run']}", flush=True)

        # ---- C: circuit-device regression
        YC = {s: Cs.loc[Cs.split == s, ["y_log10_ESP"]].values.astype(np.float32) for s in splits}
        model, curve, info = train("C", XC, YC, "reg", 1, seed, out_bias=[np.nanmedian(YC["train"])], epochs=epochs)
        t0 = time.perf_counter()
        with torch.no_grad():
            pc = model(torch.as_tensor(XC["test"])).numpy().ravel()
        inf_ms = (time.perf_counter() - t0) * 1e3 / len(test_ids) * 1000           # 7 rows per circuit included
        ct = Cs[Cs.split == "test"].assign(pred=pc)
        predC = ct.pivot(index="circuit_id", columns="backend", values="pred")[BACKENDS].loc[test_ids]
        torch.save(model.state_dict(), os.path.join(MODELS, f"C_seed{seed}.pt"))
        curves.append(curve.assign(model="C", seed=seed))
        preds_all.append(predC.add_prefix("pred_").assign(model="C", seed=seed).reset_index())
        for cfg, cands in CANDS.items():
            r = {"approach": "C", "candidate_set": cfg, "seed": seed, **info, "inference_ms_per_1000_circuits": inf_ms,
                 **select_metrics(predC, truth_test, cands, majority[cfg]), **ranking_metrics(predC, truth_test, cands),
                 **(regression_mae(predC, truth_test) if cfg == "full7" else {})}
            results.append(r)
            print(f"seed {seed} C/{cfg}: acc {r['accuracy']:.4f} tol {r['tolerant_accuracy']:.4f} regret_med {r['regret_median']:.3f} ep {info['epochs_run']}", flush=True)

    # ---- majority baselines
    for cfg, cands in CANDS.items():
        score = pd.DataFrame(0.0, index=test_ids, columns=cands); score[majority[cfg]] = 1.0
        for k, d in enumerate(cands):            # deterministic tie-break for top-2: the training runner-up
            score[d] += 1e-6 * (len(cands) - k)
        results.append({"approach": f"majority_{majority[cfg]}", "candidate_set": cfg, "seed": -1, "inference_ms_per_1000_circuits": 0.0,
                        **select_metrics(score, truth_test, cands, majority[cfg])})
    # ---- oracle (true best) for reference on regret scale
    res = pd.DataFrame(results)
    res.to_csv(os.path.join(OUT, "metrics_per_seed.csv"), index=False)
    pd.concat(curves).to_csv(os.path.join(OUT, "loss_curves.csv"), index=False)
    pd.concat(preds_all).to_csv(os.path.join(OUT, "test_predictions.csv.gz"), index=False, compression="gzip")
    json.dump({"hp": HP, "seeds": seeds, "majority": majority, "candidate_sets": CANDS, "tolerance_decades": TOL,
               "inputs": {"A": "50 circuit features", "B": "50 circuit features", "C": "50 circuit + 28 hardware features"},
               "loss": {"A": "cross-entropy", "B": "masked Huber (delta 1 decade) on raw log10 ESP", "C": "masked Huber (delta 1 decade) on raw log10 ESP"},
               "early_stopping": "validation loss, patience 20", "preprocessing": "fit on train split only"},
              open(os.path.join(OUT, "training_config.json"), "w"), indent=2)
    num = [c for c in res.columns if c not in ("approach", "candidate_set", "seed") and pd.api.types.is_numeric_dtype(res[c])]
    agg = res.groupby(["approach", "candidate_set"])[num].agg(["mean", "std"])
    agg.columns = [f"{a}_{b}" for a, b in agg.columns]
    agg = agg.reset_index()
    agg.to_csv(os.path.join(OUT, "metrics_summary.csv"), index=False)
    main_cols = ["accuracy", "top2_accuracy", "tolerant_accuracy", "regret_median", "regret_p90", "regret_max", "regret_inf_share", "minority_recall",
                 "minority_regret_mean", "spearman_per_circuit_mean", "pairwise_concordance", "mae_all", "mae_all_y_gt_-20", "inference_ms_per_1000_circuits", "epochs_run"]
    show = agg[["approach", "candidate_set"] + [f"{c}_mean" for c in main_cols if f"{c}_mean" in agg.columns]]
    with open(os.path.join(OUT, "training_tables.md"), "w") as f:
        f.write("# Training tables (train_mlp.py)\n\n## Means over seeds\n\n" + show.to_markdown(index=False, floatfmt=".4g") + "\n\n")
        f.write("## Standard deviation over seeds\n\n" + agg[["approach", "candidate_set"] + [f"{c}_std" for c in main_cols if f"{c}_std" in agg.columns]].to_markdown(index=False, floatfmt=".3g") + "\n\n")
        mae_cols = [c for c in agg.columns if c.startswith("mae_") and c.endswith("_mean") and "y_gt" not in c]
        f.write("## Per-device MAE (decades, finite test targets), means over seeds\n\n" + agg.loc[agg.candidate_set == "full7", ["approach"] + mae_cols].dropna().to_markdown(index=False, floatfmt=".3g") + "\n\n")
        mae_cols2 = [c for c in agg.columns if c.startswith("mae_") and c.endswith("_mean") and "y_gt" in c]
        f.write("## Per-device MAE on targets above -20 decades\n\n" + agg.loc[agg.candidate_set == "full7", ["approach"] + mae_cols2].dropna().to_markdown(index=False, floatfmt=".3g") + "\n\n")
        rec = [c for c in agg.columns if (c.startswith("recall_") or c.startswith("picked_")) and c.endswith("_mean")]
        f.write("## Per-device recall of the true best and number of picks (test, means over seeds)\n\n" + agg[["approach", "candidate_set"] + rec].to_markdown(index=False, floatfmt=".3g") + "\n")
    print(show.to_markdown(index=False, floatfmt=".4g"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--epochs", type=int, default=None, help="cap on epochs (smoke test)")
    a = ap.parse_args()
    main(a.seeds, a.epochs)
