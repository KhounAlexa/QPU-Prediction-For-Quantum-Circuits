"""Demonstration of the trained Approach B model with the combined Huber + pairwise ranking loss
(lambda = 1, seed 0; models/ranking/B_rank_lam1_seed0.pt). Nothing is retrained: the state dict and
the stored preprocessing (models/preprocessing.json, fitted on the training split) are loaded, the
test split is scored, and 10 representative test circuits are selected by fixed rules and displayed.

For each circuit: circuit information, actual best log10 ESP per QPU (best over optimisation levels,
level shown), predicted log10 ESP per QPU, actual and predicted rankings, actual best and recommended
QPU for the full 7-device set and for the no-Boston set. Log-space values are reported throughout;
linear ESP is shown only where it is representable.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/demo_B_rank.py
Writes research/qpu_prediction/results/demo_B_rank/ (tables, charts) and the markdown tables used by
research/qpu_prediction/demo_B_rank.md.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import train_mlp as tm  # noqa: E402  (chdir to repository root; MLP definition)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DATA = tm.DATA
MODEL = os.path.join("research", "qpu_prediction", "models", "ranking", "B_rank_lam1_seed0.pt")
PREP = os.path.join("research", "qpu_prediction", "models", "preprocessing.json")
PRED = os.path.join("research", "qpu_prediction", "results", "ranking_loss", "test_predictions.csv.gz")
OUT = os.path.join("research", "qpu_prediction", "results", "demo_B_rank")
os.makedirs(OUT, exist_ok=True)
B = tm.BACKENDS
NB = [b for b in B if b != "boston"]
GEN = {"hanoi": "Falcon", "brisbane": "Eagle", "sherbrooke": "Eagle", "strasbourg": "Eagle", "torino": "Heron r1", "fez": "Heron r2", "boston": "Heron r3"}
C_ACT, C_PRED = "#257de0", "#f47230"     # categorical slots 1 and 2 of the reference palette (validated pair)
INFO_COLS = ["family", "num_qubits", "depth", "total_gates", "n_single_qubit", "n_two_qubit", "two_qubit_density", "n_unique_pairs"]


def load_model_and_predict() -> pd.DataFrame:
    prep = json.load(open(PREP))["circuit"]
    cols, logc = prep["cols"], set(prep["log1p"])
    mean, std = np.array(prep["mean"]), np.array(prep["std"])
    A = pd.read_csv(os.path.join(DATA, "dataset_A.csv"))
    test = A[A.split == "test"].reset_index(drop=True)
    Z = test[cols].values.astype(np.float64)
    lm = np.array([c in logc for c in cols])
    Z[:, lm] = np.log1p(Z[:, lm])
    X = ((Z - mean) / std).astype(np.float32)
    model = tm.MLP(len(cols), len(B), tm.HP["hidden"], tm.HP["dropout"])
    model.load_state_dict(torch.load(MODEL))
    model.eval()
    with torch.no_grad():
        P = model(torch.as_tensor(X)).numpy()
    pred = pd.DataFrame(P, index=test.circuit_id, columns=B)
    saved = pd.read_csv(PRED)
    saved = saved[(saved.model == "B_rank") & (saved.lam == 1) & (saved.seed == 0)].set_index("circuit_id")
    diff = np.abs(saved[[f"pred_{b}" for b in B]].values - pred.loc[saved.index].values).max()
    print(f"max |loaded-model prediction - stored test prediction| = {diff:.2e}")
    assert diff < 1e-4
    return pred, test


def ranks(v: np.ndarray) -> np.ndarray:
    """1 = best; non-finite values rank last."""
    vf = np.where(np.isfinite(v), v, -np.inf)
    order = np.argsort(-vf, kind="stable")
    r = np.empty(len(v), dtype=int); r[order] = np.arange(1, len(v) + 1)
    return r


def select_circuits(S: pd.DataFrame) -> list[tuple[str, str]]:
    """Fixed selection rules over the per-circuit summary S (index circuit_id). Returns (id, reason)."""
    rnd, st = S[S.family == "random"], S[S.family != "random"]
    picks = []

    def take(df, reason, sort, asc=True):
        d = df[~df.index.isin([p for p, _ in picks])].sort_values(sort, ascending=asc)
        picks.append((d.index[0], reason))

    take(rnd[(rnd.num_qubits <= 3) & rnd.ok_full7 & rnd.ok_nb], "random, smallest circuits; correct on both sets", ["num_qubits", "depth"])
    take(rnd[(rnd.true_full7 == "fez")], "random, Fez is the true best (near-tie); wrong on both sets", ["num_qubits"])
    take(rnd[(rnd.true_full7 == "torino") & (rnd.num_qubits <= 12)], "random, Torino is the true best; full7 wrong (Boston recommended), no-Boston correct", ["num_qubits", "depth"])
    take(rnd[(rnd.true_full7 == "torino")], "random, largest Torino-best circuit; full7 wrong, no-Boston correct", ["num_qubits", "depth"], asc=[False, False])
    take(rnd[(rnd.num_qubits >= 18) & (rnd.regret_nb > 10)], "random, deep 18+ qubit circuit, no-Boston recommendation wrong by > 10 decades", ["regret_nb"], asc=False)
    take(rnd[(rnd.num_qubits >= 16) & rnd.ok_full7 & rnd.ok_nb & (rnd.depth > 200)], "random, deep 16+ qubit circuit; correct on both sets", ["depth"], asc=False)
    take(st[(st.family == "ghz_chain") & st.ok_full7 & st.ok_nb], "ghz_chain, largest; correct on both sets", ["num_qubits"], asc=False)
    take(st[(st.family == "qft_like") & st.ok_full7 & st.ok_nb & (st.num_qubits >= 8)], "qft_like, mid-size; correct on both sets", ["num_qubits"])
    take(st[(st.family == "qpe_like") & ~st.ok_nb], "qpe_like, no-Boston recommendation wrong", ["num_qubits"])
    take(st[(st.family == "dj_like") & ~st.ok_nb], "dj_like, no-Boston recommendation wrong", ["num_qubits"], asc=False)
    assert len(picks) == 10 and len({p for p, _ in picks}) == 10
    return picks


def main() -> None:
    pred, test = load_model_and_predict()
    T = pd.read_csv(os.path.join(DATA, "targets.csv"))
    truth = T.pivot(index="circuit_id", columns="backend", values="y_log10_ESP").loc[pred.index, B]
    level = T.pivot(index="circuit_id", columns="backend", values="best_level").loc[pred.index, B]
    status = T.pivot(index="circuit_id", columns="backend", values="target_status").loc[pred.index, B]
    info = test.set_index("circuit_id")[INFO_COLS]

    tf = truth.fillna(-np.inf)
    S = info.copy()
    S["true_full7"] = tf.idxmax(axis=1); S["rec_full7"] = pred.idxmax(axis=1)
    S["true_nb"] = tf[NB].idxmax(axis=1); S["rec_nb"] = pred[NB].idxmax(axis=1)
    S["ok_full7"] = S.true_full7 == S.rec_full7; S["ok_nb"] = S.true_nb == S.rec_nb
    best = tf.max(axis=1); S["best_log10_ESP"] = best
    S["regret_full7"] = best - tf.values[np.arange(len(S)), [B.index(b) for b in S.rec_full7]]
    bnb = tf[NB].max(axis=1)
    S["regret_nb"] = bnb - tf.values[np.arange(len(S)), [B.index(b) for b in S.rec_nb]]
    S.to_csv(os.path.join(OUT, "test_summary_all_circuits.csv"))
    print("test split:", len(S), "circuits; full7 correct", S.ok_full7.mean().round(4), "; no-Boston correct", S.ok_nb.mean().round(4))

    picks = select_circuits(S)
    ids = [p for p, _ in picks]
    reasons = dict(picks)

    # ---- long table: one row per circuit x device
    rows = []
    for k, cid in enumerate(ids, 1):
        t, p = truth.loc[cid].values, pred.loc[cid].values
        rt, rp = ranks(t), ranks(p)
        for j, b in enumerate(B):
            rows.append({"n": k, "circuit_id": cid, "backend": b, "generation": GEN[b], "best_level": int(level.loc[cid, b]), "target_status": status.loc[cid, b],
                         "actual_log10_ESP": t[j], "actual_ESP": 10 ** t[j] if np.isfinite(t[j]) and t[j] > -300 else (0.0 if np.isfinite(t[j]) else np.nan),
                         "predicted_log10_ESP": p[j], "predicted_ESP": 10 ** p[j] if p[j] > -300 else 0.0,
                         "error_decades": p[j] - t[j] if np.isfinite(t[j]) else np.nan, "actual_rank": rt[j], "predicted_rank": rp[j]})
    L = pd.DataFrame(rows)
    L.to_csv(os.path.join(OUT, "demo_circuit_device_table.csv"), index=False)

    # ---- per-circuit summary table
    D = S.loc[ids].copy()
    D.insert(0, "n", range(1, 11))
    D["reason"] = [reasons[c] for c in ids]
    D["actual_ranking"] = [" > ".join(B[j] for j in np.argsort(ranks(truth.loc[c].values))) for c in ids]
    D["predicted_ranking"] = [" > ".join(B[j] for j in np.argsort(ranks(pred.loc[c].values))) for c in ids]
    D["spearman_7"] = [float(pd.Series(ranks(truth.loc[c].values)).corr(pd.Series(ranks(pred.loc[c].values)), method="spearman")) for c in ids]
    D.to_csv(os.path.join(OUT, "demo_summary.csv"))

    # ---- markdown tables
    with open(os.path.join(OUT, "demo_tables.md"), "w") as f:
        f.write("## Selected circuits\n\n")
        f.write(D.reset_index()[["n", "circuit_id", "family", "num_qubits", "depth", "total_gates", "n_two_qubit", "reason"]].to_markdown(index=False) + "\n\n")
        f.write("## Actual best log10 ESP per QPU (best over optimisation levels 0-3; '-' = no finite level)\n\n")
        W = truth.loc[ids].copy(); W.insert(0, "n", range(1, 11))
        f.write(W.reset_index().to_markdown(index=False, floatfmt=".3f").replace("nan", "  -") + "\n\n")
        f.write("## Predicted log10 ESP per QPU (Approach B, Huber + ranking loss, lambda 1, seed 0)\n\n")
        W = pred.loc[ids].copy(); W.insert(0, "n", range(1, 11))
        f.write(W.reset_index().to_markdown(index=False, floatfmt=".3f") + "\n\n")
        f.write("## Rankings (1 = best)\n\n")
        R = L.pivot(index="n", columns="backend", values="actual_rank")[B].astype(str) + " / " + L.pivot(index="n", columns="backend", values="predicted_rank")[B].astype(str)
        R.insert(0, "circuit_id", ids)
        f.write("actual rank / predicted rank per QPU\n\n" + R.reset_index().to_markdown(index=False) + "\n\n")
        f.write(D.reset_index()[["n", "actual_ranking", "predicted_ranking", "spearman_7"]].to_markdown(index=False, floatfmt=".2f") + "\n\n")
        f.write("## Best and recommended QPU\n\n")
        f.write(D.reset_index()[["n", "circuit_id", "true_full7", "rec_full7", "ok_full7", "regret_full7", "true_nb", "rec_nb", "ok_nb", "regret_nb", "best_log10_ESP"]]
                .rename(columns={"true_full7": "actual best (7)", "rec_full7": "recommended (7)", "ok_full7": "correct (7)", "regret_full7": "regret (7), decades",
                                 "true_nb": "actual best (no Boston)", "rec_nb": "recommended (no Boston)", "ok_nb": "correct (no Boston)", "regret_nb": "regret (no Boston), decades"})
                .to_markdown(index=False, floatfmt=".3f") + "\n\n")
        f.write("## Per-circuit detail\n\n")
        for k, cid in enumerate(ids, 1):
            f.write(f"### {k}. `{cid}`  ({reasons[cid]})\n\n")
            f.write(info.loc[[cid]].to_markdown(index=False) + "\n\n")
            sub = L[L.n == k][["backend", "generation", "best_level", "target_status", "actual_log10_ESP", "actual_ESP", "predicted_log10_ESP", "predicted_ESP", "error_decades", "actual_rank", "predicted_rank"]]
            f.write(sub.to_markdown(index=False, floatfmt=".4g") + "\n\n")

    # ---- charts
    # 1. small multiples: actual vs predicted log10 ESP per QPU, one panel per circuit
    fig, axes = plt.subplots(2, 5, figsize=(20, 8.5), sharex=False)
    for ax, (k, cid) in zip(axes.ravel(), enumerate(ids, 1)):
        t, p = truth.loc[cid].values, pred.loc[cid].values
        x = np.arange(len(B)); w = 0.38
        tp = np.where(np.isfinite(t), t, np.nan)
        lo = np.nanmin(np.concatenate([tp, p])); lo = min(lo * 1.15, -0.05) if lo < 0 else -0.05
        ax.bar(x - w / 2, tp, w, color=C_ACT, label="actual", linewidth=0)
        ax.bar(x + w / 2, p, w, color=C_PRED, label="predicted", linewidth=0)
        for j in np.where(~np.isfinite(t))[0]:
            ax.text(x[j] - w / 2, lo * 0.97, "no finite\nlevel", ha="center", va="bottom", fontsize=6.5, color="#555")
        ax.set_ylim(lo, 0.02 if lo > -1 else 0.0)
        ax.set_xticks(x); ax.set_xticklabels(B, rotation=45, ha="right", fontsize=8)
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(f"{k}. {S.loc[cid, 'family']}, {S.loc[cid, 'num_qubits']}q, depth {S.loc[cid, 'depth']}\n"
                     f"best {S.loc[cid, 'true_full7']} / rec. {S.loc[cid, 'rec_full7']}; no-Boston {S.loc[cid, 'true_nb']} / {S.loc[cid, 'rec_nb']}", fontsize=8.5)
        ax.grid(axis="y", color="#e6e6e6", lw=0.6); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        if k in (1, 6): ax.set_ylabel("log10 ESP (best over levels)")
    axes[0, 0].legend(loc="lower left", fontsize=8, frameon=False)
    fig.suptitle("Approach B (Huber + ranking loss, lambda 1): actual vs predicted log10 ESP per QPU for 10 test circuits", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(os.path.join(OUT, "demo_esp_per_qpu.png"), dpi=150)
    plt.close(fig)

    # 2. rank comparison: slope chart per circuit (actual rank -> predicted rank)
    fig, axes = plt.subplots(2, 5, figsize=(20, 8))
    for ax, (k, cid) in zip(axes.ravel(), enumerate(ids, 1)):
        rt, rp = ranks(truth.loc[cid].values), ranks(pred.loc[cid].values)
        for j, b in enumerate(B):
            same = rt[j] == rp[j]
            ax.plot([0, 1], [rt[j], rp[j]], color=C_ACT if same else C_PRED, lw=1.8, alpha=0.9)
            ax.text(-0.05, rt[j], b, ha="right", va="center", fontsize=8)
            ax.text(1.05, rp[j], b, ha="left", va="center", fontsize=8)
        ax.set_xlim(-0.6, 1.6); ax.set_ylim(7.6, 0.4)
        ax.set_xticks([0, 1]); ax.set_xticklabels(["actual rank", "predicted rank"], fontsize=8)
        ax.set_yticks(range(1, 8)); ax.tick_params(axis="y", labelsize=7)
        for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
        ax.set_title(f"{k}. {S.loc[cid, 'family']}, {S.loc[cid, 'num_qubits']}q (Spearman {D.loc[cid, 'spearman_7']:.2f})", fontsize=9)
    axes[0, 0].plot([], [], color=C_ACT, label="rank unchanged"); axes[0, 0].plot([], [], color=C_PRED, label="rank changed")
    axes[0, 0].legend(loc="lower center", fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("Actual vs predicted QPU ranking (1 = best) for the 10 demonstration circuits", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(os.path.join(OUT, "demo_rankings.png"), dpi=150)
    plt.close(fig)

    # 3. predicted vs actual log10 ESP over the whole test split, demonstration circuits highlighted
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    tv, pv = truth.values.ravel(), pred.values.ravel()
    m = np.isfinite(tv)
    for ax, lim in zip(axes, (None, -20)):
        mm = m if lim is None else m & (tv > lim)
        ax.scatter(tv[mm], pv[mm], s=4, color="#9c9c9c", alpha=0.35, linewidths=0, label=f"all test pairs (n = {mm.sum():,})")
        for k, cid in enumerate(ids, 1):
            t, p = truth.loc[cid].values, pred.loc[cid].values
            mk = np.isfinite(t) if lim is None else np.isfinite(t) & (t > lim)
            ax.scatter(t[mk], p[mk], s=28, color=C_PRED, edgecolors="white", linewidths=0.6, zorder=3)
            for j in np.where(mk)[0]:
                ax.annotate(str(k), (t[j], p[j]), fontsize=6.5, xytext=(3, 3), textcoords="offset points", color="#333")
        lo = np.nanmin(tv[mm]) if lim is None else lim
        ax.plot([lo, 0], [lo, 0], color="#555", lw=0.8, ls="--", label="perfect prediction")
        ax.set_xlabel("actual log10 ESP (best over levels)"); ax.set_ylabel("predicted log10 ESP")
        ax.set_title("full range" if lim is None else "targets above -20 decades", fontsize=10)
        ax.grid(color="#e6e6e6", lw=0.6); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        ax.legend(loc="upper left", fontsize=8, frameon=False)
    axes[0].scatter([], [], s=28, color=C_PRED, label="demonstration circuits (numbered)")
    axes[0].legend(loc="upper left", fontsize=8, frameon=False)
    fig.suptitle("Approach B (Huber + ranking loss, lambda 1): predicted vs actual log10 ESP on the test split", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(OUT, "demo_pred_vs_actual.png"), dpi=150)
    plt.close(fig)

    print(D.reset_index()[["n", "circuit_id", "family", "num_qubits", "depth", "true_full7", "rec_full7", "true_nb", "rec_nb", "regret_nb", "spearman_7"]].to_string(index=False))


if __name__ == "__main__":
    main()
