"""Direct ESP of a compiled circuit against a profile, computed in log space.

Formula (unchanged from ef_esp_metrics.py / compute_esp_all_levels.py / research log_esp.py):

    EF  = prod over gate uses (1 - error) * prod over measured qubits (1 - readout_error)
    ESP = EF * prod over active qubits exp(-idle_q / min(T1_q, T2_q))
    idle_q = total_duration - active_time_q, with ASAP timing per qubit (barriers synchronise)

The three terms are accumulated as log10 sums and never exponentiated for ranking. Status:

    ok                 ESP = 10**log10_ESP is a positive float
    underflow          log10_ESP is finite but 10**log10_ESP is 0.0 in float64 (ranking uses log10_ESP)
    calibration_zero   a used gate or measurement has error >= 1 (IBM's faulty marker): the formula
                       gives exactly 0; log10_ESP is -inf (log10_ESP_valid_part keeps the rest)
    unscorable         a used entry has no calibration (missing error, duration, T1 or T2); nothing
                       is substituted and no number is produced

Measurements are taken from the circuit when present; otherwise every active qubit is measured at
the end (the behaviour of the reference functions). A profile may lack the readout duration (IonQ
does not publish it): when every active qubit is measured and all of them lack it, the idle time
of every qubit is independent of that common duration, so ESP is computed exactly and only the
reported duration excludes readout (duration_excludes_readout = True); otherwise the circuit is
unscorable on that device. Delays are skipped (no error; the ASAP rule
recreates idle time), as in the research log-space implementation.
"""
from __future__ import annotations

import math
import time

from qiskit import QuantumCircuit

from direct_esp_selector.profiles import Profile

L10E = math.log10(math.e)


def log_esp(qc: QuantumCircuit, prof: Profile) -> dict:
    t0 = time.perf_counter()
    out = _log_esp(qc, prof)
    out["esp_time_s"] = time.perf_counter() - t0
    return out


def _unscorable(reason: str, **extra) -> dict:
    return {"status": "unscorable", "reason": reason, "ESP": None, "log10_ESP": None, **extra}


def _log_esp(qc: QuantumCircuit, prof: Profile) -> dict:
    log_gates = log_meas = 0.0
    n_faulty_gates = n_faulty_meas = 0
    t_end: dict[int, float] = {}
    active: dict[int, float] = {}
    depth: dict[int, int] = {}
    n_gates = n_2q = n_delay = 0
    measured: list[int] = []
    readout_unknown: set[int] = set()
    has_measure = any(i.operation.name == "measure" for i in qc.data)

    for inst in qc.data:
        name = inst.operation.name
        qargs = tuple(qc.find_bit(q).index for q in inst.qubits)
        if name == "barrier":
            sync = max((t_end.get(q, 0.0) for q in qargs), default=0.0)
            for q in qargs:
                t_end[q] = sync
            continue
        if name == "delay":
            n_delay += 1
            continue
        if name == "measure":
            q = qargs[0]
            err, dur = prof.measure.get(q, (None, None))
            if err is None:
                return _unscorable(f"no readout error calibration for qubit {q}")
            if dur is None:
                readout_unknown.add(q)
                dur = 0.0
            if err >= 1.0:
                n_faulty_meas += 1
            else:
                log_meas += math.log1p(-err) * L10E
            t_end[q] = t_end.get(q, 0.0) + dur
            active[q] = active.get(q, 0.0) + dur
            measured.append(q)
            continue
        if len(qargs) not in (1, 2):
            return _unscorable(f"{len(qargs)}-qubit instruction '{name}' in a compiled circuit")
        entry = prof.gates.get((name, qargs))
        if entry is None:
            return _unscorable(f"no calibration for '{name}' on qubits {qargs}")
        err, dur = entry
        if err is None or dur is None:
            return _unscorable(f"missing {'error' if err is None else 'duration'} for '{name}' on qubits {qargs}")
        n_gates += 1
        n_2q += len(qargs) == 2
        if err >= 1.0:
            n_faulty_gates += 1
        else:
            log_gates += math.log1p(-err) * L10E
        start = max(t_end.get(q, 0.0) for q in qargs)
        layer = max(depth.get(q, 0) for q in qargs) + 1
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
            depth[q] = layer

    if not has_measure:                     # reference behaviour: measure every active qubit at the end
        for q in sorted(active):
            err, dur = prof.measure.get(q, (None, None))
            if err is None:
                return _unscorable(f"no readout error calibration for qubit {q}")
            if dur is None:
                readout_unknown.add(q)
                dur = 0.0
            if err >= 1.0:
                n_faulty_meas += 1
            else:
                log_meas += math.log1p(-err) * L10E
            t_end[q] += dur
            active[q] += dur
            measured.append(q)

    if readout_unknown:
        if readout_unknown != set(active) or len(set(measured)) != len(measured):
            return _unscorable("readout duration unknown and not every active qubit is measured exactly once "
                               "at the end, so the idle time depends on the missing value")
    total = max((t_end[q] for q in active), default=0.0)
    log_decay = 0.0
    for q, t_active in active.items():
        tau = prof.decay_time(q)
        if tau is None:
            return _unscorable(f"missing or non-positive T1/T2 for qubit {q}")
        idle = total - t_active
        if idle < -1e-12:
            return _unscorable(f"negative idle time on qubit {q}")
        log_decay -= max(idle, 0.0) / tau * L10E

    log_valid = log_gates + log_meas + log_decay
    n_faulty = n_faulty_gates + n_faulty_meas
    if n_faulty:
        status, log_esp_v, esp = "calibration_zero", -math.inf, 0.0
    else:
        esp = 10.0 ** log_valid
        status, log_esp_v = ("underflow" if esp == 0.0 else "ok"), log_valid
    return {
        "status": status,
        "reason": "" if status == "ok" else {
            "underflow": "10**log10_ESP is 0.0 in float64; ranking uses log10_ESP",
            "calibration_zero": f"{n_faulty_gates} gate use(s) and {n_faulty_meas} measurement(s) on entries with error >= 1",
        }[status],
        "ESP": esp, "log10_ESP": log_esp_v, "log10_ESP_valid_part": log_valid,
        "log10_EF_gates": log_gates, "log10_EF_meas": log_meas, "log10_decay": log_decay,
        "EF": 0.0 if n_faulty else 10.0 ** (log_gates + log_meas),
        "n_faulty_gate_uses": n_faulty_gates, "n_faulty_meas": n_faulty_meas,
        "gate_count": n_gates, "n_1q": n_gates - n_2q, "n_2q": n_2q, "n_delay_skipped": n_delay,
        "depth": max(depth.values(), default=0), "active_qubits": len(active), "n_measured": len(measured),
        "duration_s": total, "duration_excludes_readout": bool(readout_unknown),
    }
