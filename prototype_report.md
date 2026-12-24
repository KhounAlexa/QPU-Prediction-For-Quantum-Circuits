# Direct-ESP QPU selector: prototype report

Branch `prototype/direct-esp-selector`, 2026-12-24. Base: `ml/qpu-prediction-dataset` (commit
a697d8a). Nothing under `research/` and none of the existing scripts, datasets or results were
modified. No model is trained, no database, no web UI, no hardware execution; every ESP value is
an estimate from a calibration snapshot.

Code: `direct_esp_selector/` (profiles, circuit_io, compile, esp, select, cli, build_profiles,
make_sample_circuits). Profiles: `qpu_profiles/`. Tests: `tests/` (29 tests, pytest, 8 s).
Sample circuits: `sample_circuits/`. Results: `results/direct_esp_selector/` (`*_o23`: default
strategy, `*_o0123`: all four levels on every device, `*_o23_filtered`: faulty entries removed
from the compile target; `run_*.txt` hold the terminal tables). Environment: Python 3.12,
qiskit 2.6.3, qiskit-ibm-runtime 0.53.0, qiskit-ionq 1.2.0 (the local `.venv` of the checkout
was an unusable macOS copy and was rebuilt; the base branch's `circuits/` and `transpiled/`
folders were zero-byte copies in this checkout, so the sample circuits are generated fresh).

## 1. What the prototype does

1. Loads an OpenQASM 2 or 3 circuit and extracts width, depth, gate counts and operation names.
2. For each profile: compatibility (qubit count; opaque gates, control flow, non-unitary
   instructions the device does not list; mid-circuit measurement on IonQ, whose support is not
   documented in the profile). Incompatible devices are listed with the reason.
3. Builds the compile Target from the loaded profile, so the compiler and the ESP calculation see
   the same snapshot (a SHA-256 of the profile is checked on load and recorded in every result).
4. Compiles: IBM at Qiskit O2 and O3, seed 42 (the O2+O3 strategy of
   `research/qpu_prediction/level_strategy_report.md`); IonQ at Qiskit O2 against a native Target
   (GPi, GPi2, MS for Aria; GPi, GPi2, ZZ for Forte; the translations come from qiskit-ionq's
   equivalence library) with and without qiskit-ionq's native rewrite passes run to a fixed point.
   Every output is checked to contain native operations only; up to 10 active physical qubits
   the compiled circuit is checked for unitary equivalence with the input (layout and final
   permutation undone, global phase ignored), otherwise the check is reported as skipped.
5. Scores each compiled circuit with the unchanged formula
   `ESP = EF * prod_q exp(-idle_q / min(T1_q, T2_q))`, accumulated in log10 and never
   exponentiated for ranking. Reference agreement with `ef_esp_metrics.py` on the fake-backend
   Targets: relative difference below 1e-9 for ESP, EF and duration on 24 compiled circuits
   (`tests/test_esp.py`).
6. Keeps the best configuration per QPU, ranks scorable QPUs by log10 ESP, recommends the top one,
   and lists incompatible and unscorable devices separately. Output: terminal table, CSV and JSON
   with rank, QPU, technology, configuration, compiled depth, gate count, two-qubit count, ESP,
   log10 ESP, estimated duration, compile time, ESP time, calibration source, status and
   equivalence result, plus the end-to-end selection time.

Status values: `ok`; `underflow` (10**log10 ESP is 0.0 in float64, log10 ESP finite and used);
`calibration_zero` (a used gate has error 1.0, IBM's faulty marker; the formula gives exactly 0 and
the device ranks last among scored ones); `unscorable` (a used entry has no calibration: nothing
is substituted, the reason is reported).

## 2. Devices and profiles

| profile | technology | qubits | native 2q | calibration | values | faulty entries |
|---|---|---|---|---|---|---|
| fake_hanoi (FakeHanoiV2) | superconducting | 27 | cx | 2025-02-26 | individual | 2 |
| fake_brisbane | superconducting | 127 | ecr | 2025-02-26 | individual | 1 |
| fake_sherbrooke | superconducting | 127 | ecr | 2025-02-26 | individual | 9 |
| fake_strasbourg | superconducting | 127 | ecr | 2026-04-17 | individual | 5 |
| fake_torino | superconducting | 133 | cz | 2025-02-26 | individual | 22 |
| fake_fez | superconducting | 156 | cz | 2025-02-26 | individual | 14 |
| fake_boston | superconducting | 156 | cz | 2026-04-17 | individual | 5 |
| ionq_aria_1 | trapped ion | 25 | ms | undated product page | average | - |
| ionq_forte_1 | trapped ion | 36 | zz | undated product page + papers | average | - |

IBM profiles are exact per-qubit, per-gate exports of the fake backends (verified entry by entry
in `tests/test_profiles.py`). FakeStrasbourg and FakeBoston are absent from qiskit-ibm-runtime
0.46 and need 0.53. FakeBoston ships a second measurement set (`measure_2`, `reset_2`) that is
not exported.

IonQ: the investigation (sources and verbatim figures in the profile files) found that IonQ
publishes only device-wide averages, never per-qubit or per-pair numbers, and that the
characterization API schema itself only carries scalar `1q`, `2q`, `readout`, `reset`, `t1`, `t2`
timings and a `spam` fidelity. What is in the profiles and where it comes from:

| field | Aria-1 | Forte-1 |
|---|---|---|
| 1q gate error | 0.06 % (ionq.com/quantum-systems/aria) | 0.02 % (ionq.com/quantum-systems/forte) |
| 2q gate error | 0.6 % (same page) | 0.4 % (same page; a June 2025 IonQ co-authored paper reports 0.7 % median at execution) |
| SPAM error | 0.39 % (same page; Azure: 99.61 %) | 0.5 % (same page; 2024 IonQ paper: 0.5 % per qubit) |
| 1q / 2q duration | 135 us / 600 us (Azure provider page, IonQ resource page) | 130 us / 950 us (arXiv:2506.07866, IonQ co-authored; the 2024 IonQ paper gives 110 us / 900 us). No product or partner page publishes Forte timings |
| T1, T2 | "10-100 s, ~1 s" (T2 = 1 s, T1 stored as the 10 s lower bound) | same |
| readout duration | not published | not published |

Unavailable devices: **Aria-1 is retired** (ionq.com shows "Retired in 2026"; the docs list it
as Retired; Braket no longer lists it; Azure still lists `ionq.qpu.aria-1`). It is profiled as
requested, with the availability stated in the profile, and the result note flags that its
figures are undated. Forte-1 is available.

Assumptions, all written in the profiles:
- Uniform device: the published averages are applied to every qubit and ordered pair
  (`values_are: average`). The ranking note says so whenever an averaged device appears.
- SPAM error as the per-qubit measurement error. Justification: IBM's `readout_error` is the
  assignment error of a prepare-then-measure experiment (`prob_meas0_prep1`, `prob_meas1_prep0`),
  i.e. it also contains state-preparation error, so the two quantities are the comparable ones.
  IonQ publishes no readout-only figure, and the prototype does not claim one.
- Idle decay uses min(T1, T2) = T2 = 1 s; any T1 in the published range gives the same value.
- Readout duration unknown: when every active qubit is measured once at the end with the same
  unknown duration, every qubit's idle time is independent of it, so ESP is exact without it and
  only the reported duration excludes readout (`duration_excludes_readout`, "(no readout)" in
  the tables). Circuits measuring only part of their active qubits are unscorable on IonQ. This
  rule is tested in `tests/test_esp.py`.
- The 2q error applies to every MS/ZZ use whatever its angle; the 1q duration applies to GPi and
  GPi2 alike.

## 3. IonQ compilation findings

- `qiskit-ionq` 1.2.0 cannot build an offline Forte target: its backend decides between MS and ZZ
  from the API catalog and "defaults to ms offline", and its Target carries no durations or
  errors. The prototype therefore builds its own Target from the profile and only uses the
  package's gate classes, equivalence library and rewrite passes. Offline compilation to
  GPi/GPi2/MS and GPi/GPi2/ZZ works at every Qiskit level with unitary equivalence preserved
  (tested on GHZ, random layered and QFT circuits for both targets).
- qiskit-ionq's `TrappedIonOptimizerPlugin` (preset pass manager, rewrite passes, preset again)
  produced a circuit that **failed the equivalence check at optimisation level 3** on a 4-qubit
  test circuit in this environment (level 1 passed). The plugin is not registered as a Qiskit
  stage plugin either (no entry points). The prototype runs only the rewrite passes, as a
  post-pass whose output is equivalence-checked.
- Qiskit's optimisation level is nearly irrelevant on an all-to-all native target (table T3
  in section 5): levels 0, 1 and 2 give the same two-qubit count except on the QFT (68 at O0,
  56 at O2 through generic cancellation, never through routing), O3 never improves on O2, and O3
  costs 5 to 30 times the compile time (7.0 s against 0.23 s for the 8-qubit QFT on Forte). The
  native rewrite pass is what matters: it removes 40 to 60 % of the single-qubit gates on every
  circuit and improves log10 ESP by up to 0.37 decades (QAOA on Forte). The IonQ default is
  therefore Qiskit O2 with and without the rewrite (`--ionq-levels` overrides it), which is the
  concrete sense in which the IBM O2+O3 strategy does not carry over to trapped ions.
- CX costs one MS plus four GPi2 on Aria, and one ZZ plus H/S-dagger wrappers on Forte, so the
  Forte circuits carry about 1.5 times the single-qubit gates of the Aria circuits after rewrite.

## 4. Results on the sample circuits

Default strategy (IBM O2+O3, IonQ O2 with/without rewrite), seed 42, equivalence checks on.

| circuit | width | depth | gates (2q) | recommended, log10 ESP | runner-up, log10 ESP | O0-O3 recommended | filtered recommended | time default / O0-O3 / filtered (s) |
|---|---|---|---|---|---|---|---|---|
| bell_2q (QASM 2) | 2 | 2 | 2 (1) | fake_boston, -0.002 | fake_fez, -0.005 | fake_boston, -0.002 | fake_boston, -0.002 | 1.4 / 1.7 / 1.4 |
| ghz_chain_6q | 6 | 6 | 6 (5) | fake_boston, -0.014 | ionq_aria_1, -0.037 | fake_boston, -0.014 | fake_boston, -0.014 | 0.7 / 3.3 / 0.7 |
| qft_8q | 8 | 16 | 40 (32) | fake_boston, -0.118 | ionq_forte_1, -0.202 | fake_boston, -0.118 | fake_boston, -0.102 | 9.0 / 36.7 / 9.2 |
| random_layered_12q_d10 | 12 | 16 | 86 (26) | ionq_forte_1, -0.120 | fake_boston, -0.133 | ionq_forte_1, -0.120 | ionq_forte_1, -0.120 | 1.6 / 7.2 / 1.6 |
| qaoa_ring_16q_p2 | 16 | 35 | 80 (32) | ionq_aria_1, -0.641 | ionq_forte_1, -0.704 | fake_boston, -0.499 | fake_boston, -0.509 | 2.5 / 7.6 / 2.4 |
| random_layered_25q_d3 | 25 | 6 | 50 (16) | fake_boston, -0.080 | ionq_forte_1, -0.122 | fake_boston, -0.080 | fake_boston, -0.080 | 1.6 / 2.9 / 1.5 |

Full rankings per circuit are in `results/direct_esp_selector/*_o23_ranking.csv` and
`run_o23.txt`. Observations:

- All 9 devices were compatible with all 6 circuits. One calibration zero occurred in the
  default run: Strasbourg on the QAOA ring uses a faulty ecr edge at both O2 and O3 (12 uses);
  the row is kept with status `calibration_zero`, ESP 0, log10 ESP -inf, and ranks last.
  No underflow occurred on these circuits (deepest value -10 decades); the underflow path is
  covered by `tests/test_esp.py`, which also checks that two underflowing devices stay ordered.
- Every equivalence check that ran (284 configurations over the three runs, up to 10 active qubits)
  passed (240 were skipped as too wide); above 10 qubits the check is skipped and reported as such.
- Cross-technology ranking: the IonQ devices win two of the six circuits (the 12-qubit random
  layered circuit and the 16-qubit QAOA ring), where the IBM compilations need 3.5 to 4.3 times
  the two-qubit gates because of routing while the IonQ ones keep the logical two-qubit count.
  On shallow or nearest-neighbour circuits Boston wins. These comparisons rest on the averaged,
  undated IonQ figures and on the assumptions above; the selector says so in its note.
- Duration: IonQ circuits take milliseconds, IBM circuits microseconds, but the IonQ idle term
  is negligible because min(T1, T2) is 1 s; the IonQ score is almost entirely EF.

### O2+O3 against O0-O3

Per-QPU loss in decades of log10 ESP (`inf`: both O2 and O3 calibration-zero while another level
is valid), with the best level per IBM QPU in the O0-O3 run:

| circuit | hanoi | brisbane | sherbrooke | strasbourg | torino | fez | boston | best level (hanoi ... boston) |
|---|---|---|---|---|---|---|---|---|
| bell_2q | 0 | 0 | 0 | 0 | 0 | 0 | 0 | O2 O3 O3 O3 O3 O3 O2 |
| ghz_chain_6q | 0 | 0 | 0 | 0 | 0 | 0 | 0 | O1 O2 O3 O2 O2 O3 O2 |
| qft_8q | 0 | 0.130 | 0 | 0 | 0 | 0 | 0 | O3 O1 O2 O2 O2 O2 O2 |
| random_layered_12q_d10 | 0 | 0 | 0.123 | 0.073 | 0 | 0 | 0 | O2 O2 O1 O1 O2 O2 O3 |
| qaoa_ring_16q_p2 | 0 | 3.556 | 0 | inf | 0 | 1.204 | 0.331 | O2 O0 O2 O0 O3 O0 O1 |
| random_layered_25q_d3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | O3 O3 O2 O3 O3 O3 O3 |

Five of six recommendations agree with the four-level baseline at zero loss. The QAOA ring is
the exception: Boston's level 1 compilation (136 two-qubit gates, log10 ESP -0.499) beats its
level 2 and 3 compilations (150 and 139 two-qubit gates, -1.034 and -0.830), so O2+O3 recommends
Aria-1 (-0.641) instead of Boston, a loss of 0.14 decades on the recommendation. O2+O3 cost
17.6 s for the six circuits against 60.4 s for O0-O3 (IonQ at four levels included). This is
the behaviour the level-strategy report predicted: near-lossless on average, with a tail where a
single level choice flips the top device when the best two candidates are close.

### Faulty-entry filtering (`--filter-faulty`)

With the error-1.0 entries removed from the compile target (and qubits left without any usable
single-qubit gate isolated, the research branch's `filtered_target_v2` rule, needed for
Strasbourg qubit 72), Strasbourg becomes scorable on the QAOA ring (-9.19) and the Heron
devices improve by 0.3 to 1.2 decades on it (Boston -0.830 to -0.509, which flips the
recommendation back to Boston), while the Eagle devices sometimes get worse (Brisbane -1.285 to
-2.045 on the 12-qubit circuit) because the layout changes. Filtering is off by default so that
the default results stay comparable with the reference pipeline, which compiled against the raw
targets.

## 5. Runtime

End-to-end selection time per circuit with the default strategy: 0.7 to 2.5 s for five of the
six circuits and 9.0 s for the 8-qubit QFT. Breakdown for the QFT: 1.6 s of compilation over 18
configurations, 0.06 s of ESP calculation (0.1 to 5 ms per configuration) and about 7 s of
equivalence checks (0.2 to 0.7 s each: 10-qubit operators of circuits with 300 to 800 gates).
`--no-equiv` removes that cost. The first compilation of a process costs about 1 s of warm-up
(the bell_2q times). Qiskit O3 on the IonQ targets was the single most expensive step before it
was dropped from the IonQ default (table T3: 1 to 7 s per circuit). Loading the nine profiles
takes 0.1 s; building a Target 2 to 16 ms.

Table T3, IonQ level comparison (O0-O3 run; gates = compiled gate count, log10 ESP in brackets):

| circuit | QPU | O0 plain -> +rewrite | O2 plain -> +rewrite | O3 +rewrite | compile s O2 / O3 |
|---|---|---|---|---|---|
| qft_8q | aria | 616 (-0.389) -> 357 (-0.316) | 556 (-0.345) -> 304 (-0.273) | 304 (-0.273) | 0.12 / 2.94 |
| qft_8q | forte | 1160 (-0.344) -> 500 (-0.229) | 1004 (-0.311) -> 416 (-0.202) | 416 (-0.202) | 0.23 / 6.98 |
| random_layered_12q_d10 | aria | 310 (-0.189) -> 182 (-0.153) | 310 (-0.189) -> 182 (-0.153) | 182 (-0.153) | 0.07 / 1.17 |
| random_layered_12q_d10 | forte | 518 (-0.162) -> 212 (-0.120) | 518 (-0.162) -> 212 (-0.120) | 212 (-0.120) | 0.11 / 2.77 |
| qaoa_ring_16q_p2 | aria | 560 (-0.718) -> 353 (-0.641) | 560 (-0.718) -> 353 (-0.641) | 353 (-0.641) | 0.09 / 0.67 |
| qaoa_ring_16q_p2 | forte | 1072 (-1.078) -> 451 (-0.704) | 1072 (-1.078) -> 451 (-0.704) | 451 (-0.704) | 0.15 / 1.48 |
| random_layered_25q_d3 | aria | 182 (-0.151) -> 136 (-0.136) | 182 (-0.151) -> 136 (-0.136) | 136 (-0.136) | 0.04 / 0.10 |
| random_layered_25q_d3 | forte | 310 (-0.151) -> 181 (-0.122) | 310 (-0.151) -> 181 (-0.122) | 181 (-0.122) | 0.06 / 0.18 |

## 6. Limitations

- Estimates, not executions: nothing was run on hardware or a noisy simulator. The ESP
  investigation on the research branch found ESP's scale biased downward with complexity
  (idle term) while its ranking stayed usable; those caveats apply unchanged here.
- IonQ scores use undated, device-wide averages from product pages and papers, with no
  per-qubit, per-pair, readout-duration or characterization-date information; two of the three
  Forte timing figures come from papers, not from a dated snapshot. Aria-1 is retired. A live
  characterization (API key) would replace the averages block but still not provide per-qubit data.
- IBM snapshots are the offline fake-backend calibrations (2025-02 and 2026-04), not live data.
- The equivalence check covers at most 10 active physical qubits; larger compilations are
  checked only for native-gate output.
- Mid-circuit measurement, reset and delay are rejected for IonQ; reset is rejected everywhere
  (no reset error in any snapshot); delays inside IBM circuits are skipped by the ESP timing as in
  the research implementation.
- Six sample circuits of 2 to 25 qubits; no statistics are claimed from them.
- One compiler seed (42); stochastic layout variation between seeds is not covered.
