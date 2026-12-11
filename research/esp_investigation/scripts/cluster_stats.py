"""Cluster-aware statistical tests (idle-decay objective 8).

In the large-circuit run every logical circuit (track, n, d, instance) was compiled with three
transpiler seeds; at d = 1 the three compilations are identical and at d = 3 they share most of
their structure, so the 30 compiled circuits of a cell are not 30 independent observations. The
large_analysis.py bias tests permuted device labels independently in every compiled circuit,
bootstrapped paired device differences over compiled circuits, and tested the cell effect on
per-compiled-circuit means. The functions here treat the logical circuit as the sampling unit:

  device_effect       permutation of the device labels with one permutation per logical circuit,
                      applied to all of its seeds (the test statistic is unchanged: sum over
                      devices of count x mean^2 of the circuit-centred bias)
  paired_differences  bootstrap over logical circuits (all seeds of a resampled circuit together)
  cell_effect         permutation of the cell labels over per-logical-circuit means

clustered=False reproduces the earlier (per-compiled-circuit) versions for comparison. The
selection / concordance bootstrap of large_analysis.py already resampled logical circuits
(bootstrap_inst) and is unchanged.

Run as a script: re-tests the large-run bias rows (results/large/large_bias_rows.csv, SP and
POL, stabilizer truth) both ways and writes results/large/large_bias_tests_clustered.csv and
large_bias_pairs_clustered.csv.
"""
from __future__ import annotations

import os
from itertools import combinations

import numpy as np
import pandas as pd

import _env  # noqa: F401

BACKENDS = ["hanoi", "brisbane", "sherbrooke", "strasbourg"]
ROW = ["track", "n", "d", "instance", "seed"]            # one compiled circuit
INST = ["track", "n", "d", "instance"]                   # one logical circuit (cluster)


def _ss(values: np.ndarray, labels: np.ndarray) -> float:
    s = pd.Series(values).groupby(labels).agg(["mean", "size"])
    return float((s["size"] * s["mean"] ** 2).sum())


def device_effect(df: pd.DataFrame, col: str, clustered: bool = True, n_perm: int = 2000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    d = df.reset_index(drop=True).copy()
    d["centred"] = d[col] - d.groupby(ROW)[col].transform("mean")
    labels = d.backend.values.copy()
    obs = _ss(d.centred.values, labels)
    if clustered:
        # one permutation of the device names per logical circuit, applied to each of its seeds
        clusters = [g for _, g in d.groupby(INST)]
        perm_groups = [[gg.index.values for _, gg in c.groupby("seed")] for c in clusters]
    else:
        perm_groups = [[g.index.values] for _, g in d.groupby(ROW)]
    count = 0
    for _ in range(n_perm):
        perm = labels.copy()
        for rows_of_cluster in perm_groups:
            names = sorted(set(labels[rows_of_cluster[0]]))
            mapping = dict(zip(names, rng.permutation(names)))
            for idx in rows_of_cluster:
                perm[idx] = [mapping.get(x, x) for x in labels[idx]]
        if _ss(d.centred.values, perm) >= obs:
            count += 1
    spread = d.groupby("backend").centred.mean()
    return {"device_ss": obs, "device_effect_p": (count + 1) / (n_perm + 1), "n_perm": n_perm,
            "device_range": float(spread.max() - spread.min()), "n_rows": len(d),
            "n_compiled": d[ROW].drop_duplicates().shape[0], "n_logical": d[INST].drop_duplicates().shape[0],
            "clustered": clustered}


def cell_effect(df: pd.DataFrame, col: str, clustered: bool = True, n_perm: int = 2000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    unit = INST if clustered else ROW
    inst = df.groupby(unit)[col].mean().reset_index()
    inst["cell"] = inst.n.astype(str) + "/" + inst.d.astype(str)

    def stat(values, labels):
        s = pd.Series(values).groupby(labels).agg(["mean", "size"])
        return float((s["size"] * (s["mean"] - values.mean()) ** 2).sum())
    obs = stat(inst[col].values, inst.cell.values)
    count = sum(stat(inst[col].values, rng.permutation(inst.cell.values)) >= obs for _ in range(n_perm))
    return {"cell_ss": obs, "cell_effect_p": (count + 1) / (n_perm + 1), "n_units": len(inst), "clustered": clustered}


def paired_differences(df: pd.DataFrame, col: str, clustered: bool = True, n_resample: int = 1000, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    w = df.pivot_table(index=ROW, columns="backend", values=col).reset_index()
    rows = []
    for a, b in combinations([x for x in BACKENDS if x in w.columns], 2):
        diff = w[[*INST, "seed", a, b]].dropna()
        if diff.empty:
            continue
        diff = diff.assign(delta=diff[a] - diff[b])
        if clustered:
            groups = [g.delta.values for _, g in diff.groupby(INST)]
        else:
            groups = [np.array([v]) for v in diff.delta.values]
        boots = []
        for _ in range(n_resample):
            pick = rng.integers(0, len(groups), len(groups))
            boots.append(np.concatenate([groups[i] for i in pick]).mean())
        lo, hi = np.percentile(boots, 2.5), np.percentile(boots, 97.5)
        rows.append({"pair": f"{a} - {b}", "n_compiled": len(diff), "n_logical": diff[INST].drop_duplicates().shape[0],
                     "mean_diff": diff.delta.mean(), "lo": lo, "hi": hi, "frac_positive": float((diff.delta > 0).mean()),
                     "excludes_0": bool(lo > 0 or hi < 0), "clustered": clustered})
    return pd.DataFrame(rows)


def retest_large() -> None:
    d = os.path.join(_env.RESULTS, "large")
    allb = pd.read_csv(os.path.join(d, "large_bias_rows.csv"))
    tests, pairs = [], []
    for (q, src), g in allb.groupby(["quantity", "source"]):
        cells = list(g.groupby(["n", "d"])) + [((nn, "all"), g[g.n == nn]) for nn in sorted(g.n.unique())] + [(("all", "all"), g)]
        for (n, dd), h in cells:
            if h[ROW].drop_duplicates().shape[0] < 3 or h.backend.nunique() < 2:
                continue
            row = {"quantity": q, "source": src, "n": n, "d": dd, "rows": len(h),
                   "n_compiled": h[ROW].drop_duplicates().shape[0], "n_logical": h[INST].drop_duplicates().shape[0],
                   "bias_mean": h.bias.mean()}
            for cl in (False, True):
                r = device_effect(h, "bias", clustered=cl)
                tag = "clustered" if cl else "naive"
                row[f"device_effect_p_{tag}"] = r["device_effect_p"]
                row["device_range"] = r["device_range"]
                if dd == "all" and n == "all":
                    row[f"cell_effect_p_{tag}"] = cell_effect(h, "bias", clustered=cl)["cell_effect_p"]
            tests.append(row)
            if dd == "all":
                for cl in (False, True):
                    p = paired_differences(h, "bias", clustered=cl)
                    p.insert(0, "n", n); p.insert(0, "source", src); p.insert(0, "quantity", q)
                    pairs.append(p)
            print(row, flush=True)
    pd.DataFrame(tests).to_csv(os.path.join(d, "large_bias_tests_clustered.csv"), index=False)
    pd.concat(pairs, ignore_index=True).to_csv(os.path.join(d, "large_bias_pairs_clustered.csv"), index=False)
    print("wrote large_bias_tests_clustered.csv, large_bias_pairs_clustered.csv")


if __name__ == "__main__":
    retest_large()
