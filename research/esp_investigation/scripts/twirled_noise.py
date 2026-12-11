"""Noise models for the pilot (design sections 8.1, 8.4, 8.5).

exact_noise_model(backend)  Aer's NoiseModel.from_backend: depolarising + thermal relaxation
                            (Kraus) per gate, readout error, Kraus relaxation on delays.
pauli_noise_model(backend)  the same model with every gate error replaced by its Pauli
                            approximation (approximate_noise_model, needs cvxpy) and Aer's Kraus
                            delay pass replaced by TwirledRelaxationPass, so the stabilizer
                            method accepts scheduled circuits. Readout errors unchanged.

TwirledRelaxationPass inserts, on every delay, the Pauli twirl of the thermal relaxation channel
with the same T1, T2 (clipped to 2*T1 as Aer's builder does), dt and duration:
    p_x = p_y = (1 - e^(-t/T1)) / 4,   p_z = (1 - e^(-t/T2)) / 2 - (1 - e^(-t/T1)) / 4
(analytic; equals Aer's solver-based approximate_quantum_error to 1e-8, design test T1b).
"""
from __future__ import annotations

import logging
import math

import numpy as np
from qiskit.circuit import Delay
from qiskit_aer.noise import NoiseModel, pauli_error
from qiskit_aer.noise.passes import RelaxationNoisePass
from qiskit_aer.utils import approximate_noise_model

import _env  # noqa: F401
from calibration_data import get_backend

logging.getLogger("qiskit_aer").setLevel(logging.ERROR)


def twirl_probabilities(t1: float, t2: float, t: float) -> tuple[float, float, float, float]:
    a = 1.0 - math.exp(-t / t1)
    b = 1.0 - math.exp(-t / t2)
    px = py = a / 4
    pz = b / 2 - a / 4
    return 1.0 - px - py - pz, px, py, pz


class TwirledRelaxationPass(RelaxationNoisePass):
    def __init__(self, t1s, t2s, dt, **kw):
        t2c = [min(t2, 2 * t1) for t1, t2 in zip(t1s, t2s)]
        super().__init__(t1s=t1s, t2s=t2c, dt=dt, op_types=Delay, **kw)

    def _thermal_relaxation_error(self, op, qubits):
        if op.name != "delay" or op.num_qubits != 1:
            return None
        duration = op.duration
        if duration is None:
            return None
        duration = duration * self._dt if op.unit == "dt" else _to_seconds(duration, op.unit)
        if duration <= 0:
            return None
        q = qubits[0]
        t1, t2 = float(self._t1s[q]), float(self._t2s[q])
        if not np.isfinite(t1) and not np.isfinite(t2):
            return None
        pi, px, py, pz = twirl_probabilities(t1, t2, duration)
        return pauli_error([("I", pi), ("X", px), ("Y", py), ("Z", pz)])


_UNITS = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12}


def _to_seconds(value, unit):
    return value * _UNITS[unit]


_EXACT: dict[str, NoiseModel] = {}
_PAULI: dict[str, NoiseModel] = {}


def exact_noise_model(backend_cls: str) -> NoiseModel:
    if backend_cls not in _EXACT:
        _EXACT[backend_cls] = NoiseModel.from_backend(get_backend(backend_cls))
    return _EXACT[backend_cls]


def pauli_noise_model(backend_cls: str) -> NoiseModel:
    if backend_cls not in _PAULI:
        b = get_backend(backend_cls)
        nm = approximate_noise_model(exact_noise_model(backend_cls), operator_string="pauli")
        qp = b.target.qubit_properties
        t1s = [np.inf if p.t1 is None else p.t1 for p in qp]
        t2s = [np.inf if p.t2 is None else p.t2 for p in qp]
        nm._custom_noise_passes = [TwirledRelaxationPass(t1s, t2s, b.target.dt)]
        _PAULI[backend_cls] = nm
    return _PAULI[backend_cls]


def readout_matrices(nm: NoiseModel, qubits) -> dict[int, np.ndarray]:
    """Per-qubit confusion matrix M[i, j] = P(read j | true i) from the noise model."""
    out = {}
    for q in qubits:
        err = nm._local_readout_errors.get((q,))
        out[q] = np.eye(2) if err is None else np.array(err.probabilities)
    return out


# ----------------------------------------------------------------------------- ablation variants (large-circuit run)
_VARIANT: dict[tuple[str, bool, bool], NoiseModel] = {}


def pauli_noise_variant(backend_cls: str, readout: bool, idle: bool) -> NoiseModel:
    """The Pauli-approximated model with the readout errors and/or the idle (delay) relaxation
    removed. (readout=True, idle=True) is pauli_noise_model itself. Used to decompose the
    simulated success probability into gate, measurement and idle contributions."""
    key = (backend_cls, readout, idle)
    if key not in _VARIANT:
        import copy
        base = pauli_noise_model(backend_cls)
        if readout and idle:
            nm = base
        else:
            nm = copy.copy(base)                               # shallow: the error dicts are shared, not mutated
            if not idle:
                nm._custom_noise_passes = []
            if not readout:
                nm._local_readout_errors = {}
                nm._default_readout_error = None
                nm._noise_instructions = set(base._noise_instructions) - {"measure"}
        _VARIANT[key] = nm
    return _VARIANT[key]


# ----------------------------------------------------------------------------- exact-model variants (idle-decay investigation)
IDLE_KINDS = ("kraus", "none", "ad", "pd", "twirled")
_EXACT_VARIANT: dict[tuple[str, bool, str], NoiseModel] = {}


def _t1_t2(backend_cls: str):
    qp = get_backend(backend_cls).target.qubit_properties
    t1s = np.array([np.inf if p.t1 is None else p.t1 for p in qp])
    t2s = np.array([np.inf if p.t2 is None else p.t2 for p in qp])
    t2s = np.minimum(t2s, 2 * t1s)                              # Aer's builder clips T2 at 2 T1
    return t1s, t2s


def exact_noise_variant(backend_cls: str, readout: bool = True, idle: str = "kraus") -> NoiseModel:
    """The exact model (NoiseModel.from_backend: gate errors with thermal relaxation, readout
    errors) with the relaxation channel on delays replaced:

        kraus    the thermal relaxation channel with the backend's T1, T2 (from_backend itself)
        none     no channel on delays
        ad       amplitude damping only: T1 as is, T2 = 2 T1 (no pure dephasing)
        pd       pure dephasing only: T1 = inf, T2 = T_phi with 1/T_phi = 1/T2 - 1/(2 T1)
        twirled  the Pauli twirl of the kraus channel (TwirledRelaxationPass, state-averaged)

    ad followed by pd is the kraus channel (the two generators commute). readout=False removes
    the readout errors. Gate errors are never changed."""
    key = (backend_cls, readout, idle)
    if idle not in IDLE_KINDS:
        raise ValueError(idle)
    if key not in _EXACT_VARIANT:
        import copy
        base = exact_noise_model(backend_cls)
        nm = copy.copy(base)                                   # shallow: error dicts shared, never mutated
        t1s, t2s = _t1_t2(backend_cls)
        dt = get_backend(backend_cls).target.dt
        fl = lambda a: [float(x) for x in a]                  # noqa: E731  qiskit hashes pass arguments: no arrays
        if idle == "kraus":
            nm._custom_noise_passes = [RelaxationNoisePass(t1s=fl(t1s), t2s=fl(t2s), dt=dt, op_types=Delay)]
        elif idle == "none":
            nm._custom_noise_passes = []
        elif idle == "ad":
            nm._custom_noise_passes = [RelaxationNoisePass(t1s=fl(t1s), t2s=fl(2 * t1s), dt=dt, op_types=Delay)]
        elif idle == "pd":
            with np.errstate(divide="ignore", invalid="ignore"):
                rate_phi = 1.0 / t2s - 1.0 / (2 * t1s)
                tphi = np.where(rate_phi > 1e-12, 1.0 / np.maximum(rate_phi, 1e-300), np.inf)
            nm._custom_noise_passes = [RelaxationNoisePass(t1s=[np.inf] * len(t1s), t2s=fl(tphi), dt=dt, op_types=Delay)]
        elif idle == "twirled":
            nm._custom_noise_passes = [TwirledRelaxationPass(fl(t1s), fl(t2s), dt)]
        if not readout:
            nm._local_readout_errors = {}
            nm._default_readout_error = None
            nm._noise_instructions = set(base._noise_instructions) - {"measure"}
        _EXACT_VARIANT[key] = nm
    return _EXACT_VARIANT[key]
