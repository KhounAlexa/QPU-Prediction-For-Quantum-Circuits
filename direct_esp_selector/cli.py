"""Command line: python -m direct_esp_selector.cli <circuit.qasm> [...] [options]

    --levels 2 3            Qiskit optimisation levels per IBM device (default: 2 3)
    --ionq-levels 2         Qiskit optimisation levels per IonQ device (default: 2; each also with rewrite)
    --qpus fake_hanoi ...   restrict to these profiles (file stem or device name)
    --filter-faulty         compile against a target with faulty (error >= 1) entries removed
    --no-ionq-rewrite       skip the qiskit-ionq rewrite post-pass configurations
    --no-equiv              skip the small-circuit equivalence check
    --out DIR               write <circuit>_ranking.csv and <circuit>.json to DIR
    --tag TAG               suffix for the output file names
"""
from __future__ import annotations

import argparse
import json
import math

from direct_esp_selector.profiles import load_all_profiles
from direct_esp_selector.select import select_qpu


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Heuristic QPU selection by direct ESP calculation")
    ap.add_argument("circuits", nargs="+")
    ap.add_argument("--levels", nargs="+", type=int, default=[2, 3])
    ap.add_argument("--ionq-levels", nargs="+", type=int, default=[2])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--qpus", nargs="+", default=None)
    ap.add_argument("--filter-faulty", action="store_true")
    ap.add_argument("--no-ionq-rewrite", action="store_true")
    ap.add_argument("--no-equiv", action="store_true")
    ap.add_argument("--max-equiv-qubits", type=int, default=10)
    ap.add_argument("--out", default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    profiles = load_all_profiles(names=a.qpus)
    for path in a.circuits:
        res = select_qpu(path, profiles, levels=tuple(a.levels), seed=a.seed, filter_faulty=a.filter_faulty,
                         ionq_rewrite=not a.no_ionq_rewrite, check_equiv=not a.no_equiv,
                         max_equiv_qubits=a.max_equiv_qubits, out_dir=a.out, tag=a.tag, verbose=not a.quiet,
                         ionq_levels=tuple(a.ionq_levels))
        if a.quiet:
            best = res["ranking"][0] if res["ranking"] else None
            print(json.dumps({"circuit": res["circuit"], "recommended": res["recommended"],
                              "log10_ESP": None if best is None else best["log10_ESP"],
                              "selection_time_s": round(res["selection_time_s"], 3)}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
