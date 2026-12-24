"""Compatibility filtering, IonQ native compilation with equivalence, ranking and output files."""
import csv
import json
import os

import numpy as np
from qiskit import QuantumCircuit, qasm2, qasm3
from qiskit.circuit import Gate
from qiskit.quantum_info import Operator

from direct_esp_selector.circuit_io import check_compatibility, check_equivalence, circuit_features, load_circuit
from direct_esp_selector.compile import compile_all
from direct_esp_selector.make_sample_circuits import ghz, layered, qft
from direct_esp_selector.profiles import build_target, load_all_profiles
from direct_esp_selector.select import select_qpu

PROFS = {p.name: p for p in load_all_profiles()}


def test_qasm2_and_qasm3_loading_and_features(tmp_path):
    qc = ghz(4)
    p2, p3 = tmp_path / "a.qasm", tmp_path / "b.qasm"
    qasm2.dump(qc, str(p2))
    with open(p3, "w") as f:
        qasm3.dump(qc, f)
    for p in (p2, p3):
        f = circuit_features(load_circuit(str(p)))
        assert (f["width"], f["depth"], f["gate_count"], f["n_2q"]) == (4, 4, 4, 3)


def test_incompatible_devices_are_listed_with_reasons():
    wide = ghz(30)                                   # > 25 (Aria) and > 27 (Hanoi)
    feats = circuit_features(wide)
    assert "circuit uses 30 qubits, device has 25" in check_compatibility(wide, feats, PROFS["ionq_aria_1"])[0]
    assert check_compatibility(wide, feats, PROFS["fake_brisbane"]) == []
    opaque = QuantumCircuit(2)
    opaque.append(Gate("mystery", 2, []), [0, 1])
    r = check_compatibility(opaque, circuit_features(opaque), PROFS["fake_hanoi"])
    assert r and "mystery (opaque gate" in r[0]
    mid = QuantumCircuit(2, 1)
    mid.h(0)
    mid.measure(0, 0)
    mid.cx(0, 1)
    assert any("mid-circuit" in s for s in check_compatibility(mid, circuit_features(mid), PROFS["ionq_forte_1"]))
    assert check_compatibility(mid, circuit_features(mid), PROFS["fake_hanoi"]) == []


def test_ionq_native_compilation_is_equivalent_and_native_only():
    for name in ("ionq_aria_1", "ionq_forte_1"):
        prof = PROFS[name]
        T = build_target(prof)
        for qc in (ghz(4), layered(5, 4, seed=11), qft(4)):
            for c in compile_all(qc, prof, T, levels=(2, 3), seed=42):
                assert c.circuit is not None, c.error
                assert {i.operation.name for i in c.circuit.data} <= set(prof.native_gates) | {"measure", "barrier"}
                assert c.equivalence == "ok", (name, c.config, c.equivalence)
                assert c.circuit.count_ops().get("ms", 0) + c.circuit.count_ops().get("zz", 0) >= 1


def test_ibm_routed_compilation_passes_equivalence_check():
    prof = PROFS["fake_hanoi"]
    T = build_target(prof, filter_faulty=True)
    for c in compile_all(qft(5), prof, T, levels=(2, 3), seed=42):
        assert c.equivalence == "ok", c.equivalence
    # the check must fail on a wrong circuit (otherwise it proves nothing)
    qc = ghz(3)
    wrong = qc.copy()
    wrong.x(0)
    assert check_equivalence(qc, wrong) == "MISMATCH"


def test_end_to_end_selection_writes_files(tmp_path):
    qc = layered(5, 3, seed=5)
    path = tmp_path / "c.qasm"
    with open(path, "w") as f:
        qasm3.dump(qc, f)
    res = select_qpu(str(path), out_dir=str(tmp_path), verbose=False)
    ranks = [r["rank"] for r in res["ranking"]]
    assert ranks == list(range(1, len(ranks) + 1))
    vals = [r["log10_ESP"] for r in res["ranking"]]
    assert vals == sorted(vals, reverse=True)
    assert res["recommended"] == res["ranking"][0]["qpu"]
    assert {r["technology"] for r in res["ranking"]} == {"superconducting", "trapped_ion"}
    assert all(r["equivalence"] == "ok" for r in res["all_configs"] if r["status"] != "unscorable")
    with open(tmp_path / "c_ranking.csv") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["rank"] == "1" and rows[0]["qpu"] == res["recommended"]
    with open(tmp_path / "c.json") as f:
        js = json.load(f)
    assert js["settings"]["snapshot_hashes"]["fake_hanoi"] == PROFS["fake_hanoi"].data["snapshot_hash"]


def test_best_of_o2_o3_is_within_best_of_o0_to_o3():
    qc = layered(6, 5, seed=9)
    path = "/tmp/claude-1000/s/763896057850/scratchpad/_lvl.qasm"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        qasm3.dump(qc, f)
    profs = [PROFS["fake_hanoi"], PROFS["fake_fez"]]
    a = select_qpu(path, profs, levels=(2, 3), check_equiv=False, verbose=False)
    b = select_qpu(path, profs, levels=(0, 1, 2, 3), check_equiv=False, verbose=False)
    for ra in a["ranking"]:
        rb = next(r for r in b["ranking"] if r["qpu"] == ra["qpu"])
        assert rb["log10_ESP"] >= ra["log10_ESP"] - 1e-12
        assert rb["n_configs_tested"] == 4 and ra["n_configs_tested"] == 2
