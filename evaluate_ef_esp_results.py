"""Evaluate EF vs ESP against simulated Hellinger fidelity (HF).

Usage:
    python evaluate_ef_esp_results.py [ef_esp_simulation_results.csv]

Reports, for each metric M in {EF, ESP}:
  - MAE(M, HF)                      how far the metric is from the simulated fidelity in value
  - Spearman rho(M, HF)             how well the metric ranks circuits by simulated quality
  - best-device selection accuracy  for each (circuit, level): does argmax_backend M pick the
                                    backend with the highest HF?  (ties in HF count as correct)
broken down by circuit size, tier and optimization level.
"""
import sys

import numpy as np
import pandas as pd

SIZE_BINS = [(2, 4, "small 2-4q"), (5, 8, "medium 5-8q"), (9, 12, "large 9-12q")]
METRICS = ["EF", "ESP"]


def size_group(n):
    for lo, hi, name in SIZE_BINS:
        if lo <= n <= hi:
            return name
    return "other"


def mae(df, m):
    return float((df[m] - df.hellinger_fidelity).abs().mean())


def spearman(df, m):
    if len(df) < 3 or df[m].nunique() < 2 or df.hellinger_fidelity.nunique() < 2:
        return np.nan
    return float(df[[m, "hellinger_fidelity"]].corr(method="spearman").iloc[0, 1])


def selection_accuracy(df, m):
    """Fraction of (circuit, level) groups where the backend with max metric has max HF."""
    hits, n = 0, 0
    for _, g in df.groupby(["circuit", "level"]):
        if g.backend.nunique() < 2:
            continue
        best_hf = g.hellinger_fidelity.max()
        picked = g.loc[g[m].idxmax()]
        hits += int(np.isclose(picked.hellinger_fidelity, best_hf, atol=1e-9))
        n += 1
    return hits / n if n else np.nan, n


def table(df, by=None):
    groups = [("all", df)] if by is None else list(df.groupby(by, sort=True))
    rows = []
    for key, g in groups:
        row = {"group": key if by is None else (key if isinstance(key, str) else key), "n_rows": len(g)}
        for m in METRICS:
            acc, npairs = selection_accuracy(g, m)
            row[f"MAE_{m}"] = mae(g, m)
            row[f"rho_{m}"] = spearman(g, m)
            row[f"sel_acc_{m}"] = acc
        row["n_pairs"] = npairs
        rows.append(row)
    return pd.DataFrame(rows).set_index("group")


def main(path="ef_esp_simulation_results.csv"):
    df = pd.read_csv(path)
    df["size"] = df.n_qubits.map(size_group)
    pd.set_option("display.width", 200, "display.float_format", lambda x: f"{x:.4f}")

    print(f"rows: {len(df)}   circuits: {df.circuit.nunique()}   backends: {sorted(df.backend.unique())}   "
          f"levels: {sorted(df.level.unique())}")
    print(f"\nvalue ranges:\n{df[['EF', 'ESP', 'hellinger_fidelity']].describe().loc[['min', '25%', '50%', '75%', 'max']]}")

    print("\n=== OVERALL ===");                      print(table(df).to_string())
    print("\n=== BY CIRCUIT SIZE ===");              print(table(df, "size").loc[[b[2] for b in SIZE_BINS if b[2] in df["size"].values]].to_string())
    print("\n=== BY TIER (original depth) ===");     print(table(df, "tier").loc[[t for t in ("shallow", "medium", "deep") if t in df.tier.values]].to_string())
    print("\n=== BY OPTIMIZATION LEVEL ===");        print(table(df, "level").to_string())
    print("\n=== BY BACKEND (MAE / rho only; selection needs >1 backend) ===")
    print(table(df, "backend")[[f"MAE_{m}" for m in METRICS] + [f"rho_{m}" for m in METRICS] + ["n_rows"]].to_string())

    # which backend does HF actually favour, vs. what each metric picks
    print("\n=== best backend per (circuit, level): simulated vs picked ===")
    pick = {}
    for key, g in df.groupby(["circuit", "level"]):
        pick.setdefault("HF", []).append(g.loc[g.hellinger_fidelity.idxmax()].backend)
        for m in METRICS:
            pick.setdefault(m, []).append(g.loc[g[m].idxmax()].backend)
    print(pd.DataFrame({k: pd.Series(v).value_counts() for k, v in pick.items()}).fillna(0).astype(int).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
