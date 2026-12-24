"""Target-specific compilation configurations.

IBM (superconducting): Qiskit preset pass managers at the requested optimisation levels (default
2 and 3, the O2+O3 strategy of research/qpu_prediction/level_strategy_report.md), seed 42.

IonQ (trapped ion, all-to-all): Qiskit preset level 2 by default (ionq_levels) against a Target
of the native gates (GPi, GPi2 and MS or ZZ, registered by qiskit-ionq's equivalence library),
plus the same level followed by qiskit-ionq's native rewrite passes (gate cancellation, GPi commutation through the
two-qubit gate, fusion of consecutive MS/ZZ) run to a fixed point. qiskit-ionq's
TrappedIonOptimizerPlugin itself is not used: at level 3 it failed the equivalence check in this
environment (see the report). Every configuration is checked for native-gate-only output and,
on small circuits, for unitary equivalence with the input.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from qiskit import QuantumCircuit, transpile
from qiskit.transpiler import PassManager, Target

from direct_esp_selector.circuit_io import check_equivalence
from direct_esp_selector.profiles import Profile

DEFAULT_LEVELS = (2, 3)          # IBM: the O2+O3 strategy of the level-strategy report
DEFAULT_IONQ_LEVELS = (2,)       # IonQ: see the report; the level never changes the two-qubit count on an
                                 # all-to-all target, O3 equals O2 at 5 to 20 times the time, the rewrite matters
ALLOWED_OUTPUT = {"measure", "barrier", "delay"}


@dataclass
class Compiled:
    config: str
    circuit: QuantumCircuit | None
    compile_time_s: float
    equivalence: str = "not checked"
    error: str = ""
    extras: dict = field(default_factory=dict)


def compile_all(qc: QuantumCircuit, prof: Profile, target: Target, levels=DEFAULT_LEVELS, seed: int = 42,
                ionq_rewrite: bool = True, check_equiv: bool = True, max_equiv_qubits: int = 10,
                ionq_levels=DEFAULT_IONQ_LEVELS) -> list[Compiled]:
    out = []
    for level in (ionq_levels if prof.technology == "trapped_ion" else levels):
        base = _compile_qiskit(qc, target, level, seed)
        _validate(base, qc, prof, check_equiv, max_equiv_qubits)
        out.append(base)
        if prof.technology == "trapped_ion" and ionq_rewrite and base.circuit is not None:
            rew = _ionq_rewrite(base)
            _validate(rew, qc, prof, check_equiv, max_equiv_qubits)
            out.append(rew)
    return out


def _compile_qiskit(qc: QuantumCircuit, target: Target, level: int, seed: int) -> Compiled:
    name = f"qiskit_O{level}_seed{seed}"
    t0 = time.perf_counter()
    try:
        tqc = transpile(qc, target=target, optimization_level=level, seed_transpiler=seed)
    except Exception as exc:           # a circuit the compiler refuses is reported, not hidden
        return Compiled(name, None, time.perf_counter() - t0, error=f"{type(exc).__name__}: {exc}"[:200])
    return Compiled(name, tqc, time.perf_counter() - t0)


def _ionq_rewrite(base: Compiled) -> Compiled:
    from qiskit_ionq.rewrite_rules import (CancelGPI2Adjoint, CancelGPIAdjoint, CommuteGPIsThroughMS,
                                           CommuteGPIsThroughZZ, CompactMoreThanThreeSingleQubitGates,
                                           FuseConsecutiveMS, FuseConsecutiveZZ, GPI2TwiceIsGPI)
    name = base.config + "+ionq_rewrite"
    pm = PassManager([CancelGPI2Adjoint(), CancelGPIAdjoint(), GPI2TwiceIsGPI(), CommuteGPIsThroughMS(),
                      CommuteGPIsThroughZZ(), CompactMoreThanThreeSingleQubitGates(), FuseConsecutiveZZ(),
                      FuseConsecutiveMS()])
    t0 = time.perf_counter()
    try:
        cur = base.circuit
        for _ in range(50):                               # to a fixed point, as the plugin does
            nxt = pm.run(cur)
            nxt._layout = base.circuit.layout             # the pass manager drops the layout record
            if nxt == cur:
                break
            cur = nxt
    except Exception as exc:
        return Compiled(name, None, base.compile_time_s + time.perf_counter() - t0,
                        error=f"{type(exc).__name__}: {exc}"[:200])
    return Compiled(name, cur, base.compile_time_s + time.perf_counter() - t0)


def _validate(c: Compiled, qc: QuantumCircuit, prof: Profile, check_equiv: bool, max_equiv_qubits: int) -> None:
    if c.circuit is None:
        return
    native = set(prof.native_gates) | ALLOWED_OUTPUT
    foreign = sorted({i.operation.name for i in c.circuit.data if i.operation.name not in native})
    if foreign:
        c.error = f"compiler output contains non-native operations {foreign}"
        c.circuit = None
        return
    if check_equiv:
        try:
            c.equivalence = check_equivalence(qc, c.circuit, max_equiv_qubits)
        except Exception as exc:
            c.equivalence = f"skipped: check failed ({type(exc).__name__})"
