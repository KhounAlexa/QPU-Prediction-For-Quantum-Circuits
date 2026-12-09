"""Log-space ESP (design section 1): the sums of compute_esp_all_levels.ef_esp_fast kept in
log10, never exponentiated, with faulty-gate uses (calibration error >= 1) counted instead of
turning the whole product into 0 or -inf.

    log10_EF_gates = sum over gate uses with error < 1 of log10(1 - error)
    log10_EF_meas  = sum over measured qubits with readout error < 1 of log10(1 - error)
    log10_decay    = - sum over active qubits of idle_q / min(T1_q, T2_q) * log10(e)
    log10_ESP      = log10_EF_gates + log10_EF_meas + log10_decay   (finite; excludes faulty uses)
    ESP            = 10**log10_ESP if no faulty use, else 0.0        (value of the production formula)

Timing follows the production ASAP rule per qubit; barriers synchronise their qubits (needed for
mirror circuits, which contain one barrier between the halves). Measurements are taken from the
circuit when present, otherwise placed on every active qubit (production behaviour).

`check_reference` compares 10**log10_ESP with ef_esp_metrics.estimated_success_probability.
Run as a script: verification on compiled circuits from transpiled/ (design item P1).
"""
from __future__ import annotations

import argparse
import math
import os

import _env  # noqa: F401
import compute_esp_all_levels as cel
from calibration_data import get_backend

L10E = math.log10(math.e)
CLS = {folder: cls for cls, folder in cel.BACKENDS}
_CALIB: dict[str, dict] = {}


def calib(backend_cls: str) -> dict:
    """Production calibration tables plus per-qubit T1/T2 (for the T2 > 2*T1 count)."""
    if backend_cls not in _CALIB:
        tab = dict(cel.calibration_tables(backend_cls))
        qp = get_backend(backend_cls).target.qubit_properties
        tab["t1"] = {q: p.t1 for q, p in enumerate(qp)}
        tab["t2"] = {q: p.t2 for q, p in enumerate(qp)}
        _CALIB[backend_cls] = tab
    return _CALIB[backend_cls]


def gate_list(qc) -> tuple[list[tuple[str, tuple[int, ...]]], list[int]]:
    """(name, physical qargs) for every gate and barrier of a compiled circuit, in order, and the
    list of measured qubits. Delays are skipped (they carry no error and the ASAP rule recreates
    them). Anything else that is not a 1- or 2-qubit gate raises."""
    gates, measured = [], []
    for inst in qc.data:
        name = inst.operation.name
        qargs = tuple(qc.find_bit(q).index for q in inst.qubits)
        if name == "delay":
            continue
        if name == "measure":
            measured.append(qargs[0])
            continue
        if name == "barrier":
            gates.append((name, qargs))
            continue
        if len(qargs) not in (1, 2):
            raise ValueError(f"unsupported {len(qargs)}-qubit instruction '{name}'")
        gates.append((name, qargs))
    return gates, measured


def log_esp_row(gates, tab: dict, measured: list[int] | None = None) -> dict:
    """Log-space ESP of a gate list on one backend (section 1.1 columns)."""
    log_ef_gates = 0.0
    n_faulty = 0
    t_end: dict[int, float] = {}
    active: dict[int, float] = {}
    depth: dict[int, int] = {}
    n_2q = n_gates = 0
    for name, qargs in gates:
        if name == "barrier":
            sync = max((t_end.get(q, 0.0) for q in qargs), default=0.0)
            for q in qargs:                      # qiskit's scheduler syncs every barrier qubit,
                t_end[q] = sync                  # touched before or not
            continue
        try:
            err, dur = tab["gates"][(name, qargs)]
        except KeyError:
            raise KeyError(f"No calibration for '{name}' on qubits {qargs}") from None
        n_gates += 1
        if err >= 1.0:
            n_faulty += 1
        else:
            log_ef_gates += math.log1p(-err) * L10E
        start = max(t_end.get(q, 0.0) for q in qargs)
        layer = max(depth.get(q, 0) for q in qargs) + 1
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
            depth[q] = layer
        if len(qargs) == 2:
            n_2q += 1

    if measured is None:
        measured = sorted(active)
    t_end = {q: t for q, t in t_end.items() if q in active}   # barrier-only qubits carry no time
    log_ef_meas, n_faulty_meas = 0.0, 0
    for q in measured:
        err, dur = tab["measure"][q]
        if err >= 1.0:
            n_faulty_meas += 1
        else:
            log_ef_meas += math.log1p(-err) * L10E
        t_end[q] = t_end.get(q, 0.0) + dur
        active[q] = active.get(q, 0.0) + dur
    total = max(t_end.values(), default=0.0)

    log_decay, n_t2_clipped = 0.0, 0
    for q, t_active in active.items():
        log_decay -= max(total - t_active, 0.0) / tab["decay"][q] * L10E
        if tab["t2"][q] > 2 * tab["t1"][q]:
            n_t2_clipped += 1

    log_esp = log_ef_gates + log_ef_meas + log_decay
    faulty = n_faulty + n_faulty_meas > 0
    return {
        "gate_count": n_gates, "n_1q": n_gates - n_2q, "n_2q": n_2q,
        "depth": max(depth.values(), default=0), "duration_us": total * 1e6,
        "active_qubits": len(active), "n_measured": len(measured),
        "n_faulty_gate_uses": n_faulty, "n_faulty_meas": n_faulty_meas, "n_t2_clipped": n_t2_clipped,
        "log10_EF_gates": log_ef_gates, "log10_EF_meas": log_ef_meas, "log10_decay": log_decay,
        "log10_EF": log_ef_gates + log_ef_meas, "log10_ESP": log_esp,
        "EF": 0.0 if faulty else 10 ** (log_ef_gates + log_ef_meas),
        "ESP": 0.0 if faulty else 10 ** log_esp,
    }


def log_esp_circuit(qc, backend_cls: str) -> dict:
    gates, measured = gate_list(qc)
    return log_esp_row(gates, calib(backend_cls), measured or None)


def check_reference(qc, backend_cls: str, row: dict, rel_tol: float = 1e-9) -> dict:
    """Reference values from ef_esp_metrics on the same circuit; relative differences."""
    from ef_esp_metrics import _ensure_measurements, estimated_success_probability, expected_fidelity
    T = get_backend(backend_cls).target
    qm = _ensure_measurements(qc)
    out = {"ref_ESP": float("nan"), "ref_EF": float("nan"), "ref_duration_us": float("nan"),
           "rel_diff_ESP": float("nan"), "rel_diff_EF": float("nan"), "rel_diff_duration": float("nan"),
           "ref_error": ""}
    try:
        out["ref_EF"] = expected_fidelity(qm, T)
        out["ref_ESP"] = estimated_success_probability(qm, T)
        out["ref_duration_us"] = qm.estimate_duration(target=T) * 1e6
    except Exception as exc:                              # faulty gate -> reference raises
        out["ref_error"] = f"{type(exc).__name__}: {exc}"[:120]
        return out
    for k in ("ESP", "EF", "duration_us"):
        ref, val = out[f"ref_{k}"], row[k]
        key = "rel_diff_duration" if k == "duration_us" else f"rel_diff_{k}"
        out[key] = abs(val - ref) / ref if ref > 0 else (0.0 if val == 0 else float("inf"))
    out["agree"] = all(out[k] <= rel_tol for k in ("rel_diff_ESP", "rel_diff_EF", "rel_diff_duration")
                       if out["ref_ESP"] > 1e-300 or k != "rel_diff_ESP")
    return out


# ----------------------------------------------------------------------------- P1 on compiled files
def verify_on_transpiled(n_circuits: int = 11, backends=("hanoi", "brisbane", "sherbrooke", "strasbourg"),
                         levels=(0, 1, 2, 3), max_bytes: int = 150_000):
    """10**log10_ESP against ef_esp_metrics on compiled circuits from transpiled/ (qiskit parser,
    so only files below max_bytes are used). Returns a DataFrame with one row per combination."""
    import pandas as pd
    from qiskit import qasm3
    names = [c for c in cel.list_circuits()
             if all(os.path.getsize(cel.compiled_path(c, b, l)) < max_bytes for b in backends for l in levels)]
    names = names[:: max(1, len(names) // n_circuits)][:n_circuits]
    rows = []
    for c in names:
        for b in backends:
            for lvl in levels:
                path = cel.compiled_path(c, b, lvl)
                fast = cel.ef_esp_fast(cel.read_gates(path), cel.tables(CLS[b]))
                row = log_esp_row(cel.read_gates(path), calib(CLS[b]))
                ref = check_reference(qasm3.load(path), CLS[b], row)
                rows.append({"circuit": c, "backend": b, "level": lvl, **row, **ref,
                             "fast_ESP": fast["ESP"],
                             "rel_diff_fast": abs(row["ESP"] - fast["ESP"]) / fast["ESP"] if fast["ESP"] > 0 else 0.0})
                print(f"{'OK ' if ref.get('agree') else 'BAD'} {c:34s} {b:10s} L{lvl} log10_ESP={row['log10_ESP']:.4f} "
                      f"ESP={row['ESP']:.4e} ref={ref['ref_ESP']:.4e} rel={ref['rel_diff_ESP']:.1e} {ref['ref_error']}", flush=True)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=11)
    ap.add_argument("-o", default=os.path.join(_env.RESULTS, "pilot_p1_logesp_reference.csv"))
    a = ap.parse_args()
    df = verify_on_transpiled(a.n)
    df.to_csv(a.o, index=False)
    print(f"{len(df)} combinations, {int(df.agree.sum())} agree, {int((~df.agree).sum())} disagree -> {a.o}")
