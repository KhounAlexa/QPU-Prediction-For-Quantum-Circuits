# Pilot report: ESP reliability pilot (feasibility run)

Branch `research/esp-investigation`, 2026-12-09. Implements the research-side pipeline of
`experiment_design.md` (version 2) and runs the reduced pilot agreed after its review.
**This is a feasibility investigation.** With 2 instances per cell it carries no statistical
weight, and all ground truth comes from Aer noise models built from the same calibration
snapshots that ESP reads (design section 10): nothing here is hardware validation.

No production code was modified. No model was trained. No new scoring formula is proposed.
All new code is under `research/esp_investigation/scripts/`; all outputs under
`research/esp_investigation/results/`. Every table below is reproduced in
`results/pilot_tables.md` by `pilot_analysis.py` from the CSV files.

## 1. Configuration and what was run

| Factor | Value |
|---|---|
| widths n | 4, 8 |
| target logical depths d | 10, 30 |
| backends | Hanoi (27q Falcon), Brisbane, Sherbrooke, Strasbourg (127q Eagle) |
| instances per cell | 2, with one shared target string per instance |
| transpiler seed | 1 |
| layer parameters | p1 = p2 = 0.5 |
| tracks | A: random U + cx, exact density matrix; B: random 1q Clifford + cx, stabilizer with Pauli noise |
| shots (Track B) | 10,000; resolution rule c >= 10 resolved, 0 < c < 10 bounded (Wilson), c = 0 unresolved [0, 3/S] |
| sampled check (Track A) | 200,000-shot run of every Track A row against the exact probabilities |

Per track: 8 base circuits, 32 compiled rows under route R1 (filtered target) plus 32 under R0
(original target, compile only). Ground-truth rows: 160 (Track A: 32 exact + 32 sampled checks;
Track B: 32 stabilizer + 32 exact Kraus + 32 density matrix with the Pauli model). Wall time
5.7 min for `run_pilot.py` and about 3 min for the reference check on dataset circuits.

Scripts: `_env.py` (paths), `log_esp.py` (requirement 1), `filtered_target.py` (2),
`hybrid_passmanager.py` (Track B compilation), `benchmark_circuits.py` (section 3.2 circuits),
`mirror.py` (mirror construction, checks, exact probabilities, Hamming metrics), `twirled_noise.py`
(exact and Pauli-approximated noise models, twirled delay pass), `metrics.py` (section 7),
`run_pilot.py` (driver), `pilot_analysis.py` (tables). Outputs: `pilot_circuits/` (base circuits and
manifest with seeds and target strings), `pilot_compiled_index.csv`, `pilot_ground_truth.csv`,
`pilot_failures.csv`, `pilot_p1_logesp_reference.csv`, `pilot_trackB_level3.csv`,
`pilot_approximation_check.csv`, `pilot_resolution_map.csv`, `pilot_metrics_by_cell.csv`,
`pilot_metrics_by_instance.csv`, `pilot_runtime.csv`, `pilot_tables.md`.

## 2. Results per requirement

### 2.1 Log-space ESP and agreement with the reference implementation

`log_esp.py` keeps the three sums (`log10_EF_gates`, `log10_EF_meas`, `log10_decay`) and writes
`log10_ESP` and `ESP = 10**log10_ESP`; gate uses with calibration error >= 1 are counted in
`n_faulty_gate_uses` instead of zeroing the product. One addition over the production loop was
necessary: the mirror circuits contain a barrier between the halves, and Qiskit's scheduler
synchronises every qubit listed in a barrier, touched before or not. Without this rule the fast
duration was 32 ns short on one Hanoi row (relative ESP error 5e-3); with it, all rows agree.

| Comparison | Rows | Agree (rel. 1e-9) | Max relative difference in ESP |
|---|---|---|---|
| pilot mirrors vs `ef_esp_metrics.estimated_success_probability` | 64 | 64 | 4.8e-14 |
| dataset circuits from `transpiled/` (11 circuits x 4 backends x 4 levels) vs reference | 176 | 176 | 2.4e-13 |
| same 176 vs `compute_esp_all_levels.ef_esp_fast` | 176 | 176 | 2.6e-13 |
| ASAP duration of the fast path vs the scheduled circuit (64 rows) | 64 | 64 | 5.2e-15 |

The 176 dataset combinations include 11 with a faulty-gate use (ESP 0 in both implementations)
and values down to log10 ESP = -25.2 (Sherbrooke level 0), where `ESP` is still representable.

T2 clipping (design 1.2): Aer clips T2 to 2*T1 before building relaxation channels, ESP does not.
Affected active qubits in the pilot: Hanoi 27 qubit-uses in 15 of 16 rows, Brisbane 1 in 1 row,
Sherbrooke and Strasbourg none. The ESP decay term on those qubits uses the snapshot T2; the
simulation uses 2*T1. This is a known, logged difference between instrument and estimate.

### 2.2 Filtered-target compilation and instruction validation

`filtered_target()` removes the entries with error >= 1 (Hanoi cx (5,8) and (19,20); Brisbane ecr
(25,24); Sherbrooke 9 ecr entries; Strasbourg 2 ecr entries and one qubit's 1q gates). Every final
mirror (X layer, both halves after inverse translation, measurements) was checked with
`Target.instruction_supported` against the filtered target and against the faulty set of the
original target:

| Track | Rows | Instructions checked | Unsupported | Faulty uses |
|---|---|---|---|---|
| A | 32 | 20,632 | 0 | 0 |
| B | 32 | 32,264 | 0 | 0 |

Route R0 (original target) at level 3 / hybrid hit a faulty gate in **0 of 64** pilot compilations;
the audit's 477 calibration zeros at level 3 came from the larger dataset circuits, not from
circuits of this size. The two-qubit cost of R1 relative to R0 is nil on average (ratio 0.98 to
1.00 per backend; single rows range from -21% to +12%); R1 changes the layout, not the cost. Decision P2: R0 can be dropped from the full
benchmark and replaced by a count of faulty uses on the R1 output (always 0 by construction).

### 2.3 Deterministic noiseless mirror outputs

Construction: X on the initial-layout qubit of every logical bit set in s, barrier on the active
qubits, U_c, barrier, U_c^-1 translated at level 0 with trivial layout and no routing, measure
logical k into clbit k. Checks per row (noiseless probability of s exact, not sampled: statevector
for Track A, stabilizer for Track B):

| Track | Rows | P(s) = 1 within 1e-9 | 2q count second half = first half | No cross-barrier cancellation | No reduction at all under a level-3 re-pass |
|---|---|---|---|---|---|
| A | 32 | 32 (min P = 1 - 2e-14) | 32 | 32 | 31 |
| B | 32 | 32 (min P = 1.0) | 32 | 32 | 3 |

The design's check 4.2.4 ("a level-3 pass with the barriers present must not reduce the
two-qubit count") had to be split. For Track B the hybrid compilation skips the optimisation
stage on purpose, so a level-3 re-pass removes two-qubit gates *inside* each half (29 of 32 rows).
The check now compares the re-pass on the whole mirror with the re-pass on the two halves taken
separately: any extra reduction would be cancellation across the barrier. There was none in any
row of either track. Each X layer had 1 to 5 X gates; target strings are in the manifest.

### 2.4 Exact density-matrix probabilities with readout error and scheduled idle relaxation

Each row's scheduled circuit (asap, delays inserted, production invariance assertion) feeds all
simulation methods and the duration check. For the exact probabilities the measure operations are
dropped by rebuilding the circuit, the padding delays that follow each measured qubit's
measurement point are removed (2 to 7 per row), `save_probabilities_dict` is taken on the logical
qubits, and the per-qubit readout confusion matrices of the noise model are applied as tensor
contractions. Acceptance test (design 8.3) on all 32 Track A rows against a 200,000-shot sampled
run of the same scheduled circuit with the same noise model:

| Statistic | Value |
|---|---|
| success probability: largest |z| over the 32 rows | 2.33 |
| all outcomes (16 or 256 per row, 4,352 in total): outcomes with |z| > 4 | 1 (Hanoi, n = 4, d = 10, instance 0: p 0.0353 exact vs 0.0370 sampled, z = 4.29) |
| largest absolute probability difference on any outcome | 0.0022 |

One outcome in 4,352 beyond 4 standard deviations is compatible with sampling (expected about
0.3); nothing systematic is visible, and no row fails on its success probability. Readout error
is large in these snapshots: on the Hanoi row n 8, d 10, instance 0, P(s) is 0.536 before and
0.461 after readout, so leaving it out would bias every ground truth upwards.

### 2.5 Exact versus Pauli-approximated noise on identical Clifford circuits

Each Track B scheduled circuit was run three ways: density matrix with the full Kraus model
(exact), stabilizer with `approximate_noise_model(pauli)` plus the analytic twirled delay pass
(10,000 shots), and density matrix with that same Pauli model (to separate approximation error
from shot noise). Design 8.6 table over the 4 overlap cells (32 rows):

| Cell | Concordance approx vs exact ranking, resolved pairs | Same, pairs with non-overlapping Wilson intervals | Approximation-induced regret (decades): median / 90th / max | Bias log10 SP (approx - exact): median, range |
|---|---|---|---|---|
| n 4, d 10 | 1.00 (12/12) | 1.00 (10/10) | 0 / 0 / 0 | -0.0004, [-0.007, +0.011] |
| n 4, d 30 | 1.00 (12/12) | 1.00 (12/12) | 0 / 0 / 0 | +0.0017, [-0.031, +0.009] |
| n 8, d 10 | 1.00 (12/12) | 1.00 (9/9) | 0 / 0 / 0 | +0.0014, [-0.023, +0.012] |
| n 8, d 30 | 0.64 (7/11) | no resolvable pair | 0.004 / 0.007 / 0.008 | +0.016, [-0.171, +0.083] |
| pooled | 0.91 (43/47) | 1.00 (31/31) | max 0.008 | +0.002, 90th pct 0.022 |

The density-matrix run of the Pauli model sits within 0.03 decades of the exact model on all rows
with SP above the floor (max |bias| 0.031 at n 4, d 30), and the stabilizer agrees with it within
shot noise (|z| <= 2.0 on all 32 rows; the exact-Pauli POL lies inside the stabilizer's bootstrap
interval on 31 of 32). The bias of -0.17 decades seen in design test T1b does not recur at this
size. The only discordant pairs are in the n 8, d 30 cell, where all four devices sit at the
uniform-output floor (SP 0.0035 to 0.0048 against 2^-8 = 0.0039) and the "exact" ranking is a
ranking of differences of 1e-4; by the resolvable-pair criterion that cell has no pair to compare.
**Decision P5: the ranking thresholds pass on every cell that has resolvable pairs** (per-cell 1.00
>= 0.90, pooled 1.00 >= 0.95 on resolvable pairs; 0.91 pooled on the status-only count, which is
dragged down only by the floor cell); the regret thresholds pass (median 0, 90th pct <= 0.007).
Scale bias to report: +0.002 decades. The approximation is accepted for widths 4 to 8; the
decision for n >= 12 needs the overlap cells at n = 12, which this pilot did not run.

### 2.6 ESP ranking against SP, ABC and POL, separately

Per (instance), the four devices are ranked by log10 ESP and by each ground truth. Pooled over the
8 instances per track (48 device pairs):

| Ground truth | Concordance C/(C+D) | Kendall tau-a | Unresolved fraction | Best-device accuracy (strict / tolerant) | Log regret 90th pct (decades) |
|---|---|---|---|---|---|
| A: SP (exact) | 0.83 (40/48) | 0.67 | 0 | 0.875 / 0.875 | 0.0008 |
| A: POL (exact) | 0.88 (42/48) | 0.75 | 0 | 1.0 / 1.0 | 0 |
| A: ABC (exact) | 0.77 (37/48) | 0.54 | 0 | 0.75 / 0.75 | 0.002 |
| B: SP (stabilizer, 10k shots) | 0.83 (39/47) | 0.65 | 0 (1 tie) | 0.625 / 1.0 | 0.023 |
| B: POL (stabilizer) | 0.91 (39/43) | 0.73 | 0.10 (5 pairs with POL <= 0) | 0.5 / 0.875 | 0.114 (1 censored row) |
| B: ABC (stabilizer) | 0.90 (43/48) | 0.79 | 0 | 0.75 / 1.0 | 0.001 |
| B: SP (exact Kraus, same circuits) | 0.88 (42/48) | 0.75 | 0 | 0.625 / 0.625 | 0.017 |

On pairs whose truth intervals do not overlap (Track B, Wilson or bootstrap intervals) the
concordance is 0.97 (31/32 for SP, 31/32 for POL, 29/30 for ABC), with 35 to 38% of the pairs
excluded as not resolvable. The discordant pairs are concentrated in the n 8, d 30 cell (4 of 8 in
Track A SP, 4 of 8 in Track B SP; see 3.1), where every device sits at the floor; the rest are
in the d 10 cells, where two devices differ by less than 0.01 in SP.

Polarization is not resolvable at every size, as requested to be checked: at n 8, d 30 the
stabilizer POL has a bootstrap interval that includes 0 on all 8 rows (point values -0.003 to
+0.002), and the exact POL is 1.4e-4 to 6.4e-3. With a floor-aware rule (SP resolved only when its
lower bound exceeds 2^-n; POL resolved only when its lower bound is positive) the n 8, d 30 cell
becomes entirely unresolved for Track B and the pooled Track B numbers move to concordance 0.89
(SP) and 0.92 (POL) with an unresolved fraction of 0.25; for Track A the exact SP values are 1 to
3 times the floor and pass a strict floor test without margin (rows `SP_floor`, `POL_ci` in
`pilot_metrics_by_cell.csv`).

Scale (design 7.6), pooled over the 32 rows per track, resolved rows only:

| Track, truth | slope of log10 ESP vs log10 truth | intercept | MAE (decades) | Pearson r | Spearman rho |
|---|---|---|---|---|---|
| A, SP | 1.89 | 0.18 | 0.65 | 0.96 | 0.98 |
| A, POL | 1.31 | 0.06 | 0.34 | 0.98 | 0.99 |
| B (stabilizer), SP | 1.87 | 0.19 | 0.68 | 0.98 | 0.98 |
| B (stabilizer), POL | 1.44 | 0.14 | 0.37 | 0.99 | 0.99 |

Across all rows pooled, ESP tracks the truth monotonically (Spearman 0.98 to 0.99); within an
instance across the four devices the agreement is the 0.83 to 0.91 concordance above. ESP falls
about 1.9 times faster than log SP and 1.3 to 1.4 times faster than log POL: it sits within 0.1
decades of SP at n 4, d 10, 0.1 to 0.8 decades below at (4, 30) and (8, 10), and 0.7 to 3.6 decades
below at (8, 30), where the truth is pinned at the floor. The mean offset is similar on the four
devices (-0.61 to -0.74 decades), which is why rankings survive better than values.

### 2.7 Pairwise concordance, best-device accuracy, selection regret, unresolved comparisons

Per-cell values (2 instances each, 12 pairs) are in `pilot_metrics_by_cell.csv`; the pooled values
are in 2.6. Observations that matter for the full design:

- Every strict best-device miss in Track A is the n 4, d 10, instance 0 case where ESP picks
  Sherbrooke and the exact SP prefers Hanoi by 0.004 (POL prefers Sherbrooke). Absolute regret
  90th percentile: 0.0014 (A, SP) and 0.0054 (B, SP) in probability.
- Tolerant accuracy (chosen device's truth interval overlaps the best's) is 1.0 on Track B for SP
  and ABC: no ESP choice was distinguishable from the best by the instrument.
- One censored regret (Track B POL, n 8, d 30): the chosen device's POL interval includes 0, so
  only a lower bound exists; it is reported separately and not pooled.
- Unresolved pairs: 0 under the c >= 10 rule (every row had 29 or more successes), 5 of 48 for
  POL (POL <= 0), 12 of 48 under the floor-aware rule. The rule of three was never triggered at
  this size.
- Bootstrap intervals over instances are reported but, with 2 instances per cell, only the pooled
  rows (8 instances) carry any information: pooled Track A SP concordance 0.83 [0.71, 0.94].

### 2.8 Compilation and simulation failures

`pilot_failures.csv` is empty: 0 compilation failures (128 compilations), 0 mirror-check failures
(64 mirrors), 0 simulation failures (160 Aer runs). Every stage is wrapped so that a failure is
recorded with its stage and exception text and the row's remaining stages are skipped.

### 2.9 Runtime recalculation from measured performance

Design version 2 stated "about 3.1e-6 s per gate per shot" for the stabilizer method while its own
test T5 (45 s for 14,658 gates at 10,000 shots) implies 3.1e-7; the per-gate figure was off by a
factor of ten and the 15 h total was not derived from either number. Measured in this pilot:

| Quantity | Measured (min / median / max) |
|---|---|
| stabilizer, s per (gate + delay) per shot | 1.2e-7 / 1.9e-7 / 2.5e-7 (32 runs; Hanoi lowest, Eagle devices highest) |
| stabilizer, one run of 10,000 shots | 0.4 / 3.7 / 18.4 s (284 to 8,173 mirror gates) |
| exact density matrix with Kraus model, <= 10 active qubits | 0.11 / 0.59 / 1.1 s |
| compile, level 3 or hybrid (n <= 8, d <= 30) | 3 / 6 / 13 ms |
| mirror build + checks (three level-3 re-passes dominate) | 13 / 39 / 312 ms |
| Pauli noise model build (once per backend) | 1.5 s Hanoi, 5 to 6 s Eagle |
| mirror gates per (n x d), Track A / Track B | 12.7 / 21.2 median (6 to 35) |
| delays per (n x d), Track B mirrors | 2.1 median |

Full-grid estimate (design 3.1: n in {4, 8, 12, 16, 20, 25}, d in {10, 30, 100, 200}, K = 20,
4 backends, 3 transpiler seeds), using ops = 23 x n x d per Track B mirror and 2e-7 s per op-shot:

| Item | Count | Estimate |
|---|---|---|
| Track B stabilizer, 10,000 shots, 3 simulator seeds | 5,760 x 3 runs; sum of n x d over the grid = 6.9e6 per seed | 1.6e8 ops x 1e4 shots x 2e-7 s = 89 CPU-h per simulator seed, 270 CPU-h for three; about 22 h wall on 12 workers; largest row (n 25, d 200, Eagle) about 300 s |
| Track A density matrix, n = 4 and 8 | 1,920 rows | <= 1.1 s at d <= 30; gate count grows about 7x to d = 200, so <= 10 s per row: under 5 CPU-h |
| overlap cells, exact Kraus on Track B circuits, n <= 8 | 1,920 rows | same order as Track A |
| Track A and overlap at n = 12 | 1,920 rows | not measured in this pilot (no n = 12 cell); Phase 2 figures (20 to 50 s at 14 active qubits) stand |
| compilations, both tracks, R1 only (R0 dropped) | 8,640 | milliseconds at this size; the level-3 passes grow with circuit size and were not measured beyond n 8, d 30 |
| mirror checks | 8,640 | about 3x the compile time each |

The dominant cost is the stabilizer track, and it is dominated by the wide and deep cells that
section 3.1 of this report shows to be uninformative at the current depths; cutting them changes
the total by an order of magnitude. A revised grid is therefore the first decision below.

## 3. Findings that affect the design

### 3.1 The success-probability floor is 2^-n, not 0

Under depolarising noise a mirror circuit's output tends to the uniform distribution, so SP tends
to 2^-n and ABC to 0.5, not to 0. At n 8, d 30 every one of the 16 (track, instance, device) rows
had exact SP between 0.0035 and 0.012 against a floor of 0.0039, ABC 0.49 to 0.51, and POL below
0.007. The c >= 10 rule of design 7.5 calls these rows "resolved" (29 to 50 successes in 10,000
shots) although they contain no ranking information; ESP, which has no floor, spans 1e-6 to 2e-3
there and "ranks" devices by numbers the instrument cannot see. Consequences:

1. Resolution must be defined relative to the floor: SP resolved when its lower bound exceeds
   2^-n (with a margin for exact rows), POL resolved when its lower interval end is positive.
   Both rules are implemented in `pilot_analysis.py` and reported alongside the design's rule.
2. The downward depth extension (design 3.1, d in {1, 3}) is needed from n = 8 upward, not only
   from n = 16: at n 8 the informative depths are below 30. Depths 100 and 200 are uninformative
   at every width >= 8 and would be pure cost (about 85% of the Track B budget above).
3. Track A at n = 12 and d >= 30 will sit at the floor as well; the n = 12 density-matrix cost
   question (P6) is only worth answering for d <= 10.

### 3.2 Hybrid compilation overhead

Zero non-Clifford rz in all 32 hybrid compilations (full level 3 produced non-Clifford runs in all
32). The two-qubit overhead of the hybrid pass manager against full level 3 is 13 to 19% per
backend, as in the design, but the total gate count is 2.1 to 2.7 times that of level 3 because the
level-0 translation does not merge the single-qubit Clifford sequences. ESP for Track B is
therefore evaluated on a different compiled circuit than Track A for the same logical depth
(median 21 versus 13 mirror gates per n x d), and the two tracks are not comparable by (n, d).
This is the controlled difference the design accepted; the pilot quantifies it.

### 3.3 ESP scale

Pooled slopes of 1.9 (SP) and 1.3 to 1.4 (POL) mean ESP underestimates the simulated success
probability increasingly with size, by a similar amount on all four devices. Rankings within an
instance are affected less than values; whether the offset is device-independent at larger n
is exactly what the full benchmark must measure. No correction is proposed here.

### 3.4 Instrument details confirmed

Readout error must be applied to exact probabilities (2.4); post-measurement padding delays must
be dropped; barriers must be synchronised in the ESP timing loop (2.1); Aer truncates the 127-qubit
scheduled circuits to the active qubits (density-matrix runs reported 4 to 10 qubits), so no
manual compaction is needed.

## 4. Limitations of this pilot

- 2 instances per cell, 1 transpiler seed, 1 simulator seed: no cell statistic has a usable
  interval; only pooled counts over 8 instances are reported with bootstrap intervals.
- Widths 4 and 8 only; the n = 12 density-matrix feasibility (P6) and the approximation decision
  for n >= 12 are untested.
- Both ground truths and ESP read the same calibration snapshot and the same depolarising,
  relaxation and readout model (design section 10); coherent errors, crosstalk, leakage and drift
  are absent from both.
- The hybrid Track B compilation differs from Track A in gate count by about 2x (3.2).
- The exact-rows floor test uses no margin; a margin rule should be fixed before the full run.

## 5. Decisions requested from the reviewer

1. Replace the depth grid for n >= 8 with depths chosen from the resolution map (for example
   d in {1, 3, 10} at n >= 8, d in {10, 30} at n = 4), and drop d in {100, 200} everywhere.
2. Adopt the floor-aware resolution rule (3.1) as the primary rule, with a margin for exact rows.
3. Drop route R0 from the full benchmark (2.2).
4. Accept the Pauli approximation for n <= 8 (2.5) and run the n = 12 overlap cells before
   deciding for n >= 12.
5. Confirm that the two-fold gate-count difference between the tracks (3.2) is acceptable as a
   controlled difference, or run Track A on both compilations of the same Clifford circuits.
6. Approve the extended pilot at n = 12 (density-matrix cost, active-qubit counts, fallback cap)
   before the full benchmark; the stabilizer-track cost at the revised grid is then recomputed.
