"""Checks of the validation pipeline (validation/): compaction and bit order, schedule vs ESP
timing, the two IonQ noise-insertion routes, the compact IBM noise model vs the full one, and the
randomized equivalence check. Nothing here touches the ESP formula."""
import warnings

import numpy as np
import pytest
from qiskit import QuantumCircuit
from qiskit.circuit import Delay
from qiskit.circuit.library import UnitaryGate
from qiskit.transpiler import PassManager
from qiskit_aer import AerSimulator
from qiskit_aer.noise import LocalNoisePass, NoiseModel

from direct_esp_selector.compile import compile_all
from direct_esp_selector.esp import log_esp
from direct_esp_selector.profiles import build_target, load_all_profiles
from validation.equivalence import randomized_equivalence
from validation.make_circuits import ghz_star, qaoa_3reg, qft, random_layered
from validation.noise_models import (L10E, exact_probabilities, ibm_full_noise_model, ideal_probabilities, ionq_noise_model,
                                     max_abs_diff, noise_model_for, prepare, simulate)

warnings.simplefilter("ignore")
PROFILES = {p.name: p for p in load_all_profiles()}


def _measured(qc):
    qc = qc.copy()
    qc.measure_all()
    return qc


def _best(qc, prof):
    cs = [c for c in compile_all(qc, prof, build_target(prof)) if c.circuit is not None]
    scored = [(log_esp(c.circuit, prof), c) for c in cs]
    r, c = max(scored, key=lambda x: x[0]["log10_ESP"] if x[0]["log10_ESP"] is not None else -1e9)
    return r, c


@pytest.mark.parametrize("name", ["fake_hanoi", "fake_torino", "ionq_forte_1"])
def test_compaction_schedule_and_bit_order(name):
    prof = PROFILES[name]
    qc = _measured(qaoa_3reg(6, 1, seed=5))
    ideal = ideal_probabilities(qc)
    r, c = _best(qc, prof)
    prep = prepare(c.circuit, prof, ideal)
    assert prep.noise_free_max_abs_diff < 1e-9                       # compaction + layout + bit order
    assert prep.total_duration_s == pytest.approx(r["duration_s"], rel=1e-9)
    assert prep.idle_over_tau == pytest.approx(-r["log10_decay"] / L10E, abs=1e-9)
    assert prep.measure_duration_assumed_zero == (prof.technology == "trapped_ion")


def test_ionq_label_noise_equals_local_noise_pass():
    """Labelled-unitary noise (NoiseModel) and LocalNoisePass insertion give the same distribution."""
    prof = PROFILES["ionq_forte_1"]
    qc = _measured(random_layered(4, 3, seed=7))
    r, c = _best(qc, prof)
    prep = prepare(c.circuit, prof)
    nm, rec = ionq_noise_model(prof)
    p_label = exact_probabilities(prep.sim, nm)
    errs = {n: nm._default_quantum_errors[n] for n in ("gpi", "gpi2", "zz")}
    inserted = PassManager([LocalNoisePass(lambda op, qs: errs.get(op.label), method="append")]).run(prep.sim)
    ro = NoiseModel()
    ro.add_all_qubit_readout_error(nm._default_readout_error)
    p_pass = exact_probabilities(inserted, ro)
    assert max_abs_diff(p_label, p_pass) < 1e-9
    assert p_label != exact_probabilities(prep.sim, None)             # the noise does something
    for g in ("gpi", "gpi2", "zz"):                                   # Aer's model reproduces the profile error
        assert rec[g]["model_average_gate_infidelity"] == pytest.approx(rec[g]["profile_error"], rel=1e-6)
        assert rec[g]["relaxation_infidelity"] < rec[g]["profile_error"]


def test_ibm_compact_noise_model_matches_full_model():
    """Simulating the device-width circuit with the full backend noise model (Aer truncation)
    equals the compact circuit with the remapped noise model."""
    prof = PROFILES["fake_hanoi"]
    qc = _measured(ghz_star(4))
    r, c = _best(qc, prof)
    prep = prepare(c.circuit, prof)
    nm, _ = noise_model_for(prof, prep.phys)
    p_compact = exact_probabilities(prep.sim, nm)
    full = c.circuit.copy()
    full.data = [i for i in full.data if i.operation.name != "barrier"]
    full_sim = full.copy_empty_like()
    qs = [q for q, _ in prep.measured]
    for inst in full.data:
        if inst.operation.name != "measure":
            full_sim.append(inst.operation, inst.qubits, inst.clbits)
    full_sim.save_probabilities_dict(qubits=[prep.phys[q] for q in qs])
    for inst in full.data:
        if inst.operation.name == "measure":
            full_sim.append(inst.operation, inst.qubits, inst.clbits)
    res = AerSimulator(method="density_matrix", noise_model=ibm_full_noise_model(prof)).run(full_sim, shots=1).result()
    n = full_sim.num_clbits
    p_full = {format(int(k), f"0{n}b"): v for k, v in res.data()["probabilities"].items()}
    # the full-width run has no idle relaxation (no delays), so compare the compact run without delays
    no_delay = prep.sim.copy_empty_like()
    for inst in prep.sim.data:
        if inst.operation.name not in ("delay", "quantum_channel"):
            no_delay.append(inst.operation, inst.qubits, inst.clbits)
    assert max_abs_diff(exact_probabilities(no_delay, nm), p_full) < 1e-9
    assert max_abs_diff(p_compact, p_full) < 5e-3                    # idle relaxation is a small correction here


def test_seeds_change_counts_not_exact_distribution():
    prof = PROFILES["fake_torino"]
    qc = _measured(qft(3))
    r, c = _best(qc, prof)
    prep = prepare(c.circuit, prof)
    nm, _ = noise_model_for(prof, prep.phys)
    runs = simulate(prep.sim, nm, 2000, [1, 2])
    assert runs[0]["counts"] != runs[1]["counts"]
    assert max_abs_diff(runs[0]["exact"], runs[1]["exact"]) == 0.0


def test_randomized_equivalence_detects_mismatch():
    qc = qaoa_3reg(6, 1, seed=3)
    prof = PROFILES["fake_brisbane"]
    c = compile_all(qc, prof, build_target(prof), levels=(2,), check_equiv=False)[0]
    assert randomized_equivalence(qc, c.circuit).startswith("ok")
    bad = c.circuit.copy()
    phys = sorted({bad.find_bit(q).index for i in bad.data if i.operation.name != "barrier" for q in i.qubits})
    bad.x(phys[0])
    assert randomized_equivalence(qc, bad) == "MISMATCH"
