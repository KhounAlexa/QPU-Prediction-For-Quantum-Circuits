"""Verification of the prepared datasets (decision 9): dimensions, feature columns, target
values, missing values, device coverage, split leakage, label distribution per split and
candidate set. Every check is an assertion; the outcome is written to
research/qpu_prediction/data/verification.md.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/verify_datasets.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dataset_audit import BACKENDS, ROOT  # noqa: E402

os.chdir(ROOT)
DATA = os.path.join("research", "qpu_prediction", "data")
LINES: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    LINES.append(f"- {'PASS' if cond else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))
    assert cond, f"{name}: {detail}"


def main() -> None:
    circ = pd.read_csv(os.path.join(DATA, "circuits.csv"))
    t = pd.read_csv(os.path.join(DATA, "targets.csv"))
    hw = pd.read_csv(os.path.join(DATA, "hardware.csv"))
    A = pd.read_csv(os.path.join(DATA, "dataset_A.csv"))
    B = pd.read_csv(os.path.join(DATA, "dataset_B.csv"))
    C = pd.read_csv(os.path.join(DATA, "dataset_C.csv.gz"))
    fs = json.load(open(os.path.join(DATA, "feature_sets.json")))
    fcols, hwcols = fs["circuit_features"], fs["hardware_features"]
    feats = pd.read_csv("circuit_features.csv")
    esp = pd.read_csv("esp_all_levels.csv")
    esp = esp[esp.backend.isin(BACKENDS)]

    LINES.append("## Dimensions")
    check("circuits rows", len(circ) == 21113, str(circ.shape))
    check("targets rows = 21,113 x 7", len(t) == 21113 * 7, str(t.shape))
    check("hardware rows", len(hw) == 7 and set(hw.backend) == set(BACKENDS))
    check("A rows", len(A) == 21113, str(A.shape))
    check("B rows", len(B) == 21113, str(B.shape))
    check("C rows", len(C) == 21113 * 7, str(C.shape))
    check("circuit ids unique and identical across circuits/A/B", circ.circuit_id.is_unique and set(A.circuit_id) == set(B.circuit_id) == set(circ.circuit_id))

    LINES.append("\n## Feature columns")
    orig = [c for c in feats.columns if c not in ("circuit", "family")]
    check("50 circuit features, same names and order as circuit_features.csv", fcols == orig and len(fcols) == 50)
    for name, df in (("circuits", circ), ("A", A), ("B", B), ("C", C)):
        check(f"{name}: all 50 features present", all(c in df.columns for c in fcols))
    m = circ.set_index("circuit_id")[fcols]
    f0 = feats.set_index("circuit")[fcols].loc[m.index]
    check("feature values identical to circuit_features.csv", bool(np.allclose(m.values, f0.values)))
    check("C: all hardware features present", all(c in C.columns for c in hwcols), f"{len(hwcols)} hw features")
    check("C: identity columns are metadata, not inputs", not any(c in fs["C"]["inputs_primary_unseen_device"] for c in ["backend", "meta_generation", "meta_processor", "meta_calibration_date", "best_level"]))
    check("hardware features vary across devices", bool((hw[hwcols].nunique() > 1).sum() >= 20), f"{int((hw[hwcols].nunique() > 1).sum())} of {len(hwcols)} non-constant")

    LINES.append("\n## Target values")
    fin = t[t.target_status == "finite"]
    check("non-finite targets = 44 with status no_finite_level", int((t.target_status == "no_finite_level").sum()) == 44 and t.loc[t.target_status == "no_finite_level", "y_log10_ESP"].isna().all())
    check("finite targets have no NaN and are <= 0", fin.y_log10_ESP.notna().all() and (fin.y_log10_ESP <= 0).all(), f"min {fin.y_log10_ESP.min():.1f}, max {fin.y_log10_ESP.max():.3g}")
    check("targets unclipped (minimum below -1000 decades)", fin.y_log10_ESP.min() < -1000, f"min {fin.y_log10_ESP.min():.1f}")
    # best over levels agrees with linear ESP where the linear value is nonzero
    lin = esp[esp.ESP > 0].groupby(["circuit", "backend"]).ESP.max().rename("lin_max").reset_index().rename(columns={"circuit": "circuit_id"})
    j = fin.merge(lin, on=["circuit_id", "backend"])
    check("target >= log10 of the best nonzero linear ESP (never below it)", bool((j.y_log10_ESP >= np.log10(j.lin_max) - 1e-9).all()))
    check("target == log10 best linear ESP where that is representable", bool(np.allclose(j.y_log10_ESP, np.log10(j.lin_max))), f"{len(j)} pairs compared; recovered-underflow pairs with no nonzero level: {len(fin) - len(j)}")
    check("best_level in 0..3 for finite, -1 for non-finite", bool(fin.best_level.between(0, 3).all() and (t.loc[t.target_status != 'finite', 'best_level'] == -1).all()))
    zk = esp.merge(t.rename(columns={"circuit_id": "circuit"}), left_on=["circuit", "backend", "level"], right_on=["circuit", "backend", "best_level"])
    check("the best level never has linear ESP == 0 unless recovered underflow", bool(((zk.ESP > 0) | (zk.best_level_zero_kind == "underflow")).all()), f"underflow-recovered best levels: {int((zk.best_level_zero_kind == 'underflow').sum())}")
    wB = B[[f"y_{b}" for b in BACKENDS]]
    check("B targets equal the targets table", bool(np.allclose(np.nan_to_num(wB.values, nan=1.0), np.nan_to_num(t.pivot(index='circuit_id', columns='backend', values='y_log10_ESP')[BACKENDS].loc[B.circuit_id].values, nan=1.0))))
    check("B status flags match NaN targets", bool(((B[[f"status_{b}" for b in BACKENDS]].values == "no_finite_level") == wB.isna().values).all()))
    check("C targets equal the targets table", bool(np.allclose(np.nan_to_num(C.sort_values(['circuit_id', 'backend']).y_log10_ESP.values, nan=1.0), np.nan_to_num(t.sort_values(['circuit_id', 'backend']).y_log10_ESP.values, nan=1.0))))
    lab = t.dropna().sort_values("y_log10_ESP").groupby("circuit_id").backend.last()
    check("A label = argmax over the seven finite targets", bool((A.set_index("circuit_id").y_best_backend.loc[lab.index] == lab).all()))
    lab6 = t[t.backend != "boston"].dropna().sort_values("y_log10_ESP").groupby("circuit_id").backend.last()
    check("A no-Boston label = argmax over the six other devices", bool((A.set_index("circuit_id").y_best_backend_no_boston.loc[lab6.index] == lab6).all()))

    LINES.append("\n## Missing values")
    check("no NaN in circuit features", int(circ[fcols].isna().sum().sum()) == 0)
    check("no NaN in hardware features", int(hw[hwcols].isna().sum().sum()) == 0)
    check("only the 44 target NaNs in C", int(C.isna().sum().sum()) == 44, f"C NaN cells = {int(C.isna().sum().sum())}")
    check("only the 44 target NaNs in B", int(B.isna().sum().sum()) == 44)
    check("no NaN in A", int(A.isna().sum().sum()) == 0)

    LINES.append("\n## Device coverage")
    cov = t.groupby("circuit_id").backend.nunique()
    check("every circuit has all 7 devices in targets and C", bool((cov == 7).all()) and bool((C.groupby("circuit_id").backend.nunique() == 7).all()))
    check("Nighthawk absent", "nighthawk" not in set(t.backend))
    check("every circuit has >= 6 finite targets", bool((t.groupby("circuit_id").y_log10_ESP.count() >= 6).all()), f"circuits with 6: {int((t.groupby('circuit_id').y_log10_ESP.count() == 6).sum())}")

    LINES.append("\n## Split")
    check("every circuit has exactly one split", set(circ.split) == {"train", "val", "test"} and circ.split.notna().all())
    g = circ.groupby("feature_group").split.nunique()
    check("no feature group spans two splits", bool((g == 1).all()), f"{len(g)} groups")
    check("no identical feature vector in two splits", circ.groupby(fcols).split.nunique().max() == 1)
    for name, df in (("A", A), ("B", B), ("C", C)):
        chk = df[["circuit_id", "split"]].drop_duplicates().merge(circ[["circuit_id", "split"]], on="circuit_id", suffixes=("", "_ref"))
        check(f"{name}: split equals the shared circuit split", bool((chk.split == chk.split_ref).all()))
    check("C: all 7 rows of a circuit in one split", bool((C.groupby("circuit_id").split.nunique() == 1).all()))
    frac = circ.split.value_counts(normalize=True)
    check("split fractions near 70/15/15", abs(frac["train"] - 0.70) < 0.02 and abs(frac["val"] - 0.15) < 0.02 and abs(frac["test"] - 0.15) < 0.02, ", ".join(f"{k} {v:.3f}" for k, v in frac.items()))
    prop = pd.read_csv(os.path.join("research", "qpu_prediction", "results", "split_proposal.csv")).rename(columns={"circuit": "circuit_id"})
    same = circ.merge(prop[["circuit_id", "split"]], on="circuit_id", suffixes=("", "_prop"))
    check("split identical to the reviewed proposal", bool((same.split == same.split_prop).all()))
    LINES.append("\n| family | train | val | test |\n|---|---|---|---|")
    for fam, r in pd.crosstab(circ.family, circ.split).iterrows():
        LINES.append(f"| {fam} | {r['train']} | {r['val']} | {r['test']} |")

    LINES.append("\n## Label distribution per split (no rebalancing)")
    for tag, col in (("full7", "y_best_backend"), ("no_boston", "y_best_backend_no_boston")):
        ct = pd.crosstab(A.split, A[col]).reindex(columns=[b for b in BACKENDS if b in set(A[col])], fill_value=0)
        LINES.append(f"\n{tag}:\n\n| split | " + " | ".join(ct.columns) + " |\n|---|" + "---|" * len(ct.columns))
        for s, r in ct.iterrows():
            LINES.append(f"| {s} | " + " | ".join(str(int(v)) for v in r.values) + " |")
        maj = ct.loc["train"].idxmax()
        LINES.append(f"\nmajority device (train): {maj}; its test accuracy = {ct.loc['test', maj] / ct.loc['test'].sum():.4f}")

    LINES.append("\n## Target summary per device (finite)")
    LINES.append("\n| backend | n | min | p25 | median | p75 | max |\n|---|---|---|---|---|---|---|")
    for b in BACKENDS:
        v = fin[fin.backend == b].y_log10_ESP
        LINES.append(f"| {b} | {len(v)} | {v.min():.1f} | {v.quantile(.25):.2f} | {v.median():.2f} | {v.quantile(.75):.3f} | {v.max():.2g} |")

    with open(os.path.join(DATA, "verification.md"), "w") as f:
        f.write("# Dataset verification (verify_datasets.py)\n\n" + "\n".join(LINES) + "\n")
    print("\n".join(LINES))
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
