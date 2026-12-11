# QPU prediction: dataset investigation and preparation plan

Branch `ml/qpu-prediction-dataset` (from `research/esp-investigation`, which is preserved
unchanged), 2026-12-11. Planning only: nothing was recompiled, no label was rebalanced, no
model was trained, ESP is unchanged. Every number below is produced by
`research/qpu_prediction/scripts/dataset_audit.py` and stored in
`research/qpu_prediction/results/` (`audit_tables.md` holds all tables at full precision).

## 1. Existing dataset and labeling pipeline

| Artefact | Rows | Content | Status |
|---|---|---|---|
| `circuits/` (not in git) | 21,113 | OpenQASM 3 originals: 17,753 random + 480 in each of 7 structured families, 2 to 25 qubits | complete |
| `transpiled/<backend>_level<L>/` (not in git) | 21,113 x 32 | compiled circuits and `metrics.csv` for 8 backends x levels 0-3 | complete, no missing row |
| `esp_all_levels.csv` (not in git) | 675,616 | linear EF, ESP, counts, depth, duration per circuit/backend/level | complete, no NaN, ESP <= EF everywhere |
| `circuit_features.csv` | 21,113 | 50 features of the original circuits (2 size, 13 topology, 5 SupermarQ, 30 gate counts) | complete, no NaN |
| `best_esp_with_features.csv` | 21,113 | features + best linear ESP and level per device (7 devices) | derived |
| `features_best_esp.csv` | 21,113 | features + one best device / level / ESP | derived, current classification label |
| `research/esp_investigation/results/zero_rows_logspace.csv` | 68,828 | log-space value of every ESP == 0 row with faulty-gate counts | from the audit, reusable |
| `calib_fake_*.json`, `calibration_data.py` | - | per-qubit and per-gate calibration export | reusable for hardware features |

Labeling pipeline today: `best_esp_with_features.py` keeps, per (circuit, device), the level with
the highest **linear** ESP (ties to the lowest level), then `best_backend = argmax` over the
seven devices. Nighthawk is excluded (placeholder calibration). The pipeline works in linear
space, so underflow rows are 0 and ties at 0 are broken arbitrarily below the winner.

## 2. Winning-device label distribution

Best log-space ESP over levels 0-3, 7 devices, 21,113 circuits:

| Device | Wins | Share |
|---|---|---|
| Boston | 21,010 | 99.51% |
| Torino | 100 | 0.47% |
| Fez | 3 | 0.01% |
| Hanoi, Brisbane, Sherbrooke, Strasbourg | 0 | 0 |

- The log-space label agrees with the stored linear-space label on every circuit (the winner
  never underflows).
- The **majority-device baseline is 99.51% accurate**. Four of seven classes have no positive
  example at all and two have 100 and 3. Approach A as stated is a one-class problem on this
  backend set: no classifier can be evaluated meaningfully on it, and no amount of modelling
  changes that.
- The 100 Torino wins are random circuits of median 14 qubits, depth 570, 1,064 gates, won by
  a median 1.2 decades (not near-ties). The 3 Fez wins are 3-qubit, 10-gate circuits won by
  0.00002 decades (ties in practice).
- Margins: Boston's margin over the runner-up is below 0.05 decades (within 12%) on 15% of
  circuits and below 0.3 decades (within 2x) on 28%, concentrated on small circuits (88% of
  2-4 qubit circuits are within 2x, 6% of 21-25 qubit circuits). Median margin 1.5 decades,
  90th percentile 17 decades. The runner-up is Fez (12,008) or Torino (8,999) on 99.5% of
  circuits.
- Within generations the picture is different (diagnostic only, not a label proposal): among
  the three Eagle devices Sherbrooke wins 12,809, Strasbourg 5,173, Brisbane 3,131; Hanoi
  wins every circuit of its one-device Falcon group.

Consequence for the three approaches: the classification target of Approach A carries almost
no information on this device set; Approaches B and C predict per-device log ESP and are
meaningful regardless of who wins, and the best-device decision can be derived from their
predictions and evaluated with the same metrics. The review should decide whether Approach A
is kept as a baseline only (section 7) or dropped.

## 3. What can be reused

- **Circuit features (all approaches):** the 50 columns of `circuit_features.csv` as they are.
  `n_three_qubit` is nonzero in 8,070 circuits; 30 gate-count columns are sparse for the
  structured families. No recomputation needed.
- **ESP scores:** `esp_all_levels.csv` plus `zero_rows_logspace.csv` give a complete log-space
  table (`results/logesp_best_level.csv`, one row per circuit-device: best log10 ESP over the
  four levels, its level, and a finiteness flag). No recompilation and no change to ESP: the
  log-space value of a nonzero row is log10 of the stored ESP; of an underflow row it is the
  audit's recomputed sum; of a calibration-zero row it is -inf (section 5).
- **Hardware properties (Approach C):** from the fake-backend targets via
  `calibration_data.py` and the ESP investigation's `log_esp.calib`. The audit extracted 24
  device-level features (`results/hardware_features.csv`): generation, processor revision,
  qubit count, two-qubit gate type, edge count and degree, calibration date, median / mean /
  90th-percentile two-qubit error, two-qubit duration, single-qubit error, readout error and
  duration, T1, T2, min(T1, T2), T2/T1, faulty-qubit and faulty-edge counts, dt.
- **Transpile metrics** (`transpiled/*/metrics.csv`: compiled depth, size, 2q count, duration,
  est_error, layout) exist for every row but describe the *compiled* circuit on a given device,
  so they are not inputs for any approach (the input is the original circuit). They are useful
  for diagnostics only.
- **Not reusable:** `features_best_esp.csv` as a label source (linear space, no margin), and
  the `ef_esp_simulation_results.csv` rows (30 circuits, 3 devices, EF-versus-ESP study, closed).

## 4. Proposed dataset structures

One shared base table, `circuits.parquet`, 21,113 rows: `circuit_id`, `family`, `dup_group`,
`split`, the 50 features. One shared label table, `targets.parquet`, 147,791 rows
(21,113 x 7): `circuit_id`, `backend`, `y_log10_ESP`, `y_finite`, `best_level`. Everything
else is a view.

**Approach A, classification** (one row per circuit):

| circuit_id | family | 50 features ... | y_best_backend | margin_decades | runner_up |
|---|---|---|---|---|---|
| circuit_10q_100d_585g_3069 | random | 10 qubits, depth 100, 585 gates, ... | boston | 0.785 | fez |

`margin_decades` and `runner_up` are not inputs; they are kept for tolerant accuracy and
regret (section 7).

**Approach B, multi-output regression** (one row per circuit, 7 targets):

| circuit_id | 50 features ... | y_hanoi | y_brisbane | y_sherbrooke | y_strasbourg | y_torino | y_fez | y_boston | mask |
|---|---|---|---|---|---|---|---|---|---|
| circuit_10q_100d_585g_3069 | ... | -4.54 | -3.66 | -4.33 | -4.56 | -1.29 | -1.16 | -0.37 | 1111111 |

`mask` marks finite targets (section 5). Best device = argmax over the unmasked outputs.

**Approach C, circuit-device regression** (one row per circuit-device pair, 147,791 rows):

| circuit_id | 50 features ... | backend | hw_generation | hw_err_2q_median | hw_dur_2q_ns_median | hw_min_T1T2_us_median | ... 24 hw features | y_log10_ESP | y_finite | best_level |
|---|---|---|---|---|---|---|---|---|---|---|
| circuit_10q_100d_585g_3069 | ... | hanoi | Falcon | 0.00632 | 347 | 87.7 | ... | -4.54 | 1 | 3 |
| circuit_10q_100d_585g_3069 | ... | boston | Heron | 0.00127 | 68 | 285 | ... | -0.37 | 1 | 2 |

Full sample rows for the three approaches, with every column, are in
`results/sample_rows_A.csv`, `sample_rows_B.csv`, `sample_rows_C.csv`.

**Target scale.** The regression target spans -0.0007 to -1,050 decades (median -4.1, 5th
percentile -130, 1st percentile -301) and differs by device (Boston median -0.86, Eagle
devices -8 to -9). A plain squared loss would be dominated by circuits whose ESP is 1e-300,
which are useless to predict precisely and irrelevant to selection. Options for the review, in
order of preference: (a) train on `y_floor = max(y, -F)` with F = 100 decades and keep the raw
value for evaluation; (b) a Huber or quantile loss on the raw value; (c) predict log10 ESP per
original gate (a derived target that normalises size). Option (c) changes what is predicted and
is listed only for completeness. None of these changes ESP.

## 5. Underflow, faulty calibration, missing scores, incompatible devices

| Case | Rows | Handling |
|---|---|---|
| Underflow (true ESP > 0, stored 0) | 8,120 of 591,164 rows (Strasbourg 5,356, Brisbane 1,567, Sherbrooke 771, Hanoi 426; none on Heron) | recovered log-space value from `zero_rows_logspace.csv`; a finite target like any other |
| Calibration zero (a gate with error 1.0 used at that level) | 60,682 rows, 50,547 of them at level 0 | that level is excluded from "best over levels"; the audit's counterfactual value is **not** used |
| Circuit-device pair with no finite level | 44 pairs (Sherbrooke 43, Fez 1) | target missing: masked in B, row dropped in C, never a winner in A; flag `y_finite = 0` |
| Missing scores | 0 (every circuit has all 32 rows) | nothing to do |
| Incompatible devices | 0 (every circuit has <= 25 qubits; the smallest device has 27) | nothing to do; Nighthawk stays excluded |
| Faulty-qubit effects on the compiled circuit | handled by the level choice (levels 2 and 3 use a faulty gate in 0.5% of rows, level 0 in 34%) | report the chosen level |

Not a rebalancing: excluding calibration-zero levels is the existing pipeline's behaviour
(their ESP is 0 and never the best), restated in log space. The level that gives the best ESP
is 2 or 3 for 81 to 92% of pairs on every device.

## 6. Split without leakage

Finding: **5,301 circuits (25%) have a 50-feature vector identical to another circuit's**, in
1,255 duplicate groups. Every structured family is fully duplicated (each of its 24 qubit
counts holds 20 identical circuits: the generators are deterministic), and 2,270 random
circuits come in groups of 2 to 7 with identical features at up to 5,175 gates, which means
they are the same circuit under different names. Every duplicate group has a single winning
device. A per-circuit random split would put copies of the same circuit in train and test.

Proposal (`results/split_proposal.csv`, seed 20261211): one split for all three approaches,
by original circuit id, with (1) duplicate groups kept in one partition, (2) stratification by
family x qubit bin, (3) 70 / 15 / 15 train / validation / test. Resulting winners in the test
partition: Boston 3,245, Torino 17, Fez 1. Approach C inherits the split through `circuit_id`
(all seven rows of a circuit are in the same partition), so no device row of a test circuit is
seen in training. For the structured families the effective number of distinct circuits is 24
per family; their test rows measure generalisation across qubit counts, not across circuits,
and should be reported separately from the random family.

Rows from `transpiled/*/metrics.csv` must not be joined as features: they are computed on the
device and would leak the target.

## 7. Evaluation metrics

All approaches are scored on the same test circuits and, for selection, on the same candidate
set (the seven devices, or the six with a finite target for the 44 masked pairs).

- **Best-device accuracy** (strict): predicted argmax equals the true argmax.
- **Tolerant accuracy**: the predicted device's true log ESP is within 0.05 decades (within
  12%) of the best; this is the only accuracy that is informative on 2-4 qubit circuits, where
  88% of winners are within 2x of the runner-up.
- **Top-k accuracy** (k = 2, 3): true best within the k predicted best. With one device
  winning 99.5%, top-2 is near 1 by construction; report it per qubit bin and per family.
- **ESP regret**: log10 ESP(true best) - log10 ESP(chosen), median, 90th percentile, max, and
  the absolute version 10^y(best) - 10^y(chosen) for circuits whose best ESP exceeds 0.01.
  Regret is the primary selection metric because strict accuracy is saturated by the baseline.
- **Majority-device baseline**: always Boston (99.51% strict accuracy, regret 0 except on the
  103 circuits it loses). Every approach must be compared with it; also report the fixed
  "best level 2 on Boston" rule.
- **Minority-device performance**: on the 103 non-Boston circuits, recall of the true winner,
  and the regret of choosing Boston there (median 1.2 decades on the Torino circuits). With
  17 such circuits in the test partition this is a descriptive number, not a significance test;
  a stratified k-fold over the whole set (grouped by duplicate group) gives 103 instead of 17.
- **Regression quality (B, C)**: MAE and Spearman of y_log10_ESP per device, on the floored
  target and on the subset y > -20 (the regime where ESP is a success probability rather than
  a scale); per-circuit Spearman across the seven devices (ranking quality within a circuit).
- **Per-slice reporting**: family, qubit bin, original gate-count bin, with bootstrap intervals
  over circuits (grouped by duplicate group).

## 8. Unseen-device evaluation for Approach C

Approach C has 7 device points in its hardware-feature space, three generations
(1 Falcon, 3 Eagle, 3 Heron), and the Heron devices separate from the others in every
feature (two-qubit error 3 to 9x lower, durations 5 to 10x shorter). Proposal:

1. **Leave-one-device-out** (7 folds): train on six devices, predict the held-out device's
   y_log10_ESP for the test circuits; report MAE, Spearman and, re-inserting the held-out
   device into the candidate set, selection regret. Expect the Boston fold to fail (nothing
   trains on a device with its error levels) and say so; the Eagle folds are the informative
   ones (two similar devices remain).
2. **Leave-one-generation-out** (3 folds): the hard extrapolation case.
3. **Within-device per-level variation** as pseudo-devices is **not** proposed: levels change
   the compiled circuit, not the hardware, and would leak the device's calibration.

Both evaluations must use the circuit split of section 6 as well (unseen circuit and unseen
device), with the in-split variant reported alongside for reference. The honest statement is
that with seven devices Approach C can be tested for interpolation between similar devices,
not for generalisation to a new generation.

## 9. Decisions requested before implementation

1. Approach A: keep as a baseline only, or drop, given the 99.51% majority class.
2. Target floor for regression (section 4): F = 100 decades, or a loss choice.
3. The split proposal of section 6 (grouped duplicates, family x qubit stratification,
   70/15/15, seed 20261211), and whether the structured families are reported separately.
4. Whether to deduplicate the 2,270 random copies (keep one per group) or keep them with
   group-aware splitting as proposed.
5. The hardware feature list for Approach C (24 device-level summaries) and whether
   per-qubit distributions (quantiles) should be added.
6. The unseen-device protocol of section 8.
