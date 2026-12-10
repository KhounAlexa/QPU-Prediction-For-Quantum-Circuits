# Tables for `research/esp_investigation/results` (extended_analysis.py, corrected metrics, resolution.py thresholds)

Compiled rows: 128 (64 R1 ok, 64 R0 ok). Ground-truth rows: 160 (dm_pauli: 32, exact_kraus_dm: 64, sampled_kraus_dm: 32, stabilizer_pauli: 32). Failure records: 0.


### Benchmark circuits per cell (base circuits)

| track   |   n |   d |   instances |   logical_depth_mean |   n_1q_mean |   n_cx_mean |
|:--------|----:|----:|------------:|---------------------:|------------:|------------:|
| A       |   4 |  10 |           2 |                 13.5 |        16.5 |        10   |
| A       |   4 |  30 |           2 |                 41.5 |        54.5 |        32.5 |
| A       |   8 |  10 |           2 |                 15   |        46   |        18   |
| A       |   8 |  30 |           2 |                 43.5 |       126   |        60   |
| B       |   4 |  10 |           2 |                 22.5 |        41.5 |        10   |
| B       |   4 |  30 |           2 |                 73.5 |       142   |        30.5 |
| B       |   8 |  10 |           2 |                 26   |        90   |        17.5 |
| B       |   8 |  30 |           2 |                 76   |       264   |        63   |


### Log-space ESP vs reference and mirror integrity

|   rows |   ESP_agree_1e-9 |   max_rel_diff_ESP |   max_sched_vs_fast_duration |   noiseless_ok |   halves_equal_2q |   no_cross_barrier_cancellation |   unsupported_instructions |   faulty_uses_R1 |   faulty_uses_R0 |   all_checks_pass |
|-------:|-----------------:|-------------------:|-----------------------------:|---------------:|------------------:|--------------------------------:|---------------------------:|-----------------:|-----------------:|------------------:|
|     64 |               64 |           4.81e-14 |                     5.16e-15 |             64 |                64 |                              64 |                          0 |                0 |                0 |                64 |


### Compiled size per cell (R1, compiled unitary U_c and mirror)

| track   |   n |   d |   rows |   uc_2q_mean |   uc_gates_mean |   uc_active_min |   uc_active_max |   mirror_gates_mean |   delays_mean |   log10_ESP_min |   log10_ESP_max |   compile_s_max |   mirror_check_s_max |
|:--------|----:|----:|-------:|-------------:|----------------:|----------------:|----------------:|--------------------:|--------------:|----------------:|----------------:|----------------:|---------------------:|
| A       |   4 |  10 |      8 |         16   |      125        |               4 |               4 |          429        |           123 |          -0.263 |         -0.147  |         0.00684 |               0.0237 |
| A       |   4 |  30 |      8 |         56.4 |      426        |               4 |               4 |            1.44e+03 |           189 |          -1.68  |         -0.414  |         0.00752 |               0.0463 |
| A       |   8 |  10 |      8 |         42.5 |      322        |               8 |               8 |            1.1e+03  |           163 |          -1.57  |         -0.569  |         0.00811 |               0.0424 |
| A       |   8 |  30 |      8 |        184   |        1.22e+03 |               8 |               8 |            4.12e+03 |           340 |          -5.93  |         -2.65   |         0.0116  |               0.236  |
| B       |   4 |  10 |      8 |         14.5 |      227        |               4 |               4 |          658        |           129 |          -0.463 |         -0.0954 |         0.0058  |               0.0344 |
| B       |   4 |  30 |      8 |         53.8 |      744        |               4 |               4 |            2.15e+03 |           199 |          -1.42  |         -0.627  |         0.00633 |               0.0644 |
| B       |   8 |  10 |      8 |         46   |      534        |               8 |              10 |            1.59e+03 |           191 |          -2.38  |         -0.432  |         0.00752 |               0.0634 |
| B       |   8 |  30 |      8 |        192   |        2.06e+03 |               8 |               8 |            6.2e+03  |           439 |          -5.49  |         -3.33   |         0.00995 |               0.323  |


### Exact probabilities vs 200,000-shot sampling (rows with n <= 8)

Per-outcome z-scores are only meaningful where the expected count is large; the rows flagged with z > 4 are checked for the expected count of the flagged outcome (Poisson regime when below 10).

|   rows |   max_abs_z_SP |   rows_abs_z_SP_gt_3 |   rows_with_outcome_z_gt4 |   of_which_expected_count_ge_10 |   max_abs_diff_any_outcome |
|-------:|---------------:|---------------------:|--------------------------:|--------------------------------:|---------------------------:|
|     32 |           2.35 |                    0 |                         1 |                               1 |                    0.00221 |


### Sampled-check rows whose worst outcome has z > 4

|   n |   d |   instance | backend   |   SP_exact |    SP |   z_SP |   max_z_outcomes |   expected_count_at_max_z |   observed_count_at_max_z |
|----:|----:|-----------:|:----------|-----------:|------:|-------:|-----------------:|--------------------------:|--------------------------:|
|   4 |  10 |          0 | hanoi     |      0.763 | 0.762 | -0.791 |             4.29 |                  7.05e+03 |                  7.41e+03 |


### Simulation cost per method, width and active qubits (scheduled circuit)

| method         |   n |   active_qubits_sched |   rows |   sim_qubits |   time_min_s |   time_median_s |   time_max_s |   gates_mean |   gates_max |
|:---------------|----:|----------------------:|-------:|-------------:|-------------:|----------------:|-------------:|-------------:|------------:|
| dm_pauli       |   4 |                     4 |     16 |            4 |       0.038  |           0.119 |        0.346 |     1.41e+03 |        2791 |
| dm_pauli       |   8 |                     8 |     14 |            8 |       0.0581 |           0.406 |        0.631 |     4.27e+03 |        8173 |
| dm_pauli       |   8 |                     9 |      1 |            9 |       0.404  |           0.404 |        0.404 |     1.36e+03 |        1363 |
| dm_pauli       |   8 |                    10 |      1 |           10 |       0.582  |           0.582 |        0.582 |     1.24e+03 |        1243 |
| exact_kraus_dm |   4 |                     4 |     32 |            4 |       0.118  |           0.534 |        0.769 |     1.17e+03 |        2791 |
| exact_kraus_dm |   8 |                     8 |     30 |            8 |       0.13   |           0.635 |        1.02  |     3.38e+03 |        8173 |
| exact_kraus_dm |   8 |                     9 |      1 |            9 |       0.605  |           0.605 |        0.605 |     1.36e+03 |        1363 |
| exact_kraus_dm |   8 |                    10 |      1 |           10 |       0.783  |           0.783 |        0.783 |     1.24e+03 |        1243 |


### Rows above the density-matrix limit (fallback to 10,000-shot statevector sampling)

|   rows_above_limit |
|-------------------:|
|                  0 |


### Stabilizer cost

|   n |   d |   rows |   time_median_s |   time_max_s |   ops_mean |   s_per_op_shot_median |   s_per_op_shot_max |
|----:|----:|-------:|----------------:|-------------:|-----------:|-----------------------:|--------------------:|
|   4 |  10 |      8 |            1.97 |         4.23 | 658        |               2.6e-07  |            3.79e-07 |
|   4 |  30 |      8 |            7.17 |         7.77 |   2.15e+03 |               2.51e-07 |            2.74e-07 |
|   8 |  10 |      8 |            3.02 |         8.31 |   1.59e+03 |               2.25e-07 |            2.8e-07  |
|   8 |  30 |      8 |           19.8  |        23.9  |   6.2e+03  |               2.5e-07  |            2.75e-07 |


### Resolution map under the resolution.py thresholds

| track   | method           |   n |   d |   rows |   SP_resolved |   SP_below_ref |   SP_bounded_or_at_ref |   SP_unresolved |   POL_resolved |   ABC_resolved |   SP_min |   SP_max |   POL_min |   POL_max |   log10_ESP_min |   log10_ESP_max |
|:--------|:-----------------|----:|----:|-------:|--------------:|---------------:|-----------------------:|----------------:|---------------:|---------------:|---------:|---------:|----------:|----------:|----------------:|----------------:|
| A       | exact_kraus_dm   |   4 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.563   |  0.763   |  0.479    |   0.711   |          -0.263 |         -0.147  |
| A       | exact_kraus_dm   |   4 |  30 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.115   |  0.459   |  0.0554   |   0.398   |          -1.68  |         -0.414  |
| A       | exact_kraus_dm   |   8 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.113   |  0.461   |  0.0696   |   0.391   |          -1.57  |         -0.569  |
| A       | exact_kraus_dm   |   8 |  30 |      8 |             4 |              0 |                      4 |               0 |              0 |              0 |  0.00404 |  0.0116  |  0.000142 |   0.00642 |          -5.93  |         -2.65   |
| B       | exact_kraus_dm   |   4 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.464   |  0.822   |  0.362    |   0.777   |          -0.463 |         -0.0954 |
| B       | exact_kraus_dm   |   4 |  30 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.133   |  0.297   |  0.0614   |   0.238   |          -1.42  |         -0.627  |
| B       | exact_kraus_dm   |   8 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.0243  |  0.519   |  0.0109   |   0.432   |          -2.38  |         -0.432  |
| B       | exact_kraus_dm   |   8 |  30 |      8 |             0 |              0 |                      8 |               0 |              0 |              0 |  0.00352 |  0.00475 |  0.000165 |   0.0006  |          -5.49  |         -3.33   |
| B       | stabilizer_pauli |   4 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.458   |  0.825   |  0.355    |   0.783   |          -0.463 |         -0.0954 |
| B       | stabilizer_pauli |   4 |  30 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.135   |  0.3     |  0.0687   |   0.234   |          -1.42  |         -0.627  |
| B       | stabilizer_pauli |   8 |  10 |      8 |             8 |              0 |                      0 |               0 |              8 |              8 |  0.0247  |  0.515   |  0.0101   |   0.427   |          -2.38  |         -0.432  |
| B       | stabilizer_pauli |   8 |  30 |      8 |             0 |              0 |                      8 |               0 |              0 |              1 |  0.0029  |  0.005   | -0.00321  |   0.00242 |          -5.49  |         -3.33   |


### Approximation check (design 8.6) with the resolution.py thresholds: exact Kraus vs Pauli-approximated model

Pairs: both devices SP-resolved under the exact model (concordance_resolved_pairs); resolvable: the sampled Wilson intervals of the approximated instrument are disjoint. Regret: exact SP of the exact-best minus exact SP of the device the approximated model ranks first.

| n      |   d |   rows |   C |   D |   concordance_resolved_pairs |   C_res |   D_res |   concordance_resolvable_pairs |   approx_regret_n |   approx_regret_median |   approx_regret_p90 |   approx_regret_max |   bias_log10_SP_median |   bias_log10_SP_p90_abs |   bias_log10_SP_dm_pauli_median |   bias_log10_SP_dm_pauli_max_abs |   bias_POL_median |   bias_POL_max_abs |   max_abs_z_stab_vs_dm_pauli |
|:-------|----:|-------:|----:|----:|-----------------------------:|--------:|--------:|-------------------------------:|------------------:|-----------------------:|--------------------:|--------------------:|-----------------------:|------------------------:|--------------------------------:|---------------------------------:|------------------:|-------------------:|-----------------------------:|
| 4      |  10 |      8 |  12 |   0 |                            1 |      10 |       0 |                              1 |                 2 |                      0 |                   0 |                   0 |              -0.000396 |                 0.00804 |                        0.000122 |                           0.0147 |         -0.0013   |            0.0188  |                         1.2  |
| 4      |  30 |      8 |  12 |   0 |                            1 |      12 |       0 |                              1 |                 2 |                      0 |                   0 |                   0 |               0.00166  |                 0.0157  |                        0.00137  |                           0.0238 |          0.000886 |            0.0329  |                         1.04 |
| 8      |  10 |      8 |  12 |   0 |                            1 |       9 |       0 |                              1 |                 2 |                      0 |                   0 |                   0 |               0.00136  |                 0.0169  |                        0.000287 |                           0.0108 |          0.000581 |            0.012   |                         1.77 |
| 8      |  30 |      8 |   0 |   0 |                          nan |       0 |       0 |                            nan |                 0 |                    nan |                 nan |                 nan |               0.0163   |                 0.109   |                        0.019    |                           0.078  |          0.000563 |            0.00348 |                         1.99 |
| pooled |     |     32 |  36 |   0 |                            1 |      31 |       0 |                              1 |                 6 |                      0 |                   0 |                   0 |               0.00217  |                 0.0613  |                        0.00127  |                           0.078  |          4.26e-05 |            0.0329  |                         1.99 |


### Rank and selection metrics (corrected) per cell and pooled

C/D/T/U: concordant, discordant, tied, unresolved pairs (either device not resolved, or resolved on different sides of the reference). `*_res`: resolvable pairs only. Spearman uses average ranks and needs >= 3 resolved devices. Accuracy is over decidable instances; `undecidable_frac` counts instances whose ESP choice is not resolved and cannot be placed against the best; `best_uncertain_frac` counts instances where a non-resolved device could still be the true best. Bootstrap intervals resample instances.

| truth                       | track   |   n |   d |   n_instances |   C |   D |   T |   U |   concordance |   kendall_tau_a |   unresolved_frac |   C_res |   D_res |   concordance_res |   unresolvable_frac |   spearman_mean |   n_spearman |   n_evaluable |   n_decidable |   undecidable_frac |   best_uncertain_frac |   accuracy |   tolerant_accuracy |   abs_regret_mean |   abs_regret_p90 |   abs_regret_max |   log_regret_n |   log_regret_median |   log_regret_p90 |   log_regret_max |   censored_n |   censored_lb_min |   concordance_lo |   concordance_hi |   accuracy_lo |   accuracy_hi |
|:----------------------------|:--------|----:|----:|--------------:|----:|----:|----:|----:|--------------:|----------------:|------------------:|--------:|--------:|------------------:|--------------------:|----------------:|-------------:|--------------:|--------------:|-------------------:|----------------------:|-----------:|--------------------:|------------------:|-----------------:|-----------------:|---------------:|--------------------:|-----------------:|-----------------:|-------------:|------------------:|-----------------:|-----------------:|--------------:|--------------:|
| A: exact SP (+sv fallback)  | A       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       8 |       1 |             0.889 |              0.25   |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00229  |         0.00413  |         0.00459  |              2 |            0.00131  |         0.00236  |          0.00262 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| A: exact SP (+sv fallback)  | A       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      11 |       0 |             1     |              0.0833 |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| A: exact SP (+sv fallback)  | A       |   8 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |      10 |       2 |             0.833 |              0      |           0.7   |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            0.667 |            1     |         1     |             1 |
| A: exact SP (+sv fallback)  | A       |   8 |  30 |             2 |   3 |   0 |   0 |   9 |         1     |           0.25  |             0.75  |       3 |       0 |             1     |              0.75   |           1     |            1 |             1 |             1 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              1 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| A: exact SP (+sv fallback)  | pooled  |     |     |             8 |  35 |   4 |   0 |   9 |         0.897 |           0.646 |             0.188 |      32 |       3 |             0.914 |              0.271  |           0.857 |            7 |             7 |             7 |                  0 |                     0 |      0.857 |               1     |          0.000656 |         0.00184  |         0.00459  |              7 |            0        |         0.00105  |          0.00262 |            0 |               nan |            0.806 |            0.978 |         0.571 |             1 |
| A: exact POL (+sv fallback) | A       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       8 |       0 |             1     |              0.333  |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            0.833 |            0.833 |         1     |             1 |
| A: exact POL (+sv fallback) | A       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      11 |       0 |             1     |              0.0833 |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| A: exact POL (+sv fallback) | A       |   8 |  10 |             2 |  11 |   1 |   0 |   0 |         0.917 |           0.833 |             0     |      11 |       1 |             0.917 |              0      |           0.9   |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            0.833 |            1     |         1     |             1 |
| A: exact POL (+sv fallback) | A       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| A: exact POL (+sv fallback) | pooled  |     |     |             8 |  33 |   3 |   0 |  12 |         0.917 |           0.625 |             0.25  |      30 |       1 |             0.968 |              0.354  |           0.9   |            6 |             6 |             6 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              6 |            0        |         0        |          0       |            0 |               nan |            0.857 |            0.976 |         1     |             1 |
| A: exact ABC (+sv fallback) | A       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       2 |             0.818 |              0.0833 |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               0.5   |          0.00708  |         0.0128   |         0.0142   |              2 |            0.00341  |         0.00614  |          0.00682 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| A: exact ABC (+sv fallback) | A       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      12 |       0 |             1     |              0      |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| A: exact ABC (+sv fallback) | A       |   8 |  10 |             2 |   9 |   3 |   0 |   0 |         0.75  |           0.5   |             0     |       6 |       3 |             0.667 |              0.25   |           0.6   |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            0.5   |            1     |         1     |             1 |
| A: exact ABC (+sv fallback) | A       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| A: exact ABC (+sv fallback) | pooled  |     |     |             8 |  31 |   5 |   0 |  12 |         0.861 |           0.542 |             0.25  |      27 |       5 |             0.844 |              0.333  |           0.8   |            6 |             6 |             6 |                  0 |                     0 |      0.833 |               0.833 |          0.00236  |         0.00708  |         0.0142   |              6 |            0        |         0.00341  |          0.00682 |            0 |               nan |            0.722 |            0.976 |         0.5   |             1 |
| B: stabilizer SP            | B       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       1 |             0.9   |              0.167  |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.0021   |         0.00378  |         0.0042   |              2 |            0.00143  |         0.00258  |          0.00287 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: stabilizer SP            | B       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      12 |       0 |             1     |              0      |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: stabilizer SP            | B       |   8 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       0 |             1     |              0.25   |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00415  |         0.00747  |         0.0083   |              2 |            0.0184   |         0.0332   |          0.0369  |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: stabilizer SP            | B       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| B: stabilizer SP            | pooled  |     |     |             8 |  32 |   4 |   0 |  12 |         0.889 |           0.583 |             0.25  |      30 |       1 |             0.968 |              0.354  |           0.867 |            6 |             6 |             6 |                  0 |                     0 |      0.667 |               1     |          0.00208  |         0.00625  |         0.0083   |              6 |            0        |         0.0199   |          0.0369  |            0 |               nan |            0.833 |            0.958 |         0.286 |             1 |
| B: stabilizer POL           | B       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |      10 |       1 |             0.909 |              0.0833 |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.0087   |         0.0157   |         0.0174   |              2 |            0.00657  |         0.0118   |          0.0131  |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: stabilizer POL           | B       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      12 |       0 |             1     |              0      |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: stabilizer POL           | B       |   8 |  10 |             2 |  11 |   1 |   0 |   0 |         0.917 |           0.833 |             0     |       8 |       0 |             1     |              0.333  |           0.9   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00587  |         0.0106   |         0.0117   |              2 |            0.0327   |         0.0589   |          0.0654  |            0 |               nan |            0.833 |            1     |         0     |             1 |
| B: stabilizer POL           | B       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| B: stabilizer POL           | pooled  |     |     |             8 |  33 |   3 |   0 |  12 |         0.917 |           0.625 |             0.25  |      30 |       1 |             0.968 |              0.354  |           0.9   |            6 |             6 |             6 |                  0 |                     0 |      0.667 |               1     |          0.00485  |         0.0146   |         0.0174   |              6 |            0        |         0.0393   |          0.0654  |            0 |               nan |            0.854 |            0.976 |         0.286 |             1 |
| B: stabilizer ABC           | B       |   4 |  10 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |       9 |       0 |             1     |              0.25   |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: stabilizer ABC           | B       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      10 |       0 |             1     |              0.167  |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: stabilizer ABC           | B       |   8 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |      10 |       1 |             0.909 |              0.0833 |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00117  |         0.0021   |         0.00234  |              2 |            0.000854 |         0.00154  |          0.00171 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: stabilizer ABC           | B       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| B: stabilizer ABC           | pooled  |     |     |             8 |  34 |   2 |   0 |  12 |         0.944 |           0.667 |             0.25  |      29 |       1 |             0.967 |              0.375  |           0.933 |            6 |             6 |             6 |                  0 |                     0 |      0.833 |               1     |          0.00039  |         0.00117  |         0.00234  |              6 |            0        |         0.000854 |          0.00171 |            0 |               nan |            0.875 |            1     |         0.5   |             1 |
| B: exact SP (+sv fallback)  | B       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       0 |             1     |              0.25   |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00641  |         0.0115   |         0.0128   |              2 |            0.00446  |         0.00803  |          0.00892 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: exact SP (+sv fallback)  | B       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      12 |       0 |             1     |              0      |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: exact SP (+sv fallback)  | B       |   8 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       1 |             0.9   |              0.167  |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.000269 |         0.000485 |         0.000539 |              2 |            0.00118  |         0.00213  |          0.00236 |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: exact SP (+sv fallback)  | B       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| B: exact SP (+sv fallback)  | pooled  |     |     |             8 |  32 |   4 |   0 |  12 |         0.889 |           0.583 |             0.25  |      30 |       1 |             0.968 |              0.354  |           0.867 |            6 |             6 |             6 |                  0 |                     0 |      0.667 |               1     |          0.00223  |         0.00668  |         0.0128   |              6 |            0        |         0.00564  |          0.00892 |            0 |               nan |            0.833 |            0.958 |         0.286 |             1 |
| B: exact POL (+sv fallback) | B       |   4 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       2 |             0.818 |              0.0833 |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               0.5   |          0.0155   |         0.0279   |         0.031    |              2 |            0.012    |         0.0215   |          0.0239  |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: exact POL (+sv fallback) | B       |   4 |  30 |             2 |  12 |   0 |   0 |   0 |         1     |           1     |             0     |      12 |       0 |             1     |              0      |           1     |            2 |             2 |             2 |                  0 |                     0 |      1     |               1     |          0        |         0        |         0        |              2 |            0        |         0        |          0       |            0 |               nan |            1     |            1     |         1     |             1 |
| B: exact POL (+sv fallback) | B       |   8 |  10 |             2 |  10 |   2 |   0 |   0 |         0.833 |           0.667 |             0     |       9 |       0 |             1     |              0.25   |           0.8   |            2 |             2 |             2 |                  0 |                     0 |      0.5   |               1     |          0.00125  |         0.00225  |         0.0025   |              2 |            0.00703  |         0.0127   |          0.0141  |            0 |               nan |            0.833 |            0.833 |         0     |             1 |
| B: exact POL (+sv fallback) | B       |   8 |  30 |             2 |   0 |   0 |   0 |  12 |       nan     |           0     |             1     |       0 |       0 |           nan     |              1      |         nan     |            0 |             0 |             0 |                nan |                   nan |    nan     |             nan     |        nan        |       nan        |       nan        |              0 |          nan        |       nan        |        nan       |            0 |               nan |          nan     |          nan     |       nan     |           nan |
| B: exact POL (+sv fallback) | pooled  |     |     |             8 |  32 |   4 |   0 |  12 |         0.889 |           0.583 |             0.25  |      30 |       2 |             0.938 |              0.333  |           0.867 |            6 |             6 |             6 |                  0 |                     0 |      0.667 |               0.833 |          0.00558  |         0.0167   |         0.031    |              6 |            0        |         0.019    |          0.0239  |            0 |               nan |            0.833 |            0.958 |         0.286 |             1 |


### Scale agreement: log10 ESP against log10 truth on resolved rows

| track   | method           | truth   | n      |   d |   n_points |   slope |   intercept |   mae_decades |   pearson |   bias_mean |   bias_sd |
|:--------|:-----------------|:--------|:-------|----:|-----------:|--------:|------------:|--------------:|----------:|------------:|----------:|
| A       | exact_kraus_dm   | POL     | 4      |  10 |          8 |   0.665 |    -0.0554  |        0.024  |     0.878 |      0.0189 |    0.0263 |
| A       | exact_kraus_dm   | POL     | 4      |  30 |          8 |   1.44  |     0.161   |        0.194  |     0.983 |     -0.187  |    0.161  |
| A       | exact_kraus_dm   | POL     | 8      |  10 |          8 |   1.27  |    -0.057   |        0.265  |     0.915 |     -0.265  |    0.178  |
| A       | exact_kraus_dm   | POL     | pooled |     |         24 |   1.4   |     0.0923  |        0.161  |     0.976 |     -0.144  |    0.181  |
| A       | exact_kraus_dm   | SP      | 4      |  10 |          8 |   0.806 |    -0.0617  |        0.0279 |     0.85  |     -0.0278 |    0.0229 |
| A       | exact_kraus_dm   | SP      | 4      |  30 |          8 |   2.05  |     0.304   |        0.353  |     0.989 |     -0.353  |    0.241  |
| A       | exact_kraus_dm   | SP      | 8      |  10 |          8 |   1.53  |    -0.0522  |        0.396  |     0.898 |     -0.396  |    0.215  |
| A       | exact_kraus_dm   | SP      | 8      |  30 |          4 |   3.53  |     4.25    |        1.19   |     0.877 |     -1.19   |    0.467  |
| A       | exact_kraus_dm   | SP      | pooled |     |         28 |   1.6   |     0.0406  |        0.392  |     0.986 |     -0.392  |    0.431  |
| B       | exact_kraus_dm   | POL     | 4      |  10 |          8 |   1.08  |     0.032   |        0.0203 |     0.988 |      0.0139 |    0.0215 |
| B       | exact_kraus_dm   | POL     | 4      |  30 |          8 |   1.19  |     0.0124  |        0.155  |     0.951 |     -0.155  |    0.093  |
| B       | exact_kraus_dm   | POL     | 8      |  10 |          8 |   1.06  |    -0.163   |        0.216  |     0.981 |     -0.216  |    0.126  |
| B       | exact_kraus_dm   | POL     | pooled |     |         24 |   1.18  |     0.00305 |        0.13   |     0.983 |     -0.119  |    0.132  |
| B       | exact_kraus_dm   | SP      | 4      |  10 |          8 |   1.37  |     0.0307  |        0.0391 |     0.987 |     -0.0391 |    0.0403 |
| B       | exact_kraus_dm   | SP      | 4      |  30 |          8 |   2.01  |     0.331   |        0.345  |     0.962 |     -0.345  |    0.15   |
| B       | exact_kraus_dm   | SP      | 8      |  10 |          8 |   1.18  |    -0.214   |        0.356  |     0.962 |     -0.356  |    0.194  |
| B       | exact_kraus_dm   | SP      | pooled |     |         24 |   1.38  |    -0.0373  |        0.246  |     0.97  |     -0.246  |    0.203  |
| B       | stabilizer_pauli | POL     | 4      |  10 |          8 |   1.04  |     0.0244  |        0.0194 |     0.986 |      0.0139 |    0.022  |
| B       | stabilizer_pauli | POL     | 4      |  30 |          8 |   1.31  |     0.109   |        0.155  |     0.955 |     -0.154  |    0.1    |
| B       | stabilizer_pauli | POL     | 8      |  10 |          8 |   1.05  |    -0.17    |        0.215  |     0.981 |     -0.215  |    0.123  |
| B       | stabilizer_pauli | POL     | pooled |     |         24 |   1.18  |     0.00315 |        0.13   |     0.983 |     -0.118  |    0.133  |
| B       | stabilizer_pauli | SP      | 4      |  10 |          8 |   1.34  |     0.0247  |        0.0393 |     0.988 |     -0.0393 |    0.0383 |
| B       | stabilizer_pauli | SP      | 4      |  30 |          8 |   2.1   |     0.394   |        0.343  |     0.971 |     -0.343  |    0.151  |
| B       | stabilizer_pauli | SP      | 8      |  10 |          8 |   1.19  |    -0.21    |        0.353  |     0.959 |     -0.353  |    0.199  |
| B       | stabilizer_pauli | SP      | pooled |     |         24 |   1.39  |    -0.0353  |        0.245  |     0.97  |     -0.245  |    0.204  |


### Bias (log10 ESP - log10 truth) per device, with instance-bootstrap intervals

| truth                  | backend    |   n_rows |    mean |    sd |     lo |        hi |
|:-----------------------|:-----------|---------:|--------:|------:|-------:|----------:|
| A:exact_kraus_dm:POL   | brisbane   |        6 | -0.0818 | 0.156 | -0.203 |  0.0241   |
| A:exact_kraus_dm:POL   | hanoi      |        6 | -0.121  | 0.123 | -0.214 | -0.0399   |
| A:exact_kraus_dm:POL   | sherbrooke |        6 | -0.232  | 0.269 | -0.429 | -0.0551   |
| A:exact_kraus_dm:POL   | strasbourg |        6 | -0.142  | 0.155 | -0.251 | -0.0384   |
| A:exact_kraus_dm:SP    | brisbane   |        7 | -0.318  | 0.347 | -0.556 | -0.0972   |
| A:exact_kraus_dm:SP    | hanoi      |        7 | -0.271  | 0.24  | -0.436 | -0.123    |
| A:exact_kraus_dm:SP    | sherbrooke |        6 | -0.363  | 0.363 | -0.605 | -0.125    |
| A:exact_kraus_dm:SP    | strasbourg |        8 | -0.584  | 0.638 | -0.999 | -0.218    |
| B:exact_kraus_dm:POL   | brisbane   |        6 | -0.126  | 0.123 | -0.213 | -0.0404   |
| B:exact_kraus_dm:POL   | hanoi      |        6 | -0.114  | 0.121 | -0.2   | -0.03     |
| B:exact_kraus_dm:POL   | sherbrooke |        6 | -0.0674 | 0.13  | -0.17  | -0.000992 |
| B:exact_kraus_dm:POL   | strasbourg |        6 | -0.169  | 0.166 | -0.284 | -0.0564   |
| B:exact_kraus_dm:SP    | brisbane   |        6 | -0.304  | 0.202 | -0.446 | -0.163    |
| B:exact_kraus_dm:SP    | hanoi      |        6 | -0.206  | 0.172 | -0.33  | -0.0896   |
| B:exact_kraus_dm:SP    | sherbrooke |        6 | -0.151  | 0.149 | -0.266 | -0.0606   |
| B:exact_kraus_dm:SP    | strasbourg |        6 | -0.324  | 0.269 | -0.517 | -0.146    |
| B:stabilizer_pauli:POL | brisbane   |        6 | -0.132  | 0.131 | -0.224 | -0.0396   |
| B:stabilizer_pauli:POL | hanoi      |        6 | -0.107  | 0.112 | -0.185 | -0.0268   |
| B:stabilizer_pauli:POL | sherbrooke |        6 | -0.0651 | 0.134 | -0.174 |  0.00181  |
| B:stabilizer_pauli:POL | strasbourg |        6 | -0.171  | 0.162 | -0.283 | -0.0577   |
| B:stabilizer_pauli:SP  | brisbane   |        6 | -0.302  | 0.203 | -0.445 | -0.159    |
| B:stabilizer_pauli:SP  | hanoi      |        6 | -0.204  | 0.167 | -0.325 | -0.0899   |
| B:stabilizer_pauli:SP  | sherbrooke |        6 | -0.149  | 0.15  | -0.264 | -0.0605   |
| B:stabilizer_pauli:SP  | strasbourg |        6 | -0.327  | 0.274 | -0.522 | -0.145    |


### Bias per cell (n/d), with instance-bootstrap intervals

| truth                  | cell   |   n_rows |    mean |     sd |       lo |      hi |
|:-----------------------|:-------|---------:|--------:|-------:|---------:|--------:|
| A:exact_kraus_dm:POL   | 4/10   |        8 |  0.0189 | 0.0263 |  0.00597 |  0.0318 |
| A:exact_kraus_dm:POL   | 4/30   |        8 | -0.187  | 0.161  | -0.317   | -0.0562 |
| A:exact_kraus_dm:POL   | 8/10   |        8 | -0.265  | 0.178  | -0.276   | -0.254  |
| A:exact_kraus_dm:SP    | 4/10   |        8 | -0.0278 | 0.0229 | -0.041   | -0.0146 |
| A:exact_kraus_dm:SP    | 4/30   |        8 | -0.353  | 0.241  | -0.548   | -0.158  |
| A:exact_kraus_dm:SP    | 8/10   |        8 | -0.396  | 0.215  | -0.441   | -0.35   |
| A:exact_kraus_dm:SP    | 8/30   |        4 | -1.19   | 0.467  | -1.37    | -1.13   |
| B:exact_kraus_dm:POL   | 4/10   |        8 |  0.0139 | 0.0215 |  0.0044  |  0.0234 |
| B:exact_kraus_dm:POL   | 4/30   |        8 | -0.155  | 0.093  | -0.155   | -0.154  |
| B:exact_kraus_dm:POL   | 8/10   |        8 | -0.216  | 0.126  | -0.23    | -0.203  |
| B:exact_kraus_dm:SP    | 4/10   |        8 | -0.0391 | 0.0403 | -0.0643  | -0.0139 |
| B:exact_kraus_dm:SP    | 4/30   |        8 | -0.345  | 0.15   | -0.358   | -0.332  |
| B:exact_kraus_dm:SP    | 8/10   |        8 | -0.356  | 0.194  | -0.383   | -0.328  |
| B:stabilizer_pauli:POL | 4/10   |        8 |  0.0139 | 0.022  |  0.00418 |  0.0237 |
| B:stabilizer_pauli:POL | 4/30   |        8 | -0.154  | 0.1    | -0.155   | -0.154  |
| B:stabilizer_pauli:POL | 8/10   |        8 | -0.215  | 0.123  | -0.228   | -0.201  |
| B:stabilizer_pauli:SP  | 4/10   |        8 | -0.0393 | 0.0383 | -0.0649  | -0.0136 |
| B:stabilizer_pauli:SP  | 4/30   |        8 | -0.343  | 0.151  | -0.36    | -0.326  |
| B:stabilizer_pauli:SP  | 8/10   |        8 | -0.353  | 0.199  | -0.381   | -0.326  |


### Paired device differences in bias (same instance), bootstrap intervals

| truth                  | pair                    |   n_instances |   mean_diff |        lo |       hi |   frac_positive | excludes_0   |
|:-----------------------|:------------------------|--------------:|------------:|----------:|---------:|----------------:|:-------------|
| A:exact_kraus_dm:POL   | hanoi - brisbane        |             6 |     -0.0392 | -0.116    |  0.0485  |           0.167 | False        |
| A:exact_kraus_dm:POL   | hanoi - sherbrooke      |             6 |      0.111  | -0.0429   |  0.283   |           0.5   | False        |
| A:exact_kraus_dm:POL   | hanoi - strasbourg      |             6 |      0.0207 | -0.0705   |  0.143   |           0.5   | False        |
| A:exact_kraus_dm:POL   | brisbane - sherbrooke   |             6 |      0.15   |  0.0434   |  0.291   |           1     | True         |
| A:exact_kraus_dm:POL   | brisbane - strasbourg   |             6 |      0.0599 | -0.0109   |  0.118   |           0.833 | False        |
| A:exact_kraus_dm:POL   | sherbrooke - strasbourg |             6 |     -0.0904 | -0.227    |  0.0194  |           0.5   | False        |
| A:exact_kraus_dm:SP    | hanoi - brisbane        |             7 |      0.0479 | -0.0697   |  0.15    |           0.429 | False        |
| A:exact_kraus_dm:SP    | hanoi - sherbrooke      |             6 |      0.166  | -0.0296   |  0.365   |           0.5   | False        |
| A:exact_kraus_dm:SP    | hanoi - strasbourg      |             7 |      0.202  | -0.0226   |  0.495   |           0.571 | False        |
| A:exact_kraus_dm:SP    | brisbane - sherbrooke   |             6 |      0.147  |  0.013    |  0.325   |           0.667 | True         |
| A:exact_kraus_dm:SP    | brisbane - strasbourg   |             7 |      0.154  | -0.0384   |  0.387   |           0.714 | False        |
| A:exact_kraus_dm:SP    | sherbrooke - strasbourg |             6 |     -0.106  | -0.276    |  0.0418  |           0.5   | False        |
| B:exact_kraus_dm:POL   | hanoi - brisbane        |             6 |      0.0115 | -0.0652   |  0.105   |           0.5   | False        |
| B:exact_kraus_dm:POL   | hanoi - sherbrooke      |             6 |     -0.0468 | -0.174    |  0.0932  |           0.333 | False        |
| B:exact_kraus_dm:POL   | hanoi - strasbourg      |             6 |      0.0551 | -0.0283   |  0.151   |           0.667 | False        |
| B:exact_kraus_dm:POL   | brisbane - sherbrooke   |             6 |     -0.0582 | -0.134    |  0.00805 |           0.333 | False        |
| B:exact_kraus_dm:POL   | brisbane - strasbourg   |             6 |      0.0436 | -0.0215   |  0.137   |           0.5   | False        |
| B:exact_kraus_dm:POL   | sherbrooke - strasbourg |             6 |      0.102  | -0.0212   |  0.225   |           0.667 | False        |
| B:exact_kraus_dm:SP    | hanoi - brisbane        |             6 |      0.0984 |  0.017    |  0.191   |           0.667 | True         |
| B:exact_kraus_dm:SP    | hanoi - sherbrooke      |             6 |     -0.0546 | -0.199    |  0.098   |           0.333 | False        |
| B:exact_kraus_dm:SP    | hanoi - strasbourg      |             6 |      0.118  | -0.00394  |  0.283   |           0.833 | False        |
| B:exact_kraus_dm:SP    | brisbane - sherbrooke   |             6 |     -0.153  | -0.297    | -0.0306  |           0.333 | True         |
| B:exact_kraus_dm:SP    | brisbane - strasbourg   |             6 |      0.0194 | -0.108    |  0.197   |           0.333 | False        |
| B:exact_kraus_dm:SP    | sherbrooke - strasbourg |             6 |      0.172  | -7.99e-05 |  0.362   |           0.833 | False        |
| B:stabilizer_pauli:POL | hanoi - brisbane        |             6 |      0.0251 | -0.0614   |  0.124   |           0.5   | False        |
| B:stabilizer_pauli:POL | hanoi - sherbrooke      |             6 |     -0.0414 | -0.158    |  0.0963  |           0.333 | False        |
| B:stabilizer_pauli:POL | hanoi - strasbourg      |             6 |      0.064  | -0.0133   |  0.143   |           0.667 | False        |
| B:stabilizer_pauli:POL | brisbane - sherbrooke   |             6 |     -0.0665 | -0.164    |  0.0185  |           0.333 | False        |
| B:stabilizer_pauli:POL | brisbane - strasbourg   |             6 |      0.0389 | -0.0183   |  0.111   |           0.5   | False        |
| B:stabilizer_pauli:POL | sherbrooke - strasbourg |             6 |      0.105  | -0.0228   |  0.232   |           0.667 | False        |
| B:stabilizer_pauli:SP  | hanoi - brisbane        |             6 |      0.0978 |  0.0116   |  0.19    |           0.667 | True         |
| B:stabilizer_pauli:SP  | hanoi - sherbrooke      |             6 |     -0.0545 | -0.196    |  0.0965  |           0.333 | False        |
| B:stabilizer_pauli:SP  | hanoi - strasbourg      |             6 |      0.123  |  0.00219  |  0.28    |           0.833 | True         |
| B:stabilizer_pauli:SP  | brisbane - sherbrooke   |             6 |     -0.152  | -0.301    | -0.0242  |           0.333 | True         |
| B:stabilizer_pauli:SP  | brisbane - strasbourg   |             6 |      0.025  | -0.107    |  0.205   |           0.333 | False        |
| B:stabilizer_pauli:SP  | sherbrooke - strasbourg |             6 |      0.177  | -0.0034   |  0.375   |           0.667 | False        |


### Permutation tests and complexity trend of the bias

device_effect_p: permutation of device labels within each instance (2,000 permutations); cell_effect_p: permutation of cell labels across instances; slope: linear fit of bias against log10 of the mirror's gate count with an instance-bootstrap interval.

| truth                  |   rows |   instances |   bias_mean |   device_effect_p |   cell_effect_p |   slope_bias_vs_log10_gates |   slope_lo |   slope_hi |   pearson_bias_vs_log10_gates |
|:-----------------------|-------:|------------:|------------:|------------------:|----------------:|----------------------------:|-----------:|-----------:|------------------------------:|
| A:exact_kraus_dm:POL   |     24 |           6 |      -0.144 |             0.172 |          0.208  |                      -0.391 |     -0.599 |    -0.0532 |                        -0.605 |
| A:exact_kraus_dm:SP    |     28 |           8 |      -0.392 |             0.155 |          0.053  |                      -0.998 |     -1.49  |    -0.557  |                        -0.828 |
| B:exact_kraus_dm:POL   |     24 |           6 |      -0.119 |             0.382 |          0.0455 |                      -0.164 |     -0.312 |     0.0991 |                        -0.402 |
| B:exact_kraus_dm:SP    |     24 |           6 |      -0.246 |             0.163 |          0.208  |                      -0.349 |     -0.491 |    -0.0405 |                        -0.556 |
| B:stabilizer_pauli:POL |     24 |           6 |      -0.118 |             0.334 |          0.0675 |                      -0.172 |     -0.317 |     0.0735 |                        -0.421 |
| B:stabilizer_pauli:SP  |     24 |           6 |      -0.245 |             0.163 |          0.208  |                      -0.348 |     -0.485 |    -0.0435 |                        -0.553 |


### Device x cell mean bias (exact Kraus rows)

| track   | quantity   |   n |   d |   brisbane |    hanoi |   sherbrooke |   strasbourg |
|:--------|:-----------|----:|----:|-----------:|---------:|-------------:|-------------:|
| A       | POL        |   4 |  10 |     0.0502 |  0.00253 |      0.0175  |      0.00533 |
| A       | POL        |   4 |  30 |    -0.142  | -0.247   |     -0.217   |     -0.14    |
| A       | POL        |   8 |  10 |    -0.154  | -0.118   |     -0.497   |     -0.29    |
| A       | SP         |   4 |  10 |    -0.0186 | -0.0377  |     -0.0134  |     -0.0415  |
| A       | SP         |   4 |  30 |    -0.348  | -0.359   |     -0.406   |     -0.3     |
| A       | SP         |   8 |  10 |    -0.284  | -0.195   |     -0.671   |     -0.432   |
| A       | SP         |   8 |  30 |    -0.928  | -0.711   |    nan       |     -1.56    |
| B       | POL        |   4 |  10 |     0.0155 |  0.017   |      0.00782 |      0.0153  |
| B       | POL        |   4 |  30 |    -0.172  | -0.236   |     -0.0186  |     -0.193   |
| B       | POL        |   8 |  10 |    -0.221  | -0.123   |     -0.191   |     -0.33    |
| B       | SP         |   4 |  10 |    -0.0678 | -0.0218  |     -0.0257  |     -0.0412  |
| B       | SP         |   4 |  30 |    -0.492  | -0.383   |     -0.13    |     -0.374   |
| B       | SP         |   8 |  10 |    -0.354  | -0.214   |     -0.299   |     -0.556   |


### Route R0 vs R1

| track   | backend    |   rows |   R0_faulty_uses |   n2q_R0 |   n2q_R1 |
|:--------|:-----------|-------:|-----------------:|---------:|---------:|
| A       | brisbane   |      8 |                0 |      616 |      616 |
| A       | hanoi      |      8 |                0 |      573 |      573 |
| A       | sherbrooke |      8 |                0 |      616 |      592 |
| A       | strasbourg |      8 |                0 |      616 |      610 |
| B       | brisbane   |      8 |                0 |      614 |      617 |
| B       | hanoi      |      8 |                0 |      614 |      614 |
| B       | sherbrooke |      8 |                0 |      614 |      608 |
| B       | strasbourg |      8 |                0 |      614 |      611 |


### Failure records

|   failures |
|-----------:|
|          0 |


### Reconciliation of the first pilot report's pair counts with its CSV files

| report statement (section 2.6, resolvable pairs)        | CSV (pilot_metrics_by_instance.csv)   |
|:--------------------------------------------------------|:--------------------------------------|
| B:stabilizer_pauli:SP: 31/32 = 0.97                     | 30/31 = 0.968                         |
| B:stabilizer_pauli:POL: 31/32 = 0.97                    | 30/31 = 0.968                         |
| B:stabilizer_pauli:ABC: 29/30 = 0.97                    | 29/30 = 0.967                         |
| A:exact_kraus_dm:SP all resolved pairs: 40/48 = 0.83    | 40/48 = 0.833                         |
| A:exact_kraus_dm:POL all resolved pairs: 42/48 = 0.88   | 42/48 = 0.875                         |
| A:exact_kraus_dm:ABC all resolved pairs: 37/48 = 0.77   | 37/48 = 0.771                         |
| B:stabilizer_pauli:SP all resolved pairs: 39/47 = 0.83  | 39/47 = 0.830                         |
| B:stabilizer_pauli:POL all resolved pairs: 39/43 = 0.91 | 39/43 = 0.907                         |
| B:stabilizer_pauli:ABC all resolved pairs: 43/48 = 0.90 | 43/48 = 0.896                         |
| B:exact_kraus_dm:SP all resolved pairs: 42/48 = 0.88    | 42/48 = 0.875                         |
