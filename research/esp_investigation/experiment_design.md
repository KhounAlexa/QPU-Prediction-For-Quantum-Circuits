# Phase 3 experimental design: ESP reliability across circuit complexity

Version 2, 2026-12-09. Branch `research/esp-investigation`. Builds on `initial_audit.md`
(revision 2). No production code was changed; no pilot or full experiment was run. The
feasibility tests behind this version are listed in section 11 with their results.

**Research question.** Does ESP remain reliable for ranking and selecting quantum devices as
circuit width, depth and gate count increase?

**Scope rules.** No new scoring formula. No model training. The production implementation
(`ef_esp_metrics.py`, `compute_esp_all_levels.py`, `transpile_all_circuits.py`) is reused, not
modified; all new code goes under `research/esp_investigation/scripts/`.

### Changes in version 2 (review of version 1)

| # | Review point | Where addressed |
|---|---|---|
| 1 | Mirror construction: a middle Pauli layer does not give a deterministic output for generic U | 4.1, 4.2: initial X layer, U, barrier, U^-1; noiseless check and per-backend measurement mapping mandatory |
| 2 | Established mirror metrics; success probability alone becomes unresolvable | 4.4, 7.1: success probability, average bit correctness, Hamming-distance polarization |
| 3 | Exact probabilities must include readout error; idle relaxation consistent across methods | 8.4, 8.5: confusion-matrix application verified against sampling; one scheduled circuit for both methods; twirled delay pass |
| 4 | Every instruction of the final mirror must be supported by the filtered target; no faulty gates after inverse translation | 4.3: mandatory assertions, verified in test T4 |
| 5 | Exact vs Pauli-approximated noise: probability differences, ranking agreement, regret; explicit acceptance criterion | 8.6 |
| 6 | Zero observed successes are unresolved, not zero; no undefined log regret | 7.5 |
| 7 | Smaller pilot: n in {4, 8, 12}, d in {10, 30, 100}, 4 backends, 2 instances, 1 seed | 9 |
| 8 | Correct workload estimates; distinguish Kendall tau from pairwise concordance | 8.7, 7.2 |

---

## 1. Log-space ESP

### 1.1 What is retained

The audit found that 1.4% of all rows are float64 underflow (true ESP between 1e-324 and
1e-1552) and that the fast implementation already computes the log-space sums before a single
`exp`. Phase 3 keeps the sums and never forms the product. Per compiled circuit and backend:

| Column | Definition |
|---|---|
| `log10_EF_gates` | sum over gates with error < 1 of log10(1 - error) |
| `log10_EF_meas` | sum over measured qubits of log10(1 - readout_error) |
| `log10_decay` | - sum over active qubits of (idle_q / min(T1_q, T2_q)) * log10(e) |
| `log10_ESP` | sum of the three above |
| `n_faulty_gate_uses`, `n_faulty_meas` | gate instances / measured qubits with error >= 1 (section 2) |
| `duration_s`, `n_gates`, `n_2q`, `depth`, `active_qubits` | as in the existing tables |

`ESP = 10**log10_ESP` is also written for readability. Every comparison, rank and regret is
computed on `log10_ESP`. A row with a faulty-gate use has `log10_ESP = -inf` under the formula;
it is kept with its finite "excluding faulty gates" sums alongside, flagged, and handled by
section 2.

### 1.2 Implementation

`scripts/log_esp.py`: `log_esp_row(gates, tables) -> dict`, the loop of
`compute_esp_all_levels.ef_esp_fast` with the final `exp` removed and the faulty-gate counter
added (`classify_zeros.py` is already this loop). Verification: on the 132 audit combinations
`10**log10_ESP` must match `ef_esp_metrics.estimated_success_probability` to relative 1e-9
wherever the latter is above 1e-300.

Note on T2: ESP uses `min(T1, T2)` as given in the snapshot. Aer's noise builder clips T2 to
2*T1 before building relaxation channels (several Hanoi qubits have T2 > 2*T1). The two
conventions differ only for those qubits and only in the decay term; the pilot logs how many
active qubits are affected per backend.

---

## 2. Calibration errors equal to 1.0

### 2.1 Facts

- Error = 1.0 entries in the four selected snapshots: Hanoi `cx` on edges (5,8) and (19,20);
  Brisbane 1 `ecr` entry; Sherbrooke 9 `ecr` entries; Strasbourg 2 `ecr` entries plus `id`,
  `sx`, `x` on one qubit.
- `backend.properties().faulty_gates()` and `faulty_qubits()` return empty lists for the fake
  backends; these are ordinary entries whose value is 1.0.
- Qiskit's layout and routing use the coupling map; only the VF2 layout scoring at levels 2-3
  looks at error rates. In the existing dataset level 3 still produced 477 calibration zeros.

### 2.2 Policy

Calibration values are never altered. Two compilation routes:

| Route | What is done | Guarantee |
|---|---|---|
| R0 | transpile against `backend.target` | none |
| R1 | transpile against a `Target` rebuilt from `backend.target` with every entry whose error >= 1 removed; all remaining values identical; ESP is then evaluated against the **original** target | the compiler cannot emit a faulty gate |

`filtered_target()` (section 11.3) was verified: the filtered Target drops exactly the faulty
entries, `transpile` and `estimate_duration` work unchanged, and on a 12-qubit test circuit
level 3 produced identical results on both targets while level 0 on the original target used
the faulty edges 17-25 times.

Rules:

1. R1 is the main route. R0 is compiled for the pilot cells only, to count how often level 3
   still hits a faulty gate on these four backends and to measure R1's two-qubit-gate cost.
2. A compiled circuit that still uses a faulty gate (possible only under R0) is reported as a
   calibration zero, excluded from rank statistics, counted separately, never imputed.
3. Faulty single-qubit entries (Strasbourg) remove the qubit from layout candidates because
   no 1q gate remains on it. A faulty `measure` entry (none in these snapshots) would be
   removed the same way.
4. The meaning of error = 1.0 in a snapshot (unusable, or not calibrated) is unknown and is
   carried as a limitation.

---

## 3. Controlled benchmark

### 3.1 Grid (full benchmark)

| Factor | Values |
|---|---|
| width n | 4, 8, 12, 16, 20, 25 |
| target logical depth d | 10, 30, 100, 200 |
| instances per cell | K = 20 |
| backends | Hanoi, Brisbane, Sherbrooke, Strasbourg |
| compilation | section 6 |
| transpiler seeds | 3 |

Track A (generic gates, exact simulation) covers n in {4, 8, 12}: 3 x 4 x 20 = 240 base
circuits, 2,880 compiled circuits with 4 backends x 3 seeds. Track B (Clifford, stabilizer
simulation) covers all six widths: 480 base circuits, 5,760 compiled. (Version 1 wrongly
quoted 5,760 for each track.)

Test T5 (section 11) shows that on Brisbane a 25-qubit Clifford mirror of logical depth 10
is already fully scrambled (zero successes in 10,000 shots, average bit correctness 0.50,
ESP 8e-18). The full grid therefore includes a **downward depth extension d in {1, 3} for
n >= 16**, added if the pilot's resolution map (section 9) confirms that d = 10 is unresolved
at those widths. Without it the wide cells would report only "unresolved".

### 3.2 Circuit construction

Depth is controlled by construction, layer by layer. One layer: a single-qubit gate on each
qubit with probability p1 (default 0.5), followed by two-qubit gates on a random perfect
matching of the qubits, each pair used with probability p2 (default 0.5). Logical depth d
means d such layers; the compiled depth is recorded and is what ESP sees. p1 and p2 are
logged; p1 < 1 keeps the compiled one-qubit count from dominating (T5: a 25-qubit, depth-10
circuit with p1 = 1 compiles to 14,658 gates of which only 762 are two-qubit).

| Track | Gate set | Ground truth | Simulation | Widths |
|---|---|---|---|---|
| A: generic | 1q: random U3; 2q: cx | exact output distribution incl. readout (8.4) | density matrix | 4, 8, 12 |
| B: Clifford | 1q: random 1q Clifford; 2q: cx | sampled counts | stabilizer with Pauli-approximated noise (8.5) | 4, 8, 12, 16, 20, 25 |

Track A also includes the seven structured families from `circuits/` at widths 4, 8, 12
(10 instances each), analysed as a separate stratum. Tracks A and B overlap at widths 4-12 on
identical Clifford circuits for the noise-approximation comparison (8.6).

### 3.3 Logged per compiled circuit

Section 1.1 columns plus track, n, d, instance id, p1, p2, backend, route, transpiler seed,
compiled depth, compiled 2q count, swaps inserted, active physical qubits, initial layout,
target bitstring, wall time.

---

## 4. Scalable validation: mirror circuits

### 4.1 Construction (corrected)

For a compiled unitary U_c on physical qubits with initial layout L (logical k -> physical
L[k]) and a target bitstring s drawn from a logged seed:

    X on L[k] for every k with s_k = 1   (prepares |s> on the logical qubits)
    barrier
    U_c
    barrier
    U_c^-1   (QuantumCircuit.inverse(), then translated to the native basis with
              optimization_level=0, layout_method="trivial", routing_method="none")
    measure L[k] -> classical bit k for every k

The noiseless output is exactly s for any U, because U_c^-1 U_c is the identity on the
physical register including the routing permutation. A random s (instead of all zeros)
prevents amplitude damping toward |0...0> from inflating the success probability. Version 1's
middle Pauli layer is dropped; for a non-Clifford U it does not give a deterministic output.

Verified in test T2 on a 6-qubit random circuit compiled to Hanoi: noiseless simulation gave
the target string in 2,000 of 2,000 shots; the second half has the same two-qubit count as
the first; the mirror without the X layer is the identity on its active qubits (`Operator`
check).

### 4.2 Mandatory checks per compiled mirror

1. Noiseless run returns s with probability 1 (statevector for Track A at n <= 12, stabilizer
   for Track B at any n; exact, not sampled).
2. The measurement mapping uses the backend-specific initial layout; the same logical s is
   used for all four backends of an instance, so the ground truth is comparable across
   backends by logical bit.
3. Two-qubit count of the second half equals that of the first; total gate count is twice the
   first half plus the X layer.
4. No cancellation: a further level-3 pass with the barriers present must not reduce the
   two-qubit count (verified in test T3: 40 -> 40).

### 4.3 Target-support and faulty-gate assertions (new)

After inverse translation, every instruction of the final mirror (X layer, both halves,
measurements) is checked with `filtered_target.instruction_supported(name, qargs)`; any
unsupported instruction aborts the row. Independently, the gate list is scanned against the
set of (name, qargs) with error >= 1 in the **original** target; any hit aborts the row. Test
T4 found 0 unsupported instructions and 0 faulty uses on the 6-qubit mirror after translation.

### 4.4 Mirror benchmarking metrics (new)

Following mirror-circuit benchmarking (Proctor et al., *Nature Physics* 2022; Proctor et al.,
*PRL* 2022), three quantities are computed from the output distribution over logical bits,
with h_k = probability of a result at Hamming distance k from s:

| Metric | Definition | Resolvable when |
|---|---|---|
| success probability SP | h_0 | enough shots land exactly on s (7.5) |
| average bit correctness ABC | 1 - (1/n) * sum_k k * h_k | always, from every shot; floor 0.5 |
| effective polarization POL | (4^n / (4^n - 1)) * sum_k (-1/2)^k h_k - 1 / (4^n - 1) | always; floor 0 (negative values possible from sampling or structured errors) |

POL is the primary resolvable quantity: it uses the whole Hamming distribution, is 0 for a
fully depolarised output and 1 for a perfect one, and under global depolarisation relates to SP
by SP = POL + (1 - POL) * 2^-n, which makes log10 POL directly comparable with log10 ESP
for large n. SP is kept as the quantity ESP literally estimates, ABC as the most robust
per-bit summary. Test T3 on the 6-qubit mirror gave SP 0.49, ABC 0.84, POL 0.41 with ESP 0.34.

### 4.5 Clifford track compilation

Level-3 compilation of a Clifford circuit yields one-qubit runs that are not individually
Clifford (test: 4 of 50 runs at 8 qubits, 28 of 234 at 16) although the whole circuit is.
A **hybrid pass manager** (level-3 layout and routing stages, level-0 init, translation,
optimisation and scheduling stages) keeps every `rz` at an exact multiple of pi/2 with zero
non-Clifford runs at 8, 12 and 16 qubits, at 14-19% more two-qubit gates than full level 3:

    pm3 = generate_preset_pass_manager(optimization_level=3, target=filtered, seed_transpiler=s)
    pm  = generate_preset_pass_manager(optimization_level=0, target=filtered, seed_transpiler=s)
    pm.layout, pm.routing = pm3.layout, pm3.routing

ESP is computed on the native-basis output. For simulation the same circuit is rewritten with
`rz(k pi/2) -> s, z, sdg`, which carry no noise in the Aer model, consistent with `rz`.

The missing optimisation stage is a controlled difference between tracks; the overlap cells
include Track-A runs of the same Clifford circuits compiled both ways.

### 4.6 Alternatives considered

Hellinger fidelity on non-mirrored random circuits: kept only as a secondary metric in Track A
for continuity with Phase 2. Non-mirrored Clifford circuits: ideal output is a uniform
distribution over an affine subspace, no scalar success. Quantum-volume circuits: square only.
Randomized compiling: changes the circuit ESP sees; deferred.

---

## 5. Backend selection and its limitations

Hanoi (27q Falcon r5.11, snapshot 2025-02), Brisbane (127q Eagle r3, 2025-02), Sherbrooke
(127q Eagle r3, 2025-02), Strasbourg (127q Eagle r3, 2026-04). Within this group the
per-combination wins in the audit were 24,152 / 12,276 / 25,365 / 22,659, so device selection
is a real decision, unlike any set containing Boston.

Limitations to be restated with the results:

1. Hanoi has 27 qubits; the 20- and 25-qubit cells fill 74-93% of it. Widths 4-16 are reported
   for all four devices; 20 and 25 both with and without Hanoi.
2. Hanoi's two-qubit gate is `cx` (about 300-500 ns), the Eagle devices use `ecr` (500-660 ns).
   ESP sees only the calibrated error and duration of each.
3. Snapshot dates differ (2025-02 versus 2026-04). No offline source of multiple snapshots per
   device exists; calibration drift is out of reach (section 10).
4. Faulty entries differ in extent: Sherbrooke loses 9 of 144 `ecr` entries under R1,
   Strasbourg loses a qubit.
5. Four devices give coarse per-circuit rank statistics; conclusions rest on aggregation.
6. All four noise models come from the same `NoiseModel.from_backend` code on the same kind of
   calibration file.
7. Hanoi is retired hardware; its snapshot cannot be compared with a live device.

Boston, Fez and Torino are a planned extension with the same pipeline.

---

## 6. Compilation settings

- Qiskit 2.6.2. Track A: preset level 3. Track B: the hybrid pass manager of 4.5. Route R1.
- `seed_transpiler` in {1, 2, 3} per instance in the full grid (1 in the pilot). The spread of
  `log10_ESP` across seeds for a fixed instance and backend is the compiler-induced
  uncertainty (7.4).
- Scheduling: `scheduling_method="asap"` with delays, via
  `simulate_ef_esp_vs_noise.schedule_in_place`, which asserts that scheduling changes neither
  the active qubit set nor the two-qubit count. **One scheduled circuit per row feeds both
  simulation methods and the ESP duration check** (8.5).
- Measurements on the logical qubits only, through the initial layout (4.1).

---

## 7. Evaluation metrics

All per cell (n, d, track), over instances and seeds, as a function of n and d. The estimate is
`log10_ESP`; the ground truth is `log10_SP` where resolved, `log10_POL` everywhere POL > 0, with
ABC reported alongside.

### 7.1 Within-circuit rank agreement across devices

For each (instance, seed) the four devices are ranked by ESP and by the ground truth.
Reported: Spearman rho over the four devices (its distribution per cell; it takes only a few
values), and the two pairwise statistics of 7.2.

### 7.2 Kendall tau versus pairwise concordance (clarified)

Over the six device pairs of an (instance, seed): C = pairs ordered the same by ESP and by
ground truth, D = pairs ordered oppositely, U = pairs whose ground-truth order is unresolved
(7.5).

- **Pairwise concordance** = C / (C + D): the fraction of *resolved* pairs that ESP orders
  correctly. Primary statistic, pooled over the cell as sum C / sum (C + D).
- **Kendall tau** (tau-a over all six pairs) = (C - D) / 6, which counts unresolved pairs as
  neither concordant nor discordant and therefore shrinks toward 0 as resolution is lost.
  Reported for comparability with the literature; it equals 2 * concordance - 1 only when
  U = 0.
- U / 6 per (instance, seed) and its cell average is the **unresolved fraction**, a primary
  output: it marks where this instrument cannot validate ESP at all.

### 7.3 Best-device selection accuracy

Chosen = argmax ESP; true best = argmax ground truth among resolved devices. A cell's
accuracy is computed over (instance, seed) with at least two resolved devices. A tolerant
variant counts a choice as correct if its ground truth is within the uncertainty interval of
the best (7.5).

### 7.4 Selection regret

- Absolute regret: SP(best) - SP(chosen), in probability.
- Log regret: log10 SP(best) - log10 SP(chosen), computed **only when both are resolved**.
- Relative regret: 1 - SP(chosen) / SP(best), same condition.
- Censored regret: when SP(best) is resolved and SP(chosen) is not, the row contributes a
  lower bound log10 SP(best) - log10(upper bound of SP(chosen)) and is reported in a separate
  "at least" column, never pooled with exact values.

Mean, median and 90th percentile per cell, with the fraction of censored rows.

### 7.5 Resolution and uncertainty (corrected)

Ground-truth uncertainty:

- Track A gives exact probabilities, so SP is resolved whenever it exceeds the simulator's
  numerical floor (about 1e-15); no shot noise.
- Track B is sampled with S shots. A success count c is **resolved** when c >= 10 (Wilson 95%
  interval narrower than a factor of about 2); for 0 < c < 10 the Wilson interval is carried
  as a bound; for c = 0 the row is **unresolved** with SP in [0, 3/S] (rule of three) and is
  never treated as SP = 0 and never enters a logarithm.
- POL and ABC are averages over all shots and get a bootstrap interval from the shots (1,000
  resamples of the Hamming-distance histogram).

Two further sources, estimated separately and never pooled:

| Source | Estimate |
|---|---|
| compiler stochasticity | spread of `log10_ESP` and of the ground truth across the 3 transpiler seeds |
| instance sampling | bootstrap over the K instances (1,000 resamples) for every cell statistic |

A ground-truth difference between two devices is resolvable when their intervals do not
overlap; an ESP difference is resolvable when it exceeds the compiler-seed spread of both.
Rank metrics are reported on all pairs and on resolvable pairs only.

### 7.6 Scale agreement (secondary)

Per cell, a fit of `log10_ESP` against `log10_SP` (resolved rows) and against `log10_POL`
(POL > 0), with slope and intercept. Reported, not corrected.

---

## 8. Simulation feasibility

### 8.1 Noise channels

`NoiseModel.from_backend` gives per gate instance: depolarising error with the calibrated gate
error, thermal relaxation (Kraus) with the calibrated T1/T2 (T2 clipped to 2*T1) and gate
duration, relaxation on `delay` instructions through Aer's `RelaxationNoisePass`, and readout
error per qubit. Not modelled: crosstalk, coherent errors, leakage, state-dependent readout.
`rz`, `s`, `z`, `sdg` carry no noise.

### 8.2 Methods and limits (36 GB RAM, 14 cores)

| Method | Accepts | Limit |
|---|---|---|
| density matrix | full model | 14 active qubits (4.3 GB), 15 at most; Phase 2: 20-50 s at 12 logical / 14 active qubits |
| statevector with noise sampling | full model | time = shots x gates; Phase 2: 31 min for one 20-active-qubit circuit at 10,000 shots |
| stabilizer | Pauli, reset, readout; **rejects Kraus** (test T1) | any width; about 3 us per gate per shot (T5) |
| MPS, extended stabilizer | - | not usable for these circuits |

The binding constraint is the active physical qubit count after routing: 12 logical qubits
routed to 15-20 physical qubits in the dataset. Track A density-matrix runs are therefore
limited to n = 4, 8 and to the n = 12 instances that route within 15 active qubits; the rest
of n = 12 uses statevector sampling under a time cap decided in the pilot.

### 8.3 Exact probabilities with readout error (new)

Track A obtains the pre-measurement probability vector of the logical qubits with
`save_probabilities_dict(qubits=[L[0..n-1]])` on the scheduled circuit, then applies the
per-qubit readout confusion matrices from the noise model (`M[i, j] = P(read j | true i)`)
exactly, one tensor contraction per qubit. Two pitfalls found in test T3 and handled:

1. `QuantumCircuit.remove_final_measurements` corrupts a scheduled circuit (it removed only
   some measurements and some gates in the test). The measure operations are dropped by
   rebuilding the circuit without them, nothing else.
2. ASAP scheduling pads every qubit with delays up to the circuit end. Dropping the measure
   operations leaves those padding delays after the point where the qubit would have been
   measured, adding relaxation the sampled run does not have. With the padding left in, the
   exact SP was 0.4895 against 0.5055 sampled (200,000 shots, sd 0.0011). The pipeline removes,
   for each measured qubit, every delay that follows its measurement; acceptance test: the
   exact distribution must agree with a 200,000-shot sampled run on every outcome within 4
   standard deviations.

### 8.4 Idle relaxation consistency across methods (new)

One scheduled circuit per row. Track A applies Aer's `RelaxationNoisePass` (Kraus). Track B
applies a `TwirledRelaxationPass` (subclass of the Aer pass; section 11.3) that clips T2 to
2*T1 exactly as Aer's builder does and inserts the Pauli twirl of the same relaxation channel
on every delay, using the same T1, T2, dt and durations. The analytic twirl probabilities
(p_x = p_y = (1 - e^(-t/T1))/4, p_z = (1 - e^(-t/T2))/2 - (1 - e^(-t/T1))/4) matched Aer's
solver-based `approximate_quantum_error` to 1e-8 in test T1b; the analytic form is used in
the pipeline because the solver costs about 1.3e-4 s per delay (23 s for a 9,500-delay
circuit). Consistency check: the density-matrix method run with the Pauli-approximated gate
model plus twirled delays must agree with the stabilizer method on the same circuit within
shot noise (T1b: 0.0126 vs 0.0122 at 50,000 shots).

### 8.5 Noise model for the stabilizer track

Gate errors: `qiskit_aer.utils.approximate_noise_model(model, operator_string="pauli")`
(needs `cvxpy`, now installed in `.venv`; build time 1.5 s for Hanoi, 6 s for Brisbane), with
Aer's Kraus delay pass removed and the twirled pass of 8.4 added. Readout error unchanged.

### 8.6 Approximation acceptance criterion (new)

On the overlap cells (n = 4, 8, 12; Clifford circuits; identical scheduled circuits) the
exact Kraus model (density matrix) is compared with the Pauli-approximated model
(stabilizer) on every (instance, device):

| Quantity | Statistic | Threshold to accept |
|---|---|---|
| probability bias | median and 90th pct of log10 SP_approx - log10 SP_exact over resolved rows; same for POL | reported; no threshold on its own |
| device-ranking agreement | pairwise concordance between the exact ranking and the approximated ranking over resolved pairs | >= 0.95 pooled, and >= 0.90 in every overlap cell |
| approximation-induced regret | log10 SP_exact(best by exact) - log10 SP_exact(best by approximated) | median <= 0.05 decades, 90th pct <= 0.2 decades |

Decision: if both rank thresholds pass, Track B results at n >= 16 are used for ranking and
selection claims and reported as "rank-valid; scale bias b decades" with b the median bias.
If either fails, Track B is reported with the approximation flagged as the instrument's known
bias and is not used for selection claims; the extension to n >= 16 then needs a different
instrument. Test T1b gives the first data point: SP 0.0179 exact versus 0.0122 approximated
(bias -0.17 decades) on one 8-qubit Hanoi mirror, so a probability bias of this size must be
expected and the ranking criteria are what decide.

### 8.7 Workload (corrected)

Stabilizer cost measured in T5: 10,000 shots take 45 s at 14,658 gates and 551 s at 174,256
gates, about 3.1e-6 s per gate per shot; the twirled-delay pass with the solver costs
1.3e-4 s per delay (analytic form: negligible). Compiled gate count scales as roughly
65 x n x d for p1 = 1 (T5); with p1 = 0.5 about 40 x n x d.

| Item | Count | Unit | Total |
|---|---|---|---|
| compilations, both tracks, R1, 3 seeds | 8,640 | 0.1-5 s | about 5 h |
| Track A density matrix, n = 4 and 8 | 1,920 | 0.1-3 s | about 1 h |
| Track A density matrix, n = 12 within 15 active qubits | up to 960 | 20-60 s | up to 16 h |
| Track A statevector fallback, n = 12 beyond 15 active qubits | remainder of 960 | capped at 10 min | up to 1 week uncapped; decided in the pilot |
| Track B stabilizer, 10,000 shots, 3 simulator seeds | 5,760 x 3 | 1-700 s (sum of 40 x n x d over the grid, x 240 compiled per cell) | about 15 h |
| overlap cells, exact Kraus on Clifford circuits | 2,880 | as Track A | about 8 h |
| family stratum | 2,520 | as Track A | about 5 h |

Track B at 100,000 shots would cost about 150 h and is not planned; the resolution floor is
set by 10,000 shots (SP about 1e-3) and POL/ABC carry the unresolved cells.

---

## 9. Pilot experiment (reduced)

| Factor | Pilot value |
|---|---|
| widths | 4, 8, 12 |
| depths | 10, 30, 100 |
| backends | Hanoi, Brisbane, Sherbrooke, Strasbourg |
| instances per cell | 2 |
| transpiler seed | 1 |
| tracks | A and B on every cell (Track B circuits are also run exactly, for 8.6) |

Size: 9 cells x 2 instances = 18 base circuits per track; 72 compiled circuits per track under
R1, plus 72 under R0 for Track A; 72 density-matrix or statevector runs (Track A), 72
stabilizer runs and 72 exact runs of the Clifford circuits (Track B and overlap). Estimated
compute: under 2 hours, dominated by the n = 12 exact runs.

Decisions the pilot must produce, each with the number that supports it:

| Item | Decision |
|---|---|
| P1 log-space cross-check | `10**log10_ESP` matches the reference on all 132 audit combinations and all pilot rows |
| P2 R0 vs R1 | faulty-gate hits under R0 at level 3 per backend; 2q-gate cost of R1 |
| P3 mirror integrity | checks of 4.2 and 4.3 pass on all 144 compiled mirrors; exact-vs-sampled agreement of 8.3 on all Track A rows |
| P4 hybrid pass manager | zero non-Clifford runs on all four backends; 2q overhead versus level 3 |
| P5 noise approximation | the 8.6 table on the 9 overlap cells and the accept/flag decision |
| P6 n = 12 feasibility | active-qubit counts after routing; density-matrix time; whether a statevector fallback is needed and its cap |
| P7 resolution map | per cell and device: SP resolved / bounded / unresolved at 10,000 shots; POL > 0 or not; this also decides the d in {1, 3} extension of 3.1 |
| P8 metric pipeline | concordance, tau, accuracy, regret (incl. censoring) and bootstrap produce the 7.x tables on the pilot rows |

Output: `results/pilot_*.csv` and `results/pilot_report.md`. The full benchmark starts only
after the pilot report is reviewed.

---

## 10. Simulated noise versus real hardware

This phase validates ESP against a noise model built from the same calibration file ESP reads.
A positive result means the product-and-decay formula summarises a depolarising, relaxation
and readout model with these parameters, at these widths and depths, and the ranking it
induces survives the compiler's choices. A negative result at large n or d means the formula
fails on its own assumptions, which is the stronger finding.

| Effect | Simulated | In ESP | Needs hardware |
|---|---|---|---|
| depolarising gate error, readout error, T1/T2 relaxation incl. idle | yes | yes | no |
| coherent errors and their echo in mirror circuits | no | no | yes |
| crosstalk, simultaneous-gate errors | no | no | yes |
| leakage | no | no | yes |
| calibration drift between snapshot and run | no | no | yes |
| state-dependent readout, measurement back-action | no | no | yes |

Hardware validation would need live IBM access, ESP computed from the live calibration rather
than the snapshot, the same mirror circuits with enough shots to resolve SP near 1e-3, and
repetition across days. Out of scope here; all artefacts (circuits, compiled circuits, target
strings, seeds) are kept so the benchmark can be submitted later unchanged. Results from the
two instruments will be labelled "simulated-noise validation" and "hardware validation" and
never merged.

---

## 11. Reuse map and feasibility tests

### 11.1 Existing code reused unchanged

| Need | Component |
|---|---|
| backends, calibration tables | `calibration_data.get_backend`, `compute_esp_all_levels.calibration_tables` |
| compiled-circuit parsing, critical path, EF/ESP sums | `compute_esp_all_levels.read_gates`, `ef_esp_fast` |
| reference ESP | `ef_esp_metrics.estimated_success_probability`, `_ensure_measurements` |
| scheduling with invariance assertion | `simulate_ef_esp_vs_noise.schedule_in_place` |
| noise model, ideal/noisy runs, resumable loop | `simulate_ef_esp_vs_noise.noisy_simulator`, `run` |
| rank/selection statistics | `evaluate_ef_esp_results` (extended with concordance, tau, regret, censoring) |
| audit statistics, zero classification | `scripts/audit_stats.py`, `scripts/classify_zeros.py` |
| structured families | `circuits/`, `extract_circuit_features.family` |

New research-side scripts for the pilot: `log_esp.py`, `filtered_target.py`,
`hybrid_passmanager.py`, `mirror.py` (construction, checks of 4.2-4.3, exact-probability
extraction of 8.3), `twirled_noise.py` (8.4-8.5), `benchmark_circuits.py`, `metrics.py`,
`run_pilot.py`.

### 11.2 Feasibility tests run for this version (small circuits, seconds to minutes each)

| Test | Result |
|---|---|
| T1 Pauli approximation and delays | `approximate_noise_model(pauli)` builds in 1.5 s (Hanoi) but keeps Aer's Kraus delay pass, so the stabilizer method still fails on scheduled circuits and passes on unscheduled ones. |
| T1b twirled delay pass | Subclass of `RelaxationNoisePass` with T2 clipped and Pauli twirl: stabilizer accepts scheduled circuits (6.5 s, 50,000 shots, 8-qubit mirror with 151 delays). Density matrix on the same approximated model agrees (0.0126 vs 0.0122). Exact Kraus model on the same circuit: 0.0179. Analytic twirl equals the solver to 1e-8. |
| T2 deterministic mirror | X layer + U_c + barrier + U_c^-1 on Hanoi: noiseless output = target in 2,000/2,000 shots; second half 2q count equals first (20 = 20). |
| T3 exact probabilities with readout | `remove_final_measurements` corrupted the scheduled circuit; rebuilding without measure ops and applying confusion matrices gave SP 0.4895 vs 0.5055 sampled, the gap traced to padding delays after the measurement point (8.3). Metrics on that row: ABC 0.84, POL 0.41, ESP 0.34. Scheduled vs unscheduled sampled SP: 0.506 vs 0.669 (idle relaxation matters). |
| T4 target support | 0 of 400 instructions of the final mirror unsupported by the filtered target; 0 faulty-gate uses. |
| T5 25-qubit stabilizer timing (Brisbane, p1 = 1) | d = 10: 14,658 gates, 762 2q, 1,007 delays; 10,000 shots in 45 s; 0 successes; ABC 0.50; ESP 8e-18. d = 100: 174,256 gates; 551 s; 0 successes; ESP 1e-209. Solver twirl pass 2.6 s and 23.6 s. |
| earlier probes (version 1) | filtered Target behaviour; non-Clifford 1q runs after level 3 and the hybrid pass manager; mirror cancellation without a barrier. |

### 11.3 Code used in the tests

    def filtered_target(T):
        new = Target(description=f"{T.description}-filtered", num_qubits=T.num_qubits, dt=T.dt,
                     granularity=T.granularity, min_length=T.min_length,
                     pulse_alignment=T.pulse_alignment, acquire_alignment=T.acquire_alignment,
                     qubit_properties=T.qubit_properties,
                     concurrent_measurements=T.concurrent_measurements)
        for name in T.operation_names:
            op, entries = T.operation_from_name(name), T[name]
            if None in entries:                      # global instruction, no per-qubit properties
                new.add_instruction(op, name=name); continue
            keep = {q: p for q, p in entries.items()
                    if not (p is not None and p.error is not None and p.error >= 1)}
            new.add_instruction(op, keep, name=name)
        return new

    class TwirledRelaxationPass(RelaxationNoisePass):
        """Aer's delay-relaxation pass with T2 clipped to 2*T1 (as Aer's builder does) and the
        Pauli twirl of the relaxation channel, so the stabilizer method accepts it."""
        def __init__(self, t1s, t2s, dt, **kw):
            super().__init__(t1s=t1s, t2s=[min(t2, 2*t1) for t1, t2 in zip(t1s, t2s)], dt=dt, **kw)
        def _thermal_relaxation_error(self, op, qubits):
            err = super()._thermal_relaxation_error(op, qubits)
            return None if err is None else approximate_quantum_error(err, operator_string="pauli")
        # pipeline version: replace approximate_quantum_error by the analytic Pauli probabilities

---

## 12. Outputs of the phase

`results/benchmark_circuits/` (circuits, target strings, seeds), `results/compiled_index.csv`
(3.3), `results/log_esp.csv` (1.1), `results/ground_truth.csv` (SP with count and interval, ABC,
POL with bootstrap interval, method, noise-model variant, simulator seed, shots, wall time),
`results/approximation_check.csv` (8.6), `results/metrics_by_cell.csv` and
`phase3_report.md` (7.x statistics with intervals, the resolution map, the approximation
decision, the limitations of 5, 8 and 10 with measured numbers).

## 13. Open decisions deferred to the pilot report

1. Approximation accept/flag (8.6) and hence whether widths 16-25 carry selection claims.
2. n = 12 statevector fallback and its cap (P6).
3. Whether R0 is dropped after the pilot (P2).
4. Whether the depth extension d in {1, 3} for n >= 16 is added (P7), and whether p1 = 0.5 is
   kept.
