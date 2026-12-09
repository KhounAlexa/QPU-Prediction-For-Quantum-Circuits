# ESP scalability and reliability: initial audit

Revision 2, 2026-12-09. Read-only audit of the repository state at commit `360da80` (branch
`main`). No scoring code was modified and no simulations were run.

Revision 2 corrects seven points raised in review of revision 1: the median-ESP-by-qubit
claim (section 4), the underflow / calibration-zero distinction (section 5), ties at the top
versus ties among lower-ranked devices (section 4.3), the Porter-Thomas reference value
(section 7.3), recomputation with Nighthawk excluded throughout, a breakdown of Boston's
dominance (section 6), and reproducibility (section 0).

## 0. Reproducibility

Every number in this report is produced by two scripts, run from the repository root:

| Script | Reads | Writes | Runtime |
|---|---|---|---|
| `research/esp_investigation/scripts/classify_zeros.py` | `esp_all_levels.csv`, `transpiled/` | `research/esp_investigation/results/zero_rows_logspace.csv` | about 3.5 min on 13 cores |
| `research/esp_investigation/scripts/audit_stats.py` | `esp_all_levels.csv`, `circuit_features.csv`, `ef_esp_simulation_results.csv`, `transpiled/*/metrics.csv`, `zero_rows_logspace.csv` | `research/esp_investigation/results/audit_tables.md` | about 1 min |

`audit_tables.md` holds every table quoted below at full precision. Both scripts import only
the existing parser and calibration tables from `compute_esp_all_levels.py`; they do not
change any scoring code. `esp_all_levels.csv` and `transpiled/` are not in git (rebuildable
with `compute_esp_all_levels.py` and `transpile_all_circuits.py`), so `zero_rows_logspace.csv`
is committed as the intermediate result.

**Nighthawk is excluded from every statistic in this report** unless stated otherwise. Its
calibration is a placeholder (IBM warns on load). The analysed set is 7 backends x 4 levels x
21,113 circuits = 591,164 rows, and 84,452 (circuit, level) combinations for ranking.

## 1. Current ESP implementation

Two implementations exist and agree exactly (relative tolerance 1e-9) on 132
circuit/backend/level combinations covering every circuit family and backend.

### 1.1 Reference implementation: `ef_esp_metrics.py`

    EF  = prod over gates and measurements of (1 - error)
    ESP = EF * prod over active qubits q of exp(-idle_q / min(T1_q, T2_q))
    idle_q = total_duration - active_time_q

- Input: an already-compiled circuit on physical qubits plus a qiskit `Target`.
- Measurements are added on the active qubits only (`_ensure_measurements`). Untouched qubits
  contribute neither readout error nor idle decay.
- `total_duration` is `QuantumCircuit.estimate_duration(target)` (ASAP critical path);
  `active_time_q` is the sum of the qubit's own gate and measurement durations.
- `barrier` and `delay` are skipped; any instruction with more than two qubits raises.
- Validation: errors in [0, 1], durations >= 0, T1/T2 > 0, no negative idle time, and
  0 <= ESP <= EF <= 1.
- Arithmetic is in linear space (a float64 running product). No rounding by default.

### 1.2 Fast implementation: `compute_esp_all_levels.py`

- Reads compiled QASM 3 with a line parser (the qiskit parser needs about 1 ms per gate; the
  compiled set holds 2.7 billion gates), looks up (error, duration) per gate in per-backend
  tables, and computes the ASAP critical path itself.
- Arithmetic is in log space (`log1p(-error)` summed, idle/decay summed) with a single `exp`
  at the end. A gate with error >= 1 sets `log_ef = -inf`, giving exactly 0.
- The final `exp` is float64, so this path underflows at the same point as the reference:
  true ESP below about 5e-324 is stored as 0, and values between 5e-324 and 2.2e-308 are
  stored as denormals (833 rows).
- The log-space value is computed but not saved. Only linear `EF` and `ESP` reach
  `esp_all_levels.csv`.

### 1.3 Modelling choices visible in the code

- `min(T1, T2)` is used for every qubit regardless of its state.
- Idle time includes the wait before a qubit's first gate, although the qubit is still in |0>.
- Crosstalk, state-dependent readout error and leakage are not modelled.
- A gate whose calibration error is 1.0 makes EF and ESP exactly 0, whatever the rest of the
  circuit. The transpiler does not avoid such gates (section 5).
- `rz` has zero error and zero duration on all backends.

## 2. Existing datasets and results

| File | Rows | Content |
|---|---|---|
| `circuits/` (not in git) | 21,113 | OpenQASM 3: 17,753 random + 480 each of 7 structured families |
| `transpiled/<backend>_level<L>/` (not in git) | 21,113 x 32 | Compiled circuits for 8 backends x levels 0-3, each with `metrics.csv` |
| `esp_all_levels.csv` (not in git) | 675,616 | EF, ESP, counts, depth, duration per circuit/backend/level (8 backends) |
| `esp_all_levels_wide.csv` (not in git) | 21,113 | ESP per backend/level as columns |
| `circuit_features.csv` | 21,113 | 50 features of the original circuits |
| `best_esp_with_features.csv` | 21,113 | Features + best ESP and level per backend (7 backends) |
| `features_best_esp.csv` | 21,113 | Features + one best backend / level / ESP |
| `ef_esp_simulation_results.csv` | 360 | EF, ESP, Hellinger fidelity from noisy Aer simulation (30 circuits x Hanoi, Brisbane, Nighthawk x 4 levels) |
| `calib_fake_hanoi.json`, `calib_fake_brisbane.json` | - | Saved calibration snapshots |

Backends: FakeHanoiV2 (27q Falcon r5.11, snapshot 2025-02), FakeBrisbane (127q Eagle r3,
2025-02), FakeSherbrooke (127q Eagle r3, 2025-02), FakeStrasbourg (127q Eagle r3, 2026-04),
FakeTorino (133q Heron r1, 2025-02), FakeFez (156q Heron r2, 2025-02), FakeBoston (156q Heron
r3, 2026-04). FakeNighthawk (120q, 2025-12) has placeholder calibration and is excluded.

Simulation experiment (`simulate_ef_esp_vs_noise.py`, `evaluate_ef_esp_results.py`): 30
circuits of 2-12 qubits and original depth <= 100, all from the random family; 10,000 shots;
noise model from `AerSimulator.from_backend` on the same fake backend. On the 240 Hanoi and
Brisbane rows, Spearman correlation with Hellinger fidelity is 0.922 (EF) and 0.917 (ESP).
(Revision 1 quoted 0.918 / 0.916 and 90% selection accuracy over all 360 rows including
Nighthawk; selection accuracy is not recomputed here because with two backends it reduces
to a Hanoi-versus-Brisbane coin that the simulation covers for only 30 circuits.)

## 3. Ranges covered

### 3.1 Original circuits

| Quantity | min | 25% | median | 75% | 95% | 99% | max |
|---|---|---|---|---|---|---|---|
| qubits | 2 | 8 | 14 | 20 | 24 | 25 | 25 |
| depth | 2 | 43 | 116 | 248 | 492 | 840 | 1,171 |
| gates | 2 | 206 | 699 | 1,555 | 4,508 | 7,216 | 9,511 |
| two-qubit gates | 0 | 34 | 175 | 522 | 1,512 | 2,579 | 4,725 |
| three-qubit gates | 0 | 0 | 0 | 10 | 72 | 161 | 307 |

Structured families are small (median 13 to 110 gates, depth at most 72). All deep and
gate-heavy circuits are random (median 936 gates, max 9,511; depth up to 1,171). Qubit count is
uniform over 2-25 in every family.

### 3.2 Compiled circuits

| Backend (level 0 / level 3) | median gates | max gates | max 2q gates | median duration (us) | max duration (us) |
|---|---|---|---|---|---|
| Hanoi | 2,810 / 2,076 | 57,658 / 51,688 | 33,482 / 24,679 | 191 / 120 | 4,046 / 3,358 |
| Brisbane | 15,571 / 5,170 | 376,434 / 159,301 | 36,590 / 25,326 | 458 / 219 | 7,662 / 5,335 |
| Sherbrooke | 15,705 / 5,267 | 375,522 / 165,424 | 36,590 / 25,326 | 381 / 182 | 6,603 / 4,410 |
| Strasbourg | 15,828 / 5,243 | 384,306 / 171,810 | 36,590 / 25,326 | 458 / 220 | 7,654 / 5,362 |
| Torino | 7,101 / 3,333 | 153,394 / 93,092 | 36,998 / 25,440 | 65 / 34 | 1,252 / 905 |
| Fez | 7,119 / 3,361 | 153,808 / 93,654 | 37,136 / 25,532 | 66 / 33 | 1,123 / 821 |
| Boston | 7,119 / 3,349 | 153,808 / 93,153 | 37,136 / 25,534 | 64 / 31 | 1,060 / 777 |

Compiled durations on the Eagle devices reach 5-8 ms against T2 medians of 120-170 us, so the
decay term alone can reach exp(-50) per qubit. Compiled two-qubit counts reach 37,000, so at a
1% error the gate term alone is exp(-370).

## 4. How often ESP is zero or near zero (7 backends)

### 4.1 Overall and by backend

Over the 591,164 rows:

| Threshold | rows | share |
|---|---|---|
| ESP == 0 | 68,802 | 11.6% |
| ESP < 1e-300 | 70,127 | 11.9% |
| ESP < 1e-100 | 101,570 | 17.2% |
| ESP < 1e-16 | 221,347 | 37.4% |
| ESP < 1e-6 | 302,278 | 51.1% |
| ESP < 1e-3 | 357,624 | 60.5% |
| ESP < 0.1 | 430,278 | 72.8% |
| ESP >= 0.5 | 103,196 | 17.5% |

| Backend (84,452 rows each) | ESP == 0 | EF == 0 | ESP < 1e-16 | ESP < 1e-6 | ESP >= 0.5 |
|---|---|---|---|---|---|
| Hanoi | 20,998 | 20,572 | 43,650 | 53,451 | 12,169 |
| Sherbrooke | 20,204 | 19,433 | 44,772 | 54,289 | 11,532 |
| Brisbane | 8,905 | 7,338 | 39,491 | 51,062 | 11,224 |
| Strasbourg | 5,645 | 289 | 38,915 | 50,721 | 11,717 |
| Torino | 6,753 | 6,753 | 21,857 | 35,166 | 14,783 |
| Fez | 6,297 | 6,297 | 23,290 | 35,634 | 17,142 |
| Boston | 0 | 0 | 9,372 | 21,955 | 24,629 |

By level: level 0 holds 53,408 of the 68,802 exact zeros (78%); levels 2 and 3 hold 2,775 and
2,066.

### 4.2 By qubit count (correction of revision 1)

Revision 1 stated that the median ESP is "exactly 0 from 13 qubits upward". That was a
display artefact: the median had been printed with 6 decimals. The exact medians are small
but positive, and the share of exact zeros never exceeds 29%, so the median cannot be 0.

| qubits | exact zero % | median ESP | median log10 ESP (nonzero rows) | ESP < 1e-16 % | ESP < 1e-6 % | ESP >= 0.5 % |
|---|---|---|---|---|---|---|
| 2 | 0.0 | 0.95 | -0.02 | 0.0 | 0.0 | 91.7 |
| 4 | 0.0 | 0.56 | -0.25 | 0.1 | 4.2 | 51.9 |
| 6 | 0.0 | 0.14 | -0.85 | 6.0 | 21.5 | 37.0 |
| 8 | 4.1 | 4.0e-3 | -2.1 | 20.6 | 36.2 | 17.2 |
| 10 | 7.7 | 1.2e-5 | -4.0 | 31.4 | 46.3 | 12.3 |
| 12 | 7.8 | 1.5e-7 | -5.6 | 33.4 | 52.6 | 6.8 |
| 13 | 7.6 | 2.0e-9 | -7.3 | 37.0 | 57.8 | 6.1 |
| 15 | 7.2 | 1.4e-12 | -9.9 | 43.3 | 62.3 | 5.0 |
| 17 | 14.5 | 2.0e-17 | -10.8 | 50.7 | 67.5 | 4.2 |
| 20 | 21.4 | 1.5e-31 | -14.0 | 59.0 | 73.6 | 2.9 |
| 22 | 25.9 | 9.4e-49 | -19.4 | 65.9 | 77.9 | 2.3 |
| 25 | 28.6 | 6.1e-65 | -24.7 | 70.6 | 82.0 | 1.6 |

(All 24 qubit counts are in `audit_tables.md`.) The median ESP falls by roughly one order of
magnitude per added qubit up to 16 qubits and faster beyond, reaching 1e-65 at 25 qubits. The
exact-zero share is flat at 7-10% from 9 to 16 qubits (Hanoi's faulty edge, section 5), then
rises to 29% as the Eagle devices start to underflow.

By family: the structured families have 6.5-9.4% exact zeros and medians between 0.18 and
0.69, except qft_like (3.9e-3) and qpe_like (1.0e-3). The random family has 12.3% exact zeros,
57.6% below 1e-6 and a median of 1.5e-10.

Decay contribution: the ratio ESP / EF has median 3.3e-3 and 25th percentile 6.6e-16. For half
of all rows the decay term removes more than 99.7% of EF.

### 4.3 Ties: best-device selection versus full ranking (correction of revision 1)

Revision 1 reported "20% of combinations have two or more backends tied at 0" without saying
where in the ranking the tie sits. Separating the two cases over the 84,452 (circuit, level)
combinations:

| Situation | combinations | share |
|---|---|---|
| Best device tied exactly with the second (including both at 0) | 0 | 0% |
| Best within 1% of the second (near-tie, best device fragile) | 4,853 | 5.7% |
| Winner unique, but two or more lower-ranked devices tied at exactly 0 | 17,222 | 20.4% |
| Winner unique and every other device exactly 0 (only first place defined) | 2,266 | 2.7% |
| Winner's ESP below 1e-16 | 9,325 | 11.0% |
| Winner's ESP below 1e-6 | 21,718 | 25.7% |

So **best-device selection is always defined** in this dataset: no combination has its top two
devices tied, and none has all devices at 0. What breaks is the ranking below the winner: in
20% of combinations the lower part of the list contains an undefined block of devices at 0,
and in 2.7% nothing below first place is ordered at all. Lower-rank ties start at 9 qubits
(22%) and reach 42% at 24-25 qubits; "only first place defined" starts at 18 qubits and reaches
9-10% at 23-25 qubits.

The near-ties at the top concentrate on small circuits (65% of 2-4 qubit combinations have a
best/second ratio below 1.1, section 6). For large circuits the opposite holds: the ratio
between best and second-best has median 26 and 75th percentile 4e6, so the winner is decided
by very large relative gaps between very small numbers, none of which has been validated.

## 5. Underflow versus calibration-driven zero (correction of revision 1)

### 5.1 Two different mechanisms

Under the ESP formula a stored 0 arises in exactly two ways:

1. **Calibration zero.** The compiled circuit uses at least one gate instance whose
   calibration error is 1.0. Then one factor of the product is 0 and ESP is exactly 0 by
   definition. Computing in log space does not change this: `log1p(-1)` is `-inf`. **No finite
   ESP can be recovered for these rows** without changing the formula or the calibration.
2. **Float64 underflow.** No faulty gate is used, so the true ESP is a positive number, but it
   is smaller than about 5e-324 and the final product (or the final `exp` in the fast path)
   rounds to 0. Log-space computation recovers the true value exactly for these rows.

Revision 1 blurred the two by quoting a "what if the faulty gates had no error" value for the
first class. That value is a counterfactual, reported below only to show how much otherwise
viable circuits the calibration zeros hide; it is not an ESP.

### 5.2 Classification of the 68,802 zero rows

`classify_zeros.py` re-reads each zero row's compiled circuit, counts the gate instances with
error >= 1, and accumulates log10(EF) over the remaining gates plus log10 of the decay term.

| Class | rows | share of zeros | share of all rows |
|---|---|---|---|
| Calibration zero (faulty gate used) | 60,682 | 88.2% | 10.3% |
| Float64 underflow (no faulty gate, true log10 ESP < -323.3) | 8,120 | 11.8% | 1.4% |
| Unexplained | 0 | - | - |

By backend: calibration zeros Hanoi 20,572, Sherbrooke 19,433, Brisbane 7,338, Torino 6,753,
Fez 6,297, Strasbourg 289, Boston 0; underflow Strasbourg 5,356, Brisbane 1,567, Sherbrooke
771, Hanoi 426, Torino/Fez/Boston 0.

By level: calibration zeros 50,547 / 8,632 / 1,026 / 477 at levels 0 / 1 / 2 / 3; underflow
2,861 / 1,921 / 1,749 / 1,589.

No EF is ever 0 for any reason other than a faulty gate: the smallest positive EF in the
dataset is 1.8e-195, far above the float limit, and in no underflow row does the EF term alone
cross it.

### 5.3 Underflow rows

True log10(ESP) ranges from -324 to -1552 (median -438). In 5,939 of the 8,120 rows the decay
term alone is below the float limit; in 2,181 only the sum of the two terms is. These rows have
12,000 to 384,000 compiled gates and durations of 0.5 to 7.7 ms. Strasbourg dominates because
its T2 median (119 us) is the lowest of the Eagle devices; the Heron devices never underflow
because their durations are 5-7 times shorter. Keeping the log-space value (which the fast
path already computes) would make every one of these rows finite and rankable.

### 5.4 Calibration-zero rows

| Backend | faulty 2q gate instances (error = 1.0) | faulty 1q gate instances |
|---|---|---|
| Hanoi | 2 (`cx`, one edge in both directions) | 0 |
| Brisbane | 1 (`ecr`) | 0 |
| Sherbrooke | 9 (`ecr`) | 0 |
| Strasbourg | 2 (`ecr`) | 3 (`id`, `sx`, `x` on one qubit) |
| Torino | 22 (`cz`) | 0 |
| Fez | 14 (`cz`) | 0 |
| Boston | 2 (`cz`) | 3 (one qubit) |

- One faulty edge on the 27-qubit Hanoi zeroes 24% of all Hanoi rows: qiskit's layout and
  routing passes use the coupling map only and do not treat error = 1.0 as forbidden. 50,547
  of the 60,682 calibration zeros occur at level 0 (trivial layout, no error-aware placement).
- Faulty-gate uses per zero row: median 105, maximum 6,721. The transpiler routes through the
  faulty edge repeatedly; these are not single unlucky picks.
- Counterfactual only: if the faulty gates were given zero error, 4,672 of the 60,682 rows
  would have ESP above 1e-3 (median counterfactual log10 ESP is -55, so most would still be
  tiny). This quantifies how many viable circuit/device pairs the current calibration handling
  removes; it does not make those rows scorable under the present formula.
- Whether error = 1.0 in a snapshot means "measured as unusable" or "not calibrated" is not
  recorded. Treating both as a hard 0 is a modelling decision.
- Boston has no calibration zeros although its snapshot has two faulty edges and one faulty
  qubit; the transpiler happened not to use them. Its clean record is therefore partly luck of
  placement, not only lower error rates.

### 5.5 Consequence for the scalability question

Beyond about 8 qubits, stored ESP values are dominated by two separate failure modes that need
separate treatment: calibration zeros (10.3% of all rows, fixable only by changing how error =
1.0 is handled or by making the transpiler avoid such gates) and float64 underflow (1.4% of all
rows, fixable by storing the log-space value). Neither affects best-device selection in this
dataset (section 4.3), but both destroy the ordering of the remaining devices.

## 6. Boston's dominance, broken down (new in revision 2)

Two different headline numbers were quoted earlier and both are correct but measure different
things: Boston is the best device for 21,010 of 21,113 circuits (99.5%) when each circuit's
best level is taken per device (`features_best_esp.csv`), and for 80,320 of 84,452 (circuit,
level) combinations (95.1%) when the level is held fixed. The tables below use the second
definition. "Margin" is Boston's ESP divided by the best other device's ESP, for combinations
Boston wins.

| By level | Boston wins | margin median | margin < 1.1 | margin > 10 |
|---|---|---|---|---|
| 0 | 83.0% | 17 | 13.1% | 52.7% |
| 1 | 98.5% | 109 | 13.1% | 60.6% |
| 2 | 99.5% | 45 | 14.0% | 58.2% |
| 3 | 99.4% | 35 | 13.3% | 57.3% |

Level 0 is the only level where Boston loses often: Torino 2,420, Hanoi 719, Fez 443 wins.
At levels 2-3 Hanoi and Fez never or almost never win.

| By family | Boston wins | margin median | margin < 1.1 | margin > 10 |
|---|---|---|---|---|
| cnot_chain_rot | 100.0% | 1.23 | 30.1% | 2.6% |
| ghz_chain | 100.0% | 1.20 | 35.4% | 5.2% |
| layered_entangler | 99.6% | 1.08 | 58.6% | 1.8% |
| dj_like | 97.6% | 1.16 | 39.6% | 1.4% |
| qft_like | 98.1% | 6.5 | 11.4% | 47.6% |
| qpe_like | 95.8% | 11.1 | 12.0% | 52.2% |
| wstate_like | 94.8% | 1.75 | 15.4% | 5.5% |
| random | 94.6% | 250 | 10.2% | 65.9% |

For the shallow structured families Boston wins almost always but by a small margin (median
1.1-1.2, a third to a half of wins within 10%). For random, qft_like and qpe_like the margin is
one to several orders of magnitude.

| By qubits | Boston wins | margin median | margin < 1.1 | margin > 10 |
|---|---|---|---|---|
| 2-4 | 84.9% | 1.02 | 65.3% | 2.1% |
| 5-8 | 84.3% | 1.72 | 27.7% | 30.8% |
| 9-12 | 99.2% | 11.4 | 6.9% | 51.0% |
| 13-16 | 99.3% | 92 | 2.5% | 67.3% |
| 17-20 | 99.8% | 2.2e4 | 0.7% | 79.6% |
| 21-25 | 99.4% | 3.2e10 | 0.4% | 85.8% |

| By original depth | Boston wins | margin median | margin < 1.1 | margin > 10 |
|---|---|---|---|---|
| <= 10 | 96.6% | 1.06 | 64.7% | 1.5% |
| 11-30 | 98.0% | 1.74 | 14.7% | 11.6% |
| 31-100 | 96.1% | 10.9 | 13.5% | 50.9% |
| 101-300 | 93.7% | 1.1e3 | 6.9% | 73.7% |
| > 300 | 94.1% | 3.7e10 | 1.6% | 93.1% |

| By original gate count | Boston wins | margin median | margin < 1.1 | margin > 10 |
|---|---|---|---|---|
| <= 50 | 96.4% | 1.11 | 47.4% | 2.5% |
| 51-200 | 95.9% | 1.46 | 26.4% | 10.8% |
| 201-1000 | 92.2% | 11.2 | 11.5% | 51.2% |
| 1001-3000 | 96.1% | 4.4e6 | 0.1% | 95.7% |
| > 3000 | 99.9% | 2.3e24 | 0.0% | 99.6% |

Who beats Boston: Torino 2,870 times (all random circuits, mostly depth 101-300 and
201-1000 gates; Boston's ESP is then typically 0.22 of Torino's and as low as 1e-15), Hanoi
774 and Fez 483 times (small and shallow circuits, Boston within 3% of the winner in the
median), Strasbourg 5 times. When Boston wins, the runner-up is Fez (39,904) or Torino
(32,095) in 90% of cases.

Within one generation the picture differs completely. Among the Falcon/Eagle devices alone the
wins are spread: Sherbrooke 25,365, Hanoi 24,152, Strasbourg 22,659, Brisbane 12,276. Among the
Heron devices Boston takes 95.7%.

Interpretation: on small, shallow circuits all devices are close and Boston wins by a few
percent (a regime where the ranking is sensitive to any modelling choice). On large circuits
Boston wins by orders of magnitude because its two-qubit error (median 0.0013) is 3-9 times
lower than every other device's and its durations are 5-7 times shorter than the Eagle
devices'; the product form of ESP amplifies both differences exponentially in gate count.
The dominance is a property of this backend set and of the product form, not evidence about
circuit-dependent device choice.

## 7. Limitations of the existing validation

### 7.1 Backend choice

- One snapshot dominates (section 6). With this backend set, best-device accuracy is
  uninformative: a constant "Boston" predictor scores 95.1% per (circuit, level) and 99.5% per
  circuit. A non-degenerate device-selection problem exists only within a generation (for
  example the four Falcon/Eagle devices).
- Snapshot dates span 2024-2026 and three processor generations, mixing technology with
  calibration-day effects.
- Calibration zeros (section 5) penalise Hanoi and Sherbrooke on 23-24% of rows through a
  transpiler artefact.
- The simulation experiment used Hanoi, Brisbane and Nighthawk. The Heron devices that win
  the dataset were never simulated, and the Nighthawk third of the experiment rests on
  placeholder calibration.

### 7.2 Circuit coverage of the validation

- The 30 simulated circuits are all random, 2-12 qubits, original depth <= 100, compiled
  gates <= 11,431. The dataset extends to 25 qubits, depth 1,171, 384,000 compiled gates and
  seven structured families. The regime where ESP collapses (section 4) is entirely outside
  the validated range, and no structured family was validated at all.
- 17 of 360 simulations fell back to statevector sampling because routing spread the circuit
  over more than 14 physical qubits. Density-matrix simulation does not scale to the larger
  part of the dataset.

### 7.3 Hellinger fidelity as ground truth

- **Not independent of ESP.** The Aer noise model is built from the same fake-backend
  calibration (gate errors, readout errors, T1/T2) that ESP reads. The experiment tests whether
  the ESP formula summarises that noise model, not whether it predicts hardware.
- **Reference value for scrambled random circuits (correction of revision 1).** Revision 1
  called pi/4 = 0.785 a "floor". It is not a bound. It is the expected Hellinger fidelity
  between a Porter-Thomas ideal distribution (which deep random circuits approach) and a
  uniform noisy distribution, i.e. the value for one specific failure mode: full
  depolarisation of a random circuit. Observed values can be lower, and are: the Hanoi and
  Brisbane rows with ESP < 1e-16 have Hellinger fidelity between 0.205 and 0.780 (median
  0.509), because amplitude damping drives the noisy output toward |0...0> rather than toward
  uniform, which overlaps the ideal less than uniform does. Observed values can also be
  higher for circuits whose ideal output is itself close to uniform. For structured circuits
  with peaked ideal outputs the uniform-noise value is near 2^(-n/2) instead. The correct
  statement is: for random circuits, Hellinger fidelity compresses the entire range from
  "moderately noisy" to "completely scrambled" into roughly 0.2-0.8, with the depolarising
  limit at 0.785, so it cannot resolve differences between devices whose ESP is already tiny.
  The data shows this compression directly: the median Hellinger fidelity is 0.51 at
  ESP < 1e-16, 0.64 at 1e-16 to 1e-6, and 0.73 at 1e-6 to 1e-3, three ESP decades apart in
  each step.
- **Scale mismatch.** ESP spans more than 300 orders of magnitude; Hellinger fidelity spans
  0.2-1.0. MAE is dominated by this mismatch and says nothing about ranking. Only rank-based
  comparisons are meaningful, and they were computed on linear ESP with the 10 Hanoi
  calibration-zero rows tied at 0.
- **Ideal reference.** The ideal distribution is the noise-free run of the same compiled
  circuit, so compilation is assumed exact and only noise is measured. Appropriate for ESP,
  but routing and synthesis errors are invisible.
- **Shot noise.** 10,000 shots over up to 4,096 outcomes; the sampling floor of Hellinger
  fidelity between two samples of the same distribution was not measured.
- **One seed** for transpiler and simulator; no variance estimate.

### 7.4 ESP definition itself (unvalidated, not changed here)

- Idle time before a qubit's first gate is charged although the qubit is still in |0>.
- `min(T1, T2)` ignores that T2 limits only superposition and T1 only excited population.
- The product form drives the collapse to 0 irrespective of whether real failure probability
  saturates; it is the reason margins reach 1e24 for the largest circuits.
- ESP and EF rank the simulated backends identically in 119 of 120 cases, so the decay term
  has shown no measurable benefit in the validated range, while it removes 99.7% of EF in the
  median row of the full dataset.

## 8. Summary of findings (revision 2)

1. Both ESP implementations are consistent and implement the stated formula.
2. With Nighthawk excluded, stored ESP is exactly 0 in 11.6% of rows and below 1e-16 in 37.4%.
   The median ESP is positive at every qubit count but falls from 0.95 at 2 qubits to 1e-65 at
   25 qubits; the exact-zero share rises from 0 to 29%.
3. 88.2% of exact zeros are calibration zeros (a gate with error 1.0 is used; ESP is 0 by
   definition and log space cannot recover it). 11.8% are float64 underflow of true values
   between 1e-324 and 1e-1552, recoverable by keeping the log-space value.
4. Best-device selection is never tied in this dataset. Ties at 0 affect only the ordering
   below the winner: 20% of combinations overall, 42% at 24-25 qubits.
5. Boston wins 95.1% of (circuit, level) combinations. Its margin is a few percent on small
   shallow circuits and many orders of magnitude on large ones. Within the Falcon/Eagle group
   the wins are spread across four devices.
6. The existing validation agrees with ESP at Spearman 0.92 on Hanoi and Brisbane, but it
   shares the calibration with ESP, covers only 2-12 qubit random circuits, and relies on a
   fidelity measure that compresses the collapse regime into 0.2-0.8.

## 9. Open questions for the next step (no proposals made here)

- How should calibration error = 1.0 be handled: hard zero, "unknown", or transpiler avoidance
  before scoring?
- What validation instrument covers 13-25 qubits and structured families, given the limits of
  density-matrix simulation and of Hellinger fidelity for random circuits?
- Should ESP be stored and compared in log space, with explicit tie handling for ranking?
- Which backend subsets (same generation, same snapshot date) give a non-degenerate
  device-selection problem?
