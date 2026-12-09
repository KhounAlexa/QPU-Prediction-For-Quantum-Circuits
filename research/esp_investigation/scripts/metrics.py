"""Evaluation metrics of design section 7 on per-(instance) device tables.

A "truth" entry per device is a dict with value, lo, hi, status in {resolved, bounded, unresolved}.
The estimate per device is a float (log10_ESP). Devices are compared pairwise:
  C concordant, D discordant, U unresolved (either device unresolved, or - in the resolvable
  variant - truth intervals overlap), T ties (equal truth values or equal estimates).
  concordance = C / (C + D); Kendall tau-a = (C - D) / n_pairs; unresolved fraction = U / n_pairs.
Selection: chosen = argmax estimate; best = argmax truth over resolved devices (needs >= 2).
Regret: absolute (point values), log (both resolved), relative, censored lower bound when the
chosen device is not resolved (uses its upper bound), never pooled with exact values.
"""
from __future__ import annotations

import math
from itertools import combinations

import numpy as np


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def pair_stats(est: dict, truth: dict, resolvable_only: bool = False) -> dict:
    devs = [d for d in est if d in truth]
    C = D = U = T = 0
    for a, b in combinations(devs, 2):
        ta, tb = truth[a], truth[b]
        if ta["status"] == "unresolved" or tb["status"] == "unresolved":
            U += 1
            continue
        if resolvable_only and not (ta["hi"] < tb["lo"] or tb["hi"] < ta["lo"]):
            U += 1
            continue
        st, se = _sign(ta["value"] - tb["value"]), _sign(est[a] - est[b])
        if st == 0 or se == 0:
            T += 1
        elif st == se:
            C += 1
        else:
            D += 1
    n_pairs = len(devs) * (len(devs) - 1) // 2
    return {"C": C, "D": D, "U": U, "T": T, "n_pairs": n_pairs,
            "concordance": C / (C + D) if C + D else float("nan"),
            "kendall_tau_a": (C - D) / n_pairs if n_pairs else float("nan"),
            "unresolved_frac": U / n_pairs if n_pairs else float("nan")}


def spearman_all_resolved(est: dict, truth: dict) -> float:
    devs = [d for d in est if d in truth and truth[d]["status"] == "resolved"]
    if len(devs) != len(truth) or len(devs) < 3:
        return float("nan")
    x = np.array([est[d] for d in devs])
    y = np.array([truth[d]["value"] for d in devs])
    rx = x.argsort().argsort().astype(float)
    ry = y.argsort().argsort().astype(float)
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def selection(est: dict, truth: dict) -> dict:
    """Best-device accuracy and regret for one instance."""
    chosen = max(est, key=est.get)
    resolved = [d for d in truth if truth[d]["status"] == "resolved"]
    out = {"chosen": chosen, "chosen_status": truth[chosen]["status"], "n_resolved": len(resolved),
           "evaluable": len(resolved) >= 2}
    if len(resolved) < 2:
        return {**out, "best": None, "correct": float("nan"), "tolerant_correct": float("nan"),
                "abs_regret": float("nan"), "log_regret": float("nan"), "rel_regret": float("nan"),
                "censored_log_regret_lb": float("nan"), "censored": False}
    best = max(resolved, key=lambda d: truth[d]["value"])
    tb, tc = truth[best], truth[chosen]
    out.update({"best": best, "correct": float(chosen == best),
                "tolerant_correct": float(chosen in resolved and tc["hi"] >= tb["lo"]),
                "abs_regret": tb["value"] - tc["value"]})
    if chosen in resolved:
        out.update({"log_regret": math.log10(tb["value"]) - math.log10(tc["value"]) if tc["value"] > 0 and tb["value"] > 0 else float("nan"),
                    "rel_regret": 1.0 - tc["value"] / tb["value"] if tb["value"] > 0 else float("nan"),
                    "censored_log_regret_lb": float("nan"), "censored": False})
    else:
        lb = math.log10(tb["value"]) - math.log10(tc["hi"]) if tc["hi"] > 0 and tb["value"] > 0 else float("nan")
        out.update({"log_regret": float("nan"), "rel_regret": float("nan"),
                    "censored_log_regret_lb": lb, "censored": True})
    return out


def summarise(rows: list[dict]) -> dict:
    """Pool per-instance pair/selection statistics (list of dicts from pair_stats + selection)."""
    C = sum(r["C"] for r in rows); D = sum(r["D"] for r in rows); U = sum(r["U"] for r in rows)
    T = sum(r["T"] for r in rows); P = sum(r["n_pairs"] for r in rows)
    ev = [r for r in rows if r["evaluable"]]
    logs = np.array([r["log_regret"] for r in ev if not math.isnan(r["log_regret"])])
    absr = np.array([r["abs_regret"] for r in ev])
    cens = np.array([r["censored_log_regret_lb"] for r in ev if r["censored"] and not math.isnan(r["censored_log_regret_lb"])])
    sp = np.array([r["spearman"] for r in rows if not math.isnan(r.get("spearman", float("nan")))])
    q = lambda a, p: float(np.percentile(a, p)) if len(a) else float("nan")  # noqa: E731
    return {"n_instances": len(rows), "C": C, "D": D, "U": U, "ties": T,
            "concordance": C / (C + D) if C + D else float("nan"),
            "kendall_tau_a": (C - D) / P if P else float("nan"),
            "unresolved_frac": U / P if P else float("nan"),
            "spearman_mean": float(sp.mean()) if len(sp) else float("nan"), "n_spearman": len(sp),
            "n_evaluable": len(ev),
            "accuracy": float(np.mean([r["correct"] for r in ev])) if ev else float("nan"),
            "tolerant_accuracy": float(np.mean([r["tolerant_correct"] for r in ev])) if ev else float("nan"),
            "abs_regret_mean": float(absr.mean()) if len(absr) else float("nan"),
            "abs_regret_median": q(absr, 50), "abs_regret_p90": q(absr, 90),
            "log_regret_n": len(logs), "log_regret_mean": float(logs.mean()) if len(logs) else float("nan"),
            "log_regret_median": q(logs, 50), "log_regret_p90": q(logs, 90),
            "censored_n": len(cens), "censored_lb_min": float(cens.min()) if len(cens) else float("nan"),
            "censored_frac": len(cens) / len(ev) if ev else float("nan")}


def bootstrap_summary(rows: list[dict], n_resample: int = 1000, seed: int = 0, keys=("concordance", "accuracy")) -> dict:
    """Percentile intervals of pooled statistics under resampling of the instances."""
    rng = np.random.default_rng(seed)
    if not rows:
        return {f"{k}_{b}": float("nan") for k in keys for b in ("lo", "hi")}
    vals = {k: [] for k in keys}
    for _ in range(n_resample):
        pick = [rows[i] for i in rng.integers(0, len(rows), len(rows))]
        s = summarise(pick)
        for k in keys:
            vals[k].append(s[k])
    out = {}
    for k in keys:
        a = np.array([v for v in vals[k] if not math.isnan(v)])
        out[f"{k}_lo"] = float(np.percentile(a, 2.5)) if len(a) else float("nan")
        out[f"{k}_hi"] = float(np.percentile(a, 97.5)) if len(a) else float("nan")
    return out


def scale_fit(x: np.ndarray, y: np.ndarray) -> dict:
    """y = slope * x + intercept (x = log10 truth, y = log10 ESP), plus MAE in decades."""
    if len(x) < 3 or np.std(x) == 0:
        return {"n_points": len(x), "slope": float("nan"), "intercept": float("nan"), "mae_decades": float(np.mean(np.abs(y - x))) if len(x) else float("nan"),
                "pearson": float("nan")}
    slope, intercept = np.polyfit(x, y, 1)
    return {"n_points": len(x), "slope": float(slope), "intercept": float(intercept),
            "mae_decades": float(np.mean(np.abs(y - x))), "pearson": float(np.corrcoef(x, y)[0, 1])}
