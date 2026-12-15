# Demonstration: Approach B with the combined Huber + ranking loss on 10 test circuits

Branch `ml/qpu-prediction-dataset`, 2026-12-15. The trained model of the ranking-loss follow-up
(`ranking_loss_report.md`), Approach B with lambda = 1, seed 0
(`models/ranking/B_rank_lam1_seed0.pt`), is loaded as is and applied to the test split. Nothing is
retrained and no methodology changes: the stored preprocessing (fitted on the training split) is
reused, and the loaded model reproduces the stored test predictions to 3e-5 decades. Script:
`scripts/demo_B_rank.py`. Outputs in `results/demo_B_rank/`: `demo_tables.md` (all tables,
including a per-circuit detail block with linear ESP where representable), `demo_summary.csv`,
`demo_circuit_device_table.csv` (one row per circuit x QPU), `test_summary_all_circuits.csv`
(all 3,263 test circuits), and three charts.

All ESP values are log10 ESP of the best optimisation level per circuit-QPU pair (the Approach B
target), so values down to -457 decades are shown without underflow. Seed 0 alone scores 0.983
strict accuracy on the full set and 0.786 without Boston (the 3-seed means are 0.990 and 0.788).

## 1. The 10 circuits

Selected by fixed rules in the script (not by hand): 2 to 25 qubits, depth 3 to 1,144, random
circuits plus four structured families, with correct and incorrect recommendations on both
candidate sets and three circuits where Boston is not the true best device.

| n | circuit | family | qubits | depth | gates (2q) | why it is shown |
|---|---|---|---|---|---|---|
| 1 | circuit_2q_28d_42g_15196 | random | 2 | 28 | 42 (14) | smallest circuits; correct on both sets |
| 2 | circuit_5q_3d_8g_11468 | random | 5 | 3 | 8 (0) | Fez is the true best by a near-tie; wrong on both sets |
| 3 | circuit_11q_420d_770g_16999 | random | 11 | 420 | 770 (385) | Torino is the true best; Boston recommended (wrong), no-Boston correct |
| 4 | circuit_25q_728d_1400g_10715 | random | 25 | 728 | 1,400 (700) | largest Torino-best circuit; Boston recommended (wrong), no-Boston correct |
| 5 | circuit_20q_410d_6316g_5222 | random | 20 | 410 | 6,316 (1,538) | no-Boston recommendation wrong by 18.7 decades (the largest test regret) |
| 6 | circuit_25q_1144d_2200g_0139 | random | 25 | 1,144 | 2,200 (1,100) | deepest circuit; correct on both sets |
| 7 | ghz_chain_21q_002 | ghz_chain | 21 | 21 | 21 (20) | correct on both sets |
| 8 | qft_like_11q_004 | qft_like | 11 | 22 | 71 (60) | correct on both sets |
| 9 | qpe_like_10q_000 | qpe_like | 10 | 27 | 63 (45) | no-Boston recommendation wrong (near-tie) |
| 10 | dj_like_25q_006 | dj_like | 25 | 19 | 75 (15) | no-Boston recommendation wrong (near-tie) |

## 2. Actual and predicted log10 ESP per QPU

Actual (best over levels 0-3):

| n | hanoi | brisbane | sherbrooke | strasbourg | torino | fez | boston |
|---|---|---|---|---|---|---|---|
| 1 | -0.026 | -0.019 | -0.024 | -0.027 | -0.027 | -0.010 | **-0.005** |
| 2 | -0.012 | -0.014 | -0.008 | -0.017 | -0.010 | **-0.005** | -0.005 |
| 3 | -18.206 | -15.314 | -13.994 | -12.876 | **-3.078** | -12.609 | -5.333 |
| 4 | -75.971 | -222.169 | -153.283 | -161.376 | **-11.570** | -55.183 | -14.336 |
| 5 | -313.068 | -370.992 | -219.030 | -457.050 | -85.127 | -66.416 | **-22.875** |
| 6 | -119.854 | -307.361 | -235.350 | -374.584 | -51.654 | -69.642 | **-19.823** |
| 7 | -1.206 | -1.295 | -1.234 | -1.862 | -0.487 | -0.396 | **-0.109** |
| 8 | -1.803 | -1.924 | -1.958 | -2.946 | -1.054 | -0.975 | **-0.229** |
| 9 | -1.958 | -1.989 | -1.888 | -2.438 | -0.802 | -0.883 | **-0.229** |
| 10 | -2.495 | -2.882 | -3.388 | -3.631 | -0.911 | -0.813 | **-0.337** |

Predicted by the model (bold = recommended):

| n | hanoi | brisbane | sherbrooke | strasbourg | torino | fez | boston |
|---|---|---|---|---|---|---|---|
| 1 | -0.153 | -0.339 | -0.080 | -0.209 | 0.012 | 0.018 | **0.160** |
| 2 | 0.198 | **0.228** | 0.052 | 0.091 | -0.057 | -0.022 | -0.082 |
| 3 | -19.477 | -17.642 | -15.344 | -13.873 | -3.549 | -10.138 | **-2.874** |
| 4 | -110.212 | -120.405 | -110.936 | -121.217 | -18.149 | -37.618 | **-10.352** |
| 5 | -285.892 | -320.827 | -232.017 | -325.685 | -69.822 | -75.491 | **-23.113** |
| 6 | -155.451 | -170.732 | -154.805 | -168.362 | -28.038 | -51.672 | **-14.577** |
| 7 | -1.779 | -1.363 | -1.209 | -2.054 | -0.299 | -0.223 | **0.289** |
| 8 | -1.977 | -3.126 | -2.157 | -3.184 | -0.987 | -0.540 | **0.105** |
| 9 | -1.506 | -2.438 | -1.555 | -2.463 | -0.638 | -0.292 | **0.211** |
| 10 | -2.803 | -3.648 | -3.099 | -4.214 | -0.764 | -0.823 | **0.025** |

![actual vs predicted log10 ESP per QPU](results/demo_B_rank/demo_esp_per_qpu.png)

## 3. Rankings (1 = best)

| n | actual ranking | predicted ranking | Spearman (7 QPUs) |
|---|---|---|---|
| 1 | boston > fez > brisbane > sherbrooke > hanoi > torino > strasbourg | boston > fez > torino > sherbrooke > hanoi > strasbourg > brisbane | 0.54 |
| 2 | fez > boston > sherbrooke > torino > hanoi > brisbane > strasbourg | brisbane > hanoi > strasbourg > sherbrooke > fez > torino > boston | -0.71 |
| 3 | torino > boston > fez > strasbourg > sherbrooke > brisbane > hanoi | boston > torino > fez > strasbourg > sherbrooke > brisbane > hanoi | 0.96 |
| 4 | torino > boston > fez > hanoi > sherbrooke > strasbourg > brisbane | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg | 0.93 |
| 5 | boston > fez > torino > sherbrooke > hanoi > brisbane > strasbourg | boston > torino > fez > sherbrooke > hanoi > brisbane > strasbourg | 0.96 |
| 6 | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg | boston > torino > fez > sherbrooke > hanoi > strasbourg > brisbane | 0.93 |
| 7 | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg | boston > fez > torino > sherbrooke > brisbane > hanoi > strasbourg | 0.89 |
| 8 | boston > fez > torino > hanoi > brisbane > sherbrooke > strasbourg | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg | 0.96 |
| 9 | boston > torino > fez > sherbrooke > hanoi > brisbane > strasbourg | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg | 0.93 |
| 10 | boston > fez > torino > hanoi > brisbane > sherbrooke > strasbourg | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg | 0.93 |

![actual vs predicted rankings](results/demo_B_rank/demo_rankings.png)

## 4. Actual best and recommended QPU

| n | actual best (7) | recommended (7) | regret (dec) | actual best (no Boston) | recommended (no Boston) | regret (dec) |
|---|---|---|---|---|---|---|
| 1 | boston | boston, correct | 0 | fez | fez, correct | 0 |
| 2 | fez | brisbane, **wrong** | 0.010 | fez | brisbane, **wrong** | 0.010 |
| 3 | torino | boston, **wrong** | 2.255 | torino | torino, correct | 0 |
| 4 | torino | boston, **wrong** | 2.767 | torino | torino, correct | 0 |
| 5 | boston | boston, correct | 0 | fez | torino, **wrong** | 18.711 |
| 6 | boston | boston, correct | 0 | torino | torino, correct | 0 |
| 7 | boston | boston, correct | 0 | fez | fez, correct | 0 |
| 8 | boston | boston, correct | 0 | fez | fez, correct | 0 |
| 9 | boston | boston, correct | 0 | torino | fez, **wrong** | 0.081 |
| 10 | boston | boston, correct | 0 | fez | torino, **wrong** | 0.098 |

![predicted vs actual over the test split](results/demo_B_rank/demo_pred_vs_actual.png)

## 5. What the examples show

- **The device ordering is reproduced in the bulk.** In 8 of the 10 circuits Boston, then the
  two older Herons, then the Eagle and Falcon devices come out in the right tiers, with
  Spearman 0.89 to 0.96 over the 7 QPUs. The errors are swaps inside a tier.
- **Near-ties are where the recommendation fails, at negligible cost.** Circuits 2, 9 and 10 are
  decided by 0.01 to 0.10 decades between the true best and the runner-up, and the model picks
  the runner-up; the ESP lost is 2% to 20%. Circuit 2 is the one test circuit where Fez beats
  Boston, by 0.0001 decades.
- **Boston-is-not-best circuits are recognised but under-weighted.** On circuits 3 and 4 Torino
  truly beats Boston by 2.3 and 2.8 decades. The model ranks Torino second behind Boston on the
  full set, so the full-set recommendation is wrong, but it correctly recommends Torino once
  Boston is unavailable. The predicted Torino values (-3.5 and -18.1) are close to the actual
  ones (-3.1 and -11.6); the error is an over-optimistic Boston (-2.9 and -10.4 predicted
  against -5.3 and -14.3 actual).
- **Deep-tail swaps are the expensive errors.** Circuit 5 has Boston at -23 decades and Fez and
  Torino at -66 and -85; the model predicts -70 and -75 and swaps them, costing 18.7 decades
  without Boston. This is the largest no-Boston regret in the test split and is a circuit whose
  ESP is far below any usable value on every device.
- **Predictions can exceed 0 decades.** On the shallow circuits 1, 2 and 7 to 10 the predicted
  Boston (and for circuit 2 the Falcon and Eagle) values are slightly positive (up to 0.29),
  which corresponds to ESP > 1 and is not physical. The regression head is unconstrained; this
  does not affect rankings but a clip at 0 would be needed before reporting linear ESP values.
- **Regression accuracy on the usable range** is 0.3 to 0.6 decades for the Heron devices and
  larger for the older devices (circuits 4 and 6 show 40 to 200 decade errors on Eagle devices
  whose true ESP is 10^-150 or lower), consistent with the per-device MAE in the training reports.
