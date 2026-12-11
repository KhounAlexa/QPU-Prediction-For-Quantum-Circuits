"""Rerun of the 14 large-run tasks that failed to compile on Strasbourg (qubit 72 has no usable
single-qubit gate; idle-decay objective 7) with the corrected filtered target
(filtered_target.filtered_target_v2: every entry touching such a qubit removed). Everything else
is run_large.process unchanged (same shots, simulator seed, ablation rule). The original large
results are not modified; the new rows go to results/large/strasbourg_q72_rerun/ with the same
columns plus `target_version`.

Usage (repository root):  .venv/bin/python research/esp_investigation/scripts/strasbourg_rerun.py [--workers 7]
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
import multiprocessing as mp  # noqa: E402

import pandas as pd  # noqa: E402

import _env  # noqa: E402,F401
import run_large  # noqa: E402
from calibration_data import get_backend  # noqa: E402
from filtered_target import faulty_entries, filtered_target, filtered_target_v2, unusable_qubits  # noqa: E402

OUT = os.path.join(_env.RESULTS, "large", "strasbourg_q72_rerun")
CLS = {folder: cls for cls, folder in run_large.BACKENDS}


def bundle_v2(cls: str) -> dict:
    b = get_backend(cls)
    T = b.target
    return {"backend": b, "T": T, "Tf": filtered_target_v2(T), "faulty": faulty_entries(T)}


def process_v2(task: dict) -> dict:
    run_large._BACK[task["cls"]] = bundle_v2(task["cls"])        # worker-local: version-2 target
    out = run_large.process(task)
    for k in ("index", "truth"):
        for r in out[k]:
            r["target_version"] = "v2"
    return out


def target_scan() -> pd.DataFrame:
    rows = []
    for cls, folder in run_large.BACKENDS:
        T = get_backend(cls).target
        bad = unusable_qubits(T)
        cnt = lambda X: sum(len([q for q in X[nm] if q is not None]) for nm in X.operation_names)  # noqa: E731
        rows.append({"backend": folder, "n_qubits": T.num_qubits, "unusable_qubits": "|".join(map(str, sorted(bad))),
                     "entries_v1": cnt(filtered_target(T)), "entries_v2": cnt(filtered_target_v2(T))})
    return pd.DataFrame(rows)


def main(workers: int) -> None:
    os.makedirs(OUT, exist_ok=True)
    scan = target_scan()
    scan.to_csv(os.path.join(OUT, "target_scan.csv"), index=False)
    print(scan.to_string(), flush=True)
    fails = pd.read_csv(os.path.join(_env.RESULTS, "large", "pilot_failures.csv"))
    fails = fails[fails.stage == "compile/mirror"]
    tasks = [{"n": int(r.n), "d": int(r.d), "instance": int(r.instance), "seed": int(r.seed), "cls": CLS[r.backend], "backend": r.backend}
             for r in fails.itertuples()]
    tasks.sort(key=lambda t: -(t["n"] * t["d"]))
    print(f"{len(tasks)} tasks, {workers} workers", flush=True)
    out = {"index": [], "truth": [], "failures": []}
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn")) as ex:
        futures = {ex.submit(process_v2, t): t for t in tasks}
        for fut in as_completed(futures):
            t = futures[fut]
            tag = f"[n{t['n']} d{t['d']} i{t['instance']} s{t['seed']} {t['backend']}]"
            try:
                r = fut.result()
            except Exception as exc:
                out["failures"].append({"track": "B", **{k: t[k] for k in ("n", "d", "instance", "seed", "backend")},
                                        "route": "R1", "stage": "worker", "error": f"{type(exc).__name__}: {exc}"[:300]})
                print(tag, "WORKER FAILED", exc, flush=True)
                continue
            for k in ("index", "truth", "failures"):
                out[k].extend(r[k])
            for line in r["log"]:
                print(tag, line, flush=True)
            run_large.write(out, OUT)
    run_large.write(out, OUT)
    print(f"finished in {(time.perf_counter() - t0) / 60:.1f} min; {len(out['index'])} compiled rows, "
          f"{len(out['truth'])} ground-truth rows, {len(out['failures'])} failure records", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=7)
    a = ap.parse_args()
    main(a.workers)
