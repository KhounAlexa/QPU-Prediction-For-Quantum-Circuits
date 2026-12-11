"""Per-slice evaluation of the saved test predictions of train_mlp.py: best-device accuracy,
tolerant accuracy and median log regret by qubit bin and by family group (random versus
structured), for both candidate sets, averaged over seeds. Also the agreement between the
approaches' picks. Writes research/qpu_prediction/results/training/slices.md and slices.csv.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/training_slices.py
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
os.chdir(ROOT)
DATA = os.path.join("research", "qpu_prediction", "data")
OUT = os.path.join("research", "qpu_prediction", "results", "training")
EC = json.load(open(os.path.join(DATA, "eval_configs.json")))
BACKENDS = EC["candidate_sets"]["full7"]
CANDS = EC["candidate_sets"]
TOL = 0.05


def picks(pred: pd.DataFrame, prefix: str, cands: list[str]) -> np.ndarray:
    s = pred[[f"{prefix}{d}" for d in cands]].values
    return np.array(cands)[np.argmax(s, axis=1)]


def main() -> None:
    P = pd.read_csv(os.path.join(OUT, "test_predictions.csv.gz"))
    if "index" in P.columns:                      # A and B frames were saved with an unnamed index
        P["circuit_id"] = P.circuit_id.fillna(P["index"]) if "circuit_id" in P.columns else P["index"]
        P = P.drop(columns="index")
    T = pd.read_csv(os.path.join(DATA, "targets.csv")).pivot(index="circuit_id", columns="backend", values="y_log10_ESP")[BACKENDS]
    A = pd.read_csv(os.path.join(DATA, "dataset_A.csv"))[["circuit_id", "family", "qbin", "num_qubits"]]
    A["family_group"] = np.where(A.family == "random", "random", "structured")
    rows, pick_tables = [], {}
    for cfg, cands in CANDS.items():
        tf = T[cands].fillna(-np.inf)
        true_best = pd.Series(np.array(cands)[tf.values.argmax(axis=1)], index=T.index)
        ybest = pd.Series(tf.values.max(axis=1), index=T.index)
        models = {"A": f"A_{cfg}", "B": "B", "C": "C"}
        for label, model in models.items():
            g = P[P.model == model]
            prefix = "prob_" if label == "A" else "pred_"
            for seed, h in g.groupby("seed"):
                h = h.set_index("circuit_id")
                ch = pd.Series(picks(h, prefix, cands), index=h.index)
                ych = pd.Series([T.at[c, d] for c, d in ch.items()], index=h.index).fillna(-np.inf)
                regret = ybest.loc[h.index] - ych
                d = A.set_index("circuit_id").loc[h.index].assign(correct=(ch == true_best.loc[h.index]).values, tol=(regret <= TOL).values, regret=regret.values)
                pick_tables[(cfg, label, seed)] = ch
                for by in ("qbin", "family_group"):
                    for key, s in d.groupby(by):
                        fin = np.isfinite(s.regret)
                        rows.append({"candidate_set": cfg, "approach": label, "seed": seed, "slice_by": by, "slice": key, "n": len(s),
                                     "accuracy": s.correct.mean(), "tolerant_accuracy": s.tol.mean(),
                                     "regret_median": float(np.median(s.regret[fin])), "regret_p90": float(np.quantile(s.regret[fin], 0.9))})
        maj = {"full7": "boston", "no_boston": "fez"}[cfg]
        d = A.set_index("circuit_id").loc[T.index[T.index.isin(P.circuit_id)]]
        ch = pd.Series(maj, index=d.index)
        regret = ybest.loc[d.index] - pd.Series([T.at[c, maj] for c in d.index], index=d.index).fillna(-np.inf)
        d = d.assign(correct=(ch == true_best.loc[d.index]).values, tol=(regret <= TOL).values, regret=regret.values)
        for by in ("qbin", "family_group"):
            for key, s in d.groupby(by):
                fin = np.isfinite(s.regret)
                rows.append({"candidate_set": cfg, "approach": f"majority_{maj}", "seed": -1, "slice_by": by, "slice": key, "n": len(s),
                             "accuracy": s.correct.mean(), "tolerant_accuracy": s.tol.mean(),
                             "regret_median": float(np.median(s.regret[fin])), "regret_p90": float(np.quantile(s.regret[fin], 0.9))})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "slices.csv"), index=False)
    agg = df.groupby(["candidate_set", "slice_by", "slice", "approach"])[["n", "accuracy", "tolerant_accuracy", "regret_median", "regret_p90"]].mean().reset_index()
    order = {"2-4": 0, "5-8": 1, "9-12": 2, "13-16": 3, "17-20": 4, "21-25": 5, "random": 0, "structured": 1}
    agg["o"] = agg.slice.map(order)
    agg = agg.sort_values(["candidate_set", "slice_by", "o", "approach"]).drop(columns="o")
    md = ["# Per-slice results (training_slices.py), means over seeds\n"]
    for (cfg, by), g in agg.groupby(["candidate_set", "slice_by"], sort=False):
        md.append(f"\n## {cfg}, by {by}\n")
        piv = g.pivot_table(index="slice", columns="approach", values=["accuracy", "regret_median"], sort=False)
        piv.columns = [f"{m}_{a}" for m, a in piv.columns]
        piv = piv.loc[[s for s in order if s in piv.index]]
        n = g.groupby("slice").n.first()
        piv.insert(0, "n", n.loc[piv.index].astype(int))
        md.append(piv.reset_index().to_markdown(index=False, floatfmt=".3g") + "\n")
    # agreement between approaches (seed 0)
    md.append("\n## Agreement of picks between approaches (seed 0, test circuits)\n")
    for cfg in CANDS:
        a, b, c = (pick_tables[(cfg, k, 0)] for k in ("A", "B", "C"))
        idx = a.index
        md.append(f"- {cfg}: A = B on {(a == b.loc[idx]).mean():.3f}, A = C on {(a == c.loc[idx]).mean():.3f}, B = C on {(b.loc[idx] == c.loc[idx]).mean():.3f} of circuits\n")
    with open(os.path.join(OUT, "slices.md"), "w") as f:
        f.write("".join(md))
    print("".join(md))


if __name__ == "__main__":
    main()
