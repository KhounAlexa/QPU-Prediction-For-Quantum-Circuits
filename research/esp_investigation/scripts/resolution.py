"""Practical resolution thresholds for the extended pilot, fixed before the run (2026-12-10).

The uniform-output probability p_u = 2^-n is a *reference*, not a lower bound: structured errors
can push the success probability below it. A quantity is "resolved" when the instrument can tell
it from its reference with a stated margin; "bounded" when an interval exists but includes the
reference or is wider than a factor of about two; "unresolved" when nothing usable exists.

| quantity | sampled rows (S shots, Wilson / bootstrap 95% intervals) | exact rows (no interval) |
|---|---|---|
| SP  | resolved iff c >= 10 and the Wilson interval excludes p_u; bounded iff 0 < c and not resolved; unresolved iff c = 0 | resolved iff |log10(SP / p_u)| >= 0.1 decades; else at_reference |
| POL | resolved iff POL_lo > 0; else unresolved (POL <= 0 has no log and no rank meaning) | resolved iff POL >= 0.01; else at_reference |
| ABC | resolved iff ABC_lo > 0.5; else unresolved | resolved iff ABC >= 0.51; else at_reference |

Pair resolvability (used for the "resolvable pairs" statistics): sampled rows need disjoint
intervals; exact rows need |delta log10| >= 0.02 decades for SP and POL and |delta ABC| >= 0.005.
The 0.1-decade exact margin for SP corresponds to the Wilson half-width at about 100 successes in
10,000 shots; 0.01 for POL is about twice the bootstrap half-width seen at 10,000 shots and n = 8.
"""
from __future__ import annotations

import math

SP_EXACT_MARGIN_DECADES = 0.1
POL_EXACT_MIN = 0.01
ABC_EXACT_MIN = 0.51
PAIR_MIN_DECADES = 0.02
PAIR_MIN_ABC = 0.005
RESOLVED_COUNT = 10


def truth_entry(r, quantity: str) -> dict:
    """value / lo / hi / status / side for one ground-truth row (pandas row or dict with the
    pilot_ground_truth.csv columns). side: 'above' or 'below' the reference when resolved."""
    n = int(r["n"])
    p_u = 2.0 ** (-n)
    exact = int(r["c"]) < 0
    if quantity == "SP":
        v, lo, hi = float(r["SP"]), float(r["SP_lo"]), float(r["SP_hi"])
        if exact:
            dev = math.log10(v / p_u) if v > 0 else -math.inf
            status = "resolved" if abs(dev) >= SP_EXACT_MARGIN_DECADES else "at_reference"
        else:
            c = int(r["c"])
            if c == 0:
                status = "unresolved"
            elif c >= RESOLVED_COUNT and (lo > p_u or hi < p_u):
                status = "resolved"
            else:
                status = "bounded"
        side = ("above" if v > p_u else "below") if status == "resolved" else ""
    elif quantity == "POL":
        v, lo, hi = float(r["POL"]), float(r["POL_lo"]), float(r["POL_hi"])
        if exact:
            status = "resolved" if v >= POL_EXACT_MIN else "at_reference"
        else:
            status = "resolved" if lo > 0 else "unresolved"
        side = "above" if status == "resolved" else ""
    elif quantity == "ABC":
        v, lo, hi = float(r["ABC"]), float(r["ABC_lo"]), float(r["ABC_hi"])
        if exact:
            status = "resolved" if v >= ABC_EXACT_MIN else "at_reference"
        else:
            status = "resolved" if lo > 0.5 else "unresolved"
        side = "above" if status == "resolved" else ""
    else:
        raise ValueError(quantity)
    return {"value": v, "lo": lo, "hi": hi, "status": status, "side": side, "exact": exact, "quantity": quantity}


def pair_resolvable(a: dict, b: dict) -> bool:
    """Both resolved on the same side and distinguishable."""
    if a["status"] != "resolved" or b["status"] != "resolved" or a["side"] != b["side"]:
        return False
    if a["exact"] and b["exact"]:
        if a["quantity"] == "ABC":
            return abs(a["value"] - b["value"]) >= PAIR_MIN_ABC
        if a["value"] <= 0 or b["value"] <= 0:
            return False
        return abs(math.log10(a["value"]) - math.log10(b["value"])) >= PAIR_MIN_DECADES
    return a["hi"] < b["lo"] or b["hi"] < a["lo"]


# ----------------------------------------------------------------------------- version 3 (large-circuit run)
def truth_entry_v3(r, quantity: str) -> dict:
    """truth_entry plus `point` (a usable point estimate exists: exact row or c > 0 for SP;
    resolved for POL/ABC) and `noise_dominated` (the value cannot be told from the fully depolarised
    reference: SP not resolved, POL/ABC interval reaching the reference)."""
    e = truth_entry(r, quantity)
    c = int(r["c"])
    e["c"] = c
    if quantity == "SP":
        e["point"] = e["exact"] or c > 0
        e["noise_dominated"] = e["status"] != "resolved"
    else:                                   # POL / ABC: a value whose interval reaches the
        e["point"] = e["status"] == "resolved"   # reference has no usable point (or log) value
        e["noise_dominated"] = e["status"] != "resolved"
    return e


def pair_resolvable_v3(a: dict, b: dict) -> bool:
    """Intervals disjoint, whatever the status or the side of the reference. A device whose
    interval is [0, 3/S] (no success observed) is resolvable against one whose lower end is
    above 3/S; two devices resolved on opposite sides of the reference are resolvable."""
    if a["exact"] and b["exact"]:
        if a["quantity"] == "ABC":
            return abs(a["value"] - b["value"]) >= PAIR_MIN_ABC
        if a["value"] <= 0 or b["value"] <= 0:
            return False
        return abs(math.log10(a["value"]) - math.log10(b["value"])) >= PAIR_MIN_DECADES
    return a["hi"] < b["lo"] or b["hi"] < a["lo"]
