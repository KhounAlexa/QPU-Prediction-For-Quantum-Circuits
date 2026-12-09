"""Read-only: recompute every ESP == 0 row of esp_all_levels.csv in log space, so that
calibration-driven zeros (a gate with error 1.0 is used) can be separated from float64 underflow.

For each zero row the compiled circuit is re-read with the parser and calibration tables of
compute_esp_all_levels.py (no scoring code is modified). Output columns:
  n_gates, n_faulty_gates, n_faulty_meas       gate instances with calibration error >= 1
  log10_EF_excl_faulty                         log10(EF) with the faulty gates left out
  log10_decay                                  log10 of the idle-decay factor
  log10_ESP_excl_faulty                        sum of the two
  duration_us
A row with n_faulty_gates + n_faulty_meas > 0 has ESP == 0 under the formula; the log-space value
is then a counterfactual ("what if the faulty gates had no error"), not a recovered ESP.
A row with no faulty gate has a finite true ESP that float64 cannot represent (underflow).

Usage (from the repository root):
    python research/esp_investigation/scripts/classify_zeros.py [out.csv]
Default output: research/esp_investigation/results/zero_rows_logspace.csv. Runs in a few minutes.
"""
import math
import os
import sys
import time
from multiprocessing import Pool

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import compute_esp_all_levels as m  # noqa: E402

CLS = {folder: cls for cls, folder in m.BACKENDS}
L10 = math.log10(math.e)


def one(args):
    circuit, backend, level = args
    tab = m.tables(CLS[backend])
    gates = m.read_gates(m.compiled_path(circuit, backend, level))
    log_ef, n_faulty, t_end, active = 0.0, 0, {}, {}
    for name, qargs in gates:
        err, dur = tab["gates"][(name, qargs)]
        if err >= 1.0:
            n_faulty += 1
        else:
            log_ef += math.log1p(-err)
        start = max(t_end.get(q, 0.0) for q in qargs)
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
    n_faulty_meas = 0
    for q in active:
        err, dur = tab["measure"][q]
        if err >= 1.0:
            n_faulty_meas += 1
        else:
            log_ef += math.log1p(-err)
        t_end[q] += dur
        active[q] += dur
    total = max(t_end.values())
    log_decay = -sum(max(total - a, 0.0) / tab["decay"][q] for q, a in active.items())
    return dict(circuit=circuit, backend=backend, level=level, n_gates=len(gates),
                n_faulty_gates=n_faulty, n_faulty_meas=n_faulty_meas,
                log10_EF_excl_faulty=log_ef * L10, log10_decay=log_decay * L10,
                log10_ESP_excl_faulty=(log_ef + log_decay) * L10, duration_us=total * 1e6)


if __name__ == "__main__":
    out_csv = sys.argv[1] if len(sys.argv) > 1 else "research/esp_investigation/results/zero_rows_logspace.csv"
    d = pd.read_csv("esp_all_levels.csv")
    z = d[d.ESP == 0][["circuit", "backend", "level"]]
    print("zero rows:", len(z), flush=True)
    t0 = time.time()
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as p:
        rows = p.map(one, list(z.itertuples(index=False, name=None)), chunksize=16)
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    print(f"done {len(rows)} rows in {time.time() - t0:.0f}s -> {out_csv}")
