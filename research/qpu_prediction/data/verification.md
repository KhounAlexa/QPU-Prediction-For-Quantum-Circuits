# Dataset verification (verify_datasets.py)

## Dimensions
- PASS: circuits rows ((21113, 56))
- PASS: targets rows = 21,113 x 7 ((147791, 7))
- PASS: hardware rows
- PASS: A rows ((21113, 64))
- PASS: B rows ((21113, 70))
- PASS: C rows ((147791, 93))
- PASS: circuit ids unique and identical across circuits/A/B

## Feature columns
- PASS: 50 circuit features, same names and order as circuit_features.csv
- PASS: circuits: all 50 features present
- PASS: A: all 50 features present
- PASS: B: all 50 features present
- PASS: C: all 50 features present
- PASS: feature values identical to circuit_features.csv
- PASS: C: all hardware features present (28 hw features)
- PASS: C: identity columns are metadata, not inputs
- PASS: hardware features vary across devices (28 of 28 non-constant)

## Target values
- PASS: non-finite targets = 44 with status no_finite_level
- PASS: finite targets have no NaN and are <= 0 (min -1048.2, max -0.000672)
- PASS: targets unclipped (minimum below -1000 decades) (min -1048.2)
- PASS: target >= log10 of the best nonzero linear ESP (never below it)
- PASS: target == log10 best linear ESP where that is representable (146591 pairs compared; recovered-underflow pairs with no nonzero level: 1156)
- PASS: best_level in 0..3 for finite, -1 for non-finite
- PASS: the best level never has linear ESP == 0 unless recovered underflow (underflow-recovered best levels: 1156)
- PASS: B targets equal the targets table
- PASS: B status flags match NaN targets
- PASS: C targets equal the targets table
- PASS: A label = argmax over the seven finite targets
- PASS: A no-Boston label = argmax over the six other devices

## Missing values
- PASS: no NaN in circuit features
- PASS: no NaN in hardware features
- PASS: only the 44 target NaNs in C (C NaN cells = 44)
- PASS: only the 44 target NaNs in B
- PASS: no NaN in A

## Device coverage
- PASS: every circuit has all 7 devices in targets and C
- PASS: Nighthawk absent
- PASS: every circuit has >= 6 finite targets (circuits with 6: 44)

## Split
- PASS: every circuit has exactly one split
- PASS: no feature group spans two splits (17067 groups)
- PASS: no identical feature vector in two splits
- PASS: A: split equals the shared circuit split
- PASS: B: split equals the shared circuit split
- PASS: C: split equals the shared circuit split
- PASS: C: all 7 rows of a circuit in one split
- PASS: split fractions near 70/15/15 (train 0.694, test 0.155, val 0.152)
- PASS: split identical to the reviewed proposal

| family | train | val | test |
|---|---|---|---|
| cnot_chain_rot | 351 | 74 | 55 |
| dj_like | 345 | 61 | 74 |
| ghz_chain | 280 | 100 | 100 |
| layered_entangler | 344 | 72 | 64 |
| qft_like | 344 | 65 | 71 |
| qpe_like | 260 | 100 | 120 |
| random | 12441 | 2633 | 2679 |
| wstate_like | 280 | 100 | 100 |

## Label distribution per split (no rebalancing)

full7:

| split | torino | fez | boston |
|---|---|---|---|
| test | 17 | 1 | 3245 |
| train | 70 | 2 | 14573 |
| val | 13 | 0 | 3192 |

majority device (train): boston; its test accuracy = 0.9945

no_boston:

| split | hanoi | sherbrooke | torino | fez |
|---|---|---|---|---|
| test | 0 | 0 | 1379 | 1884 |
| train | 2 | 1 | 6329 | 8313 |
| val | 0 | 0 | 1391 | 1814 |

majority device (train): fez; its test accuracy = 0.5774

## Target summary per device (finite)

| backend | n | min | p25 | median | p75 | max |
|---|---|---|---|---|---|---|
| hanoi | 21113 | -545.0 | -42.20 | -9.41 | -1.038 | -0.0025 |
| brisbane | 21113 | -607.1 | -44.63 | -8.85 | -1.203 | -0.0025 |
| sherbrooke | 21070 | -1048.2 | -37.63 | -7.96 | -1.026 | -0.0015 |
| strasbourg | 21113 | -813.0 | -43.09 | -8.41 | -1.203 | -0.0032 |
| torino | 21113 | -132.0 | -10.87 | -2.66 | -0.460 | -0.0024 |
| fez | 21112 | -232.6 | -12.39 | -2.59 | -0.353 | -0.00073 |
| boston | 21113 | -53.0 | -3.79 | -0.86 | -0.124 | -0.00067 |
