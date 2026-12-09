"""Mirror circuits (design section 4) and their simulation (section 8).

build_mirror      X layer for the logical target s (through the initial layout), barrier on the
                  active qubits, U_c, barrier, U_c^-1 translated to the native basis, measure
                  logical k -> clbit k.
mirror_checks     4.2 / 4.3: noiseless output = s exactly, 2q counts, no cancellation, support.
schedule          asap scheduling with the production invariance assertion.
exact_probabilities   density-matrix probabilities of the logical qubits on the scheduled
                  circuit with measure ops dropped and post-measurement padding delays removed,
                  then per-qubit readout confusion matrices (8.3).
sample_histogram  sampled counts -> Hamming-distance histogram (any Aer method).
hamming_metrics   SP, average bit correctness, polarization from a Hamming histogram (4.4).
"""
from __future__ import annotations

import time

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, transpile
from qiskit_aer import AerSimulator

import _env  # noqa: F401
from filtered_target import validate_circuit
from hybrid_passmanager import hybrid_pm, level3_pm, to_named_clifford
from twirled_noise import readout_matrices

n2q = lambda c: sum(1 for i in c.data if len(i.qubits) == 2 and i.operation.name != "barrier")  # noqa: E731
ngates = lambda c: sum(1 for i in c.data if i.operation.name not in ("barrier", "delay", "measure"))  # noqa: E731


def active_qubits(qc) -> list[int]:
    return sorted({qc.find_bit(q).index for i in qc.data if i.operation.name not in ("barrier", "delay")
                   for q in i.qubits})


def compile_unitary(u: QuantumCircuit, target, track: str, seed: int):
    """Compiled U_c and the physical qubit of every logical qubit (initial layout)."""
    pm = level3_pm(target, seed) if track == "A" else hybrid_pm(target, seed)
    uc = pm.run(u)
    phys = [uc.layout.initial_layout[u.qubits[k]] for k in range(u.num_qubits)]
    return uc, phys


def target_int(s) -> int:
    return int(sum(int(b) << k for k, b in enumerate(s)))


def build_mirror(uc: QuantumCircuit, phys: list[int], s, Tf, seed: int) -> QuantumCircuit:
    m = QuantumCircuit(uc.num_qubits)
    for k, bit in enumerate(s):
        if bit:
            m.x(phys[k])
    act = active_qubits(uc)
    m.barrier(act)
    m.compose(uc, inplace=True)
    m.barrier(act)
    m.compose(uc.inverse(), inplace=True)
    mt = transpile(m, target=Tf, optimization_level=0, layout_method="trivial", routing_method="none",
                   seed_transpiler=seed)
    creg = ClassicalRegister(len(phys), "c")
    mt.add_register(creg)
    for k, q in enumerate(phys):
        mt.measure(q, creg[k])
    return mt


def without_measurements(qc) -> QuantumCircuit:
    out = QuantumCircuit(*qc.qregs, *qc.cregs, name=qc.name)
    for i in qc.data:
        if i.operation.name != "measure":
            out.append(i.operation, i.qubits, i.clbits)
    return out


def noiseless_probabilities(mt, phys, track: str) -> tuple[np.ndarray, str]:
    """Exact noiseless output distribution of the logical qubits (statevector for Track A,
    stabilizer for Track B; Aer truncates to the active qubits)."""
    circ = without_measurements(mt if track == "A" else to_named_clifford(mt))
    circ.save_probabilities_dict(qubits=phys, label="p")
    method = "statevector" if track == "A" else "stabilizer"
    res = AerSimulator(method=method).run(circ, shots=1).result()
    return _dict_to_vec(res.data(0)["p"], len(phys)), method


def split_halves(mt):
    """First half (between the barriers) and second half (after the second barrier, before the
    measurements) as circuits on the same registers."""
    first, second = QuantumCircuit(*mt.qregs), QuantumCircuit(*mt.qregs)
    seen = 0
    for i in mt.data:
        if i.operation.name == "barrier":
            seen += 1
            continue
        if i.operation.name == "measure":
            continue
        if seen == 1:
            first.append(i.operation, i.qubits)
        elif seen == 2:
            second.append(i.operation, i.qubits)
    return first, second


def mirror_checks(mt, uc, phys, s, Tf, faulty, track: str, seed: int) -> dict:
    n = len(phys)
    t_int = target_int(s)
    p, method = noiseless_probabilities(mt, phys, track)
    half = n2q(uc)
    total2q = n2q(mt)
    # cancellation: a level-3 pass over the physical mirror with its barriers must not remove
    # more two-qubit gates than the same pass removes inside the two halves taken separately
    re = lambda c: n2q(transpile(c, target=Tf, optimization_level=3, layout_method="trivial",  # noqa: E731
                                 routing_method="none", seed_transpiler=seed))
    first, second = split_halves(mt)
    re_mirror, re_first, re_second = re(without_measurements(mt)), re(first), re(second)
    v = validate_circuit(mt, Tf, faulty)
    out = {
        "noiseless_method": method, "noiseless_P_target": float(p[t_int]),
        "noiseless_ok": bool(abs(p[t_int] - 1.0) < 1e-9),
        "first_half_2q": half, "second_half_2q": total2q - half, "halves_equal_2q": bool(total2q == 2 * half),
        "x_layer": int(sum(int(b) for b in s)), "mirror_gates": ngates(mt), "first_half_gates": ngates(uc),
        "relevel3_2q_mirror": re_mirror, "relevel3_2q_halves": re_first + re_second,
        "no_cross_barrier_cancellation": bool(re_mirror >= re_first + re_second),
        "no_reduction_at_all": bool(re_mirror >= total2q),
        **v,
    }
    out["all_checks_pass"] = bool(out["noiseless_ok"] and out["halves_equal_2q"]
                                  and out["no_cross_barrier_cancellation"]
                                  and v["n_unsupported"] == 0 and v["n_faulty_uses"] == 0)
    return out


def schedule(mt, backend, seed: int):
    """asap scheduling (delays inserted) with the production invariance assertion."""
    before = (active_qubits(mt), n2q(mt))
    sched = transpile(mt, backend, scheduling_method="asap", optimization_level=0, layout_method="trivial",
                      routing_method="none", seed_transpiler=seed)
    after = (active_qubits(sched), n2q(sched))
    if before != after:
        raise RuntimeError(f"scheduling changed the circuit: {before} -> {after}")
    return sched


def probability_circuit(sched, phys) -> tuple[QuantumCircuit, int]:
    """Scheduled circuit without measure ops and without the padding delays that follow each
    measured qubit's measurement point, plus save_probabilities_dict on the logical qubits."""
    out = QuantumCircuit(*sched.qregs, *sched.cregs, name=sched.name)
    measured: set[int] = set()
    dropped = 0
    for i in sched.data:
        name = i.operation.name
        qs = [sched.find_bit(q).index for q in i.qubits]
        if name == "measure":
            measured.add(qs[0])
            continue
        if name == "delay" and qs[0] in measured:
            dropped += 1
            continue
        if name == "barrier":
            continue
        out.append(i.operation, i.qubits, i.clbits)
    out.save_probabilities_dict(qubits=list(phys), label="p")
    return out, dropped


def _dict_to_vec(d, n) -> np.ndarray:
    vec = np.zeros(2 ** n)
    for k, v in d.items():
        if isinstance(k, str):
            k = int(k, 16) if k.startswith("0x") else int(k, 2) if set(k) <= {"0", "1"} else int(k)
        vec[int(k)] = v
    return vec


def apply_readout(vec: np.ndarray, phys, ro: dict) -> np.ndarray:
    n = len(phys)
    for k in range(n):
        M = ro[phys[k]]
        t = vec.reshape([2] * n)
        ax = n - 1 - k
        vec = np.moveaxis(np.tensordot(t, M, axes=([ax], [0])), -1, ax).reshape(-1)
    return vec


def exact_probabilities(sched, phys, noise_model, method: str = "density_matrix", seed: int = 1) -> dict:
    circ, dropped = probability_circuit(sched, phys)
    t0 = time.perf_counter()
    res = AerSimulator(method=method, noise_model=noise_model, seed_simulator=seed).run(circ, shots=1).result()
    if not res.success:
        raise RuntimeError(f"Aer failed: {res.status}")
    dt = time.perf_counter() - t0
    pre = _dict_to_vec(res.data(0)["p"], len(phys))
    post = apply_readout(pre, phys, readout_matrices(noise_model, phys))
    meta = res.results[0].metadata
    return {"probs": post, "probs_pre_readout": pre, "sim_time_s": dt, "dropped_delays": dropped,
            "sim_qubits": meta.get("num_qubits", -1), "sim_method": meta.get("method", method)}


def sample_histogram(sched, phys, noise_model, shots: int, method: str, seed: int, s, clifford_named=False) -> dict:
    circ = to_named_clifford(sched) if clifford_named else sched
    t0 = time.perf_counter()
    res = AerSimulator(method=method, noise_model=noise_model, seed_simulator=seed).run(circ, shots=shots).result()
    if not res.success:
        raise RuntimeError(f"Aer failed: {res.status}")
    dt = time.perf_counter() - t0
    counts = res.get_counts()
    n, t_int = len(phys), target_int(s)
    h = np.zeros(n + 1)
    for key, c in counts.items():
        h[bin(int(key.replace(" ", ""), 2) ^ t_int).count("1")] += c
    meta = res.results[0].metadata
    return {"hist": h, "sim_time_s": dt, "sim_qubits": meta.get("num_qubits", -1),
            "sim_method": meta.get("method", method), "shots": shots}


def probs_to_hist(probs: np.ndarray, n: int, t_int: int) -> np.ndarray:
    idx = np.arange(2 ** n)
    dist = np.array([bin(i ^ t_int).count("1") for i in idx])
    return np.bincount(dist, weights=probs, minlength=n + 1)


def hamming_metrics(h: np.ndarray) -> dict:
    """h[k] = probability (or count) at Hamming distance k; normalised internally."""
    n = len(h) - 1
    tot = h.sum()
    h = h / tot if tot > 0 else h
    k = np.arange(n + 1)
    sp = float(h[0])
    abc = float(1.0 - (k * h).sum() / n)
    pol = float((4.0 ** n / (4.0 ** n - 1)) * ((-0.5) ** k * h).sum() - 1.0 / (4.0 ** n - 1))
    return {"SP": sp, "ABC": abc, "POL": pol}


def bootstrap_metrics(h_counts: np.ndarray, n_resample: int = 1000, seed: int = 0) -> dict:
    """Percentile intervals of ABC and POL from multinomial resampling of a count histogram."""
    rng = np.random.default_rng(seed)
    shots = int(h_counts.sum())
    p = h_counts / shots
    draws = rng.multinomial(shots, p, size=n_resample)
    n = len(h_counts) - 1
    k = np.arange(n + 1)
    abc = 1.0 - (draws * k).sum(axis=1) / shots / n
    pol = (4.0 ** n / (4.0 ** n - 1)) * (draws * (-0.5) ** k).sum(axis=1) / shots - 1.0 / (4.0 ** n - 1)
    return {"ABC_lo": float(np.percentile(abc, 2.5)), "ABC_hi": float(np.percentile(abc, 97.5)),
            "POL_lo": float(np.percentile(pol, 2.5)), "POL_hi": float(np.percentile(pol, 97.5))}


def wilson(c: int, S: int, z: float = 1.959964) -> tuple[float, float]:
    if c == 0:
        return 0.0, 3.0 / S                          # rule of three
    p = c / S
    den = 1 + z * z / S
    centre = (p + z * z / (2 * S)) / den
    half = z * np.sqrt(p * (1 - p) / S + z * z / (4 * S * S)) / den
    return float(max(centre - half, 0.0)), float(min(centre + half, 1.0))
