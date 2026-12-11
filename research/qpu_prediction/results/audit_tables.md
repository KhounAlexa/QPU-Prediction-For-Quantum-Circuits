# Dataset audit tables (dataset_audit.py)

### Rows per zero kind, by backend (levels 0-3, 21,113 circuits each)
| backend    |   calibration_zero |   nonzero |   underflow |
|:-----------|-------------------:|----------:|------------:|
| hanoi      |              20572 |     63454 |         426 |
| brisbane   |               7338 |     75547 |        1567 |
| sherbrooke |              19433 |     64248 |         771 |
| strasbourg |                289 |     78807 |        5356 |
| torino     |               6753 |     77699 |           0 |
| fez        |               6297 |     78155 |           0 |
| boston     |                  0 |     84452 |           0 |

### Rows per zero kind, by level
|   level |   calibration_zero |   nonzero |   underflow |
|--------:|-------------------:|----------:|------------:|
|       0 |              50547 |     94383 |        2861 |
|       1 |               8632 |    137238 |        1921 |
|       2 |               1026 |    145016 |        1749 |
|       3 |                477 |    145725 |        1589 |

### Circuit-device pairs with no finite log-space ESP at any level (every level uses a faulty gate)
| backend    |   pairs |   no_finite_level |
|:-----------|--------:|------------------:|
| hanoi      |   21113 |                 0 |
| brisbane   |   21113 |                 0 |
| sherbrooke |   21113 |                43 |
| strasbourg |   21113 |                 0 |
| torino     |   21113 |                 0 |
| fez        |   21113 |                 1 |
| boston     |   21113 |                 0 |

### Which level gives the best ESP per device (finite pairs)
| backend    |   0 |    1 |     2 |     3 |
|:-----------|----:|-----:|------:|------:|
| hanoi      | 272 | 2750 | 10596 |  7495 |
| brisbane   | 119 | 2695 | 10211 |  8088 |
| sherbrooke | 217 | 3667 |  9740 |  7446 |
| strasbourg | 707 | 3228 |  8827 |  8351 |
| torino     |  49 | 1842 |  8369 | 10853 |
| fez        | 224 | 2116 | 10744 |  8028 |
| boston     |   0 | 2145 |  9356 |  9612 |

### Winning device (best log-space ESP over levels 0-3, 7 devices)
21113 circuits. Agreement with the stored linear-space label (features_best_esp.csv): 1.0000. Majority-device baseline accuracy = 0.9951 (boston).
| backend    |   wins |    share |
|:-----------|-------:|---------:|
| hanoi      |      0 | 0        |
| brisbane   |      0 | 0        |
| sherbrooke |      0 | 0        |
| strasbourg |      0 | 0        |
| torino     |    100 | 0.00474  |
| fez        |      3 | 0.000142 |
| boston     |  21010 | 0.995    |

### Winning device by family
| family            |   hanoi |   brisbane |   sherbrooke |   strasbourg |   torino |   fez |   boston |
|:------------------|--------:|-----------:|-------------:|-------------:|---------:|------:|---------:|
| cnot_chain_rot    |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| dj_like           |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| ghz_chain         |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| layered_entangler |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| qft_like          |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| qpe_like          |       0 |          0 |            0 |            0 |        0 |     0 |      480 |
| random            |       0 |          0 |            0 |            0 |      100 |     3 |    17650 |
| wstate_like       |       0 |          0 |            0 |            0 |        0 |     0 |      480 |

### Winning device by qubit count
| qbin   |   hanoi |   brisbane |   sherbrooke |   strasbourg |   torino |   fez |   boston |
|:-------|--------:|-----------:|-------------:|-------------:|---------:|------:|---------:|
| 2-4    |       0 |          0 |            0 |            0 |        0 |     2 |     2561 |
| 5-8    |       0 |          0 |            0 |            0 |        0 |     1 |     3563 |
| 9-12   |       0 |          0 |            0 |            0 |       27 |     0 |     3362 |
| 13-16  |       0 |          0 |            0 |            0 |       39 |     0 |     3601 |
| 17-20  |       0 |          0 |            0 |            0 |       11 |     0 |     3503 |
| 21-25  |       0 |          0 |            0 |            0 |       23 |     0 |     4420 |

### Margin between the best and the second-best device (decades of ESP)
Share of circuits with margin < 0.05 decades (within 12%): 0.152; < 0.3 decades (within 2x): 0.278; > 1 decade: 0.572.
|   quantile |   margin_decades |
|-----------:|-----------------:|
|       0.05 |         0.000938 |
|       0.1  |         0.0137   |
|       0.25 |         0.222    |
|       0.5  |         1.52     |
|       0.75 |         6.59     |
|       0.9  |        16.9      |
|       0.95 |        27        |

### Margin by qubit count
| qbin   |    count |      25% |     50% |    75% |
|:-------|---------:|---------:|--------:|-------:|
| 2-4    | 2.56e+03 | 0.000841 | 0.00517 |  0.105 |
| 5-8    | 3.56e+03 | 0.0471   | 0.324   |  1.46  |
| 9-12   | 3.39e+03 | 0.368    | 1.15    |  4.16  |
| 13-16  | 3.64e+03 | 0.81     | 2.25    |  7.56  |
| 17-20  | 3.51e+03 | 1.33     | 4.43    | 12.3   |
| 21-25  | 4.44e+03 | 2.08     | 7.35    | 19.8   |

### Second-best device
| backend    |   count |
|:-----------|--------:|
| fez        |   12008 |
| torino     |    8999 |
| boston     |     103 |
| hanoi      |       2 |
| sherbrooke |       1 |

### Best device within each generation (diagnostic only, not a label proposal)
| backend    |   Falcon |   Eagle |   Heron |
|:-----------|---------:|--------:|--------:|
| hanoi      |    21113 |       0 |       0 |
| sherbrooke |        0 |   12809 |       0 |
| strasbourg |        0 |    5173 |       0 |
| brisbane   |        0 |    3131 |       0 |
| boston     |        0 |       0 |   21010 |
| torino     |        0 |       0 |     100 |
| fez        |        0 |       0 |       3 |

### Range of the regression target (best log10 ESP per circuit-device, finite pairs)
| stat   |   log10_ESP |
|:-------|------------:|
| min    |   -1.05e+03 |
| 1%     | -301        |
| 5%     | -130        |
| 25%    |  -21.2      |
| 50%    |   -4.12     |
| 75%    |   -0.531    |
| 95%    |   -0.0107   |
| max    |   -0.000672 |

### Regression target by device (finite pairs)
| backend    |    count |   mean |         min |    25% |    50% |    75% |       max |
|:-----------|---------:|-------:|------------:|-------:|-------:|-------:|----------:|
| hanoi      | 2.11e+04 | -36.3  | -545        | -42.2  | -9.41  | -1.04  | -0.00248  |
| brisbane   | 2.11e+04 | -41.5  | -607        | -44.6  | -8.85  | -1.2   | -0.00255  |
| sherbrooke | 2.11e+04 | -34.2  |   -1.05e+03 | -37.6  | -7.96  | -1.03  | -0.00147  |
| strasbourg | 2.11e+04 | -44.2  | -813        | -43.1  | -8.41  | -1.2   | -0.00317  |
| torino     | 2.11e+04 |  -9.15 | -132        | -10.9  | -2.66  | -0.46  | -0.00243  |
| fez        | 2.11e+04 | -10.9  | -233        | -12.4  | -2.59  | -0.353 | -0.000729 |
| boston     | 2.11e+04 |  -3.24 |  -53        |  -3.79 | -0.856 | -0.124 | -0.000672 |

### Circuits whose 50-feature vector is identical to another circuit's (leakage risk under a per-circuit split)
5301 circuits in 1255 duplicate groups; 15812 circuits are unique.
| family            |   circuits_in_duplicate_groups |
|:------------------|-------------------------------:|
| cnot_chain_rot    |                            480 |
| dj_like           |                            151 |
| ghz_chain         |                            480 |
| layered_entangler |                            480 |
| qft_like          |                            480 |
| qpe_like          |                            480 |
| random            |                           2270 |
| wstate_like       |                            480 |
Duplicate groups whose members all have the same winning device: 1255 of 1255.

### Proposed split (70/15/15 by circuit, stratified by family x qubit bin, feature-duplicate groups kept together)
| family            |   test |   train |   val |
|:------------------|-------:|--------:|------:|
| cnot_chain_rot    |     55 |     351 |    74 |
| dj_like           |     74 |     345 |    61 |
| ghz_chain         |    100 |     280 |   100 |
| layered_entangler |     64 |     344 |    72 |
| qft_like          |     71 |     344 |    65 |
| qpe_like          |    120 |     260 |   100 |
| random            |   2679 |   12441 |  2633 |
| wstate_like       |    100 |     280 |   100 |

### Winning-device counts per split
| split   |   hanoi |   brisbane |   sherbrooke |   strasbourg |   torino |   fez |   boston |
|:--------|--------:|-----------:|-------------:|-------------:|---------:|------:|---------:|
| test    |       0 |          0 |            0 |            0 |       17 |     1 |     3245 |
| train   |       0 |          0 |            0 |            0 |       70 |     2 |    14573 |
| val     |       0 |          0 |            0 |            0 |       13 |     0 |     3192 |

### Hardware features per device (from the fake-backend targets; candidates for Approach C)
| backend    | generation   | processor    |   n_qubits | two_qubit_gate   |   n_edges |   degree_mean |   degree_max | calibration_date   |   err_2q_median |   err_2q_mean |   err_2q_p90 |   dur_2q_ns_median |   err_1q_median |   err_1q_p90 |   readout_err_median |   readout_err_p90 |   readout_ns_median |   T1_us_median |   T2_us_median |   min_T1T2_us_median |   T2_over_T1_median |   n_faulty_qubits_1q |   n_faulty_2q_edges |   dt_ns |
|:-----------|:-------------|:-------------|-----------:|:-----------------|----------:|--------------:|-------------:|:-------------------|----------------:|--------------:|-------------:|-------------------:|----------------:|-------------:|---------------------:|------------------:|--------------------:|---------------:|---------------:|---------------------:|--------------------:|---------------------:|--------------------:|--------:|
| hanoi      | Falcon       | Falcon r5.11 |         27 | cx               |        56 |         4.148 |            6 | 2025-02-26         |        0.006318 |      0.008149 |     0.01467  |              346.7 |       0.0001835 |    0.0003233 |             0.0102   |           0.0402  |               817.8 |          137.5 |         117.4  |                87.7  |              0.8804 |                    0 |                   2 |  0.2222 |
| brisbane   | Eagle        | Eagle r3     |        127 | ecr              |       144 |         2.268 |            3 | 2025-02-26         |        0.007676 |      0.01276  |     0.02353  |              660   |       0.0002426 |    0.0005775 |             0.02002  |           0.06099 |              1300   |          232   |         150    |               146.7  |              0.6913 |                    0 |                   1 |  0.5    |
| sherbrooke | Eagle        | Eagle r3     |        127 | ecr              |       144 |         2.268 |            3 | 2025-02-26         |        0.0075   |      0.01018  |     0.01436  |              533.3 |       0.0002362 |    0.0007834 |             0.01978  |           0.09785 |              1216   |          278.4 |         170    |               165.8  |              0.6469 |                    0 |                   9 |  0.2222 |
| strasbourg | Eagle        | Eagle r3     |        127 | ecr              |       144 |         2.268 |            3 | 2026-04-17         |        0.008177 |      0.01284  |     0.02586  |              660   |       0.000247  |    0.001117  |             0.02722  |           0.08115 |              1600   |          248.1 |         119.3  |               116.5  |              0.4918 |                    1 |                   2 |  4      |
| torino     | Heron        | Heron r1     |        133 | cz               |       300 |         4.511 |            6 | 2025-02-26         |        0.00408  |      0.007193 |     0.01309  |               68   |       0.0002711 |    0.0008335 |             0.02295  |           0.114   |              1560   |          185   |         140.9  |               122.9  |              0.8669 |                    0 |                  22 |  4      |
| fez        | Heron        | Heron r2     |        156 | cz               |       352 |         4.513 |            6 | 2025-02-26         |        0.003815 |      0.00556  |     0.009516 |               84   |       0.0002287 |    0.0004496 |             0.007568 |           0.02673 |              1560   |          144.9 |          87.95 |                86.72 |              0.6266 |                    0 |                  14 |  4      |
| boston     | Heron        | Heron r3     |        156 | cz               |       352 |         4.513 |            6 | 2026-04-17         |        0.001271 |      0.005464 |     0.003424 |               68   |       0.000144  |    0.0002778 |             0.005127 |           0.01184 |              2200   |          292.4 |         353    |               285.4  |              1.292  |                    1 |                   2 |  4      |

### Sample row, Approach A
| circuit                         | family   |   num_qubits |   depth |   total_gates |   n_two_qubit |   program_communication |   critical_depth | label_best_backend   |   label_margin_decades |
|:--------------------------------|:---------|-------------:|--------:|--------------:|--------------:|------------------------:|-----------------:|:---------------------|-----------------------:|
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 |            67 |                   0.778 |            0.449 | boston               |                  0.785 |

### Sample row, Approach B
| circuit                         | family   |   num_qubits |   depth |   total_gates |   n_two_qubit |   program_communication |   critical_depth |   y_log10_ESP_hanoi |   y_log10_ESP_brisbane |   y_log10_ESP_sherbrooke |   y_log10_ESP_strasbourg |   y_log10_ESP_torino |   y_log10_ESP_fez |   y_log10_ESP_boston |
|:--------------------------------|:---------|-------------:|--------:|--------------:|--------------:|------------------------:|-----------------:|--------------------:|-----------------------:|-------------------------:|-------------------------:|---------------------:|------------------:|---------------------:|
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 |            67 |                   0.778 |            0.449 |               -4.54 |                  -3.66 |                    -4.33 |                    -4.56 |                -1.29 |             -1.16 |               -0.373 |

### Sample rows, Approach C (one per device)
| circuit                         | family   |   num_qubits |   depth |   total_gates | backend    | hw_generation   |   hw_err_2q_median |   hw_dur_2q_ns_median |   hw_min_T1T2_us_median |   best_level |   y_log10_ESP |
|:--------------------------------|:---------|-------------:|--------:|--------------:|:-----------|:----------------|-------------------:|----------------------:|------------------------:|-------------:|--------------:|
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | hanoi      | Falcon          |            0.00632 |                   347 |                    87.7 |            3 |        -4.54  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | brisbane   | Eagle           |            0.00768 |                   660 |                   147   |            2 |        -3.66  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | sherbrooke | Eagle           |            0.0075  |                   533 |                   166   |            2 |        -4.33  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | strasbourg | Eagle           |            0.00818 |                   660 |                   117   |            2 |        -4.56  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | torino     | Heron           |            0.00408 |                    68 |                   123   |            3 |        -1.29  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | fez        | Heron           |            0.00382 |                    84 |                    86.7 |            2 |        -1.16  |
| circuit_10q_100d_585g_3069.qasm | random   |           10 |     100 |           585 | boston     | Heron           |            0.00127 |                    68 |                   285   |            2 |        -0.373 |
