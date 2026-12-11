# Follow-up experiment: combined regression + pairwise ranking loss for Approaches B and C

Branch `ml/qpu-prediction-dataset`, 2026-12-11. One controlled change to the initial
experiment (`training_report.md`): the masked Huber loss of B and C is combined with a
within-circuit pairwise ranking loss. Datasets, ESP targets, features, split, preprocessing,
architecture, optimiser, early-stopping rule, seeds and evaluation code are unchanged
(`scripts/train_rank.py` imports them from `scripts/train_mlp.py`). No rebalancing, ESP
unchanged, unseen-device evaluation still deferred. Outputs: `models/ranking/` (36 state
dicts), `results/ranking_loss/` (`config.json`, `lambda_selection.csv`, `loss_curves.csv`,
`metrics_per_seed.csv`, `metrics_summary.csv`, `test_predictions.csv.gz`, `tables.md`).
Runtime about 25 minutes for the whole sweep.

## 1. Setup

| Item | Choice |
|---|---|
| loss | masked Huber (delta 1 decade, as before) + lambda x pairwise ranking loss |
| ranking loss | RankNet-style logistic: for each circuit and each device pair (i, j), softplus(-sign(y_i - y_j) (p_i - p_j)); mean over the valid pairs in the batch |
| invalid targets | a pair contributes only if both targets are finite (the 44 no-finite-level pairs enter neither the Huber nor the ranking term) |
| near-ties | pairs whose true gap is at most 0.05 decades (the tolerance used in evaluation) are excluded; 13.6% of all finite device pairs, mostly 2-4 qubit circuits where several devices are equivalent |
| grouping, B | the 7 outputs of a circuit row form the group (21 candidate pairs per circuit) |
| grouping, C | the 7 circuit-device rows of a circuit are kept together: batches are drawn by circuit (36 circuits = 252 rows, about the original 256-row batch) and predictions are reshaped to (circuits, 7) before the ranking term. lambda = 0 under this batching is a control that separates the batching change from the loss change |
| lambda grid | 0, 0.1, 0.3, 1, 3, 10; 3 seeds each (seeds 0-2 as before) |
| selection | validation split only: mean over seeds of strict best-device accuracy, averaged over the full7 and no_boston candidate sets; smallest lambda on ties. Early stopping uses the combined validation loss of the run's own lambda |
| comparison | test split, same metrics and majority baselines as `training_report.md`; the stored A, B, C results are reused unchanged |

Sanity check: B with lambda = 0 reproduces the stored B results exactly (same seeds, same
batching), so every difference below is due to the ranking term.

## 2. Lambda selection on the validation split (means over 3 seeds)

| Approach | lambda | strict acc. full7 | strict acc. no_boston | mean of sets | tolerant no_boston | Spearman | MAE all | MAE targets > -20 |
|---|---|---|---|---|---|---|---|---|
| B | 0 | 0.906 | 0.771 | 0.839 | 0.848 | 0.846 | 2.95 | 0.479 |
| B | 0.1 | 0.936 | 0.799 | 0.867 | 0.856 | 0.895 | 2.97 | 0.508 |
| B | 0.3 | 0.947 | 0.786 | 0.867 | 0.857 | 0.889 | 2.98 | 0.507 |
| B | **1** | 0.988 | 0.798 | **0.893** | 0.863 | 0.904 | 3.03 | 0.567 |
| B | 3 | 0.970 | 0.814 | 0.892 | 0.870 | 0.913 | 3.20 | 0.705 |
| B | 10 | 0.944 | 0.804 | 0.874 | 0.872 | 0.887 | 3.77 | 0.966 |
| C | 0 (control) | 0.895 | 0.695 | 0.795 | 0.809 | 0.823 | 2.94 | 0.510 |
| C | 0.1 | 0.924 | 0.734 | 0.829 | 0.845 | 0.855 | 3.01 | 0.553 |
| C | 0.3 | 0.838 | 0.716 | 0.777 | 0.837 | 0.785 | 3.01 | 0.556 |
| C | 1 | 0.891 | 0.736 | 0.814 | 0.847 | 0.815 | 3.09 | 0.582 |
| C | 3 | 0.911 | 0.767 | 0.839 | 0.862 | 0.840 | 3.24 | 0.678 |
| C | **10** | 0.919 | 0.774 | **0.846** | 0.861 | 0.866 | 3.73 | 1.037 |

Selected: lambda = 1 for B, lambda = 10 for C. The selection rule looks at accuracy only;
the MAE columns show that for C the selected weight is also the one that degrades the
regression most, which is discussed in section 4. For B, lambda = 1 and 3 are within seed
noise of each other on accuracy (seed standard deviation 0.02 on no_boston) and lambda = 1 is
the cheaper one in MAE.

## 3. Test-split comparison (means over 3 seeds; standard deviations in `results/ranking_loss/tables.md`)

**Full candidate set (7 devices).** Majority baseline (Boston): 0.9945 strict, 0.9948 tolerant.

| Approach | Strict acc. | Top-2 | Tolerant acc. | Regret p90 / max (dec) | Spearman | Concordance | MAE all | MAE > -20 | Never-winning device picked (of 3,263) |
|---|---|---|---|---|---|---|---|---|---|
| A (stored) | **0.9950** | 1.000 | 0.9953 | 0 / 4.03 | 0.80 | 0.86 | - | - | 0 |
| B (stored) | 0.888 | 0.926 | 0.983 | 0.002 / 2.94 | 0.83 | 0.88 | 3.14 | 0.507 | 197 |
| B + rank, lambda 1 | 0.990 | 0.998 | 0.9947 | 0 / 2.94 | **0.90** | **0.91** | 3.18 | 0.584 | 14 |
| C (stored) | 0.827 | 0.856 | 0.943 | 0.017 / 2.94 | 0.76 | 0.85 | 3.20 | 0.556 | 391 |
| C, lambda 0 (batching control) | 0.882 | 0.909 | 0.960 | 0.011 / 2.94 | 0.81 | 0.87 | 3.16 | 0.528 | 287 |
| C + rank, lambda 10 | 0.916 | 0.937 | 0.9948 | 0 / 2.94 | 0.86 | 0.90 | 3.85 | 1.047 | 161 |

**Boston unavailable (6 devices).** Majority baseline (Fez): 0.577 strict, 0.607 tolerant, regret p90 5.27.

| Approach | Strict acc. | Top-2 | Tolerant acc. | Regret p90 / max (dec) | Minority (Torino) recall | Spearman | Concordance | Never-winning device picked |
|---|---|---|---|---|---|---|---|---|
| A (stored, own classifier) | **0.823** | 1.000 | 0.852 | 0.167 / 18.7 | 0.839 | 0.73 | 0.80 | 0 |
| B (stored) | 0.741 | 0.949 | 0.833 | 0.208 / 18.7 | 0.823 | 0.79 | 0.86 | 204 |
| B + rank, lambda 1 | 0.788 | 0.990 | 0.849 | 0.180 / 23.0 | 0.835 | **0.84** | 0.88 | 44 |
| C (stored) | 0.646 | 0.892 | 0.786 | 0.245 / 18.7 | 0.831 | 0.75 | 0.84 | 422 |
| C, lambda 0 (batching control) | 0.686 | 0.928 | 0.811 | 0.234 / 31.5 | 0.802 | 0.78 | 0.85 | 303 |
| C + rank, lambda 10 | 0.762 | 0.951 | **0.855** | **0.165** / 27.2 | 0.820 | 0.84 | **0.88** | 177 |

Seed standard deviations of the strict accuracy at the selected lambda: 0.006 (B, full7),
0.023 (B, no_boston), 0.008 (C, full7), 0.011 (C, no_boston). Inference cost is unchanged
(same networks): 0.25 ms per 1,000 circuits for B, 1.1 ms for C in this run.

Per-device MAE on targets above -20 decades (test, decades):

| Approach | hanoi | brisbane | sherbrooke | strasbourg | torino | fez | boston |
|---|---|---|---|---|---|---|---|
| B (stored) | 0.58 | 0.51 | 0.68 | 0.57 | 0.44 | 0.52 | 0.27 |
| B + rank, lambda 1 | 0.63 | 0.61 | 0.71 | 0.65 | 0.46 | 0.60 | 0.42 |
| C (stored) | 0.59 | 0.51 | 0.66 | 0.60 | 0.51 | 0.60 | 0.44 |
| C, lambda 0 (control) | 0.55 | 0.49 | 0.64 | 0.57 | 0.49 | 0.58 | 0.38 |
| C + rank, lambda 10 | 0.99 | 1.15 | 0.97 | 1.25 | 0.67 | 1.08 | 1.23 |

## 4. Reading

**B: selection improves, ESP prediction is barely affected.** With lambda = 1 the strict
accuracy rises from 0.888 to 0.990 on the full set (now within 0.005 of A and the majority
baseline) and from 0.741 to 0.788 without Boston; top-2 accuracy without Boston rises to
0.990, and the ranking agreement, already the best of the three approaches, improves further
(Spearman 0.79 to 0.84, concordance 0.86 to 0.88). The cost is a 15% increase of the MAE on
targets above -20 decades (0.51 to 0.58, i.e. 0.08 decades) and 1% on the overall MAE; the
Boston MAE rises from 0.27 to 0.42 decades. The main mechanism is the one identified in the
initial report: picks of never-winning Falcon and Eagle devices fall from 197 to 14 circuits
on the full set and from 204 to 44 without Boston, because the ranking term penalises any
circuit in which such a device is scored above a Heron device, which the Huber loss, with
regression errors of 3 to 6 decades on those devices, did not do.

**C: selection improves more, but the regression degrades substantially at the selected
weight.** Two effects add up. Drawing batches by circuit alone (lambda = 0) already lifts C
from 0.827 to 0.882 (full7) and 0.646 to 0.686 (no_boston) with a slightly better MAE, so part
of C's initial deficit was optimisation rather than the approach. The ranking term then adds
another 0.03 to 0.08 of strict accuracy, and with lambda = 10 C has the best tolerant
accuracy (0.855) and the lowest p90 regret (0.165 decades) of any model without Boston. But
the MAE on targets above -20 decades nearly doubles (0.56 to 1.05) and the overall MAE rises
20%; C at lambda = 10 is a ranker that no longer predicts ESP values accurately. lambda = 3
(test: 0.906 / 0.747 strict, 0.853 tolerant, MAE > -20 of 0.69) is the compromise if the
predicted values matter; the validation rule, which looks at accuracy only, did not prefer it.

**A remains the best strict selector without Boston** (0.823 against 0.788 for B + rank,
which is above the seed noise of 0.02), but the gap has halved, B + rank is equal to A in
tolerant accuracy (0.849 vs 0.852) and p90 regret (0.18 vs 0.17 decades), and it keeps a
per-device ESP estimate and a full ranking that A does not provide. On the full set the three
are now indistinguishable in selection.

**What the ranking loss does not fix.** The roughly 120 test circuits with regret above
1 decade without Boston are the same under every variant: 18 to 20 qubit random circuits in
which Torino and Fez differ by 15 to 30 decades and the models pick the wrong one. The worst
cases (18.7 and 31.5 decades) are single circuits and move between variants only because the
seed changes which one is mis-ranked. These are not ranking-calibration errors but circuits
whose deep-tail ESP the features do not predict; they drive the max regret and are untouched
by the pairwise term.

## 5. Answer to the question posed

- B: yes. Selection accuracy improves on both candidate sets (+0.10 and +0.05 strict, +0.04
  top-2 without Boston) and the ranking agreement improves, while the ESP prediction error
  grows by 0.08 decades on the usable range and the overall MAE by 1%. lambda = 1 is the
  recommended setting for B.
- C: selection improves (+0.09 and +0.12 strict over the stored C, of which +0.05 / +0.04
  come from circuit-grouped batching alone), but at the validation-selected lambda = 10 the
  ESP prediction degrades substantially (MAE on the usable range doubles). The improvement is
  real but should be taken at lambda = 3 if C's predicted values are to be used; C still does
  not beat B + rank on any selection metric except tolerant accuracy and p90 regret, where
  the margin is within seed noise.

## 6. Limitations

- One loss form (logistic, unweighted pairs, margin 0) and one tie threshold; a margin or a
  top-weighted pairwise loss was not tried. The weight was selected on accuracy alone; a
  rule that trades accuracy against MAE would select lambda = 3 for C.
- The full7 selection metrics still saturate at the majority rate; the no_boston set remains
  a two-class problem between Torino and Fez.
- Three seeds; the no_boston strict accuracy of B + rank varies by 0.02 across seeds and the
  count of never-winning picks by an order of magnitude across seeds (see `metrics_per_seed.csv`).
- Unseen-device evaluation for C is deferred, as requested.
