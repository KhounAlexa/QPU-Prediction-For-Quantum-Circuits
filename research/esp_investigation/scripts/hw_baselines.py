"""Training-free baselines for device ranking (large-circuit objective 4).

Hardware-only rankings (one fixed order per device, no circuit information), from the same
calibration tables ESP reads (log_esp.calib):
    hw_2q        - median two-qubit gate error (lower is better)
    hw_readout   - median readout error (lower is better)
    hw_decay     - median min(T1, T2) (longer is better)
    hw_composite - log10(1 - median 2q error) + log10(1 - median 1q error)
                   + log10(1 - median readout error): one "typical operation" of each kind
Compiled-circuit rankings (per circuit, per device, from the compiled mirror):
    neg_2q       - minus the compiled two-qubit gate count of the mirror
    neg_gates    - minus the compiled gate count of the mirror
    neg_duration - minus the scheduled duration
Every baseline is a score where larger is better, so it plugs into the same metrics as ESP.
"""
from __future__ import annotations

import math

import numpy as np

import _env  # noqa: F401
from log_esp import calib

BACKENDS = [("FakeHanoiV2", "hanoi"), ("FakeBrisbane", "brisbane"),
            ("FakeSherbrooke", "sherbrooke"), ("FakeStrasbourg", "strasbourg")]


def hardware_summary() -> dict[str, dict]:
    out = {}
    for cls, folder in BACKENDS:
        t = calib(cls)
        e2 = [e for (nm, q), (e, d) in t["gates"].items() if len(q) == 2 and e < 1]
        e1 = [e for (nm, q), (e, d) in t["gates"].items() if len(q) == 1 and nm in ("sx", "x") and e < 1]
        ro = [e for q, (e, d) in t["measure"].items() if e < 1]
        dec = [v for v in t["decay"].values() if v and np.isfinite(v)]
        m2, m1, mro = float(np.median(e2)), float(np.median(e1)), float(np.median(ro))
        out[folder] = {"n_qubits": len(t["measure"]), "median_2q_error": m2, "median_1q_error": m1,
                       "median_readout_error": mro, "median_decay_us": float(np.median(dec)) * 1e6,
                       "hw_2q": -m2, "hw_readout": -mro, "hw_decay": float(np.median(dec)),
                       "hw_composite": math.log10(1 - m2) + math.log10(1 - m1) + math.log10(1 - mro)}
    return out


HW_KEYS = ("hw_composite", "hw_2q", "hw_readout", "hw_decay")
CIRCUIT_KEYS = ("neg_2q", "neg_gates", "neg_duration")
