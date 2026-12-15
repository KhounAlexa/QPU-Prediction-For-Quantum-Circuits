## Selected circuits

|   n | circuit_id                        | family    |   num_qubits |   depth |   total_gates |   n_two_qubit | reason                                                                               |
|----:|:----------------------------------|:----------|-------------:|--------:|--------------:|--------------:|:-------------------------------------------------------------------------------------|
|   1 | circuit_2q_28d_42g_15196.qasm     | random    |            2 |      28 |            42 |            14 | random, smallest circuits; correct on both sets                                      |
|   2 | circuit_5q_3d_8g_11468.qasm       | random    |            5 |       3 |             8 |             0 | random, Fez is the true best (near-tie); wrong on both sets                          |
|   3 | circuit_11q_420d_770g_16999.qasm  | random    |           11 |     420 |           770 |           385 | random, Torino is the true best; full7 wrong (Boston recommended), no-Boston correct |
|   4 | circuit_25q_728d_1400g_10715.qasm | random    |           25 |     728 |          1400 |           700 | random, largest Torino-best circuit; full7 wrong, no-Boston correct                  |
|   5 | circuit_20q_410d_6316g_5222.qasm  | random    |           20 |     410 |          6316 |          1538 | random, deep 18+ qubit circuit, no-Boston recommendation wrong by > 10 decades       |
|   6 | circuit_25q_1144d_2200g_0139.qasm | random    |           25 |    1144 |          2200 |          1100 | random, deep 16+ qubit circuit; correct on both sets                                 |
|   7 | ghz_chain_21q_002.qasm            | ghz_chain |           21 |      21 |            21 |            20 | ghz_chain, largest; correct on both sets                                             |
|   8 | qft_like_11q_004.qasm             | qft_like  |           11 |      22 |            71 |            60 | qft_like, mid-size; correct on both sets                                             |
|   9 | qpe_like_10q_000.qasm             | qpe_like  |           10 |      27 |            63 |            45 | qpe_like, no-Boston recommendation wrong                                             |
|  10 | dj_like_25q_006.qasm              | dj_like   |           25 |      19 |            75 |            15 | dj_like, no-Boston recommendation wrong                                              |

## Actual best log10 ESP per QPU (best over optimisation levels 0-3; '-' = no finite level)

| circuit_id                        |   n |    hanoi |   brisbane |   sherbrooke |   strasbourg |   torino |     fez |   boston |
|:----------------------------------|----:|---------:|-----------:|-------------:|-------------:|---------:|--------:|---------:|
| circuit_2q_28d_42g_15196.qasm     |   1 |   -0.026 |     -0.019 |       -0.024 |       -0.027 |   -0.027 |  -0.010 |   -0.005 |
| circuit_5q_3d_8g_11468.qasm       |   2 |   -0.012 |     -0.014 |       -0.008 |       -0.017 |   -0.010 |  -0.005 |   -0.005 |
| circuit_11q_420d_770g_16999.qasm  |   3 |  -18.206 |    -15.314 |      -13.994 |      -12.876 |   -3.078 | -12.609 |   -5.333 |
| circuit_25q_728d_1400g_10715.qasm |   4 |  -75.971 |   -222.169 |     -153.283 |     -161.376 |  -11.570 | -55.183 |  -14.336 |
| circuit_20q_410d_6316g_5222.qasm  |   5 | -313.068 |   -370.992 |     -219.030 |     -457.050 |  -85.127 | -66.416 |  -22.875 |
| circuit_25q_1144d_2200g_0139.qasm |   6 | -119.854 |   -307.361 |     -235.350 |     -374.584 |  -51.654 | -69.642 |  -19.823 |
| ghz_chain_21q_002.qasm            |   7 |   -1.206 |     -1.295 |       -1.234 |       -1.862 |   -0.487 |  -0.396 |   -0.109 |
| qft_like_11q_004.qasm             |   8 |   -1.803 |     -1.924 |       -1.958 |       -2.946 |   -1.054 |  -0.975 |   -0.229 |
| qpe_like_10q_000.qasm             |   9 |   -1.958 |     -1.989 |       -1.888 |       -2.438 |   -0.802 |  -0.883 |   -0.229 |
| dj_like_25q_006.qasm              |  10 |   -2.495 |     -2.882 |       -3.388 |       -3.631 |   -0.911 |  -0.813 |   -0.337 |

## Predicted log10 ESP per QPU (Approach B, Huber + ranking loss, lambda 1, seed 0)

| circuit_id                        |   n |    hanoi |   brisbane |   sherbrooke |   strasbourg |   torino |     fez |   boston |
|:----------------------------------|----:|---------:|-----------:|-------------:|-------------:|---------:|--------:|---------:|
| circuit_2q_28d_42g_15196.qasm     |   1 |   -0.153 |     -0.339 |       -0.080 |       -0.209 |    0.012 |   0.018 |    0.160 |
| circuit_5q_3d_8g_11468.qasm       |   2 |    0.198 |      0.228 |        0.052 |        0.091 |   -0.057 |  -0.022 |   -0.082 |
| circuit_11q_420d_770g_16999.qasm  |   3 |  -19.477 |    -17.642 |      -15.344 |      -13.873 |   -3.549 | -10.138 |   -2.874 |
| circuit_25q_728d_1400g_10715.qasm |   4 | -110.212 |   -120.405 |     -110.936 |     -121.217 |  -18.149 | -37.618 |  -10.352 |
| circuit_20q_410d_6316g_5222.qasm  |   5 | -285.892 |   -320.827 |     -232.017 |     -325.685 |  -69.822 | -75.491 |  -23.113 |
| circuit_25q_1144d_2200g_0139.qasm |   6 | -155.451 |   -170.732 |     -154.805 |     -168.362 |  -28.038 | -51.672 |  -14.577 |
| ghz_chain_21q_002.qasm            |   7 |   -1.779 |     -1.363 |       -1.209 |       -2.054 |   -0.299 |  -0.223 |    0.289 |
| qft_like_11q_004.qasm             |   8 |   -1.977 |     -3.126 |       -2.157 |       -3.184 |   -0.987 |  -0.540 |    0.105 |
| qpe_like_10q_000.qasm             |   9 |   -1.506 |     -2.438 |       -1.555 |       -2.463 |   -0.638 |  -0.292 |    0.211 |
| dj_like_25q_006.qasm              |  10 |   -2.803 |     -3.648 |       -3.099 |       -4.214 |   -0.764 |  -0.823 |    0.025 |

## Rankings (1 = best)

actual rank / predicted rank per QPU

|   n | circuit_id                        | hanoi   | brisbane   | sherbrooke   | strasbourg   | torino   | fez   | boston   |
|----:|:----------------------------------|:--------|:-----------|:-------------|:-------------|:---------|:------|:---------|
|   1 | circuit_2q_28d_42g_15196.qasm     | 5 / 5   | 3 / 7      | 4 / 4        | 7 / 6        | 6 / 3    | 2 / 2 | 1 / 1    |
|   2 | circuit_5q_3d_8g_11468.qasm       | 5 / 2   | 6 / 1      | 3 / 4        | 7 / 3        | 4 / 6    | 1 / 5 | 2 / 7    |
|   3 | circuit_11q_420d_770g_16999.qasm  | 7 / 7   | 6 / 6      | 5 / 5        | 4 / 4        | 1 / 2    | 3 / 3 | 2 / 1    |
|   4 | circuit_25q_728d_1400g_10715.qasm | 4 / 4   | 7 / 6      | 5 / 5        | 6 / 7        | 1 / 2    | 3 / 3 | 2 / 1    |
|   5 | circuit_20q_410d_6316g_5222.qasm  | 5 / 5   | 6 / 6      | 4 / 4        | 7 / 7        | 3 / 2    | 2 / 3 | 1 / 1    |
|   6 | circuit_25q_1144d_2200g_0139.qasm | 4 / 5   | 6 / 7      | 5 / 4        | 7 / 6        | 2 / 2    | 3 / 3 | 1 / 1    |
|   7 | ghz_chain_21q_002.qasm            | 4 / 6   | 6 / 5      | 5 / 4        | 7 / 7        | 3 / 3    | 2 / 2 | 1 / 1    |
|   8 | qft_like_11q_004.qasm             | 4 / 4   | 5 / 6      | 6 / 5        | 7 / 7        | 3 / 3    | 2 / 2 | 1 / 1    |
|   9 | qpe_like_10q_000.qasm             | 5 / 4   | 6 / 6      | 4 / 5        | 7 / 7        | 2 / 3    | 3 / 2 | 1 / 1    |
|  10 | dj_like_25q_006.qasm              | 4 / 4   | 5 / 6      | 6 / 5        | 7 / 7        | 3 / 2    | 2 / 3 | 1 / 1    |

|   n | actual_ranking                                                     | predicted_ranking                                                  |   spearman_7 |
|----:|:-------------------------------------------------------------------|:-------------------------------------------------------------------|-------------:|
|   1 | boston > fez > brisbane > sherbrooke > hanoi > torino > strasbourg | boston > fez > torino > sherbrooke > hanoi > strasbourg > brisbane |         0.54 |
|   2 | fez > boston > sherbrooke > torino > hanoi > brisbane > strasbourg | brisbane > hanoi > strasbourg > sherbrooke > fez > torino > boston |        -0.71 |
|   3 | torino > boston > fez > strasbourg > sherbrooke > brisbane > hanoi | boston > torino > fez > strasbourg > sherbrooke > brisbane > hanoi |         0.96 |
|   4 | torino > boston > fez > hanoi > sherbrooke > strasbourg > brisbane | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg |         0.93 |
|   5 | boston > fez > torino > sherbrooke > hanoi > brisbane > strasbourg | boston > torino > fez > sherbrooke > hanoi > brisbane > strasbourg |         0.96 |
|   6 | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg | boston > torino > fez > sherbrooke > hanoi > strasbourg > brisbane |         0.93 |
|   7 | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg | boston > fez > torino > sherbrooke > brisbane > hanoi > strasbourg |         0.89 |
|   8 | boston > fez > torino > hanoi > brisbane > sherbrooke > strasbourg | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg |         0.96 |
|   9 | boston > torino > fez > sherbrooke > hanoi > brisbane > strasbourg | boston > fez > torino > hanoi > sherbrooke > brisbane > strasbourg |         0.93 |
|  10 | boston > fez > torino > hanoi > brisbane > sherbrooke > strasbourg | boston > torino > fez > hanoi > sherbrooke > brisbane > strasbourg |         0.93 |

## Best and recommended QPU

|   n | circuit_id                        | actual best (7)   | recommended (7)   | correct (7)   |   regret (7), decades | actual best (no Boston)   | recommended (no Boston)   | correct (no Boston)   |   regret (no Boston), decades |   best_log10_ESP |
|----:|:----------------------------------|:------------------|:------------------|:--------------|----------------------:|:--------------------------|:--------------------------|:----------------------|------------------------------:|-----------------:|
|   1 | circuit_2q_28d_42g_15196.qasm     | boston            | boston            | True          |                 0.000 | fez                       | fez                       | True                  |                         0.000 |           -0.005 |
|   2 | circuit_5q_3d_8g_11468.qasm       | fez               | brisbane          | False         |                 0.010 | fez                       | brisbane                  | False                 |                         0.010 |           -0.005 |
|   3 | circuit_11q_420d_770g_16999.qasm  | torino            | boston            | False         |                 2.255 | torino                    | torino                    | True                  |                         0.000 |           -3.078 |
|   4 | circuit_25q_728d_1400g_10715.qasm | torino            | boston            | False         |                 2.767 | torino                    | torino                    | True                  |                         0.000 |          -11.570 |
|   5 | circuit_20q_410d_6316g_5222.qasm  | boston            | boston            | True          |                 0.000 | fez                       | torino                    | False                 |                        18.711 |          -22.875 |
|   6 | circuit_25q_1144d_2200g_0139.qasm | boston            | boston            | True          |                 0.000 | torino                    | torino                    | True                  |                         0.000 |          -19.823 |
|   7 | ghz_chain_21q_002.qasm            | boston            | boston            | True          |                 0.000 | fez                       | fez                       | True                  |                         0.000 |           -0.109 |
|   8 | qft_like_11q_004.qasm             | boston            | boston            | True          |                 0.000 | fez                       | fez                       | True                  |                         0.000 |           -0.229 |
|   9 | qpe_like_10q_000.qasm             | boston            | boston            | True          |                 0.000 | torino                    | fez                       | False                 |                         0.081 |           -0.229 |
|  10 | dj_like_25q_006.qasm              | boston            | boston            | True          |                 0.000 | fez                       | torino                    | False                 |                         0.098 |           -0.337 |

## Per-circuit detail

### 1. `circuit_2q_28d_42g_15196.qasm`  (random, smallest circuits; correct on both sets)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |            2 |      28 |            42 |               28 |            14 |                0.25 |                1 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |          -0.02554  |       0.9429 |              -0.1533  |          0.7026 |        -0.1277  |             5 |                5 |
| brisbane   | Eagle        |            2 | finite          |          -0.01913  |       0.9569 |              -0.339   |          0.4581 |        -0.3199  |             3 |                7 |
| sherbrooke | Eagle        |            2 | finite          |          -0.02352  |       0.9473 |              -0.08001 |          0.8317 |        -0.05649 |             4 |                4 |
| strasbourg | Eagle        |            3 | finite          |          -0.0271   |       0.9395 |              -0.2094  |          0.6174 |        -0.1823  |             7 |                6 |
| torino     | Heron r1     |            2 | finite          |          -0.02669  |       0.9404 |               0.01203 |          1.028  |         0.03871 |             6 |                3 |
| fez        | Heron r2     |            2 | finite          |          -0.009709 |       0.9779 |               0.01793 |          1.042  |         0.02764 |             2 |                2 |
| boston     | Heron r3     |            3 | finite          |          -0.004536 |       0.9896 |               0.1596  |          1.444  |         0.1641  |             1 |                1 |

### 2. `circuit_5q_3d_8g_11468.qasm`  (random, Fez is the true best (near-tie); wrong on both sets)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |            5 |       3 |             8 |                8 |             0 |                   0 |                0 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |          -0.01205  |       0.9726 |               0.1982  |          1.578  |         0.2102  |             5 |                2 |
| brisbane   | Eagle        |            2 | finite          |          -0.01436  |       0.9675 |               0.2279  |          1.69   |         0.2423  |             6 |                1 |
| sherbrooke | Eagle        |            2 | finite          |          -0.007553 |       0.9828 |               0.0524  |          1.128  |         0.05995 |             3 |                4 |
| strasbourg | Eagle        |            2 | finite          |          -0.01712  |       0.9613 |               0.09081 |          1.233  |         0.1079  |             7 |                3 |
| torino     | Heron r1     |            2 | finite          |          -0.0104   |       0.9763 |              -0.05684 |          0.8773 |        -0.04644 |             4 |                6 |
| fez        | Heron r2     |            2 | finite          |          -0.004544 |       0.9896 |              -0.02195 |          0.9507 |        -0.0174  |             1 |                5 |
| boston     | Heron r3     |            2 | finite          |          -0.004597 |       0.9895 |              -0.08223 |          0.8275 |        -0.07763 |             2 |                7 |

### 3. `circuit_11q_420d_770g_16999.qasm`  (random, Torino is the true best; full7 wrong (Boston recommended), no-Boston correct)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |           11 |     420 |           770 |              385 |           385 |           0.0833333 |               11 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            1 | finite          |            -18.21  |    6.224e-19 |               -19.48  |       3.336e-20 |         -1.271  |             7 |                7 |
| brisbane   | Eagle        |            1 | finite          |            -15.31  |    4.853e-16 |               -17.64  |       2.278e-18 |         -2.328  |             6 |                6 |
| sherbrooke | Eagle        |            1 | finite          |            -13.99  |    1.014e-14 |               -15.34  |       4.533e-16 |         -1.35   |             5 |                5 |
| strasbourg | Eagle        |            1 | finite          |            -12.88  |    1.329e-13 |               -13.87  |       1.339e-14 |         -0.997  |             4 |                4 |
| torino     | Heron r1     |            1 | finite          |             -3.078 |    0.0008347 |                -3.549 |       0.0002827 |         -0.4702 |             1 |                2 |
| fez        | Heron r2     |            0 | finite          |            -12.61  |    2.459e-13 |               -10.14  |       7.275e-11 |          2.471  |             3 |                3 |
| boston     | Heron r3     |            1 | finite          |             -5.333 |    4.643e-06 |                -2.874 |       0.001337  |          2.459  |             2 |                1 |

### 4. `circuit_25q_728d_1400g_10715.qasm`  (random, largest Torino-best circuit; full7 wrong, no-Boston correct)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |           25 |     728 |          1400 |              700 |           700 |           0.0384615 |               25 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |             -75.97 |   1.069e-76  |               -110.2  |       0         |         -34.24  |             4 |                4 |
| brisbane   | Eagle        |            1 | finite          |            -222.2  |   6.777e-223 |               -120.4  |       0         |         101.8   |             7 |                6 |
| sherbrooke | Eagle        |            1 | finite          |            -153.3  |   5.209e-154 |               -110.9  |       0         |          42.35  |             5 |                5 |
| strasbourg | Eagle        |            1 | finite          |            -161.4  |   4.211e-162 |               -121.2  |       0         |          40.16  |             6 |                7 |
| torino     | Heron r1     |            3 | finite          |             -11.57 |   2.694e-12  |                -18.15 |       7.101e-19 |          -6.579 |             1 |                2 |
| fez        | Heron r2     |            3 | finite          |             -55.18 |   6.557e-56  |                -37.62 |       2.41e-38  |          17.57  |             3 |                3 |
| boston     | Heron r3     |            3 | finite          |             -14.34 |   4.61e-15   |                -10.35 |       4.449e-11 |           3.985 |             2 |                1 |

### 5. `circuit_20q_410d_6316g_5222.qasm`  (random, deep 18+ qubit circuit, no-Boston recommendation wrong by > 10 decades)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |           20 |     410 |          6316 |             4605 |          1538 |            0.187561 |              190 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |            -313.1  |   0          |               -285.9  |       0         |         27.18   |             5 |                5 |
| brisbane   | Eagle        |            2 | finite          |            -371    |   0          |               -320.8  |       0         |         50.16   |             6 |                6 |
| sherbrooke | Eagle        |            2 | finite          |            -219    |   9.331e-220 |               -232    |       0         |        -12.99   |             4 |                4 |
| strasbourg | Eagle        |            3 | finite          |            -457    |   0          |               -325.7  |       0         |        131.4    |             7 |                7 |
| torino     | Heron r1     |            2 | finite          |             -85.13 |   7.463e-86  |                -69.82 |       0         |         15.31   |             3 |                2 |
| fez        | Heron r2     |            2 | finite          |             -66.42 |   3.838e-67  |                -75.49 |       0         |         -9.075  |             2 |                3 |
| boston     | Heron r3     |            2 | finite          |             -22.87 |   1.334e-23  |                -23.11 |       7.707e-24 |         -0.2382 |             1 |                1 |

### 6. `circuit_25q_1144d_2200g_0139.qasm`  (random, deep 16+ qubit circuit; correct on both sets)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| random   |           25 |    1144 |          2200 |             1100 |          1100 |           0.0384615 |               25 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |            -119.9  |   1.4e-120   |               -155.5  |       0         |         -35.6   |             4 |                5 |
| brisbane   | Eagle        |            1 | finite          |            -307.4  |   0          |               -170.7  |       0         |         136.6   |             6 |                7 |
| sherbrooke | Eagle        |            2 | finite          |            -235.3  |   4.472e-236 |               -154.8  |       0         |          80.54  |             5 |                4 |
| strasbourg | Eagle        |            1 | finite          |            -374.6  |   0          |               -168.4  |       0         |         206.2   |             7 |                6 |
| torino     | Heron r1     |            1 | finite          |             -51.65 |   2.22e-52   |                -28.04 |       9.165e-29 |          23.62  |             2 |                2 |
| fez        | Heron r2     |            2 | finite          |             -69.64 |   2.279e-70  |                -51.67 |       0         |          17.97  |             3 |                3 |
| boston     | Heron r3     |            2 | finite          |             -19.82 |   1.504e-20  |                -14.58 |       2.648e-15 |           5.246 |             1 |                1 |

### 7. `ghz_chain_21q_002.qasm`  (ghz_chain, largest; correct on both sets)

| family    |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:----------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| ghz_chain |           21 |      21 |            21 |                1 |            20 |           0.0453515 |               20 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            1 | finite          |            -1.206  |      0.0622  |               -1.779  |         0.01664 |        -0.5727  |             4 |                6 |
| brisbane   | Eagle        |            2 | finite          |            -1.295  |      0.05075 |               -1.363  |         0.04334 |        -0.06847 |             6 |                5 |
| sherbrooke | Eagle        |            2 | finite          |            -1.234  |      0.05836 |               -1.209  |         0.06186 |         0.02531 |             5 |                4 |
| strasbourg | Eagle        |            2 | finite          |            -1.862  |      0.01373 |               -2.054  |         0.00883 |        -0.1916  |             7 |                7 |
| torino     | Heron r1     |            2 | finite          |            -0.4873 |      0.3256  |               -0.299  |         0.5023  |         0.1883  |             3 |                3 |
| fez        | Heron r2     |            3 | finite          |            -0.3963 |      0.4015  |               -0.2226 |         0.5989  |         0.1737  |             2 |                2 |
| boston     | Heron r3     |            1 | finite          |            -0.1085 |      0.7789  |                0.2888 |         1.945   |         0.3973  |             1 |                1 |

### 8. `qft_like_11q_004.qasm`  (qft_like, mid-size; correct on both sets)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| qft_like |           11 |      22 |            71 |               11 |            60 |            0.247934 |               55 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            3 | finite          |            -1.803  |     0.01576  |               -1.977  |       0.01055   |        -0.1743  |             4 |                4 |
| brisbane   | Eagle        |            2 | finite          |            -1.924  |     0.01192  |               -3.126  |       0.0007479 |        -1.202   |             5 |                6 |
| sherbrooke | Eagle        |            2 | finite          |            -1.958  |     0.011    |               -2.157  |       0.006964  |        -0.1987  |             6 |                5 |
| strasbourg | Eagle        |            3 | finite          |            -2.946  |     0.001132 |               -3.184  |       0.0006544 |        -0.2379  |             7 |                7 |
| torino     | Heron r1     |            1 | finite          |            -1.054  |     0.08824  |               -0.9868 |       0.1031    |         0.06755 |             3 |                3 |
| fez        | Heron r2     |            3 | finite          |            -0.9746 |     0.106    |               -0.5404 |       0.2881    |         0.4342  |             2 |                2 |
| boston     | Heron r3     |            2 | finite          |            -0.2288 |     0.5904   |                0.105  |       1.273     |         0.3338  |             1 |                1 |

### 9. `qpe_like_10q_000.qasm`  (qpe_like, no-Boston recommendation wrong)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| qpe_like |           10 |      27 |            63 |               18 |            45 |            0.166667 |               45 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            2 | finite          |            -1.958  |     0.01101  |               -1.506  |        0.03117  |         0.4518  |             5 |                4 |
| brisbane   | Eagle        |            3 | finite          |            -1.989  |     0.01025  |               -2.438  |        0.003644 |        -0.449   |             6 |                6 |
| sherbrooke | Eagle        |            2 | finite          |            -1.888  |     0.01296  |               -1.555  |        0.02786  |         0.3324  |             4 |                5 |
| strasbourg | Eagle        |            2 | finite          |            -2.438  |     0.003646 |               -2.463  |        0.003443 |        -0.02492 |             7 |                7 |
| torino     | Heron r1     |            3 | finite          |            -0.8015 |     0.1579   |               -0.6377 |        0.2303   |         0.1638  |             2 |                3 |
| fez        | Heron r2     |            3 | finite          |            -0.8826 |     0.1311   |               -0.2919 |        0.5107   |         0.5907  |             3 |                2 |
| boston     | Heron r3     |            3 | finite          |            -0.2295 |     0.5895   |                0.2108 |        1.625    |         0.4402  |             1 |                1 |

### 10. `dj_like_25q_006.qasm`  (dj_like, no-Boston recommendation wrong)

| family   |   num_qubits |   depth |   total_gates |   n_single_qubit |   n_two_qubit |   two_qubit_density |   n_unique_pairs |
|:---------|-------------:|--------:|--------------:|-----------------:|--------------:|--------------------:|-----------------:|
| dj_like  |           25 |      19 |            75 |               60 |            15 |           0.0315789 |               15 |

| backend    | generation   |   best_level | target_status   |   actual_log10_ESP |   actual_ESP |   predicted_log10_ESP |   predicted_ESP |   error_decades |   actual_rank |   predicted_rank |
|:-----------|:-------------|-------------:|:----------------|-------------------:|-------------:|----------------------:|----------------:|----------------:|--------------:|-----------------:|
| hanoi      | Falcon       |            1 | finite          |            -2.495  |    0.0032    |              -2.803   |       0.001575  |        -0.3078  |             4 |                4 |
| brisbane   | Eagle        |            2 | finite          |            -2.882  |    0.001313  |              -3.648   |       0.0002247 |        -0.7666  |             5 |                6 |
| sherbrooke | Eagle        |            2 | finite          |            -3.388  |    0.0004088 |              -3.099   |       0.0007967 |         0.2898  |             6 |                5 |
| strasbourg | Eagle        |            2 | finite          |            -3.631  |    0.0002339 |              -4.214   |       6.108e-05 |        -0.5832  |             7 |                7 |
| torino     | Heron r1     |            1 | finite          |            -0.9109 |    0.1228    |              -0.7643  |       0.1721    |         0.1467  |             3 |                2 |
| fez        | Heron r2     |            3 | finite          |            -0.8127 |    0.1539    |              -0.823   |       0.1503    |        -0.01034 |             2 |                3 |
| boston     | Heron r3     |            3 | finite          |            -0.3372 |    0.46      |               0.02535 |       1.06      |         0.3626  |             1 |                1 |

