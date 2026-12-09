# ESP scalability and reliability: initial audit

Date: 2026-12-09. Read-only audit of the repository state at commit `360da80` (branch `main`).
No source code was modified and no simulations were run. All numbers below come from the
existing CSV files plus one read-only log-space recomputation of the zero-ESP rows (described
in section 5).

## 1. Current ESP implementation

Two implementations exist and were verified to agree exactly (relative tolerance 1e-9) on 132
circuit/backend/level combinations covering every circuit family and every backend.

### 1.1 Reference implementation: `ef_esp_metrics.py`

    EF  = prod over gates and measurements of (1 - error)
    ESP = EF * prod over active qubits q of exp(-idle_q / min(T1_q, T2_q))
    idle_q = total_duration - active_time_q

- Input is an already-compiled circuit on physical qubits and a qiskit `Target`.
- Measurements are added automatically on the active qubits only (`_ensure_measurements`).
  Qubits the circuit never touches contribute neither readout error nor idle decay.
- `total_duration` is `QuantumCircuit.estimate_duration(target)`, the ASAP critical path.
  `active_time_q` is the sum of the durations of the qubit's own gates and its measurement.
- `barrier` and `delay` are skipped. Any instruction that is not 1- or 2-qubit raises.
- Validation: errors must be in [0, 1], durations non-negative, T1/T2 positive, negative idle
  time raises, and the result must satisfy 0 <= ESP <= EF <= 1.
- Arithmetic is in **linear space** (a running float64 product). No rounding by default.

### 1.2 Fast implementation: `compute_esp_all_levels.py`

- Reads the compiled QASM 3 files with a line parser (the qiskit parser needs about 1 ms per gate
  and the compiled set holds 2.7 billion gates), looks up per-gate (error, duration) in
  per-backend tables, and computes the ASAP critical path itself.
- Arithmetic is in **log space** (`log1p(-error)` summed, idle/decay summed), then `exp` at the
  end. A gate with error >= 1 sets `log_ef = -inf`, giving exactly 0.
- Because the final `exp` is still a float64, this path underflows at the same place as the
  reference path: any true ESP below about 5e-324 is stored as 0, and values between
  5e-324 and 2.2e-308 are stored as denormals (833 such rows exist).
- The **log-space value is computed but not saved**. Only `EF` and `ESP` in linear form reach
  `esp_all_levels.csv`. This is the single most important limitation for a scalability study
  (section 5).

### 1.3 Other implementation notes

- `min(T1, T2)` is used as the decay time for every qubit. No distinction between amplitude and
  phase damping, no dependence on the qubit state.
- Idle time is "everything that is not the qubit's own gates", including time before the qubit's
  first gate. For a qubit still in |0>, T1 decay during that initial wait does not physically
  matter; the formula charges it anyway.
- Crosstalk, state-dependent readout error, and leakage are not modelled.
- A faulty gate (calibration error = 1.0) makes EF and ESP exactly 0 regardless of the rest of
  the circuit. The transpiler does not avoid such edges (section 5.2).
- Gate durations and errors are taken from the fake backend's `Target`; `rz` has zero error and
  zero duration on all backends.

## 2. Existing datasets and results

| File | Rows | Content |
|---|---|---|
| `circuits/` (not in git) | 21,113 | OpenQASM 3 circuits: 17,753 random plus 480 each of 7 structured families |
| `transpiled/<backend>_level<L>/` (not in git) | 21,113 x 32 | Compiled circuits for 8 backends x levels 0-3, each folder with a `metrics.csv` |
| `esp_all_levels.csv` (not in git) | 675,616 | EF, ESP, gate counts, depth, duration per circuit/backend/level |
| `esp_all_levels_wide.csv` (not in git) | 21,113 | ESP per backend/level as columns |
| `circuit_features.csv` | 21,113 | 50 features of the original circuits |
| `best_esp_with_features.csv` | 21,113 | Features plus best ESP and level per backend (7 backends, Nighthawk excluded) |
| `features_best_esp.csv` | 21,113 | Features plus one best backend / level / ESP |
| `ef_esp_simulation_results.csv` | 360 | EF, ESP and Hellinger fidelity from noisy Aer simulation (30 circuits x 3 backends x 4 levels) |
| `calib_fake_hanoi.json`, `calib_fake_brisbane.json` | - | Saved calibration snapshots |

Backends: FakeHanoiV2 (27q Falcon r5.11, 2025-02), FakeBrisbane (127q Eagle r3, 2025-02),
FakeSherbrooke (127q Eagle r3, 2025-02), FakeStrasbourg (127q Eagle r3, 2026-04), FakeTorino
(133q Heron r1, 2025-02), FakeFez (156q Heron r2, 2025-02), FakeBoston (156q Heron r3, 2026-04),
FakeNighthawk (120q, 2025-12, placeholder calibration, dropped from the final tables).

Simulation experiment (`simulate_ef_esp_vs_noise.py`, `evaluate_ef_esp_results.py`):
Hanoi, Brisbane, Nighthawk; 30 circuits of 2-12 qubits and original depth up to 100; 10,000
shots; AerSimulator noise model built with `AerSimulator.from_backend` from the same fake
backend. Results: Spearman rank correlation with Hellinger fidelity 0.918 (EF) and 0.916 (ESP);
best-device selection accuracy 90.0% (EF) and 90.8% (ESP); MAE 0.229 (EF) and 0.301 (ESP).

## 3. Ranges covered

### 3.1 Original circuits (`circuit_features.csv`)

| Quantity | min | 25% | median | 75% | 95% | max |
|---|---|---|---|---|---|---|
| qubits | 2 | 8 | 14 | 20 | 24 | 25 |
| depth | 2 | 43 | 116 | 248 | 492 | 1,171 |
| gates | 2 | 206 | 699 | 1,555 | 4,508 | 9,511 |
| two-qubit gates | 0 | 34 | 175 | 522 | 1,512 | 4,725 |
| three-qubit gates | 0 | 0 | 0 | 10 | 72 | 307 |

Structured families are small (median 13 to 110 gates, depth up to 72). The random family
supplies all of the deep and gate-heavy circuits (median 936 gates, max 9,511; depth up to 1,171).
Qubit counts are uniform across 2-25 in every family.

### 3.2 Compiled circuits (`transpiled/*/metrics.csv`)

| Backend (level 0 / level 3) | median gates | max gates | max 2q gates | median duration (us) | max duration (us) |
|---|---|---|---|---|---|
| Hanoi | 2,810 / 2,076 | 57,658 / 51,688 | 33,482 / 24,679 | 191 / 120 | 4,046 / 3,358 |
| Brisbane | 15,571 / 5,170 | 376,434 / 159,301 | 36,590 / 25,326 | 458 / 219 | 7,662 / 5,335 |
| Sherbrooke | 15,705 / 5,267 | 375,522 / 165,424 | 36,590 / 25,326 | 381 / 182 | 6,603 / 4,410 |
| Strasbourg | 15,828 / 5,243 | 384,306 / 171,810 | 36,590 / 25,326 | 458 / 220 | 7,654 / 5,362 |
| Torino | 7,101 / 3,333 | 153,394 / 93,092 | 36,998 / 25,440 | 65 / 34 | 1,252 / 905 |
| Fez | 7,119 / 3,361 | 153,808 / 93,654 | 37,136 / 25,532 | 66 / 33 | 1,123 / 821 |
| Boston | 7,119 / 3,349 | 153,808 / 93,153 | 37,136 / 25,534 | 64 / 31 | 1,060 / 777 |

Compiled durations on the Eagle backends reach 5 to 8 ms against T2 medians of 120 to 170 us,
so the idle-decay term alone can reach exp(-50) per qubit. Compiled two-qubit counts reach
37,000, so at a 1% error the gate term alone is exp(-370).

The 7-backend comparison covers 84,452 (circuit, level) combinations.

## 4. How often ESP is zero or near zero

Over all 675,616 rows (8 backends x 4 levels x 21,113 circuits):

| Threshold | rows | share |
|---|---|---|
| ESP == 0 | 68,828 | 10.2% |
| ESP < 1e-300 | 70,153 | 10.4% |
| ESP < 1e-100 | 101,596 | 15.0% |
| ESP < 1e-16 | 228,691 | 33.9% |
| ESP < 1e-6 | 322,443 | 47.7% |
| ESP < 1e-3 | 388,840 | 57.6% |
| ESP < 0.1 | 477,877 | 70.7% |
| ESP >= 0.5 | 126,694 | 18.8% |

By backend (rows out of 84,452 each):

| Backend | ESP == 0 | EF == 0 | ESP < 1e-16 | ESP < 1e-6 | ESP >= 0.5 |
|---|---|---|---|---|---|
| Hanoi | 20,998 | 20,572 | 43,650 | 53,451 | 12,169 |
| Sherbrooke | 20,204 | 19,433 | 44,772 | 54,289 | 11,532 |
| Brisbane | 8,905 | 7,338 | 39,491 | 51,062 | 11,224 |
| Strasbourg | 5,645 | 289 | 38,915 | 50,721 | 11,717 |
| Torino | 6,753 | 6,753 | 21,857 | 35,166 | 14,783 |
| Fez | 6,297 | 6,297 | 23,290 | 35,634 | 17,142 |
| Boston | 0 | 0 | 9,372 | 21,955 | 24,629 |
| Nighthawk | 26 | 26 | 7,344 | 20,165 | 23,498 |

By optimization level: level 0 holds 53,408 of the 68,828 exact zeros (78%). Levels 2 and 3
hold 2,795 and 2,066.

By qubit count (all backends and levels): median ESP is 0.96 at 2 qubits, 0.39 at 5, 0.011 at
8, 1e-4 at 10, 3e-6 at 12, and **exactly 0 from 13 qubits upward**. The fraction of rows below
1e-16 rises from 0 at 2-3 qubits to 0.30 at 12 qubits and 0.65 at 25 qubits. The fraction of
exact zeros rises from 0 to 0.25 at 25 qubits.

By family: the structured families have 6 to 9% exact zeros and medians of 0.26 to 0.74
(except qft_like 0.009 and qpe_like 0.004). The random family has 10.7% exact zeros, 54% below
1e-6, and a median ESP of 2e-8.

Effect on ranking (7 backends, Nighthawk excluded, 84,452 combinations):

- 17,222 combinations (20%) have two or more backends tied at exactly 0. Among those backends
  the ranking is undefined. The share grows from 0 at 2-8 qubits to 22% at 9 qubits and 42% at
  24-25 qubits.
- 9,325 combinations (11%) have a winner whose ESP is below 1e-16; 21,718 (26%) below 1e-6.
- 2,266 combinations have every backend except the winner at 0, so only first place is defined.
- The best-to-second-best ESP ratio has median 26 and 75th percentile 4e6: when ESP is small,
  the ranking is decided by enormous relative gaps between tiny numbers, which are not
  validated by any simulation.

Decay contribution: the ratio ESP / EF (the pure idle-decay factor) has median 0.01 and 25th
percentile 0. For half of all rows the decay term removes 99% or more of EF.

## 5. Underflow versus genuine zero

### 5.1 Method

For every one of the 68,828 rows with ESP == 0, the compiled circuit was re-read with the
existing `read_gates` and calibration tables from `compute_esp_all_levels.py`, and three
quantities were computed in log10 space without ever forming the product: the number of
gate instances with calibration error >= 1 that the circuit uses, log10(EF) excluding those
gates, and log10 of the decay factor. Script and output are in the session scratchpad, not in
the repository.

### 5.2 Result

| Class | rows | share of zeros |
|---|---|---|
| Genuine zero: circuit uses at least one gate with calibration error 1.0 | 60,708 | 88.2% |
| Float64 underflow: no faulty gate, true log10(ESP) below -323.3 | 8,120 | 11.8% |

No row had EF == 0 for any reason other than a faulty gate: the smallest positive EF in the
dataset is 1.8e-195, far above the float limit. Every EF == 0 is a calibration artefact.

Underflow rows: true log10(ESP) ranges from -324 to -1552 (median -438). In 5,939 of the 8,120
rows the decay term alone is below the float limit; in the other 2,181 only the combination
of EF and decay crosses it. These rows have 12,000 to 384,000 compiled gates and durations of
0.5 to 7.7 ms. Strasbourg accounts for 5,356 of the 8,120 (its T2 median of 119 us is the
lowest of the Eagle devices), Brisbane 1,567, Sherbrooke 771, Hanoi 426. Boston, Fez, Torino
and Nighthawk have no underflow at all because their durations are 5 to 7 times shorter.

Genuine zeros by backend: Hanoi 20,572, Sherbrooke 19,433, Brisbane 7,338, Torino 6,753, Fez
6,297, Strasbourg 289, Nighthawk 26, Boston 0.

Faulty-gate inventory in the calibration snapshots (gate instances with error = 1.0):

| Backend | faulty two-qubit gate instances | faulty single-qubit gate instances |
|---|---|---|
| Hanoi | 2 (`cx` on one edge, both directions) | 0 |
| Brisbane | 1 (`ecr`) | 0 |
| Sherbrooke | 9 (`ecr`) | 0 |
| Strasbourg | 2 (`ecr`) | 3 (`id`, `sx`, `x` on one qubit) |
| Torino | 22 (`cz`) | 0 |
| Fez | 14 (`cz`) | 0 |
| Boston | 2 (`cz`) | 3 (one qubit) |
| Nighthawk | 0 | 3 (one qubit) |

Observations:

- A single faulty edge on the 27-qubit Hanoi makes 24% of all Hanoi rows exactly 0, because
  qiskit's layout and routing passes do not treat an error of 1.0 as forbidden; they use the
  coupling map only. 50,547 of the 60,708 genuine zeros are at level 0 (trivial layout, basic
  routing), where no error-aware layout is attempted.
- The number of faulty-gate uses per zero row has median 105 and max 6,721. These are not
  marginal cases where one unlucky gate was picked; the transpiler routes straight through the
  faulty edge repeatedly.
- 4,677 of the genuine-zero rows would have ESP above 1e-3 if the faulty gates were simply
  counted at the backend's median error instead of 1.0. Those circuits are good candidates
  for that backend and the current score hides them.
- Whether an error of exactly 1.0 means "measured as useless" or "not calibrated" is not
  recorded in the snapshot. Treating both as a hard zero is a modelling choice, not a
  measurement.
- Boston's zero exact-zero count is therefore partly because the transpiler happened to avoid
  its two faulty edges and one faulty qubit, not only because of its lower errors.

### 5.3 Consequence for the scalability question

For circuits of 13 qubits and more the median stored ESP is 0 on every backend. Above that
point the stored values can no longer rank devices for the majority of circuits, for two
distinct reasons that need separate fixes: calibration-driven exact zeros (88%) and
float64 underflow (12%). Both are avoidable at the representation level by keeping the
log-space value, which the fast implementation already computes but discards.

## 6. What can be reused

Directly reusable:

- `ef_esp_metrics.py` as the reference definition and as a cross-check for any variant.
- `compute_esp_all_levels.py`: the line parser (`read_gates`), the per-backend calibration
  tables (`calibration_tables`), the ASAP critical-path computation, and the `--check` mode
  that verifies against the reference. The internal log-space quantities (`log_ef`,
  `log_esp`, per-qubit idle times) are exactly what a scalability study needs; they only need
  to be exported.
- The 32 compiled folders (102 GB) and their `metrics.csv` files: compiled depth, gate counts,
  duration and physical qubits for every combination, so no transpilation needs to be repeated.
- `esp_all_levels.csv`: ESP and EF for all 675,616 combinations, usable as is wherever
  ESP > 1e-300, and as the index of which rows need log-space recomputation.
- `circuit_features.csv`: 50 per-circuit features.
- `simulate_ef_esp_vs_noise.py`: scheduling with delays, consistent measurements, ideal versus
  noisy Aer runs, resumable CSV output. Any new validation on larger circuits can start from
  its `evaluate` and `run` functions.
- `evaluate_ef_esp_results.py`: MAE, Spearman and selection accuracy with breakdowns by size,
  tier, level and backend.
- `calibration_data.py`: enumerating fake backends and extracting their calibration tables.
- `esp_breakdown.py`: per-qubit idle and decay breakdown for a single circuit, useful for
  explaining individual outliers.

Reusable with caution:

- `ef_esp_simulation_results.csv` (360 rows): valid as a small-circuit anchor (2-12 qubits,
  depth <= 100), but it does not cover the regime where ESP collapses (section 7).
- `best_esp_with_features.csv` and `features_best_esp.csv`: the `best_backend` column is
  Boston for 99.5% of circuits, so it carries almost no information about device choice.

## 7. Limitations of the existing validation

### 7.1 Backend choice

- **Dominance by one snapshot.** With all 7 backends, Boston wins 21,010 of 21,113 circuits;
  with Hanoi and Brisbane only, Hanoi wins 63%. The "best device" is decided by which
  snapshot has the lowest two-qubit error (Boston's median 0.0013 versus 0.0078 to 0.0117 on
  the Falcon and Eagle devices), not by circuit structure. Selection accuracy on such a label
  is uninformative: a constant predictor scores 99.5%.
- **Snapshot dates span 2024 to 2026** and generations span Falcon, Eagle and Heron. The
  comparison mixes technology generations with calibration-day effects.
- **Nighthawk's calibration is a placeholder** (IBM warns on load). It was dropped from the
  final tables but is still present in `esp_all_levels.csv` and in the 360-row simulation.
- **Faulty-gate handling** (section 5) means Hanoi and Sherbrooke are penalised on 24% of
  rows by a transpiler artefact, not by device quality.
- The simulation experiment used only Hanoi, Brisbane and Nighthawk, so the Heron devices
  that win the dataset were never validated against simulation.

### 7.2 Circuit coverage of the validation

- The simulation covers 2-12 qubits and original depth <= 100 (compiled gates <= 11,431).
  The dataset goes to 25 qubits, depth 1,171 and 384,000 compiled gates. The regime in which
  ESP becomes 0 or ties (13 qubits and up) is entirely outside the validated range.
- 17 of 360 simulations fell back to statevector sampling because routing spread the circuit
  over more than 14 physical qubits; density-matrix simulation of the dataset's larger
  circuits is not feasible with the current approach. Any extension to 13-25 qubits needs a
  different validation instrument (for example Clifford or matrix-product-state simulation
  on selected families, or sub-circuit benchmarks).

### 7.3 Hellinger fidelity as ground truth

- **Not independent of ESP.** The Aer noise model is built by `AerSimulator.from_backend` from
  the same fake backend calibration (gate errors, readout errors, T1/T2) that ESP reads. The
  experiment tests whether the ESP formula summarises the noise model well, not whether ESP
  predicts hardware behaviour. Agreement is expected by construction; disagreement would
  indicate formula error, not hardware insight.
- **Floor for random circuits.** The ideal output of a random circuit is close to a
  Porter-Thomas distribution. A fully depolarised (uniform) output has Hellinger fidelity
  pi/4 = 0.785 against it, before sampling noise. The data shows exactly this: rows with
  ESP < 1e-16 still have Hellinger fidelity 0.21 to 0.78 (median 0.51), and rows with
  ESP < 1e-6 at 8-9 qubits have median 0.77. Hellinger fidelity therefore cannot
  distinguish "slightly noisy" from "completely scrambled" for random circuits, which is
  precisely the regime of interest.
- **Scale mismatch.** ESP spans 100+ orders of magnitude; Hellinger fidelity spans 0.2 to 1.0.
  MAE is dominated by this mismatch (0.23 to 0.30 for both metrics) and says nothing about
  ranking. Only the rank-based measures (Spearman, selection accuracy) are meaningful, and
  those were computed on linear ESP, where ties at 0 (10 rows, all Hanoi) were broken
  arbitrarily.
- **Ideal reference.** The ideal distribution is the noise-free run of the same compiled
  circuit, so compilation is treated as exact and only noise is measured. That is the right
  choice for ESP, but it means Hellinger fidelity cannot see routing or synthesis mistakes.
- **Shot noise.** With 10,000 shots and up to 4,096 outcomes, the sampling floor of Hellinger
  fidelity between two samples of the same distribution is well below 1 for the 12-qubit
  circuits; the experiment did not measure this floor.
- **One seed.** Both the transpiler and the simulator use a fixed seed, so there is no
  estimate of variance.

### 7.4 ESP definition itself (not yet validated)

- Idle time before a qubit's first gate is charged although the qubit is still in |0>.
- `min(T1, T2)` ignores that T2 limits only superposition states and T1 only excited
  populations.
- The formula multiplies per-qubit decay factors as if errors were independent; for
  large circuits the product form is what drives the collapse to 0, independent of whether
  the real failure probability saturates at 1.
- ESP and EF rank backends identically in 119 of 120 simulated cases, so the idle-decay term
  has not yet shown any measurable benefit in the validated range. Its influence (median 99%
  reduction of EF) is large exactly where it is unvalidated.

## 8. Summary of findings

1. Both ESP implementations are consistent and correct with respect to the stated formula.
2. Stored ESP is exactly 0 in 10.2% of all rows and below 1e-16 in 33.9%. From 13 qubits
   upward the median stored ESP is 0 on every backend.
3. 88% of exact zeros are genuine under the formula: the compiled circuit uses a gate whose
   calibration error is 1.0, and the transpiler does not avoid such gates. 12% are float64
   underflow of true values between 1e-324 and 1e-1552. The log-space values exist in the
   fast implementation but are not saved.
4. Zero ties make the device ranking undefined for 20% of (circuit, level) combinations,
   rising to 42% at 24-25 qubits.
5. The existing validation (360 noisy simulations, 2-12 qubits) agrees with ESP at Spearman
   0.92, but it uses the same calibration as ESP for its noise model, it never reaches the
   collapse regime, and Hellinger fidelity has a floor of about 0.785 for scrambled random
   circuits that masks exactly the differences a scalability study needs to see.
6. Device labels are dominated by a single snapshot (Boston 99.5%), so best-device accuracy
   is not a usable figure of merit for the current backend set.

## 9. Open questions for the next step (no proposals made here)

- Should calibration error = 1.0 be treated as a hard zero, as "unknown", or should the
  transpiler be made to avoid those edges before scoring?
- What is the right validation instrument for 13-25 qubit circuits, given that density-matrix
  simulation stops at about 14 qubits and Hellinger fidelity saturates for random circuits?
- Should the figure of merit be reported and compared in log space, and should ranking
  metrics be computed on the log value with explicit tie handling?
- Which backend subsets give a non-degenerate device-selection problem (same generation,
  same snapshot date)?
