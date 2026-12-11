"""Per-qubit idle accounting of a compiled mirror and its asap schedule (idle-decay objective 2).

esp_idle(mt, tab)        ESP's rule: for every active qubit, idle = (end of the whole circuit)
                         - (its own gate + measurement time); the production formula charges
                         exp(-idle / min(T1, T2)) for it. Returned per qubit, in seconds.
scheduled_idle(sched, tab, dt)
                         the delay instructions actually present on each active qubit of the
                         scheduled circuit before that qubit's measurement (padding delays after
                         the measurement are not executed on the qubit's state and are excluded),
                         split into the part before the qubit's first non-diagonal gate (while it
                         still holds a computational-basis state) and the rest.
decay_terms(...)         log10 decay charges at ESP's own rate 1/min(T1, T2) on (a) ESP's idle
                         (= log10_decay of log_esp.py) and (b) the scheduled pre-measurement idle.
"""
from __future__ import annotations

import math

import _env  # noqa: F401
from log_esp import gate_list
from mirror import active_qubits

L10E = math.log10(math.e)
DIAGONAL = ("barrier", "rz", "x", "delay", "measure")       # x maps basis states to basis states


def esp_idle(mt, tab: dict) -> dict[int, float]:
    gates, measured = gate_list(mt)
    t_end: dict = {}
    active: dict = {}
    for name, qargs in gates:
        if name == "barrier":
            sync = max((t_end.get(q, 0.0) for q in qargs), default=0.0)
            for q in qargs:
                t_end[q] = sync
            continue
        _, dur = tab["gates"][(name, qargs)]
        start = max(t_end.get(q, 0.0) for q in qargs)
        for q in qargs:
            t_end[q] = start + dur
            active[q] = active.get(q, 0.0) + dur
    t_end = {q: t for q, t in t_end.items() if q in active}
    for q in measured:
        _, dur = tab["measure"][q]
        t_end[q] = t_end.get(q, 0.0) + dur
        active[q] = active.get(q, 0.0) + dur
    total = max(t_end.values(), default=0.0)
    return {q: max(total - a, 0.0) for q, a in active.items()}


def scheduled_idle(sched, dt: float) -> tuple[dict[int, float], dict[int, float]]:
    """(pre-measurement delay per active qubit, part of it before the first non-diagonal gate)."""
    act = set(active_qubits(sched))
    pre = {q: 0.0 for q in act}
    pre_z = {q: 0.0 for q in act}
    measured: set = set()
    touched: set = set()
    for inst in sched.data:
        name = inst.operation.name
        qs = [sched.find_bit(q).index for q in inst.qubits]
        if name == "measure":
            measured.add(qs[0])
            continue
        if name == "delay":
            q = qs[0]
            if q in measured or q not in act:
                continue
            t = inst.operation.duration * (dt if inst.operation.unit == "dt" else 1.0)
            pre[q] += t
            if q not in touched:
                pre_z[q] += t
            continue
        if name not in DIAGONAL:
            touched.update(qs)
    return pre, pre_z


def decay_terms(mt, sched, tab: dict, dt: float) -> dict:
    e = esp_idle(mt, tab)
    s, s_z = scheduled_idle(sched, dt)
    dec = lambda idle: -sum(t / tab["decay"][q] for q, t in idle.items()) * L10E  # noqa: E731
    return {"esp_idle_us": sum(e.values()) * 1e6, "sched_idle_us": sum(s.values()) * 1e6,
            "sched_idle_basis_us": sum(s_z.values()) * 1e6,
            "n_active": len(e), "n_active_sched": len(s),
            "log10_decay_esp": dec(e), "log10_decay_sched": dec(s),
            "log10_decay_sched_nonbasis": dec({q: s[q] - s_z[q] for q in s})}
