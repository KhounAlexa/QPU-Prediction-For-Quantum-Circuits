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

## Direct-ESP QPU selector (prototype, branch `prototype/direct-esp-selector`)

A heuristic selector that recommends a QPU for one input circuit by compiling it for every
candidate device and computing ESP directly from the stored calibration profiles. No model, no
database, no hardware execution. Code in `direct_esp_selector/`, profiles in `qpu_profiles/`,
tests in `tests/`, sample circuits in `sample_circuits/`, results and the findings report in
`results/direct_esp_selector/` and `prototype_report.md`.

    uv venv .venv --python 3.12
    uv pip install qiskit qiskit-ibm-runtime qiskit-aer qiskit-ionq pandas numpy pytest qiskit-qasm3-import
    .venv/bin/python -m direct_esp_selector.build_profiles          # (re)export the IBM profiles
    .venv/bin/python -m direct_esp_selector.make_sample_circuits     # sample circuits
    .venv/bin/python -m direct_esp_selector.cli sample_circuits/qft_8q.qasm --out results/direct_esp_selector
    .venv/bin/python -m pytest tests -q

CLI options: `--levels 2 3` (IBM Qiskit levels, default O2+O3), `--ionq-levels 2` (IonQ, default O2
with and without the qiskit-ionq rewrite pass), `--qpus` (subset of profiles), `--filter-faulty`
(compile against a target with the error-1.0 entries removed), `--no-equiv`, `--out`, `--tag`.

Pipeline per circuit: load OpenQASM 2/3 -> width, depth, gate counts -> per device: compatibility
(qubit count, unsupported or opaque operations, control flow, mid-circuit measurement on IonQ) ->
compile (IBM: Qiskit O2 and O3, seed 42; IonQ: Qiskit O2 to GPi/GPi2/MS or GPi/GPi2/ZZ with and
without the qiskit-ionq native rewrite passes) -> native-gate check and, up to 10 active qubits,
unitary equivalence check -> log-space ESP -> best configuration per QPU -> rank by log10 ESP.
Output: terminal table, `<circuit>_ranking.csv` and `<circuit>.json` (all configurations, timings,
profile snapshot hashes, incompatible and unscorable devices with reasons).

Scoring status: `ok`, `underflow` (ESP is 0.0 in float64 but log10 ESP is finite and used for
ranking), `calibration_zero` (a used gate has error 1.0, the formula gives exactly 0), `unscorable`
(a used entry has no calibration; nothing is substituted).

Profiles: `qpu_profiles/superconducting/fake_*.json` are exact per-qubit, per-gate exports of the
qiskit-ibm-runtime fake backends (`values_are: individual`); `qpu_profiles/trapped_ion/ionq_*.json`
hold the published device-wide averages of IonQ Aria-1 and Forte-1 with a source for every number,
the list of unpublished fields and the assumptions used (`values_are: average`). Every profile
carries a snapshot hash that is checked on load; the compile Target is built from the loaded
profile, so compilation and scoring always see the same snapshot.

### Validation against Aer noise simulations (`validation/`)

A small experiment that compares the selector's ESP ranking with the Hellinger fidelity of Qiskit
Aer noise simulations of the selected compilation on every profile (18 GHZ, QFT, QAOA and random
circuits of 2 to 10 qubits; 10,000 shots; seeds 1, 2, 3; exact ideal distributions). IBM profiles
use `NoiseModel.from_backend` of the same fake-backend snapshot; IonQ profiles use Aer's device
model applied to the profile figures. The noise models are built from the same calibration data
the ESP uses, so this is a consistency check, not hardware validation. Report:
`validation_report.md`; results: `results/direct_esp_validation/`.

    .venv/bin/python -m validation.make_circuits                      # circuits -> validation/circuits/
    .venv/bin/python -m validation.run_validation                     # ~10 min; rows.csv, per_circuit.csv, summary.json
    .venv/bin/python -m validation.analyze                            # metrics.json, tables.md
    .venv/bin/python -m pytest tests/test_validation.py -q
