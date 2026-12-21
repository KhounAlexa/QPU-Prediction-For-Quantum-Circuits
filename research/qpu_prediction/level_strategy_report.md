# Optimisation-level strategies for QPU selection: how many compilations does the ESP ranking need?

Branch `ml/qpu-prediction-dataset`, 2026-12-21. Read-only analysis of the existing per-level ESP
table (`esp_all_levels.csv`) with the existing log-space ESP values and the shared train / test
split. No model is trained, no ESP value is changed, nothing is recompiled. Script:
`scripts/level_strategy_analysis.py`; all tables and CSVs in `results/level_strategy/`
(`tables.md`, `strategy_metrics.csv`, `strategy_by_qbin.csv`, `strategy_by_true_device.csv`,
`level_loss_by_qpu.csv`, `level_wins_train.csv`, `level_wins_test.csv`, and
`transpile_times.csv.gz`, the per-(circuit, QPU, level) transpile seconds recorded by
`transpile_all_circuits.py`, aggregated here so the analysis runs without the transpiled directory).

## 1. Question and setup

The baseline pipeline compiles every circuit at optimisation levels 0 to 3 on every QPU
(28 compilations per circuit), scores each compiled circuit with log-space ESP, keeps the best
level per QPU and recommends the QPU with the highest value. Five strategies that compile fewer
levels are compared against it on the same 3,263 held-out test circuits:

| Strategy | Levels compiled per QPU | Compilations per circuit |
|---|---|---|
| baseline O0-O3 | 0, 1, 2, 3 | 28 |
| O2 only | 2 | 7 |
| O3 only | 3 | 7 |
| O2+O3 | 2, 3 | 14 |
| device-specific | the level that most often gives the best log10 ESP on that QPU, determined on the 14,645 training circuits only | 7 |

Each strategy recommends the argmax over QPUs of its best compiled log10 ESP. Metrics: agreement
of the recommended QPU with the baseline's; tie-aware agreement (the recommended QPU is within
0.05 decades of the best QPU); loss = baseline log10 ESP minus the log10 ESP the strategy actually
obtains (its QPU compiled at its levels), split into a device component and a level component;
invalid cases (compiled levels all calibration-zero while another level is valid); number of
compilations and summed transpile time on the test circuits. Everything is reported for the full
seven-QPU set and, as a diagnostic, with Boston removed from the candidates.

## 2. Which level wins, per QPU (training circuits)

| QPU | L0 | L1 | L2 | L3 | device-specific level | share of pairs with best level within 0.05 dec: L2 / L3 |
|---|---|---|---|---|---|---|
| hanoi | 0.014 | 0.130 | **0.502** | 0.354 | 2 | 0.64 / 0.60 |
| brisbane | 0.005 | 0.124 | **0.487** | 0.384 | 2 | 0.56 / 0.65 |
| sherbrooke | 0.009 | 0.173 | **0.458** | 0.359 | 2 | 0.54 / 0.58 |
| strasbourg | 0.032 | 0.149 | **0.419** | 0.400 | 2 | 0.51 / 0.62 |
| torino | 0.002 | 0.089 | 0.393 | **0.516** | 3 | 0.50 / 0.72 |
| fez | 0.010 | 0.102 | **0.512** | 0.376 | 2 | 0.64 / 0.59 |
| boston | 0.000 | 0.101 | 0.445 | **0.454** | 3 | 0.74 / 0.74 |

No level dominates on any QPU: level 2 or level 3 wins, each between 39% and 52% of the time, and
level 1 wins on 9% to 17%. The test-split frequencies are the same within 2 points. The
device-specific strategy therefore reduces to "level 2 on the Falcon, Eagle and Fez devices, level 3
on Torino and Boston", and on the full candidate set it behaves exactly like O3 only, because the
recommended QPU is Boston on 99.4% of circuits and Boston is compiled at level 3 in both.

## 3. Results on the test circuits, all seven QPUs

| Strategy | Compilations (reduction) | Transpile time, s (reduction) | Agreement | Tie-aware | Loss median / p90 / max (dec) | Loss > 0.05 dec | Loss > 1 dec | Invalid outcomes | Invalid pairs |
|---|---|---|---|---|---|---|---|---|---|
| baseline O0-O3 | 91,364 | 2,437 | 1 | 1 | 0 / 0 / 0 | 0 | 0 | 0 | 0 |
| O2 only | 22,841 (-75%) | 770 (-68%) | 0.9975 | 0.9975 | 0.0005 / 0.36 / 50.9 | 22.0% | 5.7% | 0 | 141 |
| O3 only | 22,841 (-75%) | 1,031 (-58%) | 0.9972 | 0.9972 | 0 / 0.55 / 17.7 | 26.7% | 6.1% | 0 | 82 |
| O2+O3 | 45,682 (-50%) | 1,800 (-26%) | 0.9972 | 0.9972 | 0 / 0 / 13.8 | 3.7% | 1.3% | 0 | 23 |
| device-specific | 22,841 (-75%) | 852 (-65%) | 0.9969 | 0.9972 | 0 / 0.55 / 17.7 | 26.7% | 6.1% | 0 | 141 |

Loss decomposition: the device component (choosing a worse QPU) is 0 at the median and the 90th
percentile for every strategy, with maxima of 2.3 to 2.9 decades on the Torino-best circuits. The
level component (the chosen QPU compiled at a sub-optimal level) is the whole of the p90 loss and
most of the maximum. On the full set the strategies barely change which QPU is chosen; they change
how good the compiled circuit on that QPU is.

Recall of the true-best QPU: Boston 0.998 to 0.999 for all strategies; the 17 Torino-best circuits
are recovered at 0.76 (O2) and 0.88 (O3, O2+O3, device-specific); the single Fez-best circuit always.

Invalid pairs are circuit-QPU pairs that have a valid level but none among the compiled ones: 141
for O2 only and device-specific (Sherbrooke 72, Fez 46, Strasbourg 23), 82 for O3 only
(Sherbrooke 61, Strasbourg 21), 23 for O2+O3. They never affect the recommended QPU (no invalid
outcomes) because they occur on devices that are never the best, but a single-level strategy would
report "no valid compilation" for them.

Transpile time per compilation differs by level: level 3 costs about 1.3 times level 2 on average,
so O3 only saves less time than O2 only for the same compilation count, and the device-specific
mix sits between them.

## 4. By circuit size (all seven QPUs)

Loss p90 / max in decades, with agreement:

| Qubits | n | O2 only | O3 only | O2+O3 | device-specific |
|---|---|---|---|---|---|
| 2-4 | 388 | 0.02 / 0.10 (1.00) | 0.01 / 0.16 (1.00) | 0 / 0.10 (1.00) | 0.01 / 0.16 (1.00) |
| 5-8 | 562 | 0.02 / 3.5 (1.00) | 0.01 / 1.1 (1.00) | 0 / 0.8 (1.00) | 0.01 / 1.1 (0.998) |
| 9-12 | 522 | 0.14 / 5.5 (1.00) | 0.24 / 6.1 (1.00) | 0 / 5.5 (1.00) | 0.24 / 6.1 (1.00) |
| 13-16 | 562 | 0.19 / 3.2 (0.993) | 0.24 / 3.7 (0.993) | 0 / 2.3 (0.993) | 0.24 / 3.7 (0.993) |
| 17-20 | 554 | 1.03 / 40.3 (1.00) | 1.22 / 10.2 (1.00) | 0.04 / 7.5 (1.00) | 1.22 / 10.2 (1.00) |
| 21-25 | 675 | 1.43 / 50.9 (0.994) | 1.82 / 17.7 (0.993) | 0.003 / 13.8 (0.993) | 1.82 / 17.7 (0.993) |

Up to 16 qubits a single level costs at most about 0.2 decades at the 90th percentile. From 17
qubits the single-level strategies lose more than a decade on 10% of circuits, while O2+O3 stays
below 0.05 decades at p90 in every size bin. The agreement dips in the 13-16 and 21-25 bins are the
Torino-best circuits.

## 5. Diagnostic: Boston unavailable

| Strategy | Compilations | Transpile time, s | Agreement | Tie-aware | Loss median / p90 / max (dec) | Loss > 1 dec | Invalid outcomes | Invalid pairs |
|---|---|---|---|---|---|---|---|---|
| baseline O0-O3 | 78,312 | 2,103 | 1 | 1 | 0 / 0 / 0 | 0 | 0 | 0 |
| O2 only | 19,578 | 663 | 0.831 | 0.866 | 0.005 / 1.03 / 23.6 | 10.4% | 0 | 141 |
| O3 only | 19,578 | 877 | 0.895 | 0.912 | 0 / 0.89 / 40.6 | 9.4% | 0 | 82 |
| O2+O3 | 39,156 | 1,540 | 0.990 | 0.993 | 0 / 0 / 10.5 | 1.1% | 0 | 23 |
| device-specific | 19,578 | 698 | 0.866 | 0.885 | 0 / 0.65 / 22.6 | 7.3% | 0 | 141 |

Without Boston the choice is between Torino and Fez, whose best values are often close, and a
level restriction now changes the recommended QPU: agreement falls to 0.83 (O2), 0.87
(device-specific) and 0.89 (O3), with recall of the Fez-best circuits 0.85 to 0.89 and of the
Torino-best circuits 0.75 to 0.94. O2+O3 keeps 0.99 agreement and zero p90 loss. The device
component of the loss reaches 0.08 to 0.09 decades at p90 for the single-level strategies (0 on the
full set). By size, single-level agreement is 0.74 to 0.99 and is lowest for 9-12 qubits (O2) and
17-25 qubits (device-specific, 0.79 to 0.81), where the p90 loss is 1.5 to 4 decades.

## 6. Per-QPU level-restriction loss (test circuits, all 3,263 pairs per QPU)

Share of pairs losing more than 1 decade against the best level, and p90 loss in decades:

| QPU | O2 only | O3 only | O2+O3 |
|---|---|---|---|
| hanoi | 20% (3.7) | 26% (5.0) | 3% (0) |
| brisbane | 28% (9.1) | 22% (6.1) | 6% (0.03) |
| sherbrooke | 28% (10.1) | 22% (6.8) | 9% (0.67) |
| strasbourg | 28% (15.0) | 24% (8.5) | 8% (0.68) |
| torino | 18% (1.9) | 11% (1.1) | 2% (0) |
| fez | 10% (1.1) | 21% (6.8) | 5% (0.00004) |
| boston | 6% (0.35) | 6% (0.58) | 1% (0) |

The Heron devices, and Boston in particular, are the least sensitive to the level choice; the
Eagle and Falcon devices lose 20% to 28% of pairs by more than a decade under any single level,
with maxima of hundreds of decades in the deep tail. Those devices are never recommended, so the
losses do not reach the recommendation, but they do affect any use of the per-QPU values
themselves (for example as regression targets).

## 7. Conclusions

- **Compiling only levels 2 and 3 halves the compilations and cuts transpile time by 26% at
  almost no cost**: 99.7% agreement with the baseline on the full set, 99.0% without Boston, zero
  loss at the 90th percentile in every size bin, and the deep-tail maxima (10 to 14 decades) are
  confined to circuits whose ESP is already far below any usable value.
- **A single level saves 75% of the compilations but costs about a decade at the 90th percentile
  on circuits with 17 or more qubits**, and 5.7% to 6.1% of test circuits lose more than a decade
  on the full set. On the full set the recommended QPU is still right 99.7% of the time because
  Boston wins by margins that survive a bad level; without Boston the agreement drops to 0.83 to
  0.89.
- **The device-specific strategy does not beat a fixed single level.** The best level is close to
  a coin flip between 2 and 3 on every QPU, so choosing the modal level per device buys nothing
  on the full set (identical to O3 only) and lands between O2 and O3 without Boston. A per-circuit
  level choice would be needed to do better with one compilation, which is outside this analysis.
- **Invalid cases** never change a recommendation, but single-level compilation leaves 82 to 141
  test pairs on Sherbrooke, Strasbourg and Fez without a valid result; O2+O3 reduces this to 23.
- Level 0 is the best level on less than 4% of pairs for every QPU and level 1 on 9% to 17%;
  dropping them is what makes O2+O3 nearly lossless.

## 8. Limitations

- Transpile times come from one machine and one Qiskit version and include only the transpile
  call, not ESP scoring or I/O; relative reductions are the meaningful quantity.
- The device-specific level is chosen by the strict argmax frequency on the training circuits;
  a tie-aware choice (the level most often within 0.05 decades of the best) would select level 3
  for Brisbane, Sherbrooke and Strasbourg instead of level 2 and was not evaluated.
- The analysis uses the same seed-42 transpilation as the ESP table; stochastic layout
  variation between transpiler runs is not covered.
