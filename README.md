# QPU-Prediction-For-Quantum-Circuits

Compute the expected fidelity (EF) and estimated success probability (ESP) of quantum circuits
compiled to IBM fake backends, and build a per-circuit table of features and best ESP per device.

All calibration data comes from the offline fake backends shipped with `qiskit-ibm-runtime`.
No real hardware is used.

## Formulas

    EF  = prod over gates and measurements of (1 - error)
    ESP = EF * prod over active qubits of exp(-idle_time / min(T1, T2))

`idle_time` is the circuit duration minus the time the qubit spends in its own gates.

## Setup

    uv venv .venv --python 3.12
    uv pip install qiskit qiskit-ibm-runtime qiskit-aer pandas

Put the OpenQASM 3 circuits in `circuits/` (not tracked in git).

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Transpile every circuit at optimization levels 0-3 | `transpile_all_circuits.py -n 0 -b FakeHanoiV2 FakeBrisbane ...` | `transpiled/<backend>_level<L>/` |
| 2. ESP and EF for every compiled circuit | `compute_esp_all_levels.py --wide` | `esp_all_levels.csv` |
| 3. Features of every original circuit | `extract_circuit_features.py` | `circuit_features.csv` |
| 4. Best level per device, joined with features | `best_esp_with_features.py` | `best_esp_with_features.csv` |
| 5. Features plus one best device / level / ESP | `features_best_esp.py` | `features_best_esp.csv` |

Steps 2 to 5 take minutes. Step 1 takes about 5 hours per backend for 21k circuits.

## Other scripts

- `calibration_data.py`: list fake backends, read and save their calibration data.
- `ef_esp_metrics.py`: reference EF / ESP functions on a qiskit circuit and backend target.
- `esp_breakdown.py`: step-by-step ESP breakdown of one compiled circuit.
- `simulate_ef_esp_vs_noise.py`, `evaluate_ef_esp_results.py`: experiment comparing EF and ESP
  against noisy Aer simulation (results in `ef_esp_simulation_results.csv`).

## Backends used

Hanoi, Brisbane, Sherbrooke, Strasbourg, Torino, Fez, Boston. Nighthawk was dropped because its
calibration values are placeholders.
