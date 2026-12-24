"""Direct log-space ESP against the existing reference functions, plus the status logic."""
import json
import math

import pytest
from qiskit import QuantumCircuit, transpile

from calibration_data import get_backend
from direct_esp_selector.esp import log_esp
from direct_esp_selector.make_sample_circuits import ghz, layered, qaoa_ring
from direct_esp_selector.profiles import Profile, build_target, load_profile, snapshot_hash
from ef_esp_metrics import _ensure_measurements, estimated_success_probability, expected_fidelity

CASES = [("fake_hanoi", "FakeHanoiV2"), ("fake_brisbane", "FakeBrisbane"), ("fake_torino", "FakeTorino"),
         ("fake_boston", "FakeBoston")]


def _circuits():
    return [ghz(5), layered(8, 6, seed=7), qaoa_ring(6, 1, seed=3)]


@pytest.mark.parametrize("name,cls", CASES)
@pytest.mark.parametrize("level", [2, 3])
def test_matches_reference_functions(name, cls, level):
    prof = load_profile(f"qpu_profiles/superconducting/{name}.json")
    T_prof, T_ref = build_target(prof, filter_faulty=True), get_backend(cls).target
    for qc in _circuits():
        tqc = transpile(qc, target=T_prof, optimization_level=level, seed_transpiler=42)
        r = log_esp(tqc, prof)
        assert r["status"] == "ok", r
        qm = _ensure_measurements(tqc)
        ref_esp, ref_ef = estimated_success_probability(qm, T_ref), expected_fidelity(qm, T_ref)
        assert math.isclose(r["ESP"], ref_esp, rel_tol=1e-9)
        assert math.isclose(r["EF"], ref_ef, rel_tol=1e-9)
        assert math.isclose(r["duration_s"], qm.estimate_duration(target=T_ref), rel_tol=1e-9)


def _toy_profile(tmp_path, t1=1e-4, t2=1e-4, cx_err=0.01, drop=None, readout_dur=1e-6):
    qubits = {str(q): {"T1": t1, "T2": t2, "readout_error": 0.01, "readout_duration": readout_dur} for q in range(3)}
    gates = [{"gate": "sx", "qubits": [q], "error": 1e-3, "duration": 3e-8} for q in range(3)]
    gates += [{"gate": "x", "qubits": [q], "error": 1e-3, "duration": 3e-8} for q in range(3)]
    gates += [{"gate": "rz", "qubits": [q], "error": 0.0, "duration": 0.0} for q in range(3)]
    gates += [{"gate": "cx", "qubits": [a, b], "error": cx_err, "duration": 3e-7} for a, b in [(0, 1), (1, 0), (1, 2), (2, 1)]]
    if drop:
        gates = [g for g in gates if (g["gate"], tuple(g["qubits"])) != drop]
    d = {"device": "toy", "vendor": "test", "technology": "superconducting", "num_qubits": 3,
         "native_gates": ["cx", "rz", "sx", "x"], "connectivity": {"type": "coupling_map", "edges": [[0, 1], [1, 2]]},
         "calibration_date": "none", "source": {"name": "toy"}, "units": {}, "values_are": "individual",
         "qubits": qubits, "gates": gates}
    d["snapshot_hash"] = snapshot_hash(d)
    p = tmp_path / "toy.json"
    p.write_text(json.dumps(d))
    return load_profile(str(p))


def _chain(n_cx=200):
    qc = QuantumCircuit(3)
    for _ in range(n_cx):
        qc.cx(0, 1)
        qc.cx(1, 2)
    return qc


def test_underflow_is_finite_in_log_space_and_ranks(tmp_path):
    fast, slow = _toy_profile(tmp_path, t1=1e-9, t2=1e-9), _toy_profile(tmp_path, t1=2e-9, t2=2e-9)
    qc = _chain(200)
    a, b = log_esp(qc, fast), log_esp(qc, slow)
    assert a["status"] == b["status"] == "underflow"
    assert a["ESP"] == 0.0 and b["ESP"] == 0.0            # float64 cannot represent them
    assert math.isfinite(a["log10_ESP"]) and a["log10_ESP"] < -400
    assert b["log10_ESP"] > a["log10_ESP"]                # still ordered: longer decay time wins


def test_calibration_zero_is_distinct_from_underflow(tmp_path):
    prof = _toy_profile(tmp_path, cx_err=1.0)
    r = log_esp(_chain(1), prof)
    assert r["status"] == "calibration_zero" and r["ESP"] == 0.0 and r["log10_ESP"] == -math.inf
    assert r["n_faulty_gate_uses"] == 2 and math.isfinite(r["log10_ESP_valid_part"])


def test_missing_calibration_is_unscorable_not_substituted(tmp_path):
    prof = _toy_profile(tmp_path, drop=("cx", (1, 2)))
    r = log_esp(_chain(1), prof)
    assert r["status"] == "unscorable" and "no calibration for 'cx' on qubits (1, 2)" in r["reason"]
    assert r["ESP"] is None and r["log10_ESP"] is None
    prof = _toy_profile(tmp_path, t2=None)
    r = log_esp(_chain(1), prof)
    assert r["status"] == "unscorable" and "T1/T2" in r["reason"]


def test_unknown_readout_duration_rule(tmp_path):
    known, unknown = _toy_profile(tmp_path, readout_dur=5e-6), _toy_profile(tmp_path, readout_dur=None)
    qc = _chain(3)
    a, b = log_esp(qc, known), log_esp(qc, unknown)
    assert b["status"] == "ok" and b["duration_excludes_readout"] and not a["duration_excludes_readout"]
    assert math.isclose(a["log10_ESP"], b["log10_ESP"], rel_tol=1e-12)   # idle term independent of readout
    assert math.isclose(a["duration_s"] - b["duration_s"], 5e-6)
    qc = _chain(3)
    qc.measure_all()
    assert log_esp(qc, unknown)["status"] == "ok"
    partial = _chain(3)
    partial.add_register(__import__("qiskit").ClassicalRegister(1))
    partial.measure(0, 0)
    assert log_esp(partial, unknown)["status"] == "unscorable"
