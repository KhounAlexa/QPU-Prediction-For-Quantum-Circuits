
# Superconducting device class (IBM device)
import inspect
from qiskit_ibm_runtime import fake_provider
import json
import pandas as pd
from qiskit_ibm_runtime.models.exceptions import BackendPropertyError


def processor_name(backend) -> str:
    """'Eagle r3', 'Falcon r5.11 (H)', or 'n/a' for old fakes without the field."""
    pt = getattr(backend.configuration(), "processor_type", None)
    if not pt:
        return "n/a"
    name = f"{pt.get('family', '?')} r{pt.get('revision', '?')}"
    if pt.get("segment"):
        name += f" ({pt['segment']})"
    return name


def list_fake_backends():
    rows = []
    for name, cls in inspect.getmembers(fake_provider, inspect.isclass):
        if not name.startswith("Fake") or "Base" in name or name.endswith("V1"):
            continue
        try:
            b = cls()
            props = b.properties()
            if props is None:
                continue
            rows.append((
                b.num_qubits, name, b.name,
                str(props.last_update_date)[:10],
                processor_name(b),
                len(b.target.operation_names),
            ))
        except Exception:
            continue

    print(f"{'qubits':>6}  {'class':<22} {'name':<20} {'calib date':<11} {'processor':<20} ops")
    for n, cls_name, bname, date, proc, n_ops in sorted(rows):
        print(f"{n:6d}  {cls_name:<22} {bname:<20} {date:<11} {proc:<20} {n_ops}")
    print(f"\n{len(rows)} fake backends with calibration data")


def get_backend(name: str = "FakeHanoiV2"):
    """Instantiate a fake backend by class name, e.g. 'FakeBrisbane'."""
    return getattr(fake_provider, name)()


from qiskit_ibm_runtime.models.exceptions import BackendPropertyError


def _qubit_param(props, q, name, scale=1.0):
    """Return a qubit property value scaled, or None if this backend doesn't report it."""
    try:
        return props.qubit_property(q, name)[0] * scale
    except BackendPropertyError:
        return None


def get_qubit_calibration(backend) -> pd.DataFrame:
    """One row per qubit. Columns the backend doesn't report come back as NaN."""
    props = backend.properties()
    rows = []
    for q in range(backend.num_qubits):
        rows.append({
            "qubit":             q,
            "T1_us":             _qubit_param(props, q, "T1", 1e6),
            "T2_us":             _qubit_param(props, q, "T2", 1e6),
            "frequency_GHz":     _qubit_param(props, q, "frequency", 1e-9),
            "anharmonicity_GHz": _qubit_param(props, q, "anharmonicity", 1e-9),
            "readout_error":     _qubit_param(props, q, "readout_error"),
            "prob_meas0_prep1":  _qubit_param(props, q, "prob_meas0_prep1"),
            "prob_meas1_prep0":  _qubit_param(props, q, "prob_meas1_prep0"),
            "readout_length_ns": _qubit_param(props, q, "readout_length", 1e9),
        })
    return pd.DataFrame(rows).set_index("qubit")

def _gate_param(props, gate, qubits, name):
    """Return a gate parameter value, or None if the backend doesn't report it."""
    try:
        return props.gate_property(gate, qubits, name)[0]
    except BackendPropertyError:
        return None


def get_gate_calibration(backend) -> pd.DataFrame:
    """One row per calibrated gate instance: gate, qubits, error, duration."""
    props = backend.properties()
    rows = []
    for g in props.gates:
        err = _gate_param(props, g.gate, g.qubits, "gate_error")
        dur = _gate_param(props, g.gate, g.qubits, "gate_length")
        rows.append({
            "gate":        g.gate,
            "qubits":      tuple(g.qubits),
            "error":       err,
            "duration_ns": dur * 1e9 if dur is not None else None,
        })
    return pd.DataFrame(rows)


def get_device_info(backend) -> dict:
    """Static device metadata: name, size, native gates, connectivity, calibration date."""
    props = backend.properties()
    return {
        "name":             backend.name,
        "num_qubits":       backend.num_qubits,
        "calibration_date": str(props.last_update_date),
        "native_gates":     list(backend.target.operation_names),
        "coupling_map":     list(backend.coupling_map.get_edges()),
    }


def get_calibration(backend) -> dict:
    """Everything in one dict, ready to dump to JSON."""
    return {
        **get_device_info(backend),
        "qubits": get_qubit_calibration(backend).to_dict(orient="index"),
        "gates":  get_gate_calibration(backend).to_dict(orient="records"),
    }


def save_calibration(backend, path: str | None = None) -> str:
    """Write the full calibration to JSON and return the file path."""
    path = path or f"calib_{backend.name}.json"
    with open(path, "w") as f:
        json.dump(get_calibration(backend), f, indent=2, default=str)
    return path


  

if __name__ == "__main__":
    # list_fake_backends()
    # backend = get_backend("FakeHanoiV2")
    # backend = get_backend("FakeNighthawk")
    backend = get_backend("FakeBrisbane")
    print(get_device_info(backend))
    print(get_qubit_calibration(backend).head())
    print(get_gate_calibration(backend).head())
    print("saved to", save_calibration(backend))