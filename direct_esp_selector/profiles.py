"""Local QPU profiles: one JSON file per device under qpu_profiles/<technology>/.

Two layouts share the same header fields (device, vendor, technology, num_qubits, native_gates,
connectivity, calibration_date, source, units, values_are, snapshot_hash):

    values_are = "individual"   per-qubit `qubits` table (T1, T2, readout_error,
                                readout_duration) and per-gate-instance `gates` table
                                (gate, qubits, error, duration). IBM fake backends, exported
                                by build_profiles.py from the qiskit-ibm-runtime snapshots.
    values_are = "average"      an `averages` block of device-wide published figures that is
                                applied to every qubit and every ordered pair when the lookup
                                tables are built. IonQ public characterization data, written
                                by hand with a source for every number.

A missing value is stored as null and reported in Profile.missing; it is never replaced by a
default. The snapshot hash is computed over the whole file minus the hash field and checked on
load, so a profile that was edited after export is refused.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
from dataclasses import dataclass, field

from qiskit.circuit import Parameter
from qiskit.circuit.library import CXGate, CZGate, ECRGate, IGate, Measure, RZGate, SXGate, XGate
from qiskit.providers import QubitProperties
from qiskit.transpiler import InstructionProperties, Target

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_DIR = os.path.join(ROOT, "qpu_profiles")

HEADER_FIELDS = ("device", "vendor", "technology", "num_qubits", "native_gates", "connectivity",
                 "calibration_date", "source", "units", "values_are")

# Qiskit operations the profile gate names map to (IBM basis gates and the IonQ native gates).
_IBM_OPS = {
    "cx": lambda: CXGate(), "ecr": lambda: ECRGate(), "cz": lambda: CZGate(),
    "rz": lambda: RZGate(Parameter("theta")), "sx": lambda: SXGate(), "x": lambda: XGate(),
    "id": lambda: IGate(),
}
IONQ_1Q = ("gpi", "gpi2")
IONQ_2Q = ("ms", "zz")


def snapshot_hash(data: dict) -> str:
    body = {k: v for k, v in data.items() if k != "snapshot_hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass
class Profile:
    """A loaded profile plus the lookup tables the ESP calculation and the Target need."""
    data: dict
    path: str
    gates: dict[tuple[str, tuple[int, ...]], tuple[float | None, float | None]] = field(default_factory=dict)
    measure: dict[int, tuple[float | None, float | None]] = field(default_factory=dict)
    t1: dict[int, float | None] = field(default_factory=dict)
    t2: dict[int, float | None] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)

    # ---- header shortcuts
    @property
    def name(self) -> str:
        return self.data["device"]

    @property
    def technology(self) -> str:
        return self.data["technology"]

    @property
    def num_qubits(self) -> int:
        return int(self.data["num_qubits"])

    @property
    def native_gates(self) -> list[str]:
        return list(self.data["native_gates"])

    @property
    def values_are(self) -> str:
        return self.data["values_are"]

    @property
    def calibration_source(self) -> str:
        src = self.data["source"]
        return f"{src.get('name', '?')} ({self.data['calibration_date']})"

    def decay_time(self, q: int) -> float | None:
        """min(T1, T2) of qubit q, or None when either is missing or not positive."""
        t1, t2 = self.t1.get(q), self.t2.get(q)
        if t1 is None or t2 is None or t1 <= 0 or t2 <= 0:
            return None
        return min(t1, t2)

    def two_qubit_edges(self) -> list[tuple[int, int]]:
        return sorted({q for (g, q) in self.gates if len(q) == 2})

    def faulty_entries(self) -> list[tuple[str, tuple[int, ...]]]:
        """Gate or measurement entries whose error is 1 or more (IBM marks faulty gates so)."""
        out = [k for k, (e, _) in self.gates.items() if e is not None and e >= 1.0]
        out += [("measure", (q,)) for q, (e, _) in self.measure.items() if e is not None and e >= 1.0]
        return out


# ----------------------------------------------------------------------------- loading
def load_profile(path: str, verify_hash: bool = True) -> Profile:
    with open(path) as f:
        data = json.load(f)
    for k in HEADER_FIELDS:
        if k not in data:
            raise ValueError(f"{path}: missing header field '{k}'")
    if verify_hash:
        if "snapshot_hash" not in data:
            raise ValueError(f"{path}: no snapshot_hash; run build_profiles.py or add one")
        if data["snapshot_hash"] != snapshot_hash(data):
            raise ValueError(f"{path}: snapshot_hash does not match the file content (edited after export?)")
    prof = Profile(data=data, path=path)
    if data["values_are"] == "individual":
        _tables_individual(prof)
    elif data["values_are"] == "average":
        _tables_average(prof)
    else:
        raise ValueError(f"{path}: values_are must be 'individual' or 'average'")
    return prof


def _tables_individual(prof: Profile) -> None:
    d = prof.data
    for q in range(prof.num_qubits):
        row = d["qubits"].get(str(q))
        if row is None:
            prof.t1[q] = prof.t2[q] = None
            prof.measure[q] = (None, None)
            prof.missing.append(f"qubit {q}: no entry")
            continue
        prof.t1[q], prof.t2[q] = row.get("T1"), row.get("T2")
        prof.measure[q] = (row.get("readout_error"), row.get("readout_duration"))
        for k in ("T1", "T2", "readout_error", "readout_duration"):
            if row.get(k) is None:
                prof.missing.append(f"qubit {q}: {k} missing")
    for g in d["gates"]:
        key = (g["gate"], tuple(int(x) for x in g["qubits"]))
        prof.gates[key] = (g.get("error"), g.get("duration"))
        if g.get("error") is None or g.get("duration") is None:
            prof.missing.append(f"gate {key[0]} on {key[1]}: error or duration missing")


def _tables_average(prof: Profile) -> None:
    """Expand the published device averages to every qubit and ordered pair. This is a documented
    assumption (uniform device), not a measurement; the profile says so in values_are."""
    d, n = prof.data, prof.num_qubits
    av = d["averages"]

    def val(block: str, key: str):
        b = av.get(block) or {}
        v = b.get(key)
        if v is None:
            prof.missing.append(f"averages.{block}.{key} not published")
        return v

    e1, d1 = val("gate_1q", "error"), val("gate_1q", "duration")
    e2, d2 = val("gate_2q", "error"), val("gate_2q", "duration")
    em, dm = val("spam", "error"), val("readout", "duration")
    t1, t2 = val("coherence", "T1"), val("coherence", "T2")
    one_q = [g for g in prof.native_gates if g in IONQ_1Q]
    two_q = [g for g in prof.native_gates if g in IONQ_2Q]
    if not one_q or len(two_q) != 1:
        raise ValueError(f"{prof.path}: native_gates must list gpi/gpi2 and exactly one of ms/zz")
    if d["connectivity"].get("type") != "all_to_all":
        raise ValueError(f"{prof.path}: average profiles support all_to_all connectivity only")
    for q in range(n):
        prof.t1[q], prof.t2[q] = t1, t2
        prof.measure[q] = (em, dm)
        for g in one_q:
            prof.gates[(g, (q,))] = (e1, d1)
    for a in range(n):
        for b in range(n):
            if a != b:
                prof.gates[(two_q[0], (a, b))] = (e2, d2)
    # de-duplicate the missing list (val() is called once per field, so this is only defensive)
    prof.missing = list(dict.fromkeys(prof.missing))


def load_all_profiles(profiles_dir: str = PROFILES_DIR, names: list[str] | None = None) -> list[Profile]:
    """Every profile under profiles_dir (sorted by technology then file name), or only `names`."""
    paths = sorted(glob.glob(os.path.join(profiles_dir, "*", "*.json")))
    profs = [load_profile(p) for p in paths]
    if names:
        wanted = set(names)
        profs = [p for p in profs if p.name in wanted or os.path.basename(p.path)[:-5] in wanted]
        found = {p.name for p in profs} | {os.path.basename(p.path)[:-5] for p in profs}
        unknown = wanted - found
        if unknown:
            raise ValueError(f"unknown profile(s): {sorted(unknown)}; available: "
                             f"{[os.path.basename(p)[:-5] for p in paths]}")
    return profs


# ----------------------------------------------------------------------------- targets
def build_target(prof: Profile, filter_faulty: bool = False) -> Target:
    """A Qiskit Target built from the profile tables only, so the compiler sees exactly the
    calibration snapshot the ESP calculation uses. filter_faulty removes entries with error >= 1
    (the compiler can then not emit a faulty gate; the research branch's filtered-target idea)."""
    if prof.technology == "superconducting":
        return _ibm_target(prof, filter_faulty)
    if prof.technology == "trapped_ion":
        return _ionq_target(prof)
    raise ValueError(f"no target builder for technology '{prof.technology}'")


def _props(err, dur) -> InstructionProperties:
    return InstructionProperties(duration=dur, error=err)


def _keep(err, filter_faulty: bool) -> bool:
    return not (filter_faulty and err is not None and err >= 1.0)


def unusable_qubits(prof: Profile) -> set[int]:
    """Qubits without any usable non-diagonal single-qubit gate (every x/sx/id entry has error >= 1
    or is missing). The compiler cannot place a rotation there, so under filter_faulty the qubit is
    isolated entirely (research/esp_investigation filtered_target_v2; Strasbourg qubit 72)."""
    usable = {q for (g, qargs), (err, _) in prof.gates.items()
              if len(qargs) == 1 and g not in ("rz", "id") and err is not None and err < 1.0 for q in qargs}
    return set(range(prof.num_qubits)) - usable


def _ibm_target(prof: Profile, filter_faulty: bool) -> Target:
    qprops = [QubitProperties(t1=prof.t1[q], t2=prof.t2[q]) for q in range(prof.num_qubits)]
    T = Target(description=prof.name, num_qubits=prof.num_qubits, dt=prof.data.get("dt"),
               qubit_properties=qprops)
    isolate = unusable_qubits(prof) if filter_faulty else set()
    by_name: dict[str, dict] = {}
    for (g, qargs), (err, dur) in prof.gates.items():
        if _keep(err, filter_faulty) and not (isolate & set(qargs)):
            by_name.setdefault(g, {})[qargs] = _props(err, dur)
    for g, entries in by_name.items():
        if g not in _IBM_OPS:
            raise ValueError(f"{prof.path}: no Qiskit operation known for gate '{g}'")
        T.add_instruction(_IBM_OPS[g](), entries, name=g)
    meas = {(q,): _props(e, d) for q, (e, d) in prof.measure.items() if _keep(e, filter_faulty) and q not in isolate}
    T.add_instruction(Measure(), meas, name="measure")
    return T


def _ionq_target(prof: Profile) -> Target:
    from qiskit_ionq import GPI2Gate, GPIGate, MSGate, ZZGate, add_equivalences
    add_equivalences()  # registers U -> GPi/GPi2 and CX -> MS / ZZ in Qiskit's equivalence library
    qprops = [QubitProperties(t1=prof.t1[q], t2=prof.t2[q]) for q in range(prof.num_qubits)]
    T = Target(description=prof.name, num_qubits=prof.num_qubits, qubit_properties=qprops)
    one_q = {g: {} for g in prof.native_gates if g in IONQ_1Q}
    two_q = {g: {} for g in prof.native_gates if g in IONQ_2Q}
    for (g, qargs), (err, dur) in prof.gates.items():
        (one_q if len(qargs) == 1 else two_q)[g][qargs] = _props(err, dur)
    phi = Parameter("phi")
    if "gpi" in one_q:
        T.add_instruction(GPIGate(phi), one_q["gpi"], name="gpi")
    if "gpi2" in one_q:
        T.add_instruction(GPI2Gate(phi), one_q["gpi2"], name="gpi2")
    if "ms" in two_q:
        T.add_instruction(MSGate(Parameter("phi0"), Parameter("phi1"), Parameter("theta")), two_q["ms"], name="ms")
    if "zz" in two_q:
        T.add_instruction(ZZGate(Parameter("theta")), two_q["zz"], name="zz")
    T.add_instruction(Measure(), {(q,): _props(e, d) for q, (e, d) in prof.measure.items()}, name="measure")
    return T
