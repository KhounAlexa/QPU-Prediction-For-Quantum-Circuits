# Per-slice results (training_slices.py), means over seeds

## full7, by family_group
| slice      |    n |   accuracy_A |   accuracy_B |   accuracy_C |   accuracy_majority_boston |   regret_median_A |   regret_median_B |   regret_median_C |   regret_median_majority_boston |
|:-----------|-----:|-------------:|-------------:|-------------:|---------------------------:|------------------:|------------------:|------------------:|--------------------------------:|
| random     | 2679 |        0.994 |        0.904 |        0.864 |                      0.993 |                 0 |                 0 |                 0 |                               0 |
| structured |  584 |        1     |        0.816 |        0.659 |                      1     |                 0 |                 0 |                 0 |                               0 |

## full7, by qbin
| slice   |   n |   accuracy_A |   accuracy_B |   accuracy_C |   accuracy_majority_boston |   regret_median_A |   regret_median_B |   regret_median_C |   regret_median_majority_boston |
|:--------|----:|-------------:|-------------:|-------------:|---------------------------:|------------------:|------------------:|------------------:|--------------------------------:|
| 2-4     | 388 |        1     |        0.393 |        0.277 |                      1     |                 0 |           0.00241 |           0.00503 |                               0 |
| 5-8     | 562 |        0.998 |        0.827 |        0.713 |                      0.998 |                 0 |           0       |           0       |                               0 |
| 9-12    | 522 |        0.99  |        0.962 |        0.88  |                      0.987 |                 0 |           0       |           0       |                               0 |
| 13-16   | 562 |        0.992 |        0.988 |        0.948 |                      0.993 |                 0 |           0       |           0       |                               0 |
| 17-20   | 554 |        1     |        0.999 |        0.97  |                      1     |                 0 |           0       |           0       |                               0 |
| 21-25   | 675 |        0.991 |        0.991 |        0.979 |                      0.991 |                 0 |           0       |           0       |                               0 |

## no_boston, by family_group
| slice      |    n |   accuracy_A |   accuracy_B |   accuracy_C |   accuracy_majority_fez |   regret_median_A |   regret_median_B |   regret_median_C |   regret_median_majority_fez |
|:-----------|-----:|-------------:|-------------:|-------------:|------------------------:|------------------:|------------------:|------------------:|-----------------------------:|
| random     | 2679 |        0.823 |        0.756 |        0.69  |                   0.532 |                 0 |                 0 |            0      |                            0 |
| structured |  584 |        0.825 |        0.675 |        0.443 |                   0.788 |                 0 |                 0 |            0.0166 |                            0 |

## no_boston, by qbin
| slice   |   n |   accuracy_A |   accuracy_B |   accuracy_C |   accuracy_majority_fez |   regret_median_A |   regret_median_B |   regret_median_C |   regret_median_majority_fez |
|:--------|----:|-------------:|-------------:|-------------:|------------------------:|------------------:|------------------:|------------------:|-----------------------------:|
| 2-4     | 388 |        0.959 |        0.504 |        0.28  |                   0.894 |                 0 |           0.00427 |           0.00324 |                       0      |
| 5-8     | 562 |        0.891 |        0.785 |        0.556 |                   0.849 |                 0 |           0       |           0       |                       0      |
| 9-12    | 522 |        0.807 |        0.773 |        0.681 |                   0.64  |                 0 |           0       |           0       |                       0      |
| 13-16   | 562 |        0.788 |        0.781 |        0.736 |                   0.445 |                 0 |           0       |           0       |                       0.0941 |
| 17-20   | 554 |        0.666 |        0.659 |        0.638 |                   0.54  |                 0 |           0       |           0       |                       0      |
| 21-25   | 675 |        0.859 |        0.852 |        0.837 |                   0.262 |                 0 |           0       |           0       |                       1.84   |

## Agreement of picks between approaches (seed 0, test circuits)
- full7: A = B on 0.887, A = C on 0.831, B = C on 0.842 of circuits
- no_boston: A = B on 0.889, A = C on 0.748, B = C on 0.747 of circuits
