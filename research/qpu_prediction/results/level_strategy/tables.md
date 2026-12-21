# Optimisation-level strategy tables (level_strategy_analysis.py)

## Best-level frequency per QPU on the TRAINING circuits (strict argmax of log10 ESP over levels; pairs with no finite level excluded)
The device-specific strategy compiles each QPU at the level in the last column. TOL = 0.05 decades.
| backend    |   pairs |   share_L0 |   share_L1 |   share_L2 |   share_L3 |   device_specific_level |
|:-----------|--------:|-----------:|-----------:|-----------:|-----------:|------------------------:|
| hanoi      |   14645 |    0.0141  |     0.13   |      0.502 |      0.354 |                       2 |
| brisbane   |   14645 |    0.00485 |     0.124  |      0.487 |      0.384 |                       2 |
| sherbrooke |   14618 |    0.00869 |     0.173  |      0.458 |      0.359 |                       2 |
| strasbourg |   14645 |    0.0322  |     0.149  |      0.419 |      0.4   |                       2 |
| torino     |   14645 |    0.00239 |     0.0887 |      0.393 |      0.516 |                       3 |
| fez        |   14645 |    0.00997 |     0.102  |      0.512 |      0.376 |                       2 |
| boston     |   14645 |    0       |     0.101  |      0.445 |      0.454 |                       3 |

## Share of training pairs in which each level is within 0.05 decades of the pair's best level
| backend    |   within_tol_L0 |   within_tol_L1 |   within_tol_L2 |   within_tol_L3 |
|:-----------|----------------:|----------------:|----------------:|----------------:|
| hanoi      |         0.0908  |           0.243 |           0.643 |           0.6   |
| brisbane   |         0.0549  |           0.221 |           0.557 |           0.648 |
| sherbrooke |         0.0697  |           0.275 |           0.543 |           0.581 |
| strasbourg |         0.0868  |           0.253 |           0.509 |           0.619 |
| torino     |         0.00533 |           0.146 |           0.504 |           0.716 |
| fez        |         0.109   |           0.273 |           0.637 |           0.592 |
| boston     |         0.0993  |           0.346 |           0.743 |           0.736 |

## Best-level frequency per QPU on the TEST circuits (reference only, not used for any decision)
| backend    |   pairs |   share_L0 |   share_L1 |   share_L2 |   share_L3 |
|:-----------|--------:|-----------:|-----------:|-----------:|-----------:|
| hanoi      |    3263 |    0.00919 |     0.131  |      0.521 |      0.34  |
| brisbane   |    3263 |    0.00705 |     0.132  |      0.476 |      0.385 |
| sherbrooke |    3258 |    0.016   |     0.176  |      0.465 |      0.343 |
| strasbourg |    3263 |    0.0426  |     0.174  |      0.406 |      0.377 |
| torino     |    3263 |    0.00215 |     0.0889 |      0.39  |      0.519 |
| fez        |    3263 |    0.0178  |     0.0867 |      0.495 |      0.4   |
| boston     |    3263 |    0       |     0.108  |      0.447 |      0.446 |

## Strategy comparison on the 3,263 test circuits, all seven QPUs
| strategy              |   compilations_per_circuit |   compilation_reduction |   transpile_s_total |   transpile_time_reduction |   agreement |   tie_aware_agreement |   loss_median |   loss_p90 |   loss_max |   loss_gt_0.05_share |   loss_gt_1_share |   invalid_outcomes |   invalid_pairs |
|:----------------------|---------------------------:|------------------------:|--------------------:|---------------------------:|------------:|----------------------:|--------------:|-----------:|-----------:|---------------------:|------------------:|-------------------:|----------------:|
| all (O0-O3, baseline) |                         28 |                    0    |              2437   |                     0      |      1      |                1      |     0         |     0      |       0    |              0       |           0       |                  0 |               0 |
| O2 only               |                          7 |                    0.75 |               769.5 |                     0.6842 |      0.9975 |                0.9975 |     0.0004679 |     0.359  |      50.91 |              0.2197  |           0.057   |                  0 |             141 |
| O3 only               |                          7 |                    0.75 |              1031   |                     0.5771 |      0.9972 |                0.9972 |     0         |     0.5521 |      17.72 |              0.2666  |           0.06129 |                  0 |              82 |
| O2+O3                 |                         14 |                    0.5  |              1800   |                     0.2613 |      0.9972 |                0.9972 |     0         |     0      |      13.81 |              0.03678 |           0.01318 |                  0 |              23 |
| device-specific       |                          7 |                    0.75 |               851.7 |                     0.6505 |      0.9969 |                0.9972 |     0         |     0.5521 |      17.72 |              0.2666  |           0.06129 |                  0 |             141 |

## Loss decomposition (all seven QPUs): device loss = best QPU minus the strategy's QPU at its own best level; level loss = that QPU's best level minus its compiled levels
| strategy              |   device_loss_median |   device_loss_p90 |   device_loss_max |   level_loss_median |   level_loss_p90 |   level_loss_max |
|:----------------------|---------------------:|------------------:|------------------:|--------------------:|-----------------:|-----------------:|
| all (O0-O3, baseline) |                    0 |                 0 |              0    |           0         |           0      |             0    |
| O2 only               |                    0 |                 0 |             39.39 |           0.0004371 |           0.3457 |            50.91 |
| O3 only               |                    0 |                 0 |              9.05 |           0         |           0.5268 |            17.72 |
| O2+O3                 |                    0 |                 0 |              9.05 |           0         |           0      |            13.81 |
| device-specific       |                    0 |                 0 |              9.05 |           0         |           0.5268 |            17.72 |

## Recall of the true-best QPU (only QPUs that are ever the true best) and number of picks per QPU (all seven QPUs)
| strategy              |   recall_boston |   recall_fez |   recall_torino |   picked_boston |   picked_brisbane |   picked_fez |   picked_hanoi |   picked_sherbrooke |   picked_strasbourg |   picked_torino |
|:----------------------|----------------:|-------------:|----------------:|----------------:|------------------:|-------------:|---------------:|--------------------:|--------------------:|----------------:|
| all (O0-O3, baseline) |           1     |            1 |           1     |        3.24e+03 |                 0 |            1 |              0 |                   0 |                   0 |              17 |
| O2 only               |           0.999 |            1 |           0.765 |        3.24e+03 |                 0 |            1 |              0 |                   0 |                   0 |              17 |
| O3 only               |           0.998 |            1 |           0.882 |        3.24e+03 |                 0 |            1 |              0 |                   0 |                   0 |              22 |
| O2+O3                 |           0.998 |            1 |           0.882 |        3.24e+03 |                 0 |            1 |              0 |                   0 |                   0 |              22 |
| device-specific       |           0.998 |            1 |           0.882 |        3.24e+03 |                 0 |            2 |              0 |                   0 |                   0 |              22 |

## By circuit size (all seven QPUs)
| strategy              | qbin   |   n |   agreement |   tie_aware_agreement |   loss_median |   loss_p90 |   loss_max |   invalid_outcomes |
|:----------------------|:-------|----:|------------:|----------------------:|--------------:|-----------:|-----------:|-------------------:|
| all (O0-O3, baseline) | 2-4    | 388 |      1      |                1      |     0         |   0        |     0      |                  0 |
| all (O0-O3, baseline) | 5-8    | 562 |      1      |                1      |     0         |   0        |     0      |                  0 |
| all (O0-O3, baseline) | 9-12   | 522 |      1      |                1      |     0         |   0        |     0      |                  0 |
| all (O0-O3, baseline) | 13-16  | 562 |      1      |                1      |     0         |   0        |     0      |                  0 |
| all (O0-O3, baseline) | 17-20  | 554 |      1      |                1      |     0         |   0        |     0      |                  0 |
| all (O0-O3, baseline) | 21-25  | 675 |      1      |                1      |     0         |   0        |     0      |                  0 |
| O2 only               | 2-4    | 388 |      1      |                1      |     0         |   0.02199  |     0.0952 |                  0 |
| O2 only               | 5-8    | 562 |      1      |                1      |     0.000588  |   0.02235  |     3.483  |                  0 |
| O2 only               | 9-12   | 522 |      1      |                1      |     0.0006253 |   0.1418   |     5.547  |                  0 |
| O2 only               | 13-16  | 562 |      0.9929 |                0.9929 |     0.002598  |   0.1937   |     3.204  |                  0 |
| O2 only               | 17-20  | 554 |      1      |                1      |     0.02521   |   1.026    |    40.26   |                  0 |
| O2 only               | 21-25  | 675 |      0.9941 |                0.9941 |     0         |   1.426    |    50.91   |                  0 |
| O3 only               | 2-4    | 388 |      1      |                1      |     0         |   0.01206  |     0.1583 |                  0 |
| O3 only               | 5-8    | 562 |      1      |                1      |     0         |   0.006691 |     1.091  |                  0 |
| O3 only               | 9-12   | 522 |      1      |                1      |     0         |   0.2413   |     6.14   |                  0 |
| O3 only               | 13-16  | 562 |      0.9929 |                0.9929 |     0         |   0.2358   |     3.661  |                  0 |
| O3 only               | 17-20  | 554 |      1      |                1      |     0.00984   |   1.222    |    10.19   |                  0 |
| O3 only               | 21-25  | 675 |      0.9926 |                0.9926 |     0.08161   |   1.822    |    17.72   |                  0 |
| O2+O3                 | 2-4    | 388 |      1      |                1      |     0         |   0        |     0.0952 |                  0 |
| O2+O3                 | 5-8    | 562 |      1      |                1      |     0         |   0        |     0.8305 |                  0 |
| O2+O3                 | 9-12   | 522 |      1      |                1      |     0         |   0        |     5.547  |                  0 |
| O2+O3                 | 13-16  | 562 |      0.9929 |                0.9929 |     0         |   0        |     2.255  |                  0 |
| O2+O3                 | 17-20  | 554 |      1      |                1      |     0         |   0.04405  |     7.528  |                  0 |
| O2+O3                 | 21-25  | 675 |      0.9926 |                0.9926 |     0         |   0.003483 |    13.81   |                  0 |
| device-specific       | 2-4    | 388 |      1      |                1      |     0         |   0.01206  |     0.1583 |                  0 |
| device-specific       | 5-8    | 562 |      0.9982 |                1      |     0         |   0.006691 |     1.091  |                  0 |
| device-specific       | 9-12   | 522 |      1      |                1      |     0         |   0.2413   |     6.14   |                  0 |
| device-specific       | 13-16  | 562 |      0.9929 |                0.9929 |     0         |   0.2358   |     3.661  |                  0 |
| device-specific       | 17-20  | 554 |      1      |                1      |     0.00984   |   1.222    |    10.19   |                  0 |
| device-specific       | 21-25  | 675 |      0.9926 |                0.9926 |     0.08161   |   1.822    |    17.72   |                  0 |

## Strategy comparison on the 3,263 test circuits, Boston unavailable (diagnostic)
| strategy              |   compilations_per_circuit |   compilation_reduction |   transpile_s_total |   transpile_time_reduction |   agreement |   tie_aware_agreement |   loss_median |   loss_p90 |   loss_max |   loss_gt_0.05_share |   loss_gt_1_share |   invalid_outcomes |   invalid_pairs |
|:----------------------|---------------------------:|------------------------:|--------------------:|---------------------------:|------------:|----------------------:|--------------:|-----------:|-----------:|---------------------:|------------------:|-------------------:|----------------:|
| all (O0-O3, baseline) |                         24 |                    0    |              2103   |                     0      |      1      |                1      |      0        |     0      |       0    |              0       |           0       |                  0 |               0 |
| O2 only               |                          6 |                    0.75 |               663.1 |                     0.6847 |      0.8314 |                0.8661 |      0.004562 |     1.033  |      23.57 |              0.4051  |           0.1036  |                  0 |             141 |
| O3 only               |                          6 |                    0.75 |               876.7 |                     0.5832 |      0.8949 |                0.9124 |      0        |     0.8939 |      40.55 |              0.2914  |           0.09409 |                  0 |              82 |
| O2+O3                 |                         12 |                    0.5  |              1540   |                     0.2679 |      0.9902 |                0.993  |      0        |     0      |      10.51 |              0.02268 |           0.01073 |                  0 |              23 |
| device-specific       |                          6 |                    0.75 |               697.8 |                     0.6683 |      0.8661 |                0.8854 |      0        |     0.6509 |      22.6  |              0.3147  |           0.07325 |                  0 |             141 |

## Loss decomposition (Boston unavailable (diagnostic)): device loss = best QPU minus the strategy's QPU at its own best level; level loss = that QPU's best level minus its compiled levels
| strategy              |   device_loss_median |   device_loss_p90 |   device_loss_max |   level_loss_median |   level_loss_p90 |   level_loss_max |
|:----------------------|---------------------:|------------------:|------------------:|--------------------:|-----------------:|-----------------:|
| all (O0-O3, baseline) |                    0 |           0       |             0     |                   0 |           0      |             0    |
| O2 only               |                    0 |           0.09102 |            17.39  |                   0 |           0.6964 |            23.57 |
| O3 only               |                    0 |           0.01123 |            18.71  |                   0 |           0.6512 |            40.55 |
| O2+O3                 |                    0 |           0       |             2.895 |                   0 |           0      |            10.51 |
| device-specific       |                    0 |           0.07838 |            22.6   |                   0 |           0.3167 |            18.61 |

## Recall of the true-best QPU (only QPUs that are ever the true best) and number of picks per QPU (Boston unavailable (diagnostic))
| strategy              |   recall_fez |   recall_torino |   picked_brisbane |   picked_fez |   picked_hanoi |   picked_sherbrooke |   picked_strasbourg |   picked_torino |
|:----------------------|-------------:|----------------:|------------------:|-------------:|---------------:|--------------------:|--------------------:|----------------:|
| all (O0-O3, baseline) |        1     |           1     |                 0 |     1.88e+03 |              0 |                   0 |                   0 |        1.38e+03 |
| O2 only               |        0.894 |           0.745 |                 0 |     2.04e+03 |              1 |                   0 |                   0 |        1.23e+03 |
| O3 only               |        0.861 |           0.941 |                 0 |     1.7e+03  |              6 |                   0 |                   0 |        1.55e+03 |
| O2+O3                 |        0.99  |           0.991 |                 0 |     1.88e+03 |              0 |                   0 |                   0 |        1.38e+03 |
| device-specific       |        0.849 |           0.89  |                 0 |     1.75e+03 |              1 |                   2 |                   0 |        1.51e+03 |

## By circuit size (Boston unavailable (diagnostic))
| strategy              | qbin   |   n |   agreement |   tie_aware_agreement |   loss_median |   loss_p90 |   loss_max |   invalid_outcomes |
|:----------------------|:-------|----:|------------:|----------------------:|--------------:|-----------:|-----------:|-------------------:|
| all (O0-O3, baseline) | 2-4    | 388 |      1      |                1      |     0         |    0       |    0       |                  0 |
| all (O0-O3, baseline) | 5-8    | 562 |      1      |                1      |     0         |    0       |    0       |                  0 |
| all (O0-O3, baseline) | 9-12   | 522 |      1      |                1      |     0         |    0       |    0       |                  0 |
| all (O0-O3, baseline) | 13-16  | 562 |      1      |                1      |     0         |    0       |    0       |                  0 |
| all (O0-O3, baseline) | 17-20  | 554 |      1      |                1      |     0         |    0       |    0       |                  0 |
| all (O0-O3, baseline) | 21-25  | 675 |      1      |                1      |     0         |    0       |    0       |                  0 |
| O2 only               | 2-4    | 388 |      0.884  |                0.9253 |     0         |    0.1309  |    0.5024  |                  0 |
| O2 only               | 5-8    | 562 |      0.8541 |                0.9004 |     0.0002362 |    0.3512  |    2.611   |                  0 |
| O2 only               | 9-12   | 522 |      0.7414 |                0.8065 |     0.02218   |    0.6234  |   10.4     |                  0 |
| O2 only               | 13-16  | 562 |      0.8363 |                0.8665 |     0.05683   |    0.7649  |    4.719   |                  0 |
| O2 only               | 17-20  | 554 |      0.8195 |                0.8357 |     0         |    1.668   |   19.39    |                  0 |
| O2 only               | 21-25  | 675 |      0.8578 |                0.8741 |     0.09102   |    3.684   |   23.57    |                  0 |
| O3 only               | 2-4    | 388 |      0.9897 |                0.9923 |     0         |    0.00251 |    0.07777 |                  0 |
| O3 only               | 5-8    | 562 |      0.879  |                0.9181 |     0         |    0.1137  |    2.178   |                  0 |
| O3 only               | 9-12   | 522 |      0.8812 |                0.9004 |     0         |    0.2983  |    6.692   |                  0 |
| O3 only               | 13-16  | 562 |      0.9093 |                0.9181 |     0         |    0.3908  |   11.2     |                  0 |
| O3 only               | 17-20  | 554 |      0.8159 |                0.8267 |     0.03084   |    1.945   |   28.4     |                  0 |
| O3 only               | 21-25  | 675 |      0.917  |                0.9363 |     0         |    4.095   |   40.55    |                  0 |
| O2+O3                 | 2-4    | 388 |      0.9974 |                1      |     0         |    0       |    0.01145 |                  0 |
| O2+O3                 | 5-8    | 562 |      0.9929 |                0.9982 |     0         |    0       |    1.592   |                  0 |
| O2+O3                 | 9-12   | 522 |      0.9943 |                0.9943 |     0         |    0       |    1.168   |                  0 |
| O2+O3                 | 13-16  | 562 |      0.9947 |                0.9964 |     0         |    0       |    0.3467  |                  0 |
| O2+O3                 | 17-20  | 554 |      0.9711 |                0.9765 |     0         |    0       |   10.41    |                  0 |
| O2+O3                 | 21-25  | 675 |      0.9926 |                0.9941 |     0         |    0       |   10.51    |                  0 |
| device-specific       | 2-4    | 388 |      0.9227 |                0.9433 |     0         |    0.07143 |    0.3213  |                  0 |
| device-specific       | 5-8    | 562 |      0.9128 |                0.9324 |     0         |    0.07583 |    1.592   |                  0 |
| device-specific       | 9-12   | 522 |      0.954  |                0.9636 |     0         |    0.1598  |    6.692   |                  0 |
| device-specific       | 13-16  | 562 |      0.8452 |                0.8719 |     0         |    0.3087  |    4.358   |                  0 |
| device-specific       | 17-20  | 554 |      0.8141 |                0.8267 |     0.02871   |    1.45    |   17.4     |                  0 |
| device-specific       | 21-25  | 675 |      0.7867 |                0.8119 |     0.01633   |    3.421   |   22.6     |                  0 |

## Per-QPU level-restriction loss on the test circuits (best over O0-O3 minus best over the compiled levels; decades)
| strategy              | backend    |   levels |   loss_median |   loss_p90 |   loss_max |   loss_gt_0.05_share |   loss_gt_1_share |   invalid_pairs |   no_finite_level_pairs |   transpile_s_total |
|:----------------------|:-----------|---------:|--------------:|-----------:|-----------:|---------------------:|------------------:|----------------:|------------------------:|--------------------:|
| all (O0-O3, baseline) | hanoi      |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              226.3  |
| all (O0-O3, baseline) | brisbane   |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              413.1  |
| all (O0-O3, baseline) | sherbrooke |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       5 |              413.6  |
| all (O0-O3, baseline) | strasbourg |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              413.7  |
| all (O0-O3, baseline) | torino     |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              308.6  |
| all (O0-O3, baseline) | fez        |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              328.2  |
| all (O0-O3, baseline) | boston     |     0123 |     0         |  0         |       0    |              0       |           0       |               0 |                       0 |              333.6  |
| O2 only               | hanoi      |        2 |     0         |  3.716     |      85.15 |              0.3264  |           0.2029  |               0 |                       0 |               80.13 |
| O2 only               | brisbane   |        2 |     0.00366   |  9.112     |     409.7  |              0.4349  |           0.2758  |               0 |                       0 |              125.4  |
| O2 only               | sherbrooke |        2 |     0.00319   | 10.05      |     541.2  |              0.4397  |           0.2831  |              72 |                       5 |              125    |
| O2 only               | strasbourg |        2 |     0.03985   | 15.03      |     444.2  |              0.4873  |           0.2769  |              23 |                       0 |              125    |
| O2 only               | torino     |        2 |     0.03315   |  1.905     |      36.47 |              0.487   |           0.1836  |               0 |                       0 |              102.1  |
| O2 only               | fez        |        2 |     0         |  1.078     |      76.85 |              0.3715  |           0.1044  |              46 |                       0 |              105.5  |
| O2 only               | boston     |        2 |     0.0004142 |  0.3455    |      50.91 |              0.2188  |           0.05639 |               0 |                       0 |              106.4  |
| O3 only               | hanoi      |        3 |     0         |  5.002     |     165.9  |              0.4024  |           0.2639  |               0 |                       0 |              100.3  |
| O3 only               | brisbane   |        3 |     0         |  6.137     |     258.3  |              0.3267  |           0.2158  |               0 |                       0 |              163.2  |
| O3 only               | sherbrooke |        3 |     0         |  6.795     |     527.3  |              0.3988  |           0.2177  |              61 |                       5 |              163.3  |
| O3 only               | strasbourg |        3 |     0         |  8.46      |     411.2  |              0.3886  |           0.2409  |              21 |                       0 |              164    |
| O3 only               | torino     |        3 |     0         |  1.122     |      40.55 |              0.3019  |           0.1076  |               0 |                       0 |              136.8  |
| O3 only               | fez        |        3 |     0.001563  |  6.833     |     177.7  |              0.3956  |           0.2108  |               0 |                       0 |              149.1  |
| O3 only               | boston     |        3 |     0         |  0.5769    |      17.72 |              0.27    |           0.06221 |               0 |                       0 |              153.9  |
| O2+O3                 | hanoi      |       23 |     0         |  0         |      49.48 |              0.04413 |           0.03034 |               0 |                       0 |              180.4  |
| O2+O3                 | brisbane   |       23 |     0         |  0.02898   |     258.3  |              0.0901  |           0.06099 |               0 |                       0 |              288.6  |
| O2+O3                 | sherbrooke |       23 |     0         |  0.6711    |     514.3  |              0.1513  |           0.09153 |              13 |                       5 |              288.3  |
| O2+O3                 | strasbourg |       23 |     0         |  0.6795    |     324.1  |              0.1555  |           0.083   |              10 |                       0 |              289    |
| O2+O3                 | torino     |       23 |     0         |  0         |      18.21 |              0.04137 |           0.01716 |               0 |                       0 |              238.9  |
| O2+O3                 | fez        |       23 |     0         |  3.815e-05 |      85.98 |              0.06834 |           0.04903 |               0 |                       0 |              254.7  |
| O2+O3                 | boston     |       23 |     0         |  0         |      13.81 |              0.03708 |           0.01257 |               0 |                       0 |              260.3  |
| device-specific       | hanoi      |        2 |     0         |  3.716     |      85.15 |              0.3264  |           0.2029  |               0 |                       0 |               80.13 |
| device-specific       | brisbane   |        2 |     0.00366   |  9.112     |     409.7  |              0.4349  |           0.2758  |               0 |                       0 |              125.4  |
| device-specific       | sherbrooke |        2 |     0.00319   | 10.05      |     541.2  |              0.4397  |           0.2831  |              72 |                       5 |              125    |
| device-specific       | strasbourg |        2 |     0.03985   | 15.03      |     444.2  |              0.4873  |           0.2769  |              23 |                       0 |              125    |
| device-specific       | torino     |        3 |     0         |  1.122     |      40.55 |              0.3019  |           0.1076  |               0 |                       0 |              136.8  |
| device-specific       | fez        |        2 |     0         |  1.078     |      76.85 |              0.3715  |           0.1044  |              46 |                       0 |              105.5  |
| device-specific       | boston     |        3 |     0         |  0.5769    |      17.72 |              0.27    |           0.06221 |               0 |                       0 |              153.9  |
