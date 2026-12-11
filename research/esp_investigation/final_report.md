# ESP investigation: final report

Branch `research/esp-investigation`, 2026-12-11. Closes the investigation opened with
`initial_audit.md` (2026-12-09). No production code was modified at any point, no model was
trained, and no new scoring formula was developed. Every result file, script and report of the
four phases is preserved unchanged under `research/esp_investigation/`.

## 1. Motivation

The repository scores compiled circuits on IBM fake backends with the estimated success
probability (ESP), the expected fidelity (EF, the product of 1 minus the gate and readout
errors) multiplied by an idle-time decay factor exp(-idle / min(T1, T2)) per active qubit.
The audit of the stored dataset (7 backends, 4 optimisation levels, 21,113 circuits) found that
ESP is exactly 0 in 11.6% of rows and below 1e-16 in 37.4%, that its median falls from 0.95 at
2 qubits to 1e-65 at 25 qubits, and that the only existing validation shared ESP's calibration
input, covered 2 to 12 qubit random circuits and reached Spearman 0.92. The question for the
investigation was whether ESP remains reliable for ranking and selecting devices as circuit
width, depth and gate count grow, and where its errors come from.

## 2. Methodology

- **Log-space ESP.** The three sums (gate term, readout term, idle-decay term) are kept in
  log10 and never exponentiated; reference-checked against `ef_esp_metrics.py` on every
  compiled circuit of every phase (relative difference at most 1.7e-13). Underflow rows become
  finite values; calibration zeros (a gate with error 1.0) are counted separately.
- **Filtered target.** Circuits are compiled against a copy of the device target with every
  entry of error 1.0 removed, so the compiler cannot emit a faulty gate.
- **Controlled circuits and mirror benchmarking.** Random layered circuits at widths 4 to 25 and
  target depths 1 to 30, in two tracks: generic (random U + cx) and Clifford (random 1q Clifford
  + cx, compiled with a hybrid pass manager that keeps every rz a multiple of pi/2). Each
  compiled circuit becomes a mirror (X layer for a random target string, U, barrier, U inverse)
  whose noiseless output is known exactly; checks on every mirror (noiseless output, equal
  two-qubit halves, no cross-barrier cancellation, instruction support, no faulty gate use).
- **Ground truth.** Aer noise models built from the same calibration snapshots ESP reads:
  exact Kraus density matrix with readout error on the asap-scheduled mirror up to 14 active
  qubits (widths 4 to 12), and a 10,000-shot stabilizer run with Pauli-approximated gate errors
  and twirled idle relaxation at widths 16 to 25. Truth quantities: success probability (SP),
  average bit correctness (ABC) and Hamming-distance polarization (POL), with Wilson or
  bootstrap intervals and resolution thresholds fixed before each run.
- **Metrics.** Pairwise concordance on resolvable pairs, strict and tolerant best-device
  accuracy with every device as a possible best, absolute and log regret with censoring,
  unresolved-pair fractions, scale fit and bias (log10 ESP minus log10 truth), permutation tests
  for device and complexity effects, bootstrap over logical circuits. Training-free baselines
  for comparison: fixed hardware-only orderings, compiled two-qubit count, scheduled duration,
  and two ablations of ESP (gate term only; ESP without the idle term, which equals EF).
- **Phases.** Pilot (n 4, 8; 2 instances), extended pilot (n 8, 12; d 1, 3, 10; 5 instances),
  large-circuit run (n 16, 20, 25; d 1, 3, 10; 10 instances; transpiler seeds 1, 2, 3), each
  reviewed before the next. Reports: `results/pilot_report.md`,
  `results/extended_pilot_report.md`, `results/large_circuit_report.md`.

## 3. Findings

1. **Both ESP implementations are consistent** and implement the stated formula; the log-space
   form recovers the 11.8% of exact zeros that were float64 underflow. The remaining zeros are
   calibration zeros by definition.
2. **ESP ranks devices well where the instrument can see a difference.** Pairwise concordance
   against the exact or Pauli-approximated SP is 0.85 to 0.95 at every width from 8 to 25 with
   overlapping intervals; it does not decrease with width. Strict best-device accuracy is 0.91
   to 0.92 at widths 8 to 20 and 0.74 [0.54, 0.91] at 25 (a trend at 10 instances, not an
   established effect). Wrong picks cost at most 0.09 in success probability at depths 1 and 3
   because the four devices differ by only 0.01 to 0.3 decades there.
3. **The Pauli-approximated instrument is rank-valid up to 12 qubits** (concordance with the
   exact model 0.98, approximation-induced regret at most 0.0008 decades, bias at most 0.14
   decades) and unvalidated above; every truth row at 16 to 25 qubits is labelled so.
4. **ESP's scale is biased downward and the bias grows with complexity**: about -0.02 decades at
   depth 1, -0.3 to -0.9 at depth 3 (widths 16 to 25), -1.2 at (12, 10), -2.4 at (16, 10).
   ESP spreads devices far more than the truth does (0.83 vs 0.30 decades at (25, 3)); its
   confidence in an ordering is not a measure of the true separation.
5. **The bias is device-dependent at 16 to 25 qubits** (permutation p at most 0.038 in every
   cell; Sherbrooke least over-penalised, Brisbane and Strasbourg most), but the device spread
   stays a fixed fraction of the total bias and is of the order of the true device separation at
   shallow depth. At 8 to 12 qubits with 5 instances no device effect was detectable.
6. **The idle-decay term carries the whole bias.** The readout term is exact and the gate term
   is within 0.03 decades at depths 1 and 3. ESP charges 4 to 8 times the simulated idle cost
   at depths 1 to 3 (3.4 times at (16, 10)), and the device dependence of the bias sits in this
   term. Three exact-model checks at 8 and 12 qubits made before the investigation was closed
   (three circuits, not a statistic) gave factors of 2.7, 3.4 and 7. The mechanism, identified
   but not quantified in full: ESP charges every qubit until the end of the circuit while the
   scheduled mirror measures each qubit as soon as it is done (a factor 2.7 to 3.3 at depth 1,
   1.2 to 1.7 at depth 3); part of the idle happens in a computational-basis state where
   dephasing has no effect; and the rate 1/min(T1, T2) differs from the channel's actual error
   probability.
7. **EF versus ESP.** ESP without the idle term (equal to EF) has higher pairwise concordance
   (0.93 vs 0.89 pooled at 16 to 25 qubits) and about equal selection accuracy (0.88 vs 0.86
   strict); dropping the idle term fixes 8 of 10 wrong picks on seed 1 but breaks 11 others. A
   fixed hardware-only ordering picks the true best device as often as either (0.86), because
   Hanoi is the true best in most shallow circuits; ESP's advantage over it is in ordering the
   non-best devices. None of these comparisons establishes one score as better overall.
8. **Instrument limits.** Depth 10 at 20 and 25 qubits returns zero successes on every device
   in all 60 circuits at 10,000 shots; POL is unusable at 16 qubits and above under local noise;
   ABC stays resolvable everywhere. Transpiler seeds move ESP by up to a decade at depth 3 and
   make the chosen device seed-specific at depth 10. Fourteen Strasbourg tasks failed to compile
   because qubit 72 has no usable single-qubit gate while its edges remain in the filtered
   target; the fix (`filtered_target_v2`, removing every entry of such a qubit) was written and
   verified on three of the fourteen tasks but the rerun was not executed.

## 4. Limitations

- All ground truth is simulated from the same calibration snapshots ESP reads: depolarising,
  thermal-relaxation and readout models only. Coherent errors, crosstalk, leakage and drift are
  absent from both sides. Nothing here is hardware validation.
- Four IBM fake backends (one 27-qubit, three 127-qubit); the generic and Clifford tracks compile
  to different gate counts (about 2x) and are not comparable by (n, d).
- Instance counts are small (2, 5, 10 per cell); per-cell statements carry wide intervals. The
  large-run device-effect tests permuted labels per compiled circuit although the three seeds of
  a logical circuit are correlated (identical at depth 1); a cluster-aware version
  (`scripts/cluster_stats.py`) was written but not run, so those p-values are optimistic.
- The idle-decay mechanism was decomposed with the Pauli-approximated model at 16 to 25 qubits
  and with the exact model on only three circuits. The planned exact-model validation
  (`scripts/run_idle.py`, `run_controlled.py`, `idle_terms.py`, the `exact_noise_variant`
  builder in `twirled_noise.py`) is implemented and smoke-tested but has no results.
- ESP's idle term is a known over-estimate of the simulated idle cost by a factor of 3 to 8,
  with device-dependent size, in every regime measured. Its ranking consequences are modest at
  the widths and depths where the truth is resolvable, but ESP values should not be read as
  success probabilities, and ESP's spread between devices should not be read as a margin.

## 5. Final decisions

1. ESP is retained as the primary figure of merit for QPU selection. The evidence does not
   justify replacing it or developing a new scoring method; EF's better results in some
   comparisons do not establish its overall superiority.
2. Log-space ESP is retained to prevent numerical underflow.
3. All experimental results, scripts and reports are preserved as committed on
   `research/esp-investigation`; the unexecuted idle-decay scripts are kept with their
   docstrings and are not to be read as results.
4. The limitations above, in particular the idle-time decay component, are the documented
   caveats of ESP.
5. No further EF-versus-ESP experiments are conducted.
6. No new scoring formula is developed and no additional model is trained for this
   investigation.
