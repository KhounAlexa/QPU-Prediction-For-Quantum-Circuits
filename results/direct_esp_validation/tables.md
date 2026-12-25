## Per-circuit agreement (all simulated profiles)

| circuit | q | ESP top | HF top | top-1 | HF gap of ESP choice | Spearman | Kendall | pairwise | IBM top-1 | IBM Kendall | ideal sampled HF |
|---|---:|---|---|:---:|---:|---:|---:|---:|:---:|---:|---:|
| ghz_chain_2q | 2 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.93 | 0.83 | 0.92 | yes | 1.00 | 1.0000 |
| ghz_chain_5q | 5 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.90 | 0.78 | 0.89 | yes | 0.71 | 1.0000 |
| ghz_chain_8q | 8 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.97 | 0.89 | 0.94 | yes | 0.81 | 1.0000 |
| ghz_star_10q | 10 | ionq_aria_1 | fake_boston | no | +0.0026 (+0.6 sd) | 0.87 | 0.72 | 0.86 | yes | 0.62 | 1.0000 |
| ghz_star_4q | 4 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.98 | 0.94 | 0.97 | yes | 0.90 | 1.0000 |
| ghz_star_7q | 7 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.93 | 0.83 | 0.92 | yes | 0.71 | 1.0000 |
| qaoa_3reg_10q_p1 | 10 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 1.00 | 1.00 | 1.00 | yes | 1.00 | 0.9668 |
| qaoa_3reg_6q_p1 | 6 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.97 | 0.89 | 0.94 | yes | 0.90 | 0.9984 |
| qaoa_3reg_8q_p1 | 8 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.98 | 0.94 | 0.97 | yes | 0.90 | 0.9938 |
| qaoa_ring_4q_p1 | 4 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 1.00 | 1.00 | 1.00 | yes | 1.00 | 0.9997 |
| qaoa_ring_8q_p2 | 8 | fake_boston | fake_torino | no | +0.0000 (+0.2 sd) | 0.80 | 0.61 | 0.81 | no | 0.62 | 0.9942 |
| qft_3q | 3 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.98 | 0.94 | 0.97 | yes | 0.90 | 1.0000 |
| qft_5q | 5 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.92 | 0.83 | 0.92 | yes | 0.71 | 1.0000 |
| qft_8q | 8 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.97 | 0.89 | 0.94 | yes | 0.90 | 1.0000 |
| random_10q_d4 | 10 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.98 | 0.94 | 0.97 | yes | 0.90 | 0.9786 |
| random_3q_d6 | 3 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.95 | 0.89 | 0.94 | yes | 0.81 | 0.9999 |
| random_6q_d8 | 6 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 0.98 | 0.94 | 0.97 | yes | 0.90 | 0.9983 |
| random_8q_d5 | 8 | fake_boston | fake_boston | yes | +0.0000 (+0.0 sd) | 1.00 | 1.00 | 1.00 | yes | 1.00 | 0.9923 |

## Overall

| metric | all profiles (sampled HF) | all profiles (exact HF) | IBM only (sampled) | IBM only (exact) |
|---|---:|---:|---:|---:|
| top-1 agreement | 0.889 | 0.944 | 0.944 | 1.000 |
| Spearman rho, mean | 0.951 | 0.876 | 0.923 | 0.881 |
| Kendall tau, mean | 0.883 | 0.778 | 0.852 | 0.794 |
| pairwise agreement, mean | 0.941 | 0.889 | 0.926 | 0.897 |
| Kendall tau, min | 0.611 | 0.333 | 0.619 | 0.429 |
| pairwise agreement, min | 0.806 | 0.667 | 0.810 | 0.714 |
| HF gap of ESP's choice, mean (max) | 0.0001 (0.0026) | 0.0000 (0.0001) | 0.0000 (0.0000) | 0.0000 (0.0000) |

## By family

| family | circuits | top-1 (all) | Kendall (all) | top-1 (IBM) | Kendall (IBM) |
|---|---:|---:|---:|---:|---:|
| ghz_chain | 3 | 1.00 | 0.83 | 1.00 | 0.84 |
| ghz_star | 3 | 0.67 | 0.83 | 1.00 | 0.75 |
| qaoa_3reg | 3 | 1.00 | 0.94 | 1.00 | 0.94 |
| qaoa_ring | 2 | 0.50 | 0.81 | 0.50 | 0.81 |
| qft | 3 | 1.00 | 0.89 | 1.00 | 0.84 |
| random | 4 | 1.00 | 0.94 | 1.00 | 0.90 |

## Per device (mean over circuits)

| profile | technology | mean ESP rank | mean HF rank | mean ESP | mean exact HF |
|---|---|---:|---:|---:|---:|
| fake_boston | superconducting | 1.06 | 1.06 | 0.9027 | 0.9808 |
| fake_brisbane | superconducting | 7.78 | 7.89 | 0.4959 | 0.8664 |
| fake_fez | superconducting | 3.28 | 3.17 | 0.7576 | 0.9480 |
| fake_hanoi | superconducting | 6.67 | 5.89 | 0.5539 | 0.9171 |
| fake_sherbrooke | superconducting | 7.11 | 7.28 | 0.4990 | 0.8816 |
| fake_strasbourg | superconducting | 8.28 | 8.39 | 0.4648 | 0.8813 |
| fake_torino | superconducting | 5.00 | 5.22 | 0.7191 | 0.9441 |
| ionq_aria_1 | trapped_ion | 3.22 | 3.22 | 0.8302 | 0.9482 |
| ionq_forte_1 | trapped_ion | 2.61 | 2.89 | 0.8485 | 0.9610 |

## Per-circuit device tables


### ghz_chain_2q (2 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.9951 | -0.002 | 1 | 0.9990 | 0.9958 +- 0.0004 | 1 |
| 2 | fake_fez | O3 | ok | 0.9893 | -0.005 | 1 | 0.9964 | 0.9908 +- 0.0009 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9837 | -0.007 | 1 | 0.9955 | 0.9849 +- 0.0009 | 5 |
| 4 | fake_hanoi | O2 | ok | 0.9835 | -0.007 | 1 | 0.9970 | 0.9851 +- 0.0013 | 4 |
| 5 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9822 | -0.008 | 1 | 0.9940 | 0.9861 +- 0.0008 | 3 |
| 6 | fake_sherbrooke | O3 | ok | 0.9822 | -0.008 | 1 | 0.9955 | 0.9830 +- 0.0010 | 6 |
| 7 | fake_torino | O3 | ok | 0.9774 | -0.010 | 1 | 0.9973 | 0.9779 +- 0.0006 | 7 |
| 8 | fake_brisbane | O3 | ok | 0.9749 | -0.011 | 1 | 0.9965 | 0.9779 +- 0.0015 | 8 |
| 9 | fake_strasbourg | O3 | ok | 0.9701 | -0.013 | 1 | 0.9933 | 0.9701 +- 0.0007 | 9 |

### ghz_chain_5q (5 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9759 | -0.011 | 4 | 0.9935 | 0.9790 +- 0.0009 | 1 |
| 2 | fake_fez | O3 | ok | 0.9482 | -0.023 | 4 | 0.9822 | 0.9555 +- 0.0013 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9371 | -0.028 | 4 | 0.9747 | 0.9493 +- 0.0025 | 4 |
| 4 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9356 | -0.029 | 4 | 0.9688 | 0.9495 +- 0.0035 | 3 |
| 5 | fake_torino | O2 | ok | 0.9050 | -0.043 | 4 | 0.9817 | 0.9184 +- 0.0023 | 6 |
| 6 | fake_sherbrooke | O2 | ok | 0.8808 | -0.055 | 4 | 0.9500 | 0.9039 +- 0.0038 | 8 |
| 7 | fake_hanoi | O2 | ok | 0.8636 | -0.064 | 4 | 0.9808 | 0.9396 +- 0.0010 | 5 |
| 8 | fake_brisbane | O2 | ok | 0.8234 | -0.084 | 4 | 0.9540 | 0.9046 +- 0.0046 | 7 |
| 9 | fake_strasbourg | O2 | ok | 0.8160 | -0.088 | 4 | 0.9365 | 0.8687 +- 0.0048 | 9 |

### ghz_chain_8q (8 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9499 | -0.022 | 7 | 0.9821 | 0.9574 +- 0.0010 | 1 |
| 2 | fake_fez | O2 | ok | 0.8808 | -0.055 | 7 | 0.9592 | 0.9145 +- 0.0039 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8773 | -0.057 | 7 | 0.9439 | 0.9127 +- 0.0050 | 3 |
| 4 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8714 | -0.060 | 7 | 0.9480 | 0.9084 +- 0.0043 | 4 |
| 5 | fake_torino | O3 | ok | 0.7883 | -0.103 | 7 | 0.9343 | 0.8246 +- 0.0058 | 6 |
| 6 | fake_hanoi | O2 | ok | 0.7158 | -0.145 | 7 | 0.9492 | 0.8580 +- 0.0027 | 5 |
| 7 | fake_brisbane | O2 | ok | 0.6983 | -0.156 | 7 | 0.8769 | 0.7895 +- 0.0088 | 7 |
| 8 | fake_strasbourg | O2 | ok | 0.6060 | -0.218 | 7 | 0.8377 | 0.7292 +- 0.0071 | 9 |
| 9 | fake_sherbrooke | O2 | ok | 0.6015 | -0.221 | 7 | 0.8249 | 0.7440 +- 0.0060 | 8 |

### ghz_star_10q (10 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8594 | -0.066 | 9 | 0.9407 | 0.9022 +- 0.0056 | 2 |
| 2 | fake_boston | O2 | ok | 0.8279 | -0.082 | 30 | 0.9380 | 0.9048 +- 0.0043 | 1 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8192 | -0.087 | 9 | 0.9272 | 0.8785 +- 0.0070 | 3 |
| 4 | fake_torino | O3 | ok | 0.6300 | -0.201 | 24 | 0.8263 | 0.6749 +- 0.0035 | 5 |
| 5 | fake_fez | O2 | ok | 0.5717 | -0.243 | 30 | 0.8423 | 0.7758 +- 0.0082 | 4 |
| 6 | fake_sherbrooke | O2 | ok | 0.1956 | -0.709 | 27 | 0.6899 | 0.5829 +- 0.0046 | 7 |
| 7 | fake_strasbourg | O2 | ok | 0.1520 | -0.818 | 27 | 0.6403 | 0.4979 +- 0.0050 | 8 |
| 8 | fake_brisbane | O2 | ok | 0.1502 | -0.823 | 27 | 0.5228 | 0.4400 +- 0.0030 | 9 |
| 9 | fake_hanoi | O3 | ok | 0.1341 | -0.873 | 25 | 0.7516 | 0.6249 +- 0.0045 | 6 |

### ghz_star_4q (4 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.9828 | -0.008 | 3 | 0.9959 | 0.9834 +- 0.0015 | 1 |
| 2 | fake_fez | O3 | ok | 0.9631 | -0.016 | 3 | 0.9857 | 0.9659 +- 0.0025 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9563 | -0.019 | 3 | 0.9801 | 0.9641 +- 0.0024 | 3 |
| 4 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9549 | -0.020 | 3 | 0.9823 | 0.9616 +- 0.0026 | 4 |
| 5 | fake_torino | O2 | ok | 0.9457 | -0.024 | 3 | 0.9807 | 0.9490 +- 0.0023 | 6 |
| 6 | fake_hanoi | O2 | ok | 0.9116 | -0.040 | 3 | 0.9847 | 0.9503 +- 0.0017 | 5 |
| 7 | fake_sherbrooke | O3 | ok | 0.9083 | -0.042 | 3 | 0.9679 | 0.9271 +- 0.0038 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.8747 | -0.058 | 3 | 0.9532 | 0.9003 +- 0.0048 | 8 |
| 9 | fake_strasbourg | O2 | ok | 0.8709 | -0.060 | 3 | 0.9657 | 0.8924 +- 0.0045 | 9 |

### ghz_star_7q (7 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.9249 | -0.034 | 15 | 0.9730 | 0.9497 +- 0.0027 | 1 |
| 2 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9115 | -0.040 | 6 | 0.9603 | 0.9331 +- 0.0031 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8952 | -0.048 | 6 | 0.9575 | 0.9226 +- 0.0040 | 3 |
| 4 | fake_fez | O2 | ok | 0.7978 | -0.098 | 15 | 0.9172 | 0.8749 +- 0.0058 | 5 |
| 5 | fake_torino | O3 | ok | 0.7827 | -0.106 | 15 | 0.9263 | 0.8178 +- 0.0067 | 6 |
| 6 | fake_hanoi | O2 | ok | 0.6614 | -0.180 | 11 | 0.9295 | 0.8750 +- 0.0036 | 4 |
| 7 | fake_strasbourg | O2 | ok | 0.3478 | -0.459 | 18 | 0.8139 | 0.6675 +- 0.0072 | 8 |
| 8 | fake_brisbane | O2 | ok | 0.3143 | -0.503 | 18 | 0.7478 | 0.6682 +- 0.0061 | 7 |
| 9 | fake_sherbrooke | O2 | ok | 0.2343 | -0.630 | 18 | 0.6442 | 0.6014 +- 0.0066 | 9 |

### qaoa_3reg_10q_p1 (10 qubits; ideal distribution sampled with the same shots: HF 0.9668)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.8066 | -0.093 | 63 | 0.9990 | 0.9669 +- 0.0007 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.6897 | -0.161 | 30 | 0.9983 | 0.9669 +- 0.0011 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.6761 | -0.170 | 30 | 0.9958 | 0.9649 +- 0.0008 | 3 |
| 4 | fake_fez | O3 | ok | 0.4972 | -0.303 | 63 | 0.9928 | 0.9625 +- 0.0006 | 4 |
| 5 | fake_torino | O3 | ok | 0.4460 | -0.351 | 66 | 0.9899 | 0.9551 +- 0.0015 | 5 |
| 6 | fake_hanoi | O2 | ok | 0.3174 | -0.498 | 61 | 0.9802 | 0.9476 +- 0.0007 | 6 |
| 7 | fake_strasbourg | O2 | ok | 0.0766 | -1.116 | 66 | 0.9653 | 0.9257 +- 0.0004 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.0517 | -1.287 | 66 | 0.9562 | 0.9223 +- 0.0010 | 8 |
| 9 | fake_sherbrooke | O2 | ok | 0.0243 | -1.615 | 66 | 0.9485 | 0.9136 +- 0.0016 | 9 |

### qaoa_3reg_6q_p1 (6 qubits; ideal distribution sampled with the same shots: HF 0.9984)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9190 | -0.037 | 31 | 0.9991 | 0.9966 +- 0.0002 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8262 | -0.083 | 18 | 0.9965 | 0.9933 +- 0.0005 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8141 | -0.089 | 18 | 0.9933 | 0.9903 +- 0.0003 | 4 |
| 4 | fake_fez | O2 | ok | 0.7576 | -0.121 | 31 | 0.9940 | 0.9905 +- 0.0009 | 3 |
| 5 | fake_torino | O2 | ok | 0.7098 | -0.149 | 27 | 0.9906 | 0.9811 +- 0.0007 | 5 |
| 6 | fake_sherbrooke | O2 | ok | 0.4963 | -0.304 | 29 | 0.9836 | 0.9732 +- 0.0016 | 6 |
| 7 | fake_hanoi | O2 | ok | 0.4157 | -0.381 | 31 | 0.9660 | 0.9607 +- 0.0007 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.3986 | -0.399 | 29 | 0.9624 | 0.9525 +- 0.0017 | 9 |
| 9 | fake_strasbourg | O2 | ok | 0.3527 | -0.453 | 29 | 0.9752 | 0.9602 +- 0.0018 | 8 |

### qaoa_3reg_8q_p1 (8 qubits; ideal distribution sampled with the same shots: HF 0.9938)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.8752 | -0.058 | 44 | 0.9997 | 0.9933 +- 0.0004 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.7754 | -0.110 | 24 | 0.9993 | 0.9928 +- 0.0002 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.7553 | -0.122 | 24 | 0.9983 | 0.9913 +- 0.0003 | 3 |
| 4 | fake_fez | O3 | ok | 0.6694 | -0.174 | 44 | 0.9980 | 0.9913 +- 0.0010 | 4 |
| 5 | fake_torino | O3 | ok | 0.6053 | -0.218 | 36 | 0.9983 | 0.9888 +- 0.0012 | 5 |
| 6 | fake_sherbrooke | O3 | ok | 0.4064 | -0.391 | 38 | 0.9946 | 0.9860 +- 0.0007 | 6 |
| 7 | fake_hanoi | O3 | ok | 0.3954 | -0.403 | 44 | 0.9907 | 0.9824 +- 0.0017 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.3554 | -0.449 | 38 | 0.9891 | 0.9802 +- 0.0005 | 9 |
| 9 | fake_strasbourg | O2 | ok | 0.2564 | -0.591 | 38 | 0.9922 | 0.9813 +- 0.0006 | 8 |

### qaoa_ring_4q_p1 (4 qubits; ideal distribution sampled with the same shots: HF 0.9997)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9685 | -0.014 | 12 | 1.0000 | 0.9996 +- 0.0002 | 1 |
| 2 | fake_fez | O2 | ok | 0.9245 | -0.034 | 12 | 0.9999 | 0.9995 +- 0.0002 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9186 | -0.037 | 8 | 1.0000 | 0.9995 +- 0.0001 | 3 |
| 4 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9000 | -0.046 | 8 | 0.9999 | 0.9994 +- 0.0002 | 4 |
| 5 | fake_torino | O3 | ok | 0.8895 | -0.051 | 12 | 0.9999 | 0.9994 +- 0.0002 | 5 |
| 6 | fake_hanoi | O2 | ok | 0.7953 | -0.099 | 11 | 0.9997 | 0.9991 +- 0.0001 | 6 |
| 7 | fake_brisbane | O2 | ok | 0.7604 | -0.119 | 11 | 0.9995 | 0.9988 +- 0.0002 | 7 |
| 8 | fake_strasbourg | O2 | ok | 0.7376 | -0.132 | 11 | 0.9993 | 0.9986 +- 0.0005 | 8 |
| 9 | fake_sherbrooke | O2 | ok | 0.5651 | -0.248 | 11 | 0.9989 | 0.9980 +- 0.0001 | 9 |

### qaoa_ring_8q_p2 (8 qubits; ideal distribution sampled with the same shots: HF 0.9942)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.6841 | -0.165 | 56 | 0.9999 | 0.9937 +- 0.0004 | 2 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.6266 | -0.203 | 32 | 1.0000 | 0.9933 +- 0.0002 | 4 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.6076 | -0.216 | 32 | 1.0000 | 0.9934 +- 0.0003 | 3 |
| 4 | fake_torino | O3 | ok | 0.3898 | -0.409 | 56 | 0.9998 | 0.9937 +- 0.0002 | 1 |
| 5 | fake_fez | O3 | ok | 0.2820 | -0.550 | 56 | 0.9992 | 0.9929 +- 0.0002 | 5 |
| 6 | fake_strasbourg | O2 | ok | 0.0264 | -1.579 | 56 | 0.9721 | 0.9668 +- 0.0011 | 8 |
| 7 | fake_sherbrooke | O2 | ok | 0.0209 | -1.679 | 56 | 0.9938 | 0.9874 +- 0.0003 | 6 |
| 8 | fake_hanoi | O2 | ok | 0.0144 | -1.840 | 56 | 0.9635 | 0.9597 +- 0.0009 | 9 |
| 9 | fake_brisbane | O2 | ok | 0.0143 | -1.845 | 56 | 0.9757 | 0.9699 +- 0.0017 | 7 |

### qft_3q (3 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9780 | -0.010 | 9 | 0.9884 | 0.9811 +- 0.0004 | 1 |
| 2 | fake_fez | O3 | ok | 0.9463 | -0.024 | 9 | 0.9669 | 0.9523 +- 0.0015 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9454 | -0.024 | 6 | 0.9621 | 0.9478 +- 0.0006 | 3 |
| 4 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9283 | -0.032 | 6 | 0.9422 | 0.9318 +- 0.0007 | 4 |
| 5 | fake_torino | O3 | ok | 0.9180 | -0.037 | 9 | 0.9538 | 0.9300 +- 0.0017 | 5 |
| 6 | fake_sherbrooke | O2 | ok | 0.9114 | -0.040 | 9 | 0.9460 | 0.9266 +- 0.0006 | 7 |
| 7 | fake_hanoi | O3 | ok | 0.8779 | -0.057 | 9 | 0.9544 | 0.9294 +- 0.0011 | 6 |
| 8 | fake_brisbane | O2 | ok | 0.8754 | -0.058 | 9 | 0.9342 | 0.9001 +- 0.0013 | 8 |
| 9 | fake_strasbourg | O2 | ok | 0.8567 | -0.067 | 9 | 0.9351 | 0.8975 +- 0.0015 | 9 |

### qft_5q (5 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.9264 | -0.033 | 30 | 0.9551 | 0.9404 +- 0.0009 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8416 | -0.075 | 20 | 0.8795 | 0.8591 +- 0.0014 | 2 |
| 3 | fake_fez | O2 | ok | 0.8076 | -0.093 | 30 | 0.8770 | 0.8514 +- 0.0017 | 3 |
| 4 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.7909 | -0.102 | 20 | 0.8218 | 0.8097 +- 0.0008 | 4 |
| 5 | fake_torino | O3 | ok | 0.7837 | -0.106 | 30 | 0.8857 | 0.8067 +- 0.0018 | 5 |
| 6 | fake_sherbrooke | O3 | ok | 0.6556 | -0.183 | 30 | 0.8245 | 0.7492 +- 0.0022 | 7 |
| 7 | fake_brisbane | O3 | ok | 0.5364 | -0.271 | 30 | 0.7143 | 0.6714 +- 0.0034 | 9 |
| 8 | fake_hanoi | O3 | ok | 0.5083 | -0.294 | 26 | 0.7887 | 0.7580 +- 0.0020 | 6 |
| 9 | fake_strasbourg | O2 | ok | 0.5033 | -0.298 | 30 | 0.7885 | 0.6905 +- 0.0035 | 8 |

### qft_8q (8 qubits; ideal distribution sampled with the same shots: HF 1.0000)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.7745 | -0.111 | 97 | 0.8465 | 0.8223 +- 0.0014 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.6280 | -0.202 | 56 | 0.6995 | 0.6755 +- 0.0006 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.5264 | -0.279 | 56 | 0.5798 | 0.5660 +- 0.0018 | 4 |
| 4 | fake_fez | O3 | ok | 0.4767 | -0.322 | 97 | 0.6234 | 0.5951 +- 0.0022 | 3 |
| 5 | fake_torino | O3 | ok | 0.3830 | -0.417 | 99 | 0.6119 | 0.5253 +- 0.0032 | 5 |
| 6 | fake_hanoi | O3 | ok | 0.2243 | -0.649 | 94 | 0.4292 | 0.3882 +- 0.0042 | 6 |
| 7 | fake_sherbrooke | O3 | ok | 0.1025 | -0.989 | 109 | 0.3611 | 0.3195 +- 0.0051 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.0846 | -1.072 | 109 | 0.2759 | 0.2373 +- 0.0030 | 9 |
| 9 | fake_strasbourg | O2 | ok | 0.0551 | -1.259 | 109 | 0.3158 | 0.2644 +- 0.0027 | 8 |

### random_10q_d4 (10 qubits; ideal distribution sampled with the same shots: HF 0.9786)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.8624 | -0.064 | 49 | 0.9947 | 0.9712 +- 0.0013 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8589 | -0.066 | 17 | 0.9941 | 0.9693 +- 0.0009 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8114 | -0.091 | 17 | 0.9859 | 0.9600 +- 0.0003 | 3 |
| 4 | fake_fez | O2 | ok | 0.6259 | -0.203 | 55 | 0.9744 | 0.9446 +- 0.0019 | 4 |
| 5 | fake_torino | O2 | ok | 0.5226 | -0.282 | 53 | 0.9734 | 0.9058 +- 0.0011 | 6 |
| 6 | fake_hanoi | O2 | ok | 0.3394 | -0.469 | 51 | 0.9444 | 0.9064 +- 0.0002 | 5 |
| 7 | fake_sherbrooke | O2 | ok | 0.3382 | -0.471 | 53 | 0.9300 | 0.8691 +- 0.0041 | 7 |
| 8 | fake_brisbane | O2 | ok | 0.2252 | -0.647 | 53 | 0.8832 | 0.8310 +- 0.0017 | 8 |
| 9 | fake_strasbourg | O2 | ok | 0.1300 | -0.886 | 53 | 0.8970 | 0.8248 +- 0.0019 | 9 |

### random_3q_d6 (3 qubits; ideal distribution sampled with the same shots: HF 0.9999)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9841 | -0.007 | 5 | 0.9999 | 0.9995 +- 0.0000 | 1 |
| 2 | fake_fez | O3 | ok | 0.9631 | -0.016 | 5 | 0.9994 | 0.9981 +- 0.0001 | 2 |
| 3 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.9579 | -0.019 | 4 | 0.9992 | 0.9980 +- 0.0003 | 3 |
| 4 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.9496 | -0.022 | 4 | 0.9982 | 0.9971 +- 0.0006 | 4 |
| 5 | fake_torino | O3 | ok | 0.9434 | -0.025 | 5 | 0.9989 | 0.9965 +- 0.0002 | 6 |
| 6 | fake_sherbrooke | O2 | ok | 0.9411 | -0.026 | 5 | 0.9981 | 0.9964 +- 0.0005 | 7 |
| 7 | fake_hanoi | O2 | ok | 0.9175 | -0.037 | 5 | 0.9991 | 0.9968 +- 0.0002 | 5 |
| 8 | fake_strasbourg | O2 | ok | 0.9003 | -0.046 | 5 | 0.9979 | 0.9929 +- 0.0003 | 8 |
| 9 | fake_brisbane | O2 | ok | 0.8823 | -0.054 | 5 | 0.9956 | 0.9911 +- 0.0014 | 9 |

### random_6q_d8 (6 qubits; ideal distribution sampled with the same shots: HF 0.9983)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O2 | ok | 0.9003 | -0.046 | 41 | 0.9951 | 0.9884 +- 0.0008 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8689 | -0.061 | 17 | 0.9937 | 0.9867 +- 0.0005 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8260 | -0.083 | 17 | 0.9846 | 0.9786 +- 0.0016 | 3 |
| 4 | fake_fez | O2 | ok | 0.7580 | -0.120 | 41 | 0.9763 | 0.9668 +- 0.0004 | 4 |
| 5 | fake_torino | O3 | ok | 0.6372 | -0.196 | 41 | 0.9696 | 0.9341 +- 0.0029 | 5 |
| 6 | fake_hanoi | O3 | ok | 0.4594 | -0.338 | 41 | 0.9562 | 0.9284 +- 0.0022 | 6 |
| 7 | fake_brisbane | O2 | ok | 0.4052 | -0.392 | 44 | 0.9187 | 0.8905 +- 0.0010 | 7 |
| 8 | fake_strasbourg | O2 | ok | 0.3082 | -0.511 | 44 | 0.9103 | 0.8733 +- 0.0012 | 9 |
| 9 | fake_sherbrooke | O2 | ok | 0.2581 | -0.588 | 44 | 0.9061 | 0.8878 +- 0.0020 | 8 |

### random_8q_d5 (8 qubits; ideal distribution sampled with the same shots: HF 0.9923)

| ESP rank | profile | config | status | ESP | log10 ESP | 2q | HF exact | HF 10k shots (mean +- sd over 3 seeds) | HF rank |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | fake_boston | O3 | ok | 0.9132 | -0.039 | 29 | 0.9954 | 0.9830 +- 0.0003 | 1 |
| 2 | ionq_forte_1 | O2+ionq_rewrite | ok | 0.8749 | -0.058 | 14 | 0.9909 | 0.9761 +- 0.0022 | 2 |
| 3 | ionq_aria_1 | O2+ionq_rewrite | ok | 0.8363 | -0.078 | 14 | 0.9803 | 0.9676 +- 0.0018 | 3 |
| 4 | fake_fez | O2 | ok | 0.7778 | -0.109 | 29 | 0.9803 | 0.9585 +- 0.0011 | 4 |
| 5 | fake_torino | O3 | ok | 0.6865 | -0.163 | 27 | 0.9747 | 0.9184 +- 0.0025 | 5 |
| 6 | fake_brisbane | O2 | ok | 0.5010 | -0.300 | 28 | 0.9397 | 0.9034 +- 0.0034 | 6 |
| 7 | fake_sherbrooke | O2 | ok | 0.4597 | -0.337 | 28 | 0.9120 | 0.8869 +- 0.0032 | 7 |
| 8 | fake_hanoi | O2 | ok | 0.4353 | -0.361 | 26 | 0.9425 | 0.8865 +- 0.0021 | 8 |
| 9 | fake_strasbourg | O2 | ok | 0.3995 | -0.399 | 28 | 0.9278 | 0.8719 +- 0.0014 | 9 |
