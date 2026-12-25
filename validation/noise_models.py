"""Aer simulation of a selector-compiled circuit on the calibration snapshot of its profile.

Pipeline for one compiled circuit (output of direct_esp_selector.compile on a profile target):

    compact      keep only the physical qubits the circuit touches; classical bits are kept
                 as they are, so the bit strings are in the input circuit's order
    schedule     ASAP schedule with the profile durations (Qiskit ASAPScheduleAnalysis +
                 PadDelay); the padded delays are the idle times of the ESP formula
    relaxation   thermal relaxation (T1, T2 of the profile) on every padded delay, via Aer's
                 RelaxationNoisePass; nothing else is applied to delays
    gate noise   IBM: NoiseModel.from_backend(<fake backend of the snapshot>), restricted and
                      remapped to the compact qubits (gate errors = thermal relaxation during
                      the gate + depolarizing top-up to the reported average gate error,
                      asymmetric readout assignment errors; Aer's device model)
                 IonQ: the same Aer device model (basic_device_gate_errors) applied to the profile
                      figures: 1q and 2q error, 1q and 2q duration, T1, T2; the published SPAM
                      error as a symmetric readout assignment error; native gates are simulated
                      as labelled unitaries so the noise is attached to the native operation
    simulate     AerSimulator density_matrix method (the noise channels are applied exactly;
                 the seed affects only the sampling of the shots and readout flips), 10,000
                 shots per seed, plus the exact noisy output distribution of the same run

Assumptions and double-counting notes are listed in ASSUMPTIONS and in validation_report.md.
"""
from __future__ import annotations

import math
import time
import warnings
from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import Delay, Parameter
from qiskit.circuit.library import Measure, UnitaryGate
from qiskit.providers import QubitProperties
from qiskit.quantum_info import Statevector, average_gate_fidelity, hellinger_fidelity
from qiskit.transpiler import InstructionDurations, InstructionProperties, PassManager, Target
from qiskit.transpiler.passes import ASAPScheduleAnalysis, PadDelay
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, RelaxationNoisePass
from qiskit_aer.noise.device import basic_device_gate_errors

from direct_esp_selector.profiles import Profile

IONQ_NATIVE = ("gpi", "gpi2", "ms", "zz")
IONQ_DT = 1e-9          # scheduling resolution for IonQ profiles (durations are given in seconds; the
                        # profile has no dt); 130 us and 950 us are exact multiples
L10E = math.log10(math.e)

ASSUMPTIONS = [
    "Gate noise (both technologies) is Aer's device model: thermal relaxation for the gate duration with the "
    "qubit's T1/T2, followed by a depolarizing channel whose strength is chosen so that the average gate "
    "infidelity of the composition equals the calibrated gate error. Relaxation during a gate is therefore "
    "part of the calibrated error, not added on top of it (no double counting).",
    "Idle noise is thermal relaxation on the delays of an ASAP schedule built from the same durations the ESP "
    "formula uses; the padded idle time per qubit is checked against the ESP decay term for every circuit. "
    "ESP models idle decay as exp(-idle/min(T1,T2)); the simulation applies the T1/T2 channel. These differ "
    "by construction and the comparison is on rankings.",
    "No relaxation is applied during measurement on either technology (Aer's from_backend model attaches no "
    "relaxation to measure; IonQ's readout duration is unpublished). The ESP timeline includes the IBM readout "
    "durations, which are uniform per device, so they add no idle time on either side.",
    "IBM readout noise is the fake backend's asymmetric assignment matrix (prob_meas1_prep0, prob_meas0_prep1); "
    "ESP uses the symmetric readout_error of the same snapshot. IonQ readout noise is the published SPAM error as "
    "a symmetric assignment error on every measured qubit; no separate state-preparation error is applied, so "
    "the SPAM figure is counted once (as in the ESP profile assumption).",
    "IonQ values are device-wide averages applied uniformly (profile values_are = 'average'); the two-qubit "
    "error is applied to every MS/ZZ use regardless of angle; GPi and GPi2 share the 1q error and duration.",
    "T2 is capped at 2*T1 where a snapshot violates the physical bound (Aer's device model does the same for "
    "gate relaxation); the number of capped qubits is recorded per simulation.",
    "The selector's compiled circuits are simulated exactly as compiled (no re-transpilation); IonQ native "
    "gates become labelled unitaries of their own matrix so the noise stays attached to the native operation.",
    "Aria-1 is retired; its simulation is a historical profile only.",
]


@dataclass
class SimPrep:
    """A compacted, scheduled, relaxation-annotated circuit ready for Aer plus the checks."""
    phys: list[int]                     # phys[i] = physical qubit of compact qubit i
    compact: QuantumCircuit             # compacted, unscheduled, native gates
    sim: QuantumCircuit                 # scheduled, relaxation inserted, unitaries, save_probabilities
    measured: list[tuple[int, int]]     # (compact qubit, clbit index) in clbit order
    total_duration_s: float
    idle_over_tau: float                # sum_q idle_q / min(T1_q, T2_q)
    n_t2_capped: int
    measure_duration_assumed_zero: bool
    noise_free_max_abs_diff: float = float("nan")   # exact noise-free probabilities vs ideal
    info: dict = field(default_factory=dict)


# ----------------------------------------------------------------------------- ideal
def ideal_probabilities(qc: QuantumCircuit) -> dict[str, float]:
    """Exact output distribution of the input circuit (final measurements removed)."""
    a = qc.remove_final_measurements(inplace=False)
    return Statevector(a).probabilities_dict()


# ----------------------------------------------------------------------------- compaction
def compact_circuit(qc: QuantumCircuit) -> tuple[QuantumCircuit, list[int]]:
    """Squeeze a device-width circuit onto the physical qubits it touches. Classical bits keep
    their registers and indices, so counts are in the input circuit's bit order."""
    active = sorted({qc.find_bit(q).index for inst in qc.data if inst.operation.name != "barrier"
                     for q in inst.qubits})
    s = {p: i for i, p in enumerate(active)}
    out = QuantumCircuit(len(active))
    for creg in qc.cregs:
        out.add_register(creg)
    for inst in qc.data:
        qs = [s[qc.find_bit(q).index] for q in inst.qubits if qc.find_bit(q).index in s]
        if inst.operation.name == "barrier":
            if qs:
                out.barrier(qs)
            continue
        out.append(inst.operation, qs, [out.clbits[qc.find_bit(c).index] for c in inst.clbits])
    return out, active


# ----------------------------------------------------------------------------- scheduling
def profile_durations(prof: Profile, phys: list[int], compact: QuantumCircuit) -> tuple[InstructionDurations, float, bool]:
    """InstructionDurations (dt units) for the compact qubits from the profile tables.
    Returns (durations, dt, measure_duration_assumed_zero)."""
    dt = prof.data.get("dt") or IONQ_DT
    entries, assumed_zero = {}, False
    for inst in compact.data:
        name = inst.operation.name
        qs = tuple(compact.find_bit(q).index for q in inst.qubits)
        if name in ("barrier", "delay"):
            continue
        pq = tuple(phys[i] for i in qs)
        if name == "measure":
            dur = prof.measure[pq[0]][1]
            if dur is None:                       # IonQ: unpublished; all measured once at the end
                dur, assumed_zero = 0.0, True
        else:
            dur = prof.gates[(name, pq)][1]
            if dur is None:
                raise ValueError(f"{prof.name}: no duration for {name} on {pq}")
        entries[(name, qs)] = int(round(dur / dt))
    durations = InstructionDurations([(n, list(q), d) for (n, q), d in entries.items()], dt=dt)
    return durations, dt, assumed_zero


def schedule(compact: QuantumCircuit, durations: InstructionDurations) -> QuantumCircuit:
    return PassManager([ASAPScheduleAnalysis(durations), PadDelay(durations=durations)]).run(compact)


def wire_times(sched: QuantumCircuit, durations: InstructionDurations, dt: float) -> tuple[list[float], list[float]]:
    """(busy time, idle time) per compact qubit in seconds, from the padded circuit."""
    n = sched.num_qubits
    busy, idle = [0.0] * n, [0.0] * n
    for inst in sched.data:
        name = inst.operation.name
        qs = [sched.find_bit(q).index for q in inst.qubits]
        if name == "barrier":
            continue
        if name == "delay":
            d = inst.operation.duration
            d = d * dt if inst.operation.unit == "dt" else _to_seconds(d, inst.operation.unit)
            for q in qs:
                idle[q] += d
            continue
        d = durations.get(name, qs, unit="s")
        for q in qs:
            busy[q] += d
    return busy, idle


def _to_seconds(d: float, unit: str) -> float:
    return d * {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12}[unit]


# ----------------------------------------------------------------------------- preparation
def prepare(compiled: QuantumCircuit, prof: Profile, ideal: dict[str, float] | None = None) -> SimPrep:
    compact, phys = compact_circuit(compiled)
    durations, dt, assumed_zero = profile_durations(prof, phys, compact)
    sched = schedule(compact, durations)
    busy, idle = wire_times(sched, durations, dt)
    totals = [b + i for b, i in zip(busy, idle)]
    if max(totals) - min(totals) > 1e-12:
        raise RuntimeError(f"{prof.name}: padded wires have different lengths {totals}")
    t1s, t2s, capped = [], [], 0
    for p in phys:
        t1, t2 = prof.t1[p], prof.t2[p]
        if t1 is None or t2 is None:
            raise ValueError(f"{prof.name}: missing T1/T2 for qubit {p}")
        if t2 > 2 * t1:
            t2, capped = 2 * t1, capped + 1
        t1s.append(t1)
        t2s.append(t2)
    idle_over_tau = sum(i / prof.decay_time(p) for i, p in zip(idle, phys))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        relaxed = PassManager([RelaxationNoisePass(t1s, t2s, dt=dt, op_types=Delay)]).run(sched)
    measured = sorted(((relaxed.find_bit(inst.qubits[0]).index, relaxed.find_bit(inst.clbits[0]).index)
                       for inst in relaxed.data if inst.operation.name == "measure"), key=lambda x: x[1])
    sim = _simulation_circuit(relaxed, prof, measured)
    prep = SimPrep(phys, compact, sim, measured, max(totals), idle_over_tau, capped, assumed_zero,
                   info={"n_delays": sum(1 for i in relaxed.data if i.operation.name == "delay"),
                         "n_relaxation_channels": sum(1 for i in relaxed.data if i.operation.name == "quantum_channel"),
                         "dt": dt})
    if ideal is not None:
        exact = exact_probabilities(_simulation_circuit(compact, prof, measured), noise_model=None)
        prep.noise_free_max_abs_diff = max_abs_diff(exact, ideal)
    return prep


def _simulation_circuit(qc: QuantumCircuit, prof: Profile, measured: list[tuple[int, int]]) -> QuantumCircuit:
    """Native IonQ gates -> labelled unitaries; save_probabilities_dict on the measured qubits
    (in classical-bit order) right before the first measurement."""
    out = qc.copy_empty_like()
    saved = False
    for inst in qc.data:
        op = inst.operation
        if op.name == "measure" and not saved:
            out.save_probabilities_dict(qubits=[q for q, _ in measured])
            saved = True
        if op.name in IONQ_NATIVE:
            op = UnitaryGate(op.to_matrix(), label=op.name)
        out.append(op, inst.qubits, inst.clbits)
    if not saved:
        raise ValueError("compiled circuit has no measurement")
    return out


# ----------------------------------------------------------------------------- noise models
_IBM_CACHE: dict[str, NoiseModel] = {}


def ibm_full_noise_model(prof: Profile) -> NoiseModel:
    """Aer noise model of the fake backend the profile was exported from (cached)."""
    if prof.name not in _IBM_CACHE:
        from qiskit_ibm_runtime import fake_provider
        backend = getattr(fake_provider, prof.data["display_name"])()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _IBM_CACHE[prof.name] = NoiseModel.from_backend(backend)
    return _IBM_CACHE[prof.name]


def ibm_compact_noise_model(prof: Profile, phys: list[int]) -> NoiseModel:
    """The backend noise model restricted to the compact qubits with indices remapped."""
    full = ibm_full_noise_model(prof).to_dict()
    keep, s = set(phys), {p: i for i, p in enumerate(phys)}
    errors = []
    for e in full["errors"]:
        gq = e.get("gate_qubits")
        if gq is None:
            errors.append(e)
            continue
        new = [[s[q] for q in qs] for qs in gq if set(qs) <= keep]
        if new:
            errors.append(dict(e, gate_qubits=new))
    nm = NoiseModel.from_dict({"errors": errors})
    return nm


def ionq_noise_model(prof: Profile) -> tuple[NoiseModel, dict]:
    """Aer device model applied to the profile's device-wide figures. Returns the model and a
    record of the conversion (relaxation infidelity, resulting average gate infidelity)."""
    t1, t2 = prof.t1[0], prof.t2[0]
    T = Target(num_qubits=2, qubit_properties=[QubitProperties(t1=t1, t2=t2)] * 2)
    from qiskit_ionq import GPI2Gate, GPIGate, MSGate, ZZGate
    ops = {"gpi": GPIGate(Parameter("p")), "gpi2": GPI2Gate(Parameter("p")),
           "ms": MSGate(Parameter("a"), Parameter("b"), Parameter("c")), "zz": ZZGate(Parameter("t"))}
    for g in prof.native_gates:
        if g in ("gpi", "gpi2"):
            err, dur = prof.gates[(g, (0,))]
            T.add_instruction(ops[g], {(0,): InstructionProperties(duration=dur, error=err),
                                       (1,): InstructionProperties(duration=dur, error=err)}, name=g)
        else:
            err, dur = prof.gates[(g, (0, 1))]
            T.add_instruction(ops[g], {(0, 1): InstructionProperties(duration=dur, error=err)}, name=g)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        errors = basic_device_gate_errors(target=T)
    nm = NoiseModel()
    record = {}
    for name, qubits, err in errors:
        if qubits in ((0,), (0, 1)):
            nm.add_all_qubit_quantum_error(err, name)
            e_prof, dur = prof.gates[(name, qubits)]
            from qiskit_aer.noise import thermal_relaxation_error
            relax = thermal_relaxation_error(t1, t2, dur)
            if len(qubits) == 2:
                relax = relax.expand(thermal_relaxation_error(t1, t2, dur))
            record[name] = {"profile_error": e_prof, "duration_s": dur,
                            "relaxation_infidelity": 1 - average_gate_fidelity(relax),
                            "model_average_gate_infidelity": 1 - average_gate_fidelity(err)}
    spam = prof.measure[0][0]
    nm.add_all_qubit_readout_error(ReadoutError([[1 - spam, spam], [spam, 1 - spam]]))
    record["readout"] = {"spam_error": spam, "model": "symmetric assignment error p(flip) = SPAM on every measured qubit"}
    record["T1_s"], record["T2_s"] = t1, t2
    return nm, record


def noise_model_for(prof: Profile, phys: list[int]) -> tuple[NoiseModel, dict]:
    if prof.technology == "superconducting":
        nm = ibm_compact_noise_model(prof, phys)
        return nm, {"source": f"NoiseModel.from_backend({prof.data['display_name']}) restricted to qubits {phys}",
                    "noise_instructions": sorted(nm.noise_instructions)}
    if prof.technology == "trapped_ion":
        nm, rec = ionq_noise_model(prof)
        rec["source"] = "Aer basic_device_gate_errors on the profile figures (uniform device)"
        return nm, rec
    raise ValueError(prof.technology)


# ----------------------------------------------------------------------------- simulation
def exact_probabilities(sim: QuantumCircuit, noise_model: NoiseModel | None) -> dict[str, float]:
    backend = AerSimulator(method="density_matrix", noise_model=noise_model)
    res = backend.run(sim, shots=1, seed_simulator=0).result()
    return _probs_to_strings(res.data()["probabilities"], sim)


def simulate(sim: QuantumCircuit, noise_model: NoiseModel, shots: int, seeds: list[int]) -> list[dict]:
    """One density-matrix run per seed: sampled counts and the exact noisy distribution."""
    backend = AerSimulator(method="density_matrix", noise_model=noise_model)
    out = []
    for seed in seeds:
        t0 = time.perf_counter()
        res = backend.run(sim, shots=shots, seed_simulator=seed).result()
        out.append({"seed": seed, "counts": res.get_counts(), "exact": _probs_to_strings(res.data()["probabilities"], sim),
                    "time_s": time.perf_counter() - t0})
    return out


def _probs_to_strings(probs: dict, sim: QuantumCircuit) -> dict[str, float]:
    n = sim.num_clbits
    return {format(int(k), f"0{n}b"): float(v) for k, v in probs.items()}


def max_abs_diff(a: dict[str, float], b: dict[str, float]) -> float:
    keys = set(a) | set(b)
    return max(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)


def fidelity(ideal: dict[str, float], dist: dict) -> float:
    return float(hellinger_fidelity(ideal, dist))


def sample_ideal(ideal: dict[str, float], shots: int, seed: int) -> dict[str, int]:
    """Shot-noise baseline: sample the exact ideal distribution (numpy, seeded)."""
    rng = np.random.default_rng(seed)
    keys = list(ideal)
    draws = rng.multinomial(shots, np.array([ideal[k] for k in keys]) / sum(ideal.values()))
    return {k: int(c) for k, c in zip(keys, draws) if c}
