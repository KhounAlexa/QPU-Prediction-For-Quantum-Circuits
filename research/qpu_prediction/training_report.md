# Initial training experiment: Approaches A, B and C

Branch `ml/qpu-prediction-dataset`, 2026-12-11. First comparison of the three approaches on
the prepared datasets (`dataset_preparation_report.md`). No hyperparameter tuning, no
rebalancing, ESP unchanged, unseen-device experiments deferred. Reproduced by
`scripts/train_mlp.py` (training and evaluation, about 4 minutes for three seeds) and
`scripts/training_slices.py` (per-slice tables). Outputs: `models/` (state dicts for every
model and seed, `preprocessing.json`), `results/training/` (`training_config.json`,
`loss_curves.csv`, `metrics_per_seed.csv`, `metrics_summary.csv`, `test_predictions.csv.gz`,
`training_tables.md`, `slices.md`).

## 1. Setup

| Item | Choice (identical for A, B, C) |
|---|---|
| model | MLP, two hidden layers of 256, ReLU, dropout 0.1, linear output |
| inputs | A, B: the 50 circuit features; C: the 50 circuit features + 28 hardware features |
| preprocessing | fitted on the training split only: log1p on count-like features (nonnegative, training max > 50), then standardisation; same for the hardware features |
| targets | A: best device (7 classes; separate 6-class model for no_boston); B: the 7 best log10 ESP values; C: log10 ESP of the pair. Raw log-space values, unclipped; the output bias starts at the training median |
| loss | A: cross-entropy; B, C: Huber with delta = 1 decade, masked on the 44 no-finite-level targets |
| optimisation | Adam 1e-3, batch 256, early stopping on the validation loss (patience 20, at most 300 epochs), 3 seeds |
| split | the shared train / val / test split (14,645 / 3,205 / 3,263 circuits) |
| inference | all candidates scored, no validity mask; chosen = argmax (predicted probability for A, predicted log10 ESP for B and C) over the candidate set |
| candidate sets | full7; no_boston (Boston unavailable: B and C reuse the same models, A has its own classifier) |
| baselines | majority device from the training split: Boston (full7), Fez (no_boston) |

Training behaviour: validation loss converged in 53 (A no_boston), 156 (A full7), 196 (B) and
96 (C) epochs on average; training time 3 to 43 s per model. Best validation Huber loss 2.68
(B) and 2.70 (C) decades-equivalent, dominated by the deep tail of the targets.

## 2. Results on the test split (means over 3 seeds; standard deviations in `training_tables.md`)

**Full candidate set (7 devices).** Boston is the true best on 99.45% of test circuits.

| Approach | Best-device acc. | Top-2 acc. | Tolerant acc. (0.05 dec) | Regret median / p90 / max (dec) | Minority recall (17 Torino + 1 Fez) | Spearman per circuit | Pairwise concordance | Inference, ms per 1,000 circuits |
|---|---|---|---|---|---|---|---|---|
| majority (Boston) | 0.9945 | 0.9945 | 0.9948 | 0 / 0 / 2.94 | 0 | - | - | 0 |
| A | **0.9950** | 1.000 | 0.9953 | 0 / 0 / 4.03 | 0.28 | 0.80 | 0.86 | 0.17 |
| B | 0.888 | 0.926 | 0.983 | 0 / 0.002 / 2.94 | 0.02 | **0.83** | **0.88** | 0.19 |
| C | 0.827 | 0.856 | 0.943 | 0 / 0.017 / 2.94 | 0 | 0.76 | 0.85 | 0.78 |

**Boston unavailable (6 devices).** Fez is the true best on 57.7%, Torino on 42.3%.

| Approach | Best-device acc. | Top-2 acc. | Tolerant acc. | Regret median / p90 / max (dec) | Minority recall (1,379 Torino) | Minority regret mean | Spearman | Concordance |
|---|---|---|---|---|---|---|---|---|
| majority (Fez) | 0.577 | 0.577 | 0.607 | 0 / 5.27 / 130.9 | 0 | 4.42 | - | - |
| A (separate classifier) | **0.823** | 1.000 | **0.852** | 0 / **0.167** / 18.7 | 0.84 | 0.059 | 0.73 | 0.80 |
| B (same model) | 0.741 | 0.949 | 0.833 | 0 / 0.208 / 18.7 | 0.82 | 0.050 | **0.79** | **0.86** |
| C (same model) | 0.646 | 0.892 | 0.786 | 0 / 0.245 / 18.7 | 0.83 | 0.064 | 0.75 | 0.84 |

**Per-device regression MAE (decades, finite test targets):**

| | Hanoi | Brisbane | Sherbrooke | Strasbourg | Torino | Fez | Boston | all | all, targets > -20 |
|---|---|---|---|---|---|---|---|---|---|
| B | 3.09 | 4.52 | 6.14 | 5.76 | 0.86 | 1.27 | 0.33 | 3.14 | 0.51 |
| C | 3.07 | 4.59 | 6.13 | 5.92 | 0.90 | 1.34 | 0.49 | 3.20 | 0.56 |

## 3. Reading

- **With all seven devices available, nothing beats always choosing Boston.** A matches the
  majority baseline (0.9950 vs 0.9945; it recovers 5 of the 17 Torino circuits and mis-picks
  Torino on 3), and B and C are below it in strict accuracy. Their errors are almost all
  near-ties: tolerant accuracy is 0.98 (B) and 0.94 (C), the 90th-percentile regret is 0.002
  and 0.017 decades, and the strict misses concentrate on 2-4 qubit circuits (B 0.39, C 0.28
  strict accuracy there, median regret 0.002 to 0.005 decades) where the devices are within a
  few percent of each other. The full7 configuration cannot separate the approaches: the
  label is one-class and the regret scale is set by near-ties.
- **With Boston unavailable, every approach beats the majority baseline by a wide margin**, and
  the ordering is A > B > C in strict and tolerant accuracy and in regret. A's separate
  classifier reaches 0.82 against 0.58; its 90th-percentile regret is 0.17 decades against
  5.27 for the baseline, and the mean regret on the Torino circuits falls from 4.42 to 0.06.
  B, with the same model as in full7, gets 0.74 strict / 0.83 tolerant and the best
  within-circuit ranking (Spearman 0.79, concordance 0.86). All three recover 82 to 84% of the
  Torino circuits. The maximum regret of 18.7 decades is one circuit missed by every approach.
- **B and C lose accuracy by picking devices that never win.** In no_boston B picks a Falcon or
  Eagle device on 6% of test circuits and C on 13% (zero of them are correct), because the
  regression error on those devices is 3 to 6 decades against 0.3 to 1.3 on the Heron
  devices: their targets are deeper and more spread (median -8 to -9 decades, down to -1,048)
  and the Huber loss does not prioritise the top of the ranking. A never makes this mistake
  because those classes have no training support. A ranking-aware loss or a two-stage rule
  (regress, then choose among devices within a margin) is the obvious next step for B and C,
  but it is outside this initial comparison.
- **C does not gain from the hardware features here.** With seven devices the 28 hardware
  columns are a device identifier in disguise; C's per-device MAE equals B's and its selection
  is worse (0.65 vs 0.74 in no_boston), its inference is 4x slower (seven rows per circuit) and
  its training 3x longer. C's value, if any, is for unseen devices, which this experiment
  defers.
- **Regression quality is good where ESP is a probability.** On targets above -20 decades the
  MAE is 0.5 decades for both B and C (Boston 0.27 to 0.44); the overall MAE of 3.1 to 3.2 is
  carried by the deep tail (targets to -1,048), which does not affect selection.
- **Slices** (`slices.md`): in no_boston A is strongest on small circuits (0.96 at 2-4 qubits)
  and all approaches are weakest at 17-20 qubits (0.64 to 0.67); on structured families C
  drops to 0.44 (worse than the 0.79 majority baseline) while A and B stay at 0.83 and 0.68.
  The three approaches agree on the pick on 75 to 89% of test circuits.
- **Seeds**: standard deviations over three seeds are 0.0004 (A full7), 0.005 (A no_boston),
  0.02 to 0.04 (B, C strict accuracy); the no_boston ordering A > B > C holds for every seed.

## 4. Limitations and what this does not show

- One architecture, one loss setting, three seeds, no tuning: the ranking of the approaches is
  a statement about these defaults, not about the approaches' ceilings. B and C in particular
  are penalised by a loss that treats all decades alike.
- full7 metrics are saturated by the majority class; conclusions about selection skill rest on
  the no_boston configuration, a two-class problem between the two remaining Heron devices.
- No unseen-device evaluation was run (deferred); the hardware features' usefulness is untested.
- The structured families contribute 24 distinct feature vectors each; their slice results
  measure interpolation across qubit counts.

## 5. Summary

On the full device set Boston is the true best device for 99.45% of test circuits, so the
majority baseline already reaches 0.9945 strict accuracy. Only A matches it (0.9950); B
(0.888) and C (0.827) fall below it in strict accuracy because they mis-rank near-ties and
occasionally pick never-winning Falcon/Eagle devices, although their tolerant accuracy (0.983
and 0.943) and median regret (0) show that these errors cost almost nothing in ESP. The full
set therefore separates the approaches only through such cheap errors. When Boston is unavailable,
classification (A) selects best (0.82 strict, 0.85 tolerant, 0.17 decades p90 regret),
multi-output regression (B) ranks best (Spearman 0.79, concordance 0.86) and selects second
(0.74 / 0.83), and circuit-device regression (C) is third (0.65 / 0.79) with no benefit from
its hardware features in-distribution. All three recover about 83% of the circuits on which
the majority baseline is wrong.
