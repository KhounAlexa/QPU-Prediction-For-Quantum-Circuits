"""The IBM profiles reproduce the fake-backend snapshots exactly, and the Targets built from them
carry the same calibration (so compilation and scoring see one snapshot)."""
import json
import math

import pytest

from calibration_data import get_backend
from direct_esp_selector.profiles import build_target, load_all_profiles, load_profile, snapshot_hash, unusable_qubits

IBM = {"fake_hanoi": "FakeHanoiV2", "fake_brisbane": "FakeBrisbane", "fake_sherbrooke": "FakeSherbrooke",
       "fake_strasbourg": "FakeStrasbourg", "fake_torino": "FakeTorino", "fake_fez": "FakeFez", "fake_boston": "FakeBoston"}


def _same(a, b):
    if a is None or b is None:
        return a is b
    return math.isclose(a, b, rel_tol=0, abs_tol=0)


@pytest.mark.parametrize("name", sorted(IBM))
def test_ibm_profile_matches_fake_backend(name):
    prof = load_profile(f"qpu_profiles/superconducting/{name}.json")
    T = get_backend(IBM[name]).target
    assert prof.num_qubits == T.num_qubits and prof.missing == []
    for q in range(T.num_qubits):
        qp, m = T.qubit_properties[q], T["measure"][(q,)]
        assert _same(prof.t1[q], qp.t1) and _same(prof.t2[q], qp.t2)
        assert _same(prof.measure[q][0], m.error) and _same(prof.measure[q][1], m.duration)
    n = 0
    for g in prof.native_gates:
        for qargs, p in T[g].items():
            n += 1
            assert _same(prof.gates[(g, qargs)][0], p.error) and _same(prof.gates[(g, qargs)][1], p.duration)
    assert n == len(prof.gates)
    assert set(prof.two_qubit_edges()) == {tuple(e) for e in get_backend(IBM[name]).coupling_map.get_edges()}


def test_target_built_from_profile_carries_the_snapshot():
    prof = load_profile("qpu_profiles/superconducting/fake_hanoi.json")
    T = build_target(prof)
    for (g, qargs), (err, dur) in prof.gates.items():
        assert T[g][qargs].error == err and T[g][qargs].duration == dur
    assert len(T.qubit_properties) == prof.num_qubits and T.qubit_properties[3].t1 == prof.t1[3]
    Tf = build_target(prof, filter_faulty=True)
    for g, qargs in prof.faulty_entries():
        assert qargs in T[g] and qargs not in Tf[g]


def test_hash_refuses_edited_profile(tmp_path):
    with open("qpu_profiles/superconducting/fake_hanoi.json") as f:
        d = json.load(f)
    assert d["snapshot_hash"] == snapshot_hash(d)
    d["qubits"]["0"]["T1"] = 1.0
    p = tmp_path / "edited.json"
    p.write_text(json.dumps(d))
    with pytest.raises(ValueError, match="snapshot_hash"):
        load_profile(str(p))


def test_ionq_profiles_are_averages_with_sources():
    profs = {p.name: p for p in load_all_profiles() if p.technology == "trapped_ion"}
    assert set(profs) == {"ionq_aria_1", "ionq_forte_1"}
    for p in profs.values():
        assert p.values_are == "average" and p.data["unavailable"] and p.data["assumptions"]
        for block in ("gate_1q", "gate_2q", "spam"):
            assert "error_source" in p.data["averages"][block]
        assert p.measure[0][1] is None and "readout" in p.missing[0]
        assert p.decay_time(0) == 1.0
    assert "ms" in profs["ionq_aria_1"].native_gates and "zz" in profs["ionq_forte_1"].native_gates
    assert len(profs["ionq_aria_1"].two_qubit_edges()) == 25 * 24


def test_filtered_target_isolates_unusable_qubits_and_compiles():
    from qiskit import transpile
    from direct_esp_selector.esp import log_esp
    from direct_esp_selector.make_sample_circuits import qaoa_ring
    prof = load_profile("qpu_profiles/superconducting/fake_strasbourg.json")
    bad = unusable_qubits(prof)
    assert bad, "Strasbourg snapshot is expected to have a qubit with every x/sx/id at error 1.0"
    Tf = build_target(prof, filter_faulty=True)
    for q in bad:
        assert all(q not in qargs for g in Tf.operation_names for qargs in Tf[g] if qargs)
    tqc = transpile(qaoa_ring(16, 2, seed=16_2), target=Tf, optimization_level=2, seed_transpiler=42)
    r = log_esp(tqc, prof)
    assert r["status"] == "ok" and r["n_faulty_gate_uses"] == 0
