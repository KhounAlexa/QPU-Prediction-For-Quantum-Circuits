"""Export the calibration snapshot of each IBM fake backend to a JSON profile under
qpu_profiles/superconducting/. The IonQ profiles under qpu_profiles/trapped_ion/ are written by
hand from published figures (see their `source` blocks); this script only (re)computes their
snapshot hash with --hash-only.

Usage:
    python -m direct_esp_selector.build_profiles                      # the seven IBM fake backends
    python -m direct_esp_selector.build_profiles -b FakeHanoiV2 FakeFez
    python -m direct_esp_selector.build_profiles --hash-only qpu_profiles/trapped_ion/*.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.metadata as meta
import json
import os

from calibration_data import get_backend, processor_name
from direct_esp_selector.profiles import PROFILES_DIR, snapshot_hash

IBM_FAKES = ["FakeHanoiV2", "FakeBrisbane", "FakeSherbrooke", "FakeStrasbourg", "FakeTorino", "FakeFez", "FakeBoston"]
NON_GATES = {"measure", "reset", "delay", "barrier", "if_else", "for_loop", "while_loop", "switch_case", "box"}


def ibm_profile(class_name: str) -> dict:
    b = get_backend(class_name)
    T, props = b.target, b.properties()
    qubits = {}
    for q in range(T.num_qubits):
        qp = T.qubit_properties[q] if T.qubit_properties else None
        m = T["measure"].get((q,))
        qubits[str(q)] = {
            "T1": qp.t1 if qp else None, "T2": qp.t2 if qp else None,
            "readout_error": m.error if m else None, "readout_duration": m.duration if m else None,
        }
    gates, skipped = [], []
    for g in sorted(T.operation_names):
        if g in NON_GATES or g.endswith("_2"):      # Boston reports a second measure/reset set
            if g.endswith("_2"):
                skipped.append(g)
            continue
        for qargs, p in T[g].items():
            if qargs is None:
                continue
            gates.append({"gate": g, "qubits": list(qargs),
                          "error": p.error if p else None, "duration": p.duration if p else None})
    native = sorted(g for g in T.operation_names if g not in NON_GATES and not g.endswith("_2"))
    edges = sorted({tuple(e) for e in b.coupling_map.get_edges()})
    data = {
        "device": b.name, "display_name": class_name, "vendor": "IBM", "technology": "superconducting",
        "processor": processor_name(b), "num_qubits": T.num_qubits,
        "native_gates": native, "non_gate_operations": ["measure", "reset", "delay"],
        "connectivity": {"type": "coupling_map", "directed": True, "edges": [list(e) for e in edges]},
        "dt": T.dt,
        "calibration_date": str(props.last_update_date),
        "source": {
            "name": f"qiskit-ibm-runtime {meta.version('qiskit-ibm-runtime')} fake_provider.{class_name}",
            "kind": "offline calibration snapshot shipped with the package (no hardware access)",
            "qiskit": meta.version("qiskit"), "exported": dt.date.today().isoformat(),
        },
        "units": {"T1": "s", "T2": "s", "duration": "s", "readout_duration": "s",
                  "error": "probability (gate error or readout assignment error)", "dt": "s"},
        "values_are": "individual",
        "notes": [
            "Per-qubit and per-gate-instance values exactly as the fake backend's Target reports them.",
            "A gate error of 1.0 is IBM's marker for a faulty (uncalibrated) gate, kept as-is.",
            "readout_error is the assignment error of a prepare-then-measure experiment, so it includes state-preparation error.",
        ] + ([f"Secondary operation sets {skipped} present in the snapshot were not exported."] if skipped else []),
        "qubits": qubits,
        "gates": gates,
    }
    data["snapshot_hash"] = snapshot_hash(data)
    return data


def write(data: dict, path: str) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-b", "--backends", nargs="+", default=IBM_FAKES)
    ap.add_argument("--hash-only", nargs="*", default=None, help="recompute snapshot_hash of these files")
    a = ap.parse_args()
    if a.hash_only is not None:
        for p in a.hash_only:
            with open(p) as f:
                d = json.load(f)
            d["snapshot_hash"] = snapshot_hash(d)
            write(d, p)
            print("hashed", p)
    else:
        os.makedirs(os.path.join(PROFILES_DIR, "superconducting"), exist_ok=True)
        for cls in a.backends:
            d = ibm_profile(cls)
            path = os.path.join(PROFILES_DIR, "superconducting", f"{d['device']}.json")
            write(d, path)
            n_f = sum(1 for g in d["gates"] if g["error"] is not None and g["error"] >= 1)
            print(f"{cls:<16} {d['num_qubits']:>4}q  {d['calibration_date'][:10]}  gates {len(d['gates']):>5}  "
                  f"faulty {n_f:>2}  -> {path}")
