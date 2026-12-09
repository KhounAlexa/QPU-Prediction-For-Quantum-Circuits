"""One row per circuit: the circuit's features plus, for each device, only the highest ESP over
optimization levels 0-3 and the level that gave it.

Input:  esp_all_levels.csv    (from compute_esp_all_levels.py, one row per circuit/backend/level)
        circuit_features.csv  (from extract_circuit_features.py, one row per circuit)
Output: best_esp_with_features.csv with columns
        circuit, family, <features...>,
        ESP_<backend>, level_<backend> for each backend in BACKENDS,
        best_backend, best_ESP, best_level

Usage:
    python best_esp_with_features.py
    python best_esp_with_features.py --esp esp_all_levels.csv --features circuit_features.csv -o out.csv
    python best_esp_with_features.py -b hanoi brisbane nighthawk   # include Nighthawk again
"""
from __future__ import annotations

import argparse

import pandas as pd

ESP_CSV = "esp_all_levels.csv"
FEATURES_CSV = "circuit_features.csv"
OUT_CSV = "best_esp_with_features.csv"
# Nighthawk is left out: IBM states its calibration values are placeholders, and it "wins" every circuit.
BACKENDS = ["hanoi", "brisbane", "sherbrooke", "strasbourg", "torino", "fez", "boston"]


def best_level_per_backend(esp: pd.DataFrame, backends: list[str] = BACKENDS) -> pd.DataFrame:
    """For each (circuit, backend) keep the row with the highest ESP; ties go to the lowest level.
    Returns one row per circuit with ESP_<backend> and level_<backend> columns."""
    esp = esp[esp.backend.isin(backends)]
    esp = esp.sort_values(["circuit", "backend", "ESP", "level"], ascending=[True, True, False, True])
    best = esp.drop_duplicates(["circuit", "backend"], keep="first")
    wide = best.pivot(index="circuit", columns="backend", values=["ESP", "level"])
    out = pd.DataFrame(index=wide.index)
    for b in backends:
        out[f"ESP_{b}"] = wide[("ESP", b)]
        out[f"level_{b}"] = wide[("level", b)].astype(int)
    esp_cols = [f"ESP_{b}" for b in backends]
    out["best_backend"] = out[esp_cols].idxmax(axis=1).str.removeprefix("ESP_")
    out["best_ESP"] = out[esp_cols].max(axis=1)
    out["best_level"] = [out.at[c, f"level_{b}"] for c, b in zip(out.index, out["best_backend"])]
    return out.reset_index()


def build(esp_csv: str = ESP_CSV, features_csv: str = FEATURES_CSV, out_csv: str = OUT_CSV,
          backends: list[str] = BACKENDS) -> pd.DataFrame:
    esp = pd.read_csv(esp_csv)
    feats = pd.read_csv(features_csv)
    best = best_level_per_backend(esp, backends)
    df = feats.merge(best, on="circuit", how="inner")
    missing = len(feats) - len(df)
    if missing:
        print(f"warning: {missing} circuits in {features_csv} have no ESP rows and were dropped")
    df.to_csv(out_csv, index=False)
    print(f"done: {len(df)} circuits, {len(feats.columns) - 2} features + best ESP per device -> {out_csv}")
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--esp", default=ESP_CSV)
    ap.add_argument("--features", default=FEATURES_CSV)
    ap.add_argument("-o", default=OUT_CSV)
    ap.add_argument("-b", nargs="+", default=BACKENDS, help="backends to keep (default: all in BACKENDS)")
    a = ap.parse_args()
    build(a.esp, a.features, a.o, a.b)
