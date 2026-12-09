"""Build features_best_esp.csv: one row per circuit with the circuit name, the 50 features and a
best device, its level, and best_ESP (the highest ESP over all devices and optimization levels).

Input:  best_esp_with_features.csv (from best_esp_with_features.py)
Output: features_best_esp.csv with columns: circuit, <50 features>, best_backend, best_level, best_ESP

Usage:
    python features_best_esp.py
    python features_best_esp.py -i best_esp_with_features.csv -o features_best_esp.csv
"""
import argparse

import pandas as pd

IN_CSV = "best_esp_with_features.csv"
OUT_CSV = "features_best_esp.csv"


def feature_columns(df: pd.DataFrame) -> list[str]:
    """All columns that are features: not the id/family and not the ESP/level/best columns."""
    return [c for c in df.columns
            if c not in ("circuit", "family") and not c.startswith(("ESP_", "level_", "best_"))]


def build(in_csv: str = IN_CSV, out_csv: str = OUT_CSV) -> pd.DataFrame:
    df = pd.read_csv(in_csv)
    feats = feature_columns(df)
    out = df[["circuit", *feats, "best_backend", "best_level", "best_ESP"]]
    out.to_csv(out_csv, index=False)
    print(f"done: {len(out)} circuits, {len(feats)} features + best_backend, best_level, best_ESP -> {out_csv}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", default=IN_CSV)
    ap.add_argument("-o", default=OUT_CSV)
    a = ap.parse_args()
    build(a.i, a.o)
