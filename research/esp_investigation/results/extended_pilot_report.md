# Extended pilot report: ESP ranking reliability before the random-guessing regime

Branch `research/esp-investigation`, 2026-12-10. Extends the first pilot (`pilot_report.md`,
commit 9eb372a) with the configuration approved after its review. Still a feasibility study on
simulated noise built from the same calibration snapshots ESP reads: no hardware validation, no
claim of statistical significance beyond what the stated intervals carry. No production code
was modified, nothing was trained, no scoring formula is proposed. The first pilot's result files
are untouched; the extended run lives in `results/extended/`, and a re-analysis of the first pilot
with the corrected metrics is in `results/pilot_reanalysis_*`.

## 1. Configuration and what was run

| Factor | Value |
|---|---|
| widths n | 8, 12 |
| target logical depths d | 1, 3, 10 |
| backends | Hanoi, Brisbane, Sherbrooke, Strasbourg |
| instances per cell | 5 (one shared target string per instance across tracks and backends) |
| transpiler seed | 1; simulator seed 1; p1 = p2 = 0.5 |
| tracks | A: random U + cx; B: random single-qubit Clifford + cx (hybrid pass manager) |
| ground truth | exact density matrix with readout (both tracks) where the scheduled circuit has <= 14 active qubits, else a 10,000-shot statevector run with the same Kraus model; Track B also stabilizer with the Pauli-approximated model (10,000 shots) and density matrix with that same model |
| sampled check | 200,000-shot run on every Track A row with n = 8 |

Per track: 30 base circuits, 120 compiled rows under R1 and 120 under R0. Ground-truth rows:
539 (237 exact density matrix, 3 statevector fallbacks, 120 stabilizer, 119 density matrix with
the Pauli model, 60 sampled checks). `run_pilot.py --config extended` took 58 minutes of wall time,
of which the 14-active-qubit density-matrix rows took about 40.

Code changes (all under `research/esp_investigation/scripts/`): `run_pilot.py` gained the
`extended` configuration, the density-matrix qubit limit with the statevector fallback and the
`active_qubits_sched` column; `resolution.py` (new) holds the resolution thresholds, written
before the run; `metrics.py` gained the corrected Spearman, pair, selection and summary
functions (`*_v2`); `extended_analysis.py` (new) produces every table quoted here
(`results/extended/extended_tables.md`) and the first-pilot re-analysis
(`results/pilot_reanalysis_tables.md`, with `--reconcile`).

## 2. Resolution thresholds (objective 5), fixed before the run

The uniform-output probability p_u = 2^-n is used as a *reference* that a resolved value must be
distinguishable from, on either side; it is not treated as a lower bound, and a value resolved
below it is kept with its side recorded (none occurred in this run).

| Quantity | Sampled rows (Wilson / bootstrap 95% intervals) | Exact rows |
|---|---|---|
| SP | resolved iff c >= 10 and the Wilson interval excludes p_u; bounded iff 0 < c and not resolved; unresolved iff c = 0 | resolved iff abs(log10(SP / p_u)) >= 0.1 decades, else at_reference |
| POL | resolved iff lower bootstrap end > 0 | resolved iff POL >= 0.01 |
| ABC | resolved iff lower bootstrap end > 0.5 | resolved iff ABC >= 0.51 |
| pair resolvable | both resolved on the same side and intervals disjoint | both resolved and differing by >= 0.02 decades (SP, POL) or 0.005 (ABC) |

The exact margins were chosen to match the sampled instrument: 0.1 decades is the Wilson
half-width at about 100 successes in 10,000 shots; 0.01 in POL is about twice the bootstrap
half-width observed at 10,000 shots and n = 8. Under these rules every SP value in the extended
run is resolved (all 240 rows per instrument; none below the reference); POL is unresolved on
10 of 20 Track A rows and 10 of 20 Track B exact rows at (12, 10), and on 4 of 20 stabilizer rows there.

## 3. Instrument checks

| Check | Result |
|---|---|
| log-space ESP vs reference (`ef_esp_metrics`) | 240 of 240 mirrors agree, max relative difference 2.1e-14 |
| fast ASAP duration vs scheduled circuit | 240 of 240, max relative difference 5.2e-15 |
| noiseless mirror output = target (exact) | 240 of 240 |
| two-qubit count of the two halves equal; no cross-barrier cancellation | 240 of 240 |
| instructions supported by the filtered target / faulty uses on R1 | 0 unsupported, 0 faulty uses |
| faulty uses on R0 (original target) | 4 of 240 compilations (Hanoi, Track B); R1 two-qubit totals differ from R0 by -4% to +2% per backend |
| exact probabilities vs 200,000-shot sampling (60 rows, n = 8) | success probability: max abs z = 2.47, no row beyond 3; per-outcome z > 4 on 21 rows, but in 20 of them the flagged outcome has an expected count below 1 (1 to 5 counts observed where 0.01 to 0.7 were expected, the Poisson regime where z is not valid); one flagged outcome with expected count 12.7 vs 27 observed |
| compile and mirror-check failures | 0 |

The per-outcome check needs a Poisson tail test for low-expectation outcomes; the 20 flags with
expected counts below 1 are not evidence of bias in the success probability (which agrees on
every row), but a one-sided excess of rare outcomes in the sampled runs is visible and is noted
as an open point for the exact-probability pipeline (candidates: a 1e-7-level floor difference
between the density-matrix sampling and the saved probabilities).

## 4. Density-matrix feasibility at 12 logical qubits (objective 2)

Routing at n = 12 (level 3 / hybrid, filtered target, seed 1) produced scheduled circuits with:

| Active physical qubits | Rows (both tracks, 120) | Exact density-matrix time per row, median / max | Method used |
|---|---|---|---|
| 12 | 100 | 1.6 s / 15.4 s (up to 5,205 mirror gates) | density matrix |
| 13 | 7 | 8.3 s / 52 s | density matrix |
| 14 | 10 | 107 s / 210 s | density matrix |
| 15 | 2 | 42 s per 10,000 shots | statevector fallback |
| 16 | 1 | 127 s per 10,000 shots | statevector fallback |

Density matrix is feasible at 12 logical qubits on this machine (36 GB) for 97.5% of the rows,
with a cost that rises about 10x per extra active qubit beyond 12. The three rows above 14 active
qubits all sit in the (12, 10) cells of Strasbourg and Sherbrooke. The statevector fallback
(10,000 shots, same Kraus model) costs less than the 14-qubit density-matrix rows and gives SP with
Wilson intervals instead of exact values. Decision P6: keep the limit at 14 active qubits and the
10,000-shot fallback; at n = 12, d <= 10 no time cap was needed (longest row 210 s).

## 5. Pauli approximation at 12 qubits (objective 3)

Track B, 119 rows with both the exact model and the approximated instrument:

| Cell | Concordance, approximated vs exact ranking (resolved pairs) | Same on resolvable pairs | Approximation-induced regret (decades) median / 90th / max | Bias log10 SP, stabilizer vs exact: median, 90th pct abs | Density matrix with the Pauli model vs exact: max abs bias |
|---|---|---|---|---|---|
| 8, 1 | 0.97 (29/30) | 1.00 (23/23) | 0 / 0 / 0 | +0.001, 0.003 | 0.003 |
| 8, 3 | 0.97 (29/30) | 1.00 (28/28) | 0 / 0.0005 / 0.0008 | -0.0004, 0.018 | 0.050 |
| 8, 10 | 1.00 (30/30) | 1.00 (26/26) | 0 / 0 / 0 | -0.005, 0.026 | 0.035 |
| 12, 1 | 1.00 (30/30) | 1.00 (29/29) | 0 / 0 / 0 | -0.0002, 0.004 | 0.004 |
| 12, 3 | 1.00 (30/30) | 1.00 (29/29) | 0 / 0 / 0 | -0.002, 0.011 | 0.032 |
| 12, 10 | 0.93 (25/27) | 1.00 (23/23) | 0 / 0 / 0 | +0.006, 0.076 | 0.137 |
| pooled | 0.98 (173/177) | 1.00 (158/158) | 0 / 0 / 0.0008 | -0.0004, 0.027 | 0.137 |

The stabilizer agrees with the density-matrix run of the same Pauli model within shot noise on
every row (max abs z = 2.64 over 119 rows), so the residual bias is the Pauli approximation
itself, and it stays below 0.08 decades at the 90th percentile and 0.14 at worst (one row at
(12, 10) where SP is 0.003). All design 8.6 thresholds pass at n = 12: the approximated model is
rank-valid for widths up to 12 with a scale bias of about 0.00 decades (median) and at most 0.14.

## 6. ESP ranking before the random-guessing regime (objectives 1, 4, 8)

Ground truth per instance and device: SP, POL and ABC separately. Pooled over 30 instances per
track (180 device pairs), corrected metrics (section 8):

| Ground truth | Concordance, all resolved pairs | Same, resolvable pairs | Unresolved / unresolvable pair fraction | Kendall tau-a | Spearman mean (avg ranks) | Accuracy strict / tolerant (decidable instances) | Abs regret 90th pct / max | Log regret 90th pct / max (decades) |
|---|---|---|---|---|---|---|---|---|
| A: exact SP | 0.878 (158/180) [0.81, 0.94] | 0.929 (131/141) | 0 / 0.22 | 0.76 | 0.81 | 0.73 / 0.90 (30) [0.57, 0.87] | 0.026 / 0.056 | 0.015 / 0.29 |
| A: exact POL | 0.862 (137/159) | 0.916 (120/131) | 0.12 / 0.27 | 0.64 | 0.79 | 0.71 / 0.86 (28) | 0.031 / 0.099 | 0.026 / 0.36 |
| A: exact ABC | 0.861 (155/180) | 0.903 (121/134) | 0 / 0.26 | 0.72 | 0.81 | 0.63 / 0.83 (30) | 0.007 / 0.037 | 0.005 / 0.026 |
| B: stabilizer SP | 0.856 (154/180) [0.79, 0.91] | 0.882 (142/161) | 0 / 0.11 | 0.71 | 0.78 | 0.70 / 0.80 (30) [0.57, 0.83] | 0.036 / 0.146 | 0.037 / 0.16 |
| B: stabilizer POL | 0.865 (147/170) | 0.902 (129/143) | 0.06 / 0.21 | 0.69 | 0.79 | 0.70 / 0.87 (30) | 0.028 / 0.180 | 0.062 / 0.21 |
| B: stabilizer ABC | 0.806 (145/180) | 0.888 (135/152) | 0 / 0.16 | 0.61 | 0.70 | 0.53 / 0.80 (30) | 0.008 / 0.029 | 0.004 / 0.014 |
| B: exact SP | 0.867 (156/180) | 0.894 (127/142) | 0 / 0.21 | 0.73 | 0.81 | 0.73 / 0.87 (30) | 0.017 / 0.196 | 0.028 / 0.22 |
| B: exact POL | 0.856 (137/160) | 0.895 (119/133) | 0.11 / 0.26 | 0.63 | 0.80 | 0.71 / 0.86 (28) | 0.029 / 0.211 | 0.039 / 0.24 |

Brackets are instance-bootstrap 95% intervals. No instance was undecidable or had an uncertain
best under the thresholds of section 2, and no regret was censored. Per cell (5 instances, 30
pairs each; Track A exact SP unless stated):

| Cell n, d | Concordance all / resolvable | Spearman mean | Accuracy strict / tolerant | Abs regret max | Log regret max | Median device separation in SP (decades) / in ESP |
|---|---|---|---|---|---|---|
| 8, 1 | 0.97 / 1.00 | 0.96 | 1.0 / 1.0 | 0 | 0 | 0.022 / 0.029 |
| 8, 3 | 0.73 / 0.87 | 0.52 | 0.4 / 0.8 | 0.056 | 0.039 | 0.029 / 0.052 |
| 8, 10 | 0.83 / 0.89 | 0.68 | 0.8 / 1.0 | 0.005 | 0.007 | 0.134 / 0.324 |
| 12, 1 | 0.90 / 0.96 | 0.88 | 0.4 / 0.8 | 0.035 | 0.021 | 0.036 / 0.030 |
| 12, 3 | 0.93 / 0.96 | 0.92 | 1.0 / 1.0 | 0 | 0 | 0.051 / 0.092 |
| 12, 10 | 0.90 / 0.93 | 0.88 | 0.8 / 0.8 | 0.025 | 0.293 | 0.330 / 0.462 |
| B stabilizer SP, 8, 3 | 0.70 / 0.68 | 0.44 | 0.6 / 0.6 | 0.146 | 0.104 | 0.039 / 0.081 |
| B stabilizer SP, 12, 10 | 0.90 / 0.92 | 0.88 | 0.8 / 0.8 | 0.009 | 0.156 | 0.230 / 0.831 |

Reading. In the regime the reviewer asked about (d = 1 and 3, SP 0.37 to 0.96, every value far
from the reference), ESP ranks the four devices correctly on 73 to 97% of pairs and picks the
true best device on 40 to 100% of instances per cell; but at these depths the devices differ by
only 0.01 to 0.05 decades in SP, so a wrong pick costs at most 0.056 (Track A) or 0.146 (one Track
B instance at (8, 3): Hanoi chosen, Sherbrooke best) in success probability, and 90% of the picks
cost under 0.04. The weakest cells are (8, 3) on both tracks (Spearman 0.44 to 0.52): the device
separation in SP there is smaller than at d = 10 while ESP's own cross-device spread is not, so
ESP orders near-ties by its own bias pattern. At d = 10 the devices separate (0.13 to 0.33 decades
in SP) and concordance returns to 0.83 to 0.90, with one costly miss at (12, 10): Strasbourg
chosen over Hanoi, 0.29 decades of log regret but only 0.025 in probability. POL gives the same
picture as SP with 11 to 12% of pairs unresolved at (12, 10); ABC, whose dynamic range is
compressed toward 0.5, is the least concordant truth (0.81 to 0.86 pooled, 0.53 to 0.63 strict
accuracy).

Scale (resolved rows, pooled): slope of log10 ESP against log10 SP 1.66 (A) and 1.70 (B), against
log10 POL 1.50 and 1.43; Pearson 0.97 to 0.98; mean bias -0.32 decades (SP) and -0.15 (POL). The
per-cell slopes are below 1 at d = 1 (0.6 to 0.96) and 1.3 to 2.0 at d >= 3.

## 7. Does ESP's bias differ across devices and complexities? (objective 9)

Bias = log10 ESP - log10 truth on resolved rows (120 rows per instrument for SP, 110 to 116 for
POL). Tests: permutation of device labels within each instance (device effect) and of cell labels
across instances (complexity effect), 2,000 permutations; instance-bootstrap intervals for means
and paired differences.

| Instrument, truth | Mean bias | Per-device means (Hanoi / Brisbane / Sherbrooke / Strasbourg) | Device effect p | Cell effect p | Slope of bias vs log10 mirror gates [95% CI] |
|---|---|---|---|---|---|
| A exact, SP | -0.32 | -0.33 / -0.28 / -0.35 / -0.32 | 0.57 | 0.0005 | -0.72 [-0.93, -0.49] |
| A exact, POL | -0.15 | -0.22 / -0.08 / -0.14 / -0.14 | 0.18 | 0.0005 | -0.45 [-0.63, -0.30] |
| B exact, SP | -0.34 | -0.35 / -0.31 / -0.30 / -0.40 | 0.45 | 0.0005 | -0.62 [-0.82, -0.37] |
| B exact, POL | -0.15 | -0.19 / -0.10 / -0.07 / -0.22 | 0.08 | 0.0005 | -0.33 [-0.45, -0.21] |
| B stabilizer, SP | -0.34 | -0.34 / -0.32 / -0.30 / -0.40 | 0.47 | 0.0005 | -0.62 [-0.82, -0.37] |
| B stabilizer, POL | -0.19 | -0.21 / -0.15 / -0.16 / -0.24 | 0.62 | 0.0005 | -0.41 [-0.62, -0.23] |

Mean bias per cell (Track A exact, SP / POL): (8, 1) -0.02 / +0.02; (8, 3) -0.10 / -0.05;
(8, 10) -0.44 / -0.31; (12, 1) -0.05 / +0.01; (12, 3) -0.15 / -0.07; (12, 10) -1.18 / -0.83.
Track B is within 0.1 decades of these at every cell.

Conclusion. The bias depends strongly on circuit complexity (p = 0.0005 on every instrument,
growing from about -0.02 decades at depth 1 to -1.2 decades at (12, 10), about -0.6 decades per
decade of gate count) and does not differ detectably between devices: no device-label permutation
reaches p < 0.05, and of the 36 paired device differences only one excludes zero (Sherbrooke
minus Strasbourg on Track B exact POL, +0.11 [+0.01, +0.24]), which is what chance produces in 36
tests. The device x cell table shows the spread between devices inside a cell growing with depth
(0.01 decades at d = 1, up to 0.3 at (12, 10) for SP and 0.9 for POL on Track B), so a device
effect at larger n and d cannot be excluded with 5 instances; it is not visible at this size.
Because the bias is shared by all devices, ESP's rankings survive its scale error, which is why
section 6 looks better than the scale numbers suggest.

## 8. Metric corrections (objective 6)

1. **Spearman tie handling.** The first pilot's Spearman used ordinal ranks from `argsort`, which
   breaks ties arbitrarily. `spearman_avg_ranks` now uses `scipy.stats.spearmanr` (average ranks)
   over the resolved devices and returns NaN with fewer than three resolved devices or a constant
   input. No ties occurred in the extended run (`T = 0` in every row); the correction changes the
   first pilot's values at (8, 30) where the truth was at the floor.
2. **Selection with unresolved candidates.** `selection_v2` separates three cases: the ESP choice
   is resolved (decidable, compared with the best resolved device); it is not resolved but its
   upper bound lies below the best's lower bound (decidable, wrong, censored regret); otherwise
   the instance is *undecidable* and is excluded from the accuracy denominator and counted.
   It also flags `best_uncertain` when a non-resolved device's upper bound exceeds the best
   resolved value. In the first pilot's (8, 30) cell this turns the earlier "accuracy 0.5" into "not
   evaluable" (no instance with two resolved devices); in the extended run every instance is decidable.
3. **Censored regret.** The lower bound now uses the best device's lower interval end and the
   chosen device's upper end (log10 lo(best) - log10 hi(chosen)), reported in its own column and
   never pooled; the absolute regret for such rows is likewise a lower bound.
4. Unresolved pairs are counted when either device is not resolved **or** the two are resolved on
   opposite sides of the reference; ties in truth or estimate are a separate count.

The first pilot re-analysed with these rules (`pilot_reanalysis_tables.md`): pooled Track A SP
concordance 0.90 (35/39) with 9 of 48 pairs unresolved; Track B stabilizer SP 0.89 (32/36) with 12
unresolved; strict accuracies over decidable instances 0.67 to 1.0, tolerant 0.83 to 1.0.

## 9. Reconciliation of the first pilot report (objective 7)

| Statement in `pilot_report.md` section 2.6 | Value in `pilot_metrics_by_instance.csv` |
|---|---|
| resolvable pairs, B stabilizer SP: 31/32 = 0.97 | 30/31 = 0.968 |
| resolvable pairs, B stabilizer POL: 31/32 = 0.97 | 30/31 = 0.968 |
| resolvable pairs, B stabilizer ABC: 29/30 = 0.97 | 29/30 = 0.967 |
| all other pair counts quoted (40/48, 42/48, 37/48, 39/47, 39/43, 43/48, 42/48) | identical |
| section 2.5, approximated vs exact on resolvable pairs: 31/31 | 31/31 (`pilot_approximation_check.csv`) |

The two "31/32" counts were a transcription error (the ratio 0.97 was right); the CSV files are
the record. `pilot_report.md` is left as committed; this table supersedes those two lines.

## 10. Runtime (objective 8)

| Quantity | Measured in the extended run |
|---|---|
| wall time, 480 compilations + 240 mirrors + 539 simulations | 58 min (single process; about 40 min in the 14-qubit density-matrix rows) |
| compile, level 3 / hybrid, n <= 12, d <= 10 | <= 0.18 s |
| mirror build + three level-3 re-pass checks | <= 0.19 s |
| density matrix, exact Kraus | see section 4; 12 active qubits median 1.6 s |
| statevector fallback, 15 to 16 active qubits, 10,000 shots | 42 to 127 s |
| stabilizer, 10,000 shots | 1.7e-7 to 3.3e-7 s per (gate + delay) per shot; 0.4 to 13 s per row |
| mirror ops per (n x d), Track B (gates + delays) | about 29 at d = 10 |

Revised full-benchmark estimate if the grid is n in {4, 8, 12, 16, 20, 25}, d in {1, 3, 10}
(plus d = 30 at n = 4), K = 20, 4 backends, 3 transpiler seeds:

| Item | Estimate |
|---|---|
| Track B stabilizer, 3 simulator seeds | sum of n x d over the grid = 1,310 per (instance, backend, seed), 240 of them: 3.1e5 x 29 ops x 1e4 shots x 2e-7 s = 5.1 CPU-h per simulator seed, 15 CPU-h total (the first pilot's 270 CPU-h came from the d = 100 and 200 cells) |
| Track A density matrix, n = 4 and 8 | 1,680 rows, under 1 s each: under 1 CPU-h |
| Track A and overlap density matrix, n = 12 | 1,440 rows at the measured mix (83% at 12 qubits, 8% at 14, 2.5% fallback): about 12 s per row average, 5 CPU-h |
| compilations and mirror checks, about 7,000 rows | under 1 CPU-h at these sizes; the n >= 16 rows were not measured |

The design's version-2 table is superseded by these numbers.

## 11. Decisions for the reviewer

1. Adopt the thresholds of section 2 (`resolution.py`) for the full benchmark, including the
   0.02-decade pair threshold for exact rows.
2. Fix the full grid at d in {1, 3, 10} for n >= 8 (d = 30 only at n = 4): section 6 shows the
   (8, 30) regime is at the reference and section 10 shows the cost collapse.
3. Add transpiler seeds 2 and 3 before drawing any per-cell conclusion: at d = 1 and 3 the
   device separation (0.01 to 0.05 decades) is of the order of the compiler-induced spread the
   design expects to measure, and the (8, 3) weakness may be compiler noise.
4. Keep the density-matrix limit at 14 active qubits with the 10,000-shot statevector fallback.
5. Accept the Pauli approximation up to n = 12 (section 5); widths 16 to 25 run on the stabilizer
   instrument only, with the fallback cells at n = 12 as the last exact anchor.
6. Replace the per-outcome z check by a Poisson tail test and look at the rare-outcome excess
   (section 3) before the full run; it does not affect SP, POL or ABC at the precision used here.
