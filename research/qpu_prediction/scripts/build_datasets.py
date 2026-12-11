"""Build the prepared datasets for Approaches A, B and C (review decisions of 2026-12-11).

Inputs (unchanged): esp_all_levels.csv, circuit_features.csv,
research/esp_investigation/results/zero_rows_logspace.csv, the fake-backend targets.
ESP is not modified; targets are the best log10 ESP over optimization levels 0-3 per
circuit-device pair, unclipped; calibration-zero levels are excluded from the best (their ESP
is 0 by definition); a pair with no finite level keeps a NaN target and status
"no_finite_level" (44 pairs).

Outputs in research/qpu_prediction/data/:
  circuits.csv        21,113 rows: circuit_id, family, num_qubits, qbin, feature_group, split,
                      50 features (same names and order as circuit_features.csv)
  targets.csv         147,791 rows: circuit_id, backend, y_log10_ESP, target_status,
                      n_finite_levels, best_level (metadata), best_level_zero_kind
  hardware.csv        7 rows: hw_* numeric features and meta_* identity columns
  dataset_A.csv       circuits + y_best_backend (7 devices) and y_best_backend_no_boston,
                      with margin / runner-up metadata for both candidate sets
  dataset_B.csv       circuits + y_<backend> (NaN where no finite level) + status_<backend>
  dataset_C.csv.gz    one row per circuit-device pair: circuit features + hw_* features +
                      meta_* identity columns + y_log10_ESP, target_status, best_level
  feature_sets.json   which columns are inputs / targets / metadata per approach and per
                      evaluation configuration
  eval_configs.json   candidate sets (full seven devices; Boston unavailable), metrics,
                      unseen-device protocols for Approach C
Split: one shared split by circuit, 70/15/15 train/val/test, stratified by family x qubit
bin, feature groups (identical 50-feature vectors) kept in one partition, seed 20261211.
Identical features are grouped as a leakage precaution; they are not assumed to be the same
circuit.

Usage (repository root):  .venv/bin/python research/qpu_prediction/scripts/build_datasets.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dataset_audit import BACKENDS, CLS, GEN, QBINS, QLAB, ROOT, best_level, logspace_table  # noqa: E402

os.chdir(ROOT)
DATA = os.path.join("research", "qpu_prediction", "data")
os.makedirs(DATA, exist_ok=True)
SEED = 20261211
SPLIT = {"train": 0.70, "val": 0.15, "test": 0.15}
HW_IDENTITY = ["backend", "generation", "processor", "calibration_date"]   # excluded as inputs (decision 6)


def circuit_table() -> tuple[pd.DataFrame, list[str]]:
    feats = pd.read_csv("circuit_features.csv")
    fcols = [c for c in feats.columns if c not in ("circuit", "family")]
    df = feats.rename(columns={"circuit": "circuit_id"})
    df["qbin"] = pd.cut(df.num_qubits, QBINS, labels=QLAB).astype(str)
    df["feature_group"] = df.groupby(fcols, sort=False).ngroup()
    df["split"] = group_split(df, fcols)
    front = ["circuit_id", "family", "num_qubits", "qbin", "feature_group", "split"]
    return df[front + fcols], fcols


def group_split(df: pd.DataFrame, fcols: list[str]) -> pd.Series:
    rng = np.random.default_rng(SEED)
    groups = df.drop_duplicates("feature_group")[["feature_group", "family", "qbin"]].copy()
    groups["qbin"] = pd.Categorical(groups.qbin, QLAB)        # same iteration order as the reviewed proposal
    groups["split"] = ""
    for _, g in groups.groupby(["family", "qbin"], sort=True, observed=True):
        idx = rng.permutation(g.index.values)
        n = len(idx)
        n_test, n_val = int(round(SPLIT["test"] * n)), int(round(SPLIT["val"] * n))
        groups.loc[idx[:n_test], "split"] = "test"
        groups.loc[idx[n_test:n_test + n_val], "split"] = "val"
        groups.loc[idx[n_test + n_val:], "split"] = "train"
    return df.feature_group.map(groups.set_index("feature_group").split)


def target_table() -> pd.DataFrame:
    e = logspace_table()
    b = best_level(e)
    nfin = e.assign(fin=np.isfinite(e.log10_ESP)).groupby(["circuit", "backend"]).fin.sum().rename("n_finite_levels").reset_index()
    kind = e[["circuit", "backend", "level", "zero_kind"]].rename(columns={"level": "best_level", "zero_kind": "best_level_zero_kind"})
    t = b.merge(nfin, on=["circuit", "backend"]).merge(kind, on=["circuit", "backend", "best_level"], how="left")
    t["y_log10_ESP"] = np.where(t.finite, t.log10_ESP, np.nan)
    t["target_status"] = np.where(t.finite, "finite", "no_finite_level")
    t.loc[~t.finite, "best_level_zero_kind"] = "calibration_zero"
    t = t.rename(columns={"circuit": "circuit_id"})
    t["backend"] = pd.Categorical(t.backend, BACKENDS)
    t = t.sort_values(["circuit_id", "backend"]).reset_index(drop=True)
    t["backend"] = t.backend.astype(str)
    return t[["circuit_id", "backend", "y_log10_ESP", "target_status", "n_finite_levels", "best_level", "best_level_zero_kind"]]


def hardware_table() -> pd.DataFrame:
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
        d1 = np.array([p.duration for q, p in T["sx"].items() if p is not None and p.duration is not None]) * 1e9
        ro = np.array([p.error for q, p in T["measure"].items() if p is not None and p.error is not None])
        rd = np.array([p.duration for q, p in T["measure"].items() if p is not None and p.duration is not None]) * 1e9
        faulty_q = {q[0] for n in ("x", "sx") for q, p in T[n].items() if p is not None and p.error is not None and p.error >= 1}
        faulty_e = sum(1 for q, p in T[two].items() if p is not None and p.error is not None and p.error >= 1)
        deg = pd.Series([q for pair in T[two] for q in pair]).value_counts()
        ok2, ok1, okr = e2[e2 < 1], e1[e1 < 1], ro[ro < 1]
        rows.append({
            "backend": d, "generation": GEN[d], "processor": processor_name(bk),
            "calibration_date": str(bk.properties().last_update_date)[:10],
            "hw_n_qubits": T.num_qubits, "hw_gate_cx": int(two == "cx"), "hw_gate_ecr": int(two == "ecr"), "hw_gate_cz": int(two == "cz"),
            "hw_n_edges": len(T[two]), "hw_degree_mean": deg.mean(), "hw_degree_max": int(deg.max()),
            "hw_err_2q_median": np.median(ok2), "hw_err_2q_mean": ok2.mean(), "hw_err_2q_p10": np.quantile(ok2, 0.1), "hw_err_2q_p90": np.quantile(ok2, 0.9),
            "hw_log10_err_2q_median": np.log10(np.median(ok2)),
            "hw_dur_2q_ns_median": np.median(d2), "hw_dur_1q_ns_median": np.median(d1),
            "hw_err_1q_median": np.median(ok1), "hw_err_1q_p90": np.quantile(ok1, 0.9),
            "hw_readout_err_median": np.median(okr), "hw_readout_err_p90": np.quantile(okr, 0.9), "hw_readout_ns_median": np.median(rd),
            "hw_T1_us_median": np.nanmedian(t1), "hw_T1_us_p10": np.nanquantile(t1, 0.1),
            "hw_T2_us_median": np.nanmedian(t2), "hw_T2_us_p10": np.nanquantile(t2, 0.1),
            "hw_min_T1T2_us_median": np.nanmedian(np.minimum(t1, t2)), "hw_T2_over_T1_median": np.nanmedian(t2 / t1),
            "hw_frac_faulty_qubits_1q": len(faulty_q) / T.num_qubits, "hw_frac_faulty_2q_edges": faulty_e / len(T[two]),
            "hw_dt_ns": T.dt * 1e9,
        })
    return pd.DataFrame(rows)


def approach_a(circ: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    w = t.pivot(index="circuit_id", columns="backend", values="y_log10_ESP")[BACKENDS]
    out = circ.copy()
    for tag, cands in (("", BACKENDS), ("_no_boston", [b for b in BACKENDS if b != "boston"])):
        v = w[cands]
        order = np.argsort(-np.nan_to_num(v.values, nan=-np.inf), axis=1)
        best = np.array(cands)[order[:, 0]]
        second = np.array(cands)[order[:, 1]]
        yb = v.values[np.arange(len(v)), order[:, 0]]
        ys = v.values[np.arange(len(v)), order[:, 1]]
        lab = pd.DataFrame({f"y_best_backend{tag}": best, f"meta_runner_up{tag}": second,
                            f"meta_best_log10_ESP{tag}": yb, f"meta_margin_decades{tag}": yb - ys}, index=v.index)
        out = out.merge(lab, left_on="circuit_id", right_index=True)
    return out


def approach_b(circ: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    w = t.pivot(index="circuit_id", columns="backend", values="y_log10_ESP")[BACKENDS].add_prefix("y_")
    s = t.pivot(index="circuit_id", columns="backend", values="target_status")[BACKENDS].add_prefix("status_")
    return circ.merge(w, left_on="circuit_id", right_index=True).merge(s, left_on="circuit_id", right_index=True)


def approach_c(circ: pd.DataFrame, t: pd.DataFrame, hw: pd.DataFrame) -> pd.DataFrame:
    hwm = hw.rename(columns={c: f"meta_{c}" for c in HW_IDENTITY if c != "backend"})
    c = t.merge(circ, on="circuit_id").merge(hwm, on="backend")
    front = ["circuit_id", "backend", "split", "family", "num_qubits", "qbin", "feature_group"]
    fcols = [x for x in circ.columns if x not in front]
    hwcols = [x for x in hwm.columns if x.startswith("hw_")]
    meta = [x for x in hwm.columns if x.startswith("meta_")]
    return c[front + fcols + hwcols + meta + ["y_log10_ESP", "target_status", "n_finite_levels", "best_level", "best_level_zero_kind"]]


def main() -> None:
    circ, fcols = circuit_table()
    t = target_table()
    hw = hardware_table()
    A, B, C = approach_a(circ, t), approach_b(circ, t), approach_c(circ, t, hw)
    circ.to_csv(os.path.join(DATA, "circuits.csv"), index=False)
    t.to_csv(os.path.join(DATA, "targets.csv"), index=False)
    hw.to_csv(os.path.join(DATA, "hardware.csv"), index=False)
    A.to_csv(os.path.join(DATA, "dataset_A.csv"), index=False)
    B.to_csv(os.path.join(DATA, "dataset_B.csv"), index=False)
    C.to_csv(os.path.join(DATA, "dataset_C.csv.gz"), index=False, compression="gzip")
    hwcols = [c for c in hw.columns if c.startswith("hw_")]
    feature_sets = {
        "circuit_features": fcols,
        "hardware_features": hwcols,
        "hardware_identity_metadata": [f"meta_{c}" for c in HW_IDENTITY if c != "backend"] + ["backend"],
        "A": {"inputs": fcols, "target": "y_best_backend", "target_no_boston": "y_best_backend_no_boston",
              "metadata": ["meta_runner_up", "meta_best_log10_ESP", "meta_margin_decades", "meta_runner_up_no_boston",
                           "meta_best_log10_ESP_no_boston", "meta_margin_decades_no_boston", "feature_group", "family", "qbin"]},
        "B": {"inputs": fcols, "targets": [f"y_{b}" for b in BACKENDS], "status": [f"status_{b}" for b in BACKENDS],
              "note": "status_* marks no_finite_level targets (NaN): mask them in the training loss; never use them at inference"},
        "C": {"inputs_primary_unseen_device": fcols + hwcols,
              "inputs_in_distribution": fcols + hwcols,
              "excluded_as_inputs": ["backend", "meta_generation", "meta_processor", "meta_calibration_date", "best_level",
                                     "n_finite_levels", "best_level_zero_kind", "target_status"],
              "target": "y_log10_ESP", "status": "target_status",
              "note": "backend is kept as a join / grouping key only; best_level is metadata, not an input"},
    }
    with open(os.path.join(DATA, "feature_sets.json"), "w") as f:
        json.dump(feature_sets, f, indent=2)
    eval_configs = {
        "split": {"by": "circuit_id", "group": "feature_group", "stratify": ["family", "qbin"], "fractions": SPLIT, "seed": SEED},
        "candidate_sets": {"full7": BACKENDS, "no_boston": [b for b in BACKENDS if b != "boston"]},
        "selection_rule": "argmax of the predicted log10 ESP over the candidate set; for A the predicted class, restricted to the candidate set by taking the highest-probability candidate",
        "inference_rule": "all candidates are scored; no ground-truth validity mask is used at inference; a pair with status no_finite_level counts as a wrong pick if chosen (its true ESP is 0)",
        "metrics": {
            "best_device_accuracy": "predicted best == true best (true best over finite targets of the candidate set)",
            "tolerant_accuracy": "true log10 ESP of the chosen device >= best - 0.05 decades",
            "top_k_accuracy": {"k": [2, 3]},
            "log_regret_decades": "log10 ESP(true best) - log10 ESP(chosen); +inf when the chosen pair is no_finite_level; report median, p90, max and the share of +inf",
            "abs_regret": "10**y(best) - 10**y(chosen), on circuits with best ESP >= 0.01",
            "majority_baseline": {"full7": "boston", "no_boston": "most frequent winner in the training split of the no_boston labels"},
            "minority_device": "recall of the true winner and regret on circuits whose true best is not the majority device",
            "regression": ["MAE per device", "Spearman per device", "per-circuit Spearman across candidates"],
            "slices": ["family", "qbin", "original gate-count bin"],
            "uncertainty": "bootstrap over feature groups"},
        "unseen_device_C": {
            "leave_one_device_out": {"folds": BACKENDS, "inputs": "inputs_primary_unseen_device", "test_circuits": "test split only; in-split variant reported alongside"},
            "leave_one_generation_out": {"folds": ["Falcon", "Eagle", "Heron"]},
            "excluded_inputs": ["backend", "meta_generation", "meta_processor", "meta_calibration_date"]},
    }
    with open(os.path.join(DATA, "eval_configs.json"), "w") as f:
        json.dump(eval_configs, f, indent=2)
    print(f"circuits {circ.shape}, targets {t.shape}, hardware {hw.shape}, A {A.shape}, B {B.shape}, C {C.shape}")


if __name__ == "__main__":
    main()
