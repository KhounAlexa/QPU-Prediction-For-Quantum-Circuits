"""Read-only audit of the existing dataset for the three QPU-prediction approaches (planning
phase, 2026-12-11). Nothing is recompiled, nothing is trained, ESP is unchanged.

Reads   esp_all_levels.csv (linear ESP per circuit/backend/level, 8 backends),
        research/esp_investigation/results/zero_rows_logspace.csv (log-space value of every
        ESP == 0 row: underflow recovered, calibration zeros flagged),
        circuit_features.csv, features_best_esp.csv, the fake backends (hardware features).
Writes  research/qpu_prediction/results/audit_tables.md and
        research/qpu_prediction/results/{logesp_best_level.csv, label_distribution.csv,
        hardware_features.csv, split_proposal.csv, sample_rows_*.csv}

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/dataset_audit.py
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
OUT = os.path.join("research", "qpu_prediction", "results")
os.makedirs(OUT, exist_ok=True)
BACKENDS = ["hanoi", "brisbane", "sherbrooke", "strasbourg", "torino", "fez", "boston"]   # Nighthawk excluded
CLS = {"hanoi": "FakeHanoiV2", "brisbane": "FakeBrisbane", "sherbrooke": "FakeSherbrooke", "strasbourg": "FakeStrasbourg",
       "torino": "FakeTorino", "fez": "FakeFez", "boston": "FakeBoston"}
GEN = {"hanoi": "Falcon", "brisbane": "Eagle", "sherbrooke": "Eagle", "strasbourg": "Eagle",
       "torino": "Heron", "fez": "Heron", "boston": "Heron"}
QBINS = [1, 4, 8, 12, 16, 20, 25]
QLAB = ["2-4", "5-8", "9-12", "13-16", "17-20", "21-25"]
MD: list[str] = []


def md(title: str, df=None, text: str = "", floatfmt=".3g"):
    MD.append(f"\n### {title}\n")
    if text:
        MD.append(text + "\n")
    if df is not None:
        MD.append(df.to_markdown(index=False, floatfmt=floatfmt) + "\n")


# ----------------------------------------------------------------------------- 1. log-space ESP per circuit/backend/level
def logspace_table() -> pd.DataFrame:
    e = pd.read_csv("esp_all_levels.csv")
    e = e[e.backend.isin(BACKENDS)].copy()
    z = pd.read_csv(os.path.join("research", "esp_investigation", "results", "zero_rows_logspace.csv"))
    z["faulty"] = (z.n_faulty_gates + z.n_faulty_meas) > 0
    e = e.merge(z[["circuit", "backend", "level", "faulty", "log10_ESP_excl_faulty", "n_faulty_gates", "n_faulty_meas"]],
                on=["circuit", "backend", "level"], how="left")
    e["faulty"] = e.faulty.fillna(False).astype(bool)
    with np.errstate(divide="ignore"):
        e["log10_ESP"] = np.where(e.ESP > 0, np.log10(e.ESP.where(e.ESP > 0, 1.0)),
                                  np.where(e.faulty, -np.inf, e.log10_ESP_excl_faulty))
    e["zero_kind"] = np.select([e.ESP > 0, e.faulty], ["nonzero", "calibration_zero"], "underflow")
    return e


def best_level(e: pd.DataFrame) -> pd.DataFrame:
    """One row per (circuit, backend): best finite log10 ESP over levels 0-3 and its level;
    -inf and level -1 when every level uses a faulty gate."""
    f = e.copy()
    f["finite"] = np.isfinite(f.log10_ESP)
    f = f.sort_values(["circuit", "backend", "finite", "log10_ESP", "level"], ascending=[True, True, False, False, True])
    b = f.drop_duplicates(["circuit", "backend"], keep="first")[["circuit", "backend", "level", "log10_ESP", "finite", "n_qubits"]]
    b = b.rename(columns={"level": "best_level"})
    b.loc[~b.finite, "best_level"] = -1
    return b


# ----------------------------------------------------------------------------- main
def main() -> None:
    e = logspace_table()
    feats = pd.read_csv("circuit_features.csv")
    fb = pd.read_csv("features_best_esp.csv")[["circuit", "best_backend", "best_level", "best_ESP"]]
    md("Rows per zero kind, by backend (levels 0-3, 21,113 circuits each)",
       e.pivot_table(index="backend", columns="zero_kind", values="circuit", aggfunc="size", fill_value=0).reindex(BACKENDS).reset_index())
    md("Rows per zero kind, by level", e.pivot_table(index="level", columns="zero_kind", values="circuit", aggfunc="size", fill_value=0).reset_index())

    b = best_level(e)
    b.to_csv(os.path.join(OUT, "logesp_best_level.csv"), index=False)
    nf = b.groupby("backend").finite.agg(["size", "sum"]).reindex(BACKENDS)
    nf["no_finite_level"] = nf["size"] - nf["sum"]
    md("Circuit-device pairs with no finite log-space ESP at any level (every level uses a faulty gate)",
       nf.reset_index()[["backend", "size", "no_finite_level"]].rename(columns={"size": "pairs"}))
    lv = b[b.finite].pivot_table(index="backend", columns="best_level", values="circuit", aggfunc="size", fill_value=0).reindex(BACKENDS).reset_index()
    md("Which level gives the best ESP per device (finite pairs)", lv)

    # ---- label distribution (Approach A)
    w = b.pivot(index="circuit", columns="backend", values="log10_ESP")[BACKENDS]
    w["best_backend"] = w[BACKENDS].idxmax(axis=1)
    srt = np.sort(w[BACKENDS].values, axis=1)
    w["best_log10"] = srt[:, -1]
    w["second_log10"] = srt[:, -2]
    w["margin_decades"] = w.best_log10 - w.second_log10
    w["n_finite"] = np.isfinite(w[BACKENDS].values).sum(axis=1)
    w = w.reset_index().merge(feats[["circuit", "family", "num_qubits", "depth", "total_gates"]], on="circuit").merge(fb, on="circuit", suffixes=("", "_linear"))
    w["qbin"] = pd.cut(w.num_qubits, QBINS, labels=QLAB)
    w.to_csv(os.path.join(OUT, "label_distribution.csv"), index=False)
    agree = (w.best_backend == w.best_backend_linear).mean()
    dist = w.best_backend.value_counts().reindex(BACKENDS, fill_value=0)
    md("Winning device (best log-space ESP over levels 0-3, 7 devices)",
       pd.DataFrame({"backend": dist.index, "wins": dist.values, "share": dist.values / len(w)}),
       text=f"{len(w)} circuits. Agreement with the stored linear-space label (features_best_esp.csv): {agree:.4f}. "
            f"Majority-device baseline accuracy = {dist.max() / len(w):.4f} ({dist.idxmax()}).")
    md("Winning device by family", pd.crosstab(w.family, w.best_backend).reindex(columns=BACKENDS, fill_value=0).reset_index())
    md("Winning device by qubit count", pd.crosstab(w.qbin, w.best_backend).reindex(columns=BACKENDS, fill_value=0).reset_index())
    q = w.margin_decades.quantile([0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95])
    md("Margin between the best and the second-best device (decades of ESP)",
       pd.DataFrame({"quantile": q.index, "margin_decades": q.values}),
       text=f"Share of circuits with margin < 0.05 decades (within 12%): {(w.margin_decades < 0.05).mean():.3f}; "
            f"< 0.3 decades (within 2x): {(w.margin_decades < 0.3).mean():.3f}; > 1 decade: {(w.margin_decades > 1).mean():.3f}.")
    md("Margin by qubit count", w.groupby("qbin", observed=True).margin_decades.describe()[["count", "25%", "50%", "75%"]].reset_index())
    rank2 = w[BACKENDS].apply(lambda r: r.sort_values(ascending=False).index[1], axis=1)
    md("Second-best device", rank2.value_counts().rename_axis("backend").reset_index(name="count"))
    gen_best = {}
    for g in ("Falcon", "Eagle", "Heron"):
        cols = [d for d in BACKENDS if GEN[d] == g]
        gen_best[g] = w[cols].idxmax(axis=1).value_counts()
    md("Best device within each generation (diagnostic only, not a label proposal)",
       pd.concat(gen_best, axis=1).fillna(0).astype(int).rename_axis("backend").reset_index())

    # ---- underflow / faulty handling summary for the regression targets
    allv = b.log10_ESP[b.finite]
    md("Range of the regression target (best log10 ESP per circuit-device, finite pairs)",
       pd.DataFrame({"stat": ["min", "1%", "5%", "25%", "50%", "75%", "95%", "max"],
                     "log10_ESP": [allv.min(), *allv.quantile([0.01, 0.05, 0.25, 0.5, 0.75, 0.95]).values, allv.max()]}))
    md("Regression target by device (finite pairs)", b[b.finite].groupby("backend").log10_ESP.describe()[["count", "mean", "min", "25%", "50%", "75%", "max"]].reindex(BACKENDS).reset_index())

    # ---- duplicates / leakage
    fcols = [c for c in feats.columns if c not in ("circuit", "family")]
    dup = feats.duplicated(subset=fcols, keep=False)
    md("Circuits whose 50-feature vector is identical to another circuit's (leakage risk under a per-circuit split)",
       feats[dup].groupby("family").size().rename("circuits_in_duplicate_groups").reset_index(),
       text=f"{int(dup.sum())} circuits in {feats[dup].groupby(fcols).ngroups} duplicate groups; "
            f"{(~dup).sum()} circuits are unique.")
    lab = w.set_index("circuit").best_backend
    dgroups = feats[dup].groupby(fcols).circuit.apply(list)
    same_label = sum(lab[g].nunique() == 1 for g in dgroups)
    MD.append(f"Duplicate groups whose members all have the same winning device: {same_label} of {len(dgroups)}.\n")

    # ---- split proposal: stratified by family x qubit bin, grouped by feature-duplicate group
    rng = np.random.default_rng(20261211)
    feats["qbin"] = pd.cut(feats.num_qubits, QBINS, labels=QLAB)
    feats["group"] = feats.groupby(fcols, sort=False).ngroup()
    groups = feats.drop_duplicates("group")[["group", "family", "qbin"]]
    groups["split"] = ""
    for _, g in groups.groupby(["family", "qbin"], observed=True):
        idx = rng.permutation(g.index.values)
        n = len(idx)
        n_test, n_val = int(round(0.15 * n)), int(round(0.15 * n))
        groups.loc[idx[:n_test], "split"] = "test"
        groups.loc[idx[n_test:n_test + n_val], "split"] = "val"
        groups.loc[idx[n_test + n_val:], "split"] = "train"
    split = feats[["circuit", "family", "num_qubits", "qbin", "group"]].merge(groups[["group", "split"]], on="group")
    split.to_csv(os.path.join(OUT, "split_proposal.csv"), index=False)
    md("Proposed split (70/15/15 by circuit, stratified by family x qubit bin, feature-duplicate groups kept together)",
       pd.crosstab(split.family, split.split).reset_index())
    md("Winning-device counts per split", pd.crosstab(split.merge(w[["circuit", "best_backend"]], on="circuit").split,
                                                       split.merge(w[["circuit", "best_backend"]], on="circuit").best_backend).reindex(columns=BACKENDS, fill_value=0).reset_index())

    # ---- hardware features (Approach C)
    sys.path.insert(0, os.path.join("research", "esp_investigation", "scripts"))
    from calibration_data import get_backend, processor_name
    rows = []
    for d in BACKENDS:
        bk = get_backend(CLS[d])
        T = bk.target
        qp = T.qubit_properties
        t1 = np.array([p.t1 for p in qp], float) * 1e6
        t2 = np.array([p.t2 for p in qp], float) * 1e6
        two = [n for n in ("cx", "ecr", "cz") if n in T.operation_names][0]
        e2 = np.array([p.error for q, p in T[two].items() if p is not None and p.error is not None])
        d2 = np.array([p.duration for q, p in T[two].items() if p is not None and p.duration is not None]) * 1e9
        e1 = np.array([p.error for q, p in T["sx"].items() if p is not None and p.error is not None])
        ro = np.array([p.error for q, p in T["measure"].items() if p is not None and p.error is not None])
        rd = np.array([p.duration for q, p in T["measure"].items() if p is not None and p.duration is not None]) * 1e9
        faulty_q = {q[0] for n in ("x", "sx") for q, p in T[n].items() if p is not None and p.error is not None and p.error >= 1}
        faulty_e = sum(1 for q, p in T[two].items() if p is not None and p.error is not None and p.error >= 1)
        deg = pd.Series([q for pair in T[two] for q in pair]).value_counts()
        rows.append({"backend": d, "generation": GEN[d], "processor": processor_name(bk), "n_qubits": T.num_qubits,
                     "two_qubit_gate": two, "n_edges": len(T[two]), "degree_mean": deg.mean(), "degree_max": deg.max(),
                     "calibration_date": str(bk.properties().last_update_date)[:10],
                     "err_2q_median": np.median(e2[e2 < 1]), "err_2q_mean": e2[e2 < 1].mean(), "err_2q_p90": np.quantile(e2[e2 < 1], 0.9),
                     "dur_2q_ns_median": np.median(d2), "err_1q_median": np.median(e1[e1 < 1]), "err_1q_p90": np.quantile(e1[e1 < 1], 0.9),
                     "readout_err_median": np.median(ro[ro < 1]), "readout_err_p90": np.quantile(ro[ro < 1], 0.9), "readout_ns_median": np.median(rd),
                     "T1_us_median": np.nanmedian(t1), "T2_us_median": np.nanmedian(t2), "min_T1T2_us_median": np.nanmedian(np.minimum(t1, t2)),
                     "T2_over_T1_median": np.nanmedian(t2 / t1), "n_faulty_qubits_1q": len(faulty_q), "n_faulty_2q_edges": faulty_e,
                     "dt_ns": T.dt * 1e9})
    hw = pd.DataFrame(rows)
    hw.to_csv(os.path.join(OUT, "hardware_features.csv"), index=False)
    md("Hardware features per device (from the fake-backend targets; candidates for Approach C)", hw, floatfmt=".4g")

    # ---- sample rows
    sample = "circuit_10q_100d_585g_3069.qasm"
    fr = feats[feats.circuit == sample].drop(columns=["qbin", "group"])
    wr = w[w.circuit == sample]
    a_row = fr.assign(label_best_backend=wr.best_backend.values[0], label_margin_decades=wr.margin_decades.values[0])
    b_row = fr.copy()
    for d in BACKENDS:
        b_row[f"y_log10_ESP_{d}"] = wr[d].values[0]
        b_row[f"best_level_{d}"] = int(b.loc[(b.circuit == sample) & (b.backend == d), "best_level"].values[0])
    c_rows = pd.concat([fr.assign(backend=d, **{f"hw_{k}": v for k, v in hw[hw.backend == d].drop(columns=["backend"]).iloc[0].items()},
                                  y_log10_ESP=wr[d].values[0], y_finite=np.isfinite(wr[d].values[0]),
                                  best_level=int(b.loc[(b.circuit == sample) & (b.backend == d), "best_level"].values[0]))
                        for d in BACKENDS], ignore_index=True)
    a_row.to_csv(os.path.join(OUT, "sample_rows_A.csv"), index=False)
    b_row.to_csv(os.path.join(OUT, "sample_rows_B.csv"), index=False)
    c_rows.to_csv(os.path.join(OUT, "sample_rows_C.csv"), index=False)
    show = ["circuit", "family", "num_qubits", "depth", "total_gates", "n_two_qubit", "program_communication", "critical_depth"]
    md("Sample row, Approach A", a_row[show + ["label_best_backend", "label_margin_decades"]])
    md("Sample row, Approach B", b_row[show + [f"y_log10_ESP_{d}" for d in BACKENDS]])
    md("Sample rows, Approach C (one per device)", c_rows[show[:5] + ["backend", "hw_generation", "hw_err_2q_median", "hw_dur_2q_ns_median", "hw_min_T1T2_us_median", "best_level", "y_log10_ESP"]])

    with open(os.path.join(OUT, "audit_tables.md"), "w") as f:
        f.write("# Dataset audit tables (dataset_audit.py)\n" + "".join(MD))
    print("".join(MD))


if __name__ == "__main__":
    main()
