# Large-circuit report: ESP ranking reliability at 16, 20 and 25 qubits

Branch `research/esp-investigation`, 2026-12-10. Follows the extended pilot
(`extended_pilot_report.md`, commit 10c0a4c) with the configuration approved after its review.
Simulated noise built from the same calibration snapshots ESP reads; no hardware validation; no
production code modified; nothing trained; no scoring formula proposed. All earlier result files
are untouched; this run lives in `results/large/`. Every table quoted here is produced by
`scripts/large_analysis.py` (`results/large/large_tables.md` and `large_*.csv`).

**Pauli approximation label (objective 10).** Every ground-truth row of this run is simulated
with the Pauli-approximated noise model on the stabilizer method and carries the column
`approximation_validated = False`. The approximation was validated against the exact Kraus
model only up to n = 12 (extended report section 5). Nothing in this report validates it at
16 to 25 qubits; an exact density-matrix anchor is not computable there. Readers should take the
"truth" of this report as "the Pauli-approximated truth".

## 1. Configuration and what was run

| Factor | Value |
|---|---|
| widths n | 16, 20, 25 |
| target logical depths d | 1, 3, 10 |
| instances per cell | 10 (one shared target string per instance) |
| transpiler seeds | 1, 2, 3 (layout and routing of the hybrid pass manager; simulator seed 1) |
| backends | Hanoi (27 qubits, cx), Brisbane, Sherbrooke, Strasbourg (127 qubits, ecr) |
| track | B only: random single-qubit Clifford + cx layers, hybrid pass manager, filtered target (route R1) |
| ESP | log-space, reference-checked on every mirror |
| instrument | 10,000-shot stabilizer run of the asap-scheduled mirror, Pauli-approximated gate errors, readout errors, twirled idle relaxation |
| ablation (objective 5) | seed 1, cells with d <= 3 and (16, 10): the same run without readout errors and without idle relaxation |

90 base circuits, 1,080 compile tasks (n x d x instance x seed x backend), 1,066 compiled and
simulated, 14 compilation failures (section 3), 1,066 instrument rows and 554 ablation rows.
`run_large.py` ran 117 minutes of wall time on 13 single-thread worker processes (25 CPU-hours,
section 10).

Shot budget. The probe at (25, 10) showed 300 CPU-seconds per 10,000-shot row and zero successes
on every device, so the ablation runs were restricted to the cells where the success probability
is still resolvable at this budget; the primary instrument kept 10,000 shots on every row so that
the resolution thresholds are the same as in the pilots.

Code added under `scripts/`: `run_large.py` (parallel runner), `large_analysis.py`,
`hw_baselines.py` (training-free baselines), `idle_check.py` (section 9), and new functions in
`metrics.py` (`*_v3`), `resolution.py` (`truth_entry_v3`, `pair_resolvable_v3`) and
`twirled_noise.py` (`pauli_noise_variant`).

## 2. Metric corrections (objectives 6 and 7) and definitions

Resolution thresholds are unchanged from `resolution.py` (SP resolved iff c >= 10 and the
Wilson interval excludes 2^-n; POL resolved iff the bootstrap lower end > 0; ABC iff > 0.5).
At these widths 2^-n is 1.5e-5 (n = 16) to 3e-8 (n = 25), far below the 10,000-shot floor, so
"resolved" means SP of about 1e-3 or more, and the floor is set by the shot budget, not by the
uniform reference.

1. **Pair resolvability (objective 6).** `pair_resolvable_v3`: a pair is resolvable iff the two
   truth intervals are disjoint, whatever the status of either device and whatever side of the
   reference it lies on. Two devices resolved on opposite sides of the reference are now
   resolvable (version 2 counted them as unresolved); a device with no success in S shots
   (interval [0, 3/S]) is resolvable against a device whose lower end exceeds 3/S. Three tiers
   are reported: resolvable pairs (the main statistic), pairs where both devices have a point
   estimate, and pairs where both are resolved.
2. **Selection with unresolved candidates (objective 7).** `selection_v3`: with L the largest
   lower interval end over the devices, the candidate set is every device whose upper end is at
   least L, including devices without a point estimate. Tolerant accuracy = the ESP choice is a
   candidate (always decidable). Strict accuracy is evaluated only on decidable circuits: the
   choice is the sole candidate (correct) or not a candidate (wrong); when the choice is one of
   several candidates the circuit is undecidable and excluded. The old argmax comparison is kept
   as "point accuracy" for reference. Regret is given from point values and as interval lower and
   upper bounds; when the chosen device has no success the lower bound is the only value
   (censored). Circuits where every device is noise-dominated are excluded from all selection
   statistics and counted separately.
3. **Point estimates.** A POL or ABC value whose interval reaches the reference has no usable
   point value (no log, no rank meaning) and is treated like an SP row with c = 0.
4. **Noise-dominated (objective 9).** A row is SP-noise-dominated when SP is not resolved,
   POL-noise-dominated when POL is not resolved. A circuit (n, d, instance, seed) is
   "all noise-dominated" when every device is; the list is `large_noise_dominated_circuits.csv`.
5. **Uncertainty (objective 8).** Bootstrap intervals resample logical circuits (the three seeds
   of a circuit move together); seed variability is reported separately in section 6.

## 3. Instrument checks and failures

| Check | Result (1,066 compiled rows) |
|---|---|
| log-space ESP vs `ef_esp_metrics` reference | 1,066 agree, max relative difference 1.7e-13 |
| fast ASAP duration vs scheduled circuit | max relative difference 7.1e-15 |
| noiseless mirror output = target (stabilizer) | 1,066 of 1,066 |
| halves equal in two-qubit count; no cross-barrier cancellation | 1,066 of 1,066 |
| unsupported instructions / faulty uses on R1 | 0 / 0 |
| compile failures | 14, all Strasbourg (section 3.1) |
| simulation failures | 0 |

**3.1 Compilation failures.** Strasbourg qubit 72 has faulty `sx`, `x` and `id` entries
(error >= 1). The filtered target removes them but keeps the qubit with `rz` and its `ecr`
edges, so the level-3 layout stage can still place a logical qubit on it, and the basis
translation then fails ("Unable to translate ... to the target basis"). This happened on 14 of
the 270 Strasbourg tasks: 7 at (25, 10), 1 at (20, 10), 1 at (16, 10), 1 at (25, 3), 2 at
(20, 3), 2 at (16, 3). The affected circuits are evaluated on three devices. The route R1 rule
needs a second step: drop every edge of a qubit that has no usable single-qubit gate (decision 2).

**3.2 Compiled sizes.** Mean compiled two-qubit count of U_c: 4 to 6 at d = 1 (no routing
needed, identical across seeds and devices), 16 to 34 at d = 3, 164 to 314 at d = 10 (up to 449).
Mirror gate counts at (25, 10): 2,300 on Hanoi (cx basis) against 11,300 to 11,800 on the ecr
devices, where the level-0 translation of the hybrid route produces about 13 single-qubit gates
per two-qubit gate. Active physical qubits: n at d = 1, up to 32 at n = 25. Compile time at most
6.7 s, mirror checks at most 0.7 s per row. Median log10 ESP per cell: -0.22, -0.58, -5.7 (n = 16,
d = 1, 3, 10); -0.29, -0.66, -9.0 (n = 20); -0.38, -1.5, -13.7 (n = 25; minimum -35.5).

## 4. Noise-dominated circuits and instrument floors (objective 9)

| Cell n, d | SP resolved / bounded / unresolved (rows) | SP max | POL resolved | ABC resolved | circuits with every device SP-noise-dominated | ... POL-noise-dominated |
|---|---|---|---|---|---|---|
| 16, 1 | 120 / 0 / 0 | 0.83 | 120 | 120 | 0 of 30 | 0 |
| 16, 3 | 118 / 0 / 0 | 0.66 | 118 | 118 | 0 | 0 |
| 16, 10 | 57 / 56 / 6 | 0.015 | 13 | 119 | 3 | 20 |
| 20, 1 | 120 / 0 / 0 | 0.80 | 120 | 120 | 0 | 0 |
| 20, 3 | 118 / 0 / 0 | 0.64 | 118 | 118 | 0 | 0 |
| 20, 10 | 0 / 38 / 81 | 0.0009 | 5 | 115 | 30 of 30 | 25 |
| 25, 1 | 120 / 0 / 0 | 0.65 | 120 | 120 | 0 | 0 |
| 25, 3 | 119 / 0 / 0 | 0.51 | 119 | 119 | 0 | 0 |
| 25, 10 | 0 / 3 / 110 | 0.0001 | 6 | 113 | 30 of 30 | 25 |

Reading.

- **Depth 10 at 20 and 25 qubits is entirely noise-dominated** at 10,000 shots: no device reaches
  10 successes in any of the 60 circuits (maximum 9 and 1 successes), and ESP's values there
  (1e-5 to 1e-35) cannot be checked against anything. Pairwise and selection statistics for these
  cells are undefined, not zero. The few POL rows "resolved" there (5 and 6 of about 115) are the
  one-sided 2.5% false-positive rate of the bootstrap interval (about 3 per cell expected).
- **(16, 10) is at the edge**: SP between 0 and 0.015, half the rows resolved, 67% of device
  pairs unresolvable, 3 of 30 circuits fully noise-dominated.
- **POL is not usable at these widths.** Under local Pauli noise most errors land at Hamming
  distance 1 to 4, and the polarization formula's alternating weights cancel them: at (16, 10)
  the best row has SP 0.0146 but POL 0.0066 (h_1 = 0.029, h_2 = 0.047), and POL's own shot noise
  floor is about 5e-4. POL resolves 13 of 119 rows at (16, 10) where SP resolves 57, and in the
  pilots at n <= 12 it tracked SP. Sections 5 to 8 therefore use SP (and ABC where stated).
- **ABC stays resolved everywhere** (0.50 to 0.67 at d = 10) because it measures the marginal
  correctness of each bit, which local noise does not drive to 0.5. It is a different quantity
  from the success probability, and ESP's agreement with it at d = 10 is in section 5.

## 5. Ranking reliability against width (objectives 1 and 3)

ESP against the stabilizer SP, version-3 metrics. Brackets: bootstrap over logical circuits.

| Cell n, d | circuits (evaluable) | Concordance, resolvable pairs | Unresolvable pairs | Strict accuracy (decidable) | Tolerant accuracy | Point accuracy | Abs regret max | Log regret max (decades) |
|---|---|---|---|---|---|---|---|---|
| 16, 1 | 30 (30) | 0.852 (138/162) [0.76, 0.93] | 0.10 | 1.00 (30) | 1.00 | 1.00 | 0 | 0 |
| 16, 3 | 30 (30) | 0.898 (132/147) [0.81, 0.97] | 0.16 | 0.857 (21) [0.56, 1.0] | 0.900 | 0.733 | 0.053 | 0.039 |
| 16, 10 | 30 (27) | 0.914 (53/58) [0.81, 1.0] | 0.67 | 0.778 (9) | 0.926 | 0.778 | 0.006 | 0.677 |
| 20, 1 | 30 (30) | 0.863 (132/153) [0.78, 0.96] | 0.15 | 1.00 (27) | 1.00 | 1.00 | 0 | 0 |
| 20, 3 | 30 (30) | 0.946 (157/166) [0.90, 0.99] | 0.05 | 0.821 (28) [0.60, 1.0] | 0.833 | 0.800 | 0.094 | 0.076 |
| 20, 10 | 30 (0) | 2 resolvable pairs only (both concordant) | 0.99 | undefined | undefined | undefined | - | - |
| 25, 1 | 30 (30) | 0.935 (129/138) [0.88, 0.98] | 0.23 | 0.857 (21) [0.56, 1.0] | 0.900 | 0.700 | 0.054 | 0.041 |
| 25, 3 | 30 (30) | 0.822 (125/152) [0.71, 0.92] | 0.14 | 0.640 (25) [0.38, 0.89] | 0.700 | 0.633 | 0.077 | 0.102 |
| 25, 10 | 30 (0) | undefined (0/0) | 1.00 | undefined | undefined | undefined | - | - |
| n = 16, all d | 90 (87) | 0.880 (323/367) [0.83, 0.93] | 0.31 | 0.917 (60) [0.80, 1.0] | 0.943 | 0.839 | 0.053 | 0.677 |
| n = 20, all d | 90 (60) | 0.907 (291/321) [0.85, 0.96] | 0.40 | 0.909 (55) [0.79, 1.0] | 0.917 | 0.900 | 0.094 | 0.076 |
| n = 25, all d | 90 (60) | 0.876 (254/290) [0.80, 0.94] | 0.44 | 0.739 (46) [0.54, 0.91] | 0.800 [0.65, 0.93] | 0.667 | 0.077 | 0.102 |
| pooled | 270 (207) | 0.888 (868/978) [0.85, 0.92] | 0.38 | 0.863 (161) [0.77, 0.93] | 0.894 [0.83, 0.95] | 0.807 | 0.094 | 0.677 |

With the extended pilot's n = 8 and 12 rows re-evaluated under the same metrics (5 instances,
seed 1, `large_width_trend.csv`):

| d | Concordance (resolvable pairs) at n = 8 / 12 / 16 / 20 / 25 | Strict accuracy at n = 8 / 12 / 16 / 20 / 25 |
|---|---|---|
| 1 | 0.96 / 0.97 / 0.85 / 0.86 / 0.94 | 0.67 / 1.00 / 1.00 / 1.00 / 0.86 |
| 3 | 0.68 / 0.83 / 0.90 / 0.95 / 0.82 | 0.50 / 0.50 / 0.86 / 0.82 / 0.64 |
| 10 | 0.96 / 0.92 / 0.91 / undefined / undefined | 1.00 / 0.75 / 0.78 / undefined / undefined |

Reading.

- **Pairwise agreement does not decrease with width** where it can be measured: 0.85 to 0.95 on
  resolvable pairs at every width from 8 to 25, with overlapping intervals. What grows with width
  is the share of pairs that cannot be resolved at all (0.31, 0.40, 0.44 of all pairs at n = 16,
  20, 25), driven by the d = 10 cells.
- **Best-device selection is weaker at n = 25**: strict accuracy 0.74 [0.54, 0.91] against 0.92
  and 0.91 at n = 16 and 20, the difference carried by (25, 3) (0.64) and (25, 1) (0.86, where
  Hanoi is the true best in 30 of 30 circuits and ESP picks Sherbrooke in 9). The intervals
  overlap, so with 10 instances this is a trend, not an established effect. The cost of the misses
  is small in probability (at most 0.094 absolute, 0.10 decades at d <= 3) because the devices
  differ by only 0.09 to 0.30 decades in SP at these depths.
- **ESP separates the devices far more than the truth does.** Median spread between the best and
  worst device per circuit, log10 SP vs log10 ESP: 0.089 vs 0.107 at (16, 1), 0.124 vs 0.260 at
  (16, 3), 0.302 vs 0.826 at (25, 3); at d = 10 ESP spreads the devices over 2.4, 3.7 and 8.1
  decades (n = 16, 20, 25) while the truth is unresolvable. ESP's confidence in a device ordering
  is not a measure of the true separation (section 8).
- **ABC at depth 10** (where SP is unresolvable at n >= 20): concordance 0.80, 0.75, 0.85 and
  strict accuracy 0.64, 0.48, 0.73 at n = 16, 20, 25, with absolute regret at most 0.03 in ABC.
  ESP therefore keeps some ordering power for bit-marginal correctness in the regime where the
  global success probability is gone, but at a level close to the fixed hardware order
  (section 7).
- The 0.677-decade log regret at (16, 10) is a point-value regret at the floor: ESP chose
  Brisbane with 4 successes in 10,000 (SP 0.0004) where Sherbrooke had 19 (0.0019); its absolute
  size is 0.0015. The choice is strictly wrong because Brisbane's interval lies below
  Sherbrooke's lower end.

## 6. Transpiler-seed variability (objective 8)

| Cell n, d | sd of log10 ESP over seeds, median / max | Median device spread of log10 ESP | sd of log10 SP over seeds, median (resolved) | Circuits with the same ESP choice under all 3 seeds | ... same true best |
|---|---|---|---|---|---|
| 16, 1 | 0 / 0 | 0.107 | 0 | 10 of 10 | 10 |
| 16, 3 | 0.043 / 0.37 | 0.26 | 0.011 | 6 | 8 |
| 16, 10 | 1.16 / 2.6 | 2.45 | 0.24 | 0 | 1 |
| 20, 1 | 0 / 0 | 0.136 | 0 | 10 | 10 |
| 20, 3 | 0.029 / 0.86 | 0.33 | 0.000 | 7 | 7 |
| 20, 10 | 1.52 / 5.6 | 3.73 | - | 2 | 1 (of those defined) |
| 25, 1 | 0 / 0 | 0.142 | 0 | 10 | 10 |
| 25, 3 | 0.21 / 0.96 | 0.83 | 0.066 | 5 | 4 |
| 25, 10 | 2.45 / 12.4 | 8.06 | - | 2 | 0 |

At d = 1 the three seeds produce identical compilations (no routing is needed; the layout is
deterministic given the target). At d = 3 the seed moves log10 ESP by 0.03 to 0.2 decades
(median), up to 1 decade, which is 10 to 25% of the spread between devices, and the ESP choice is
the same under all three seeds in only 5 to 7 of 10 circuits; the true best device is also
seed-dependent (4 to 8 of 10 stable). At d = 10 the seed moves ESP by 1 to 2.5 decades (up to 12)
and the ESP choice is stable in 0 to 2 of 10 circuits. Per-seed pooled statistics (SP, d <= 3
plus (16, 10)) are consistent across seeds: concordance 0.86 to 0.91, strict accuracy 0.90 to
0.95 (n = 16), 0.89 to 0.95 (n = 20), 0.67 to 0.81 (n = 25). Conclusion: at d >= 3 a device
ranking is a property of (circuit, seed), not of the circuit; any per-cell claim must be made
per seed or averaged over seeds with the seed spread reported, as done here.

## 7. Training-free baselines (objective 4)

Scores where larger is better, evaluated with the same metrics against the stabilizer SP, pooled
over the evaluable circuits (207):

| Estimator | What it uses | Concordance, resolvable pairs | Strict accuracy | Tolerant accuracy | Abs regret mean / max |
|---|---|---|---|---|---|
| ESP | compiled circuit + calibration | 0.888 [0.85, 0.92] | 0.863 [0.77, 0.93] | 0.894 | 0.006 / 0.094 |
| fixed hardware order (median 2q error; same order from median readout error and from the composite) | calibration only: Hanoi > Sherbrooke > Brisbane > Strasbourg | 0.779 [0.75, 0.81] | 0.860 [0.79, 0.92] | 0.889 | 0.004 / 0.117 |
| fixed order by median min(T1, T2) | calibration only | 0.301 | 0.070 | 0.227 | 0.078 / 0.243 |
| shorter scheduled duration | compiled circuit | 0.820 [0.79, 0.85] | 0.877 [0.81, 0.93] | 0.903 | 0.004 / 0.081 |
| fewer compiled gates | compiled circuit | 0.766 | 0.860 | 0.889 | 0.004 / 0.117 |
| fewer compiled two-qubit gates | compiled circuit | 0.675 on 246 untied pairs (732 ties) | 0.786 | 0.826 | 0.009 / 0.243 |
| ESP gate term only (ablation) | ESP without readout and idle terms | 0.791 | 0.768 | 0.812 | 0.014 / 0.243 |
| ESP without the idle term (ablation) | gate + readout terms | 0.928 [0.90, 0.95] | 0.879 [0.83, 0.93] | 0.903 | 0.004 / 0.148 |

Per width, strict accuracy ESP / fixed hardware order / shorter duration / ESP without idle:
n = 16: 0.92 / 0.87 / 0.87 / 0.84; n = 20: 0.91 / 0.89 / 0.89 / 0.93; n = 25: 0.74 / 0.80 / 0.87 /
0.87. Concordance: n = 16: 0.88 / 0.77 / 0.81 / 0.90; n = 20: 0.91 / 0.79 / 0.80 / 0.96; n = 25:
0.88 / 0.78 / 0.85 / 0.93.

Reading. The three hardware-only summaries (2q error, readout error, composite) give the same
fixed device order, and that order already picks the true best device as often as ESP does
(0.860 vs 0.863 strict), because Hanoi is the true best in 24 to 30 of 30 circuits in every cell
with d <= 3 except (25, 3) (19 of 30). ESP's advantage over the fixed order is in pairwise
agreement (+0.11), i.e. in ordering the three non-best devices, and it disappears at n = 25,
where the fixed order and the scheduled duration beat ESP in selection. Ranking by T1/T2 alone
is anti-correlated with the truth (Hanoi has the shortest coherence times and the lowest gate and
readout errors). Compiled two-qubit count is tied across devices on most circuits (identical
routing at d = 1). The two ablation rows are not proposals: they show that ESP's gate and readout
terms carry its ranking power, and that the idle term reduces pairwise agreement from 0.93 to
0.89 (section 9).

## 8. Does the bias become device-dependent as complexity grows? (objective 2)

Bias = log10 ESP - log10 SP on resolved rows; device effect tested by permuting the device labels
within each compiled circuit (2,000 permutations); 30 circuits per cell.

| Cell n, d | rows | Mean bias | Per device: Hanoi / Brisbane / Sherbrooke / Strasbourg | Spread of device means | Device-effect p | Spread / mean bias |
|---|---|---|---|---|---|---|
| 16, 1 | 120 | -0.065 | -0.063 / -0.074 / -0.041 / -0.081 | 0.040 | 0.0005 | 0.62 |
| 16, 3 | 118 | -0.320 | -0.257 / -0.388 / -0.286 / -0.349 | 0.131 | 0.0005 | 0.41 |
| 16, 10 | 57 | -2.35 | -2.35 / -2.99 / -2.58 / -1.97 | 0.995 | 0.038 | 0.42 |
| 20, 1 | 120 | -0.083 | -0.074 / -0.108 / -0.054 / -0.096 | 0.054 | 0.0005 | 0.65 |
| 20, 3 | 118 | -0.416 | -0.320 / -0.507 / -0.375 / -0.464 | 0.187 | 0.001 | 0.45 |
| 25, 1 | 120 | -0.114 | -0.107 / -0.141 / -0.079 / -0.130 | 0.062 | 0.0005 | 0.54 |
| 25, 3 | 119 | -0.851 | -0.790 / -0.901 / -0.770 / -0.947 | 0.197 | 0.020 | 0.23 |
| pooled | 772 | -0.458 | -0.458 / -0.466 / -0.401 / -0.506 | 0.109 | 0.0005 | - |

Cell effect (permutation of cell labels across circuits): p = 0.0005. Paired differences pooled
over cells, bootstrap over circuits: Brisbane - Sherbrooke -0.118 [-0.18, -0.07], Hanoi - Brisbane
+0.097 [+0.06, +0.14], Hanoi - Strasbourg +0.055 [+0.01, +0.10]; per width, 3 to 4 of the 6 pairs
exclude zero at every n. Extended-pilot cells (5 instances) re-analysed the same way give p of
0.13 to 0.97 except (12, 1) (0.002), consistent with the earlier "not detectable at 5 instances".

Conclusion. With 30 compiled circuits per cell the bias is device-dependent in every cell
(p <= 0.038), with a stable ordering: Sherbrooke is the least over-penalised device and Brisbane
and Strasbourg the most, in all seven resolvable cells. The absolute device spread grows with
complexity (0.04 to 0.06 decades at d = 1, 0.13 to 0.20 at d = 3, 1.0 at (16, 10)), roughly in
proportion to the total bias (spread / mean bias 0.2 to 0.65, with no upward trend). So the answer
to objective 2 is: the device dependence is real and grows in decades with complexity, but it is a
fixed fraction of a bias that itself grows; it is not a new effect that appears at large circuits.
Because the spread (0.04 to 0.2 decades at d <= 3) is of the same size as the true device
separation (0.09 to 0.30 decades, section 5), it is large enough to flip rankings, which is what
sections 5 and 7 show at n = 25. The scale slope of log10 ESP against log10 SP is 0.7 to 1.0 at
d = 1 and 2.5 to 2.8 at d = 3 (Pearson 0.86 to 0.94).

## 9. Gate, measurement and idle contributions to the bias (objective 5)

Seed 1, cells with d <= 3 and (16, 10); for every (circuit, device) with the full run and both
ablated runs resolved (277 rows, `large_decomposition_rows.csv`). Truth contributions:
meas = log10 SP(full) - log10 SP(no readout errors); idle = log10 SP(full) - log10 SP(no idle
relaxation); gates = the remainder (gate errors plus interactions). ESP contributions are its three
log-space terms. Bias per term = ESP term - truth contribution; the three sum to the bias.

| Cell n, d | rows | Truth: gates / meas / idle | ESP: gates / meas / idle | Bias: gates / meas / idle | Total bias |
|---|---|---|---|---|---|
| 16, 1 | 40 | -0.028 / -0.114 / -0.009 | -0.027 / -0.114 / -0.074 | +0.001 / -0.000 / -0.065 | -0.065 |
| 16, 3 | 39 | -0.125 / -0.118 / -0.108 | -0.113 / -0.120 / -0.454 | +0.012 / -0.002 / -0.347 | -0.336 |
| 16, 10 | 20 | -1.33 / -0.116 / -1.20 | -1.07 / -0.142 / -4.10 | +0.26 / -0.026 / -2.90 | -2.67 |
| 20, 1 | 40 | -0.035 / -0.148 / -0.012 | -0.036 / -0.149 / -0.094 | -0.000 / -0.001 / -0.082 | -0.083 |
| 20, 3 | 40 | -0.181 / -0.150 / -0.135 | -0.168 / -0.153 / -0.579 | +0.013 / -0.003 / -0.444 | -0.434 |
| 25, 1 | 40 | -0.043 / -0.209 / -0.016 | -0.045 / -0.209 / -0.129 | -0.001 / +0.000 / -0.113 | -0.114 |
| 25, 3 | 39 | -0.294 / -0.207 / -0.288 | -0.264 / -0.214 / -1.20 | +0.031 / -0.007 / -0.916 | -0.892 |

Per device (pooled): bias of the idle term Hanoi -0.45, Sherbrooke -0.50, Strasbourg -0.56,
Brisbane -0.60; gate term +0.01 to +0.04; readout term -0.002 to -0.006.

Findings.

- **The readout term is exact** (within 0.01 decades everywhere): the product of (1 - readout
  error) over measured qubits is what the simulation does.
- **The gate term is accurate at d <= 3** (within 0.03 decades) and slightly optimistic at
  (16, 10) (+0.26 decades), where error interactions and cancellations between the many gates
  matter.
- **The idle term carries the whole bias.** ESP charges 4.2 to 4.3 times the simulated idle cost
  at d = 3, 7.9 to 8.2 times at d = 1 and 3.4 times at (16, 10). It is also where the device
  dependence of section 8 sits: the idle-term bias differs by 0.15 decades between Hanoi and
  Brisbane while the gate-term bias differs by 0.03.
- **Wrong picks.** Of the 10 circuits (seed 1, SP) where ESP picks the wrong device, replacing the
  idle term by its simulated value fixes 7; replacing the gate term or the readout term fixes 0.
  Dropping the idle term fixes 8 of the 10 but breaks 11 other picks in the same 66 circuits
  (53 correct against ESP's 56); over all seeds the no-idle ablation has higher concordance (0.93
  vs 0.89) and about equal selection accuracy (section 7). The idle term is thus the source of
  ESP's scale error and of most of its pairwise discordance, but simply removing it is not a
  better selector; a correct idle model would be, and that is outside this phase.

**9.1 Mechanism check** (`idle_check.py`, `large_idle_check.csv`; one circuit per cell, all four
devices). ESP charges every active qubit for the time between its own activity and the end of the
circuit. The asap-scheduled mirror measures each qubit as soon as its last gate finishes, so the
idle time that actually exists on the active qubits before measurement is 2.7 to 3.3 times
smaller than ESP's at d = 1, 1.2 to 1.7 times smaller at d = 3 and 1.07 to 1.17 at d = 10.
In addition, 25 to 47% of the real delay at d = 1 (1 to 9% at d = 3) occurs before the qubit's
first non-diagonal gate, while it sits in a computational-basis state where dephasing has no
effect on the outcome. These two timing effects explain the d = 1 factor (about 3 of the 8) and a
part of the d = 3 factor (about 1.5 of 4). The rest is the rate: ESP's exp(-t / min(T1, T2))
against the twirled channel's error probability of about t / (4 T1) + t / (2 T2) (a factor 1.3 to
1.5 for these devices, where T2 is below T1 on most qubits), and the fraction of idle Pauli errors
that remain invisible to a Z-basis measurement after propagation. A full account would need the
exact Kraus model, which is not available at these widths (objective 10).

## 10. Runtime

| Item | Measured |
|---|---|
| wall time, 1,080 tasks, 13 worker processes | 117 min |
| stabilizer instrument, 1,066 rows | 20.5 CPU-h; 1.7e-6 to 2.5e-6 CPU-s per (gate + delay) per shot, single thread |
| ablation runs, 554 rows | 4.7 CPU-h |
| compilation, mirror checks, scheduling, 1,066 rows | 0.07 CPU-h (at most 6.7 s compile, 0.7 s checks) |
| cost per row, (25, 10), 10,000 shots | 282 s median, 416 s max (Hanoi 50 s: 5x fewer gates) |
| share of CPU in the two fully noise-dominated cells (20, 10) and (25, 10) | 13 of 20.5 CPU-h |

Correction to the extended report: its figure of 2e-7 s per operation per shot was wall time
with Aer's 14-thread shot parallelism; the single-thread CPU cost is ten times higher, and the
hybrid route's level-0 translation (13 single-qubit gates per two-qubit gate on ecr devices)
multiplies the operation count by about 5 relative to Hanoi's cx basis. A full benchmark with
K = 20 instances, 3 seeds, 4 backends, n in {4, ..., 25}, d in {1, 3, 10} at 10,000 shots would
cost about 45 CPU-h (3.5 h on this machine), of which 26 CPU-h would be spent on (20, 10) and
(25, 10) rows that return zero successes.

## 11. Decisions for the reviewer

1. **Evaluable regime.** Depth 10 at n >= 20 is outside what 10,000 shots can resolve for the
   success probability (section 4); resolving SP of 1e-5 would need about 1e6 shots per row, 100x
   the cost. Options: drop these cells from the SP evaluation and report them as noise-dominated
   (this report), or evaluate them on ABC only with its different meaning stated.
2. **Filtered target.** Add the rule "remove every edge of a qubit with no usable single-qubit
   gate" to route R1 (Strasbourg qubit 72, 14 failed tasks). Re-running the 14 tasks after the
   fix changes the Strasbourg rows only.
3. **Truth quantities at n >= 16.** Use SP as the primary truth and ABC as the secondary; POL is
   not resolvable under local noise at these widths (section 4) although it was adequate at
   n <= 12.
4. **Seeds.** Report per-seed statistics at d >= 3 (section 6); a device ranking at d = 10 is
   seed-specific.
5. **Bias.** The idle-decay term is the dominant and device-dependent source of ESP's scale bias
   (sections 8 and 9). Any next-phase revision of the score should start from the idle model
   (measurement-time accounting, basis-state dephasing, rate); this report does not propose one.
6. **Pauli approximation.** Unvalidated at n >= 16 (objective 10). The n = 12 anchor is the last
   exact comparison; the only cheaper check available is a density-matrix run of the Pauli model
   itself, which tests the stabilizer sampling, not the approximation.
7. **Compile route cost.** The hybrid route's single-qubit gate inflation sets both ESP's gate term
   and the simulation cost; a Clifford-preserving single-qubit consolidation pass would cut the
   stabilizer cost about 3x on the ecr devices and should be considered before the full run.
