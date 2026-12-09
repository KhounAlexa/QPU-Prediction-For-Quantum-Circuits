"""Extract features from the original (uncompiled) circuits in circuits/ and save them to
circuit_features.csv, one row per circuit.

Features per circuit:
  - gate counts        one column per gate name seen in the circuit set (count_ops)
  - num_qubits, depth
  - 13 basic + topology features (gate counts by arity up to 3 qubits, fusion-aware block proxy, 2-qubit
    density, unique pairs, entanglement width, qubit degree max/avg/std, interaction-graph
    diameter, average interactions per pair)
  - 5 SupermarQ features (program_communication, critical_depth, entanglement_ratio,
    parallelism, liveness)

Usage:
    python extract_circuit_features.py            # every circuit
    python extract_circuit_features.py -n 5       # first 5 circuits (quick test)
    python extract_circuit_features.py -o out.csv
    python extract_circuit_features.py -j 4       # 4 worker processes (default: cores - 1)
"""
from __future__ import annotations

import argparse
import os
import time
from collections import deque
from multiprocessing import Pool

import pandas as pd
from qiskit import QuantumCircuit, qasm3

CIRCUITS_DIR = "circuits"
OUT_CSV = "circuit_features.csv"
NOT_GATES = frozenset({"barrier", "measure", "delay", "reset"})
# Gates that are diagonal in the computational basis: they extend a fusion block for free.
DIAGONAL_GATES = frozenset({"id", "z", "s", "sdg", "t", "tdg", "p", "u1", "rz", "cz", "cp",
                            "cu1", "crz", "rzz", "ccz", "mcphase", "diagonal"})
MAX_FUSED_QUBITS = 5


def load_circuit(path: str) -> QuantumCircuit:
    with open(path) as f:
        return qasm3.loads(f.read())


def gate_counts(qc: QuantumCircuit) -> dict[str, int]:
    """Count of each gate name, ignoring barrier/measure/delay/reset."""
    return {f"gate_{k}": int(v) for k, v in qc.count_ops().items() if k not in NOT_GATES}


def basic_topology_features(qc: QuantumCircuit) -> dict[str, float]:
    """13 basic + topology features of the circuit's 2-qubit interaction graph."""
    n_by_size = {1: 0, 2: 0, 3: 0}
    num_qubits = qc.num_qubits
    degree = [0] * num_qubits
    unique_pairs: set[frozenset[int]] = set()
    nd_blocks, cur_support = 0, set()

    for inst in qc.data:
        name = inst.operation.name
        if name in NOT_GATES:
            continue
        idxs = tuple(qc.find_bit(q).index for q in inst.qubits)
        n_q = len(idxs)
        if n_q in n_by_size:
            n_by_size[n_q] += 1
        if n_q >= 2:
            for i in idxs:
                degree[i] += 1
            if n_q == 2:
                unique_pairs.add(frozenset(idxs))
        if name not in DIAGONAL_GATES:           # fusion block tracking
            merged = cur_support | set(idxs)
            if len(merged) <= MAX_FUSED_QUBITS:
                cur_support = merged
            else:
                nd_blocks += 1
                cur_support = set(idxs)
    if cur_support:
        nd_blocks += 1

    depth = qc.depth()
    n_two = n_by_size[2]
    n_pairs = len(unique_pairs)
    degree_avg = sum(degree) / num_qubits if num_qubits else 0.0
    degree_std = (sum((d - degree_avg) ** 2 for d in degree) / num_qubits) ** 0.5 if num_qubits else 0.0

    adj: dict[int, set[int]] = {i: set() for i in range(num_qubits)}
    for pair in unique_pairs:
        a, b = tuple(pair)
        adj[a].add(b)
        adj[b].add(a)

    def eccentricity(src: int) -> int:
        dist = {src: 0}
        queue = deque([src])
        while queue:
            node = queue.popleft()
            for nb in adj[node]:
                if nb not in dist:
                    dist[nb] = dist[node] + 1
                    queue.append(nb)
        return max(dist.values())

    return {
        "total_gates": sum(n_by_size.values()),
        "n_single_qubit": n_by_size[1],
        "n_two_qubit": n_two,
        "n_three_qubit": n_by_size[3],
        "nd_blocks": nd_blocks,
        "two_qubit_density": n_two / (num_qubits * depth) if num_qubits * depth else 0.0,
        "n_unique_pairs": n_pairs,
        "entanglement_width": sum(1 for d in degree if d > 0),
        "qubit_degree_max": max(degree, default=0),
        "qubit_degree_avg": degree_avg,
        "qubit_degree_std": degree_std,
        "diameter": max((eccentricity(i) for i in range(num_qubits)), default=0),
        "avg_pair_interactions": n_two / n_pairs if n_pairs else 0.0,
    }


def supermarq_features(qc: QuantumCircuit) -> dict[str, float]:
    """The 5 SupermarQ features, same definitions as mqt.bench's calc_supermarq_features."""
    n = qc.num_qubits
    neighbours: list[set[int]] = [set() for _ in range(n)]
    liveness_sum = 0
    n_gates = n_multi = 0
    for inst in qc.data:
        if inst.operation.name in NOT_GATES:
            continue
        idxs = [qc.find_bit(q).index for q in inst.qubits]
        n_gates += 1
        liveness_sum += len(idxs)
        if len(idxs) > 1:
            n_multi += 1
            for i in idxs:
                neighbours[i].update(j for j in idxs if j != i)
    depth = qc.depth(filter_function=lambda inst: inst.operation.name not in NOT_GATES)
    multi_depth = qc.depth(filter_function=lambda inst: len(inst.qubits) > 1
                           and inst.operation.name not in NOT_GATES)
    return {
        "program_communication": sum(len(s) for s in neighbours) / (n * (n - 1)) if n > 1 else 0.0,
        "critical_depth": multi_depth / n_multi if n_multi else 0.0,
        "entanglement_ratio": n_multi / n_gates if n_gates else 0.0,
        "parallelism": (n_gates / depth - 1) / (n - 1) if depth and n > 1 else 0.0,
        "liveness": liveness_sum / (depth * n) if depth and n else 0.0,
    }


def circuit_features(qc: QuantumCircuit) -> dict[str, float]:
    """All features of one circuit as a flat dict."""
    return {
        **gate_counts(qc),
        "num_qubits": qc.num_qubits,
        "depth": qc.depth(),
        **basic_topology_features(qc),
        **supermarq_features(qc),
    }


def family(circuit: str) -> str:
    """'ghz_chain_5q_...' -> 'ghz_chain'; 'circuit_10q_...' -> 'random'."""
    parts = circuit.split("_")
    if parts[0] == "circuit":
        return "random"
    fam = []
    for part in parts:
        if part.endswith("q") and part[:-1].isdigit():
            break
        fam.append(part)
    return "_".join(fam)


def one_circuit(name: str) -> dict | str:
    """Feature row of one circuit file; an error string if it fails."""
    try:
        qc = load_circuit(os.path.join(CIRCUITS_DIR, name))
        return {"circuit": name, "family": family(name), **circuit_features(qc)}
    except Exception as exc:
        return f"FAILED {name}: {exc!r}"


def run(n: int = 0, out_csv: str = OUT_CSV, workers: int | None = None) -> pd.DataFrame:
    names = sorted(f for f in os.listdir(CIRCUITS_DIR) if f.endswith(".qasm"))
    if n:
        names = names[:n]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    rows, t0 = [], time.perf_counter()
    with Pool(workers) as pool:
        for k, r in enumerate(pool.imap(one_circuit, names, chunksize=8), 1):
            if isinstance(r, str):
                print(r, flush=True)
            else:
                rows.append(r)
            if k % 1000 == 0:
                dt = time.perf_counter() - t0
                print(f"[{k}/{len(names)}] {dt:.0f}s, eta {dt / k * (len(names) - k) / 60:.0f} min", flush=True)
    df = pd.DataFrame(rows).fillna(0)
    gate_cols = sorted(c for c in df.columns if c.startswith("gate_"))
    other = [c for c in df.columns if not c.startswith("gate_")]
    df = df[other + gate_cols]
    df[gate_cols] = df[gate_cols].astype(int)
    df.to_csv(out_csv, index=False)
    print(f"done: {len(df)} circuits, {len(df.columns) - 2} features, {time.perf_counter() - t0:.0f}s -> {out_csv}")
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=0, help="number of circuits (0 = all)")
    ap.add_argument("-o", default=OUT_CSV)
    ap.add_argument("-j", type=int, default=None, help="worker processes (default: cores - 1)")
    a = ap.parse_args()
    run(a.n, a.o, a.j)
