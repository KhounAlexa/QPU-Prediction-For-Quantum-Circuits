# Phase 3 experimental design: ESP reliability across circuit complexity

Version 1, 2026-12-09. Branch `research/esp-investigation`. Builds on `initial_audit.md`
(revision 2) and on four feasibility probes run while writing this document (section 11).
No production code was changed; no full experiment was run.

**Research question.** Does ESP remain reliable for ranking and selecting quantum devices as
circuit width, depth and gate count increase?

**Scope rules carried over from the brief.** No new scoring formula is proposed. No models are
trained. The production implementation (`ef_esp_metrics.py`, `compute_esp_all_levels.py`,
`transpile_all_circuits.py`) is reused, not modified; every new piece of code lives under
`research/esp_investigation/scripts/`.

---

## 1. Log-space ESP

### 1.1 What changes

The audit found that 1.4% of all rows are float64 underflow (true ESP between 1e-324 and
1e-1552) and that the fast implementation already computes the log-space sums before taking a
single `exp`. Phase 3 retains the log-space quantities and never forms the product.

Per compiled circuit and backend, record:

| Column | Definition |
|---|---|
| `log10_EF_gates` | sum over gates with error < 1 of log10(1 - error) |
| `log10_EF_meas` | sum over active qubits of log10(1 - readout_error) |
| `log10_decay` | - sum over active qubits of (idle_q / min(T1_q, T2_q)) * log10(e) |
| `log10_ESP` | sum of the three above |
| `n_faulty_gate_uses` | number of gate instances with error >= 1 in the circuit (section 2) |
| `n_faulty_meas` | number of active qubits whose readout error >= 1 |
| `duration_s`, `n_gates`, `n_2q`, `depth`, `active_qubits` | as today |

`ESP` in linear form is still emitted as `10**log10_ESP` for readability, but every comparison,
rank and regret in this phase is computed on `log10_ESP`. A row with `n_faulty_gate_uses > 0`
has `log10_ESP = -inf` under the formula; it is kept in the table with the finite "excluding
faulty gates" sums alongside, flagged, and handled by the rules in section 2.

### 1.2 Implementation (research-side, reuses production code)

`research/esp_investigation/scripts/log_esp.py`: a thin function
`log_esp_row(gates, tables) -> dict` built from the same `read_gates`, `calibration_tables`
and ASAP critical-path loop as `compute_esp_all_levels.ef_esp_fast`, with the final `exp`
removed and the faulty-gate counter added. `classify_zeros.py` (already committed) is the
prototype of exactly this loop. Verification: on the 132 combinations used in the audit the
value `10**log10_ESP` must equal `ef_esp_metrics.estimated_success_probability` to relative
1e-9 wherever the latter is above 1e-300.

### 1.3 Ties

With log-space values, exact ties between devices occur only when two devices give
`-inf` (both use a faulty gate). Those are resolved by the faulty-gate policy below, not by
tie-breaking.

---

## 2. Calibration errors equal to 1.0

### 2.1 Findings that drive the policy

- Error = 1.0 appears in all seven snapshots: Hanoi `cx` on (5,8) and (19,20); Brisbane 1 `ecr`
  entry; Sherbrooke 9 `ecr` entries; Strasbourg 2 `ecr` entries plus `id`, `sx`, `x` on one
  qubit; Torino 22 `cz`; Fez 14 `cz`; Boston 2 `cz` plus one faulty qubit. (The audit's
  revision 2 described Hanoi's two entries as one edge in both directions; probe 1 shows they
  are two distinct edges, (5,8) and (19,20). The audit is corrected in this commit.)
- `backend.properties().faulty_gates()` and `faulty_qubits()` return empty lists for the fake
  backends, so Qiskit's own faulty-component filter does not catch these entries. They are
  ordinary entries whose error value is 1.0.
- Qiskit's layout and routing use the coupling map, not error rates, except for the VF2
  layout scoring at levels 2-3. In the dataset, level 3 still produced 477 calibration zeros
  across seven backends, so VF2 scoring reduces but does not prevent faulty-edge use.

### 2.2 Policy for Phase 3

The calibration values are never altered. Two compilation routes are compared:

| Route | What is done | Guarantee |
|---|---|---|
| R0 (as today) | transpile against `backend.target` | none; faulty gates may be used |
| R1 (filtered target) | transpile against a `Target` rebuilt from `backend.target` with the entries whose error >= 1 removed; all remaining values identical | faulty gates cannot be used, because the transpiler does not know them |

R1 was verified in probe 1: a 27-qubit filtered Target drops the two `cx` entries, `transpile`
and `estimate_duration` run unchanged against it, and the compiled circuit's ESP is then
evaluated against the **original** target (so the scoring side sees the same calibration as
before; only the compiler's view changed). The construction is about 15 lines
(`filtered_target(target)` in section 11) and will be committed as
`research/esp_investigation/scripts/filtered_target.py`.

Rules:

1. Every circuit is compiled with R1 for the main analysis. R0 is compiled as well for the
   pilot cells only, to measure how often R0 hits a faulty gate at level 3 on these four
   backends and how much R1 costs in extra two-qubit gates (probe 1 found no cost on the test
   circuit, since level 3 avoided the edges anyway).
2. A row whose compiled circuit still uses a faulty gate (possible only under R0) is reported
   as "calibration zero", excluded from rank statistics, and counted separately. It is never
   given an imputed finite ESP.
3. Faulty single-qubit gates (Strasbourg, Boston) are handled the same way: the qubit's `sx`,
   `x`, `id` entries are removed from the filtered Target, which removes the qubit from
   layout candidates because no 1q gate is available on it. Readout errors are never 1.0 in
   these snapshots; if one appears, the qubit is removed from the measurement set by the same
   mechanism (remove its `measure` entry).
4. What error = 1.0 means in a snapshot (measured as unusable, or not calibrated) is unknown
   and is recorded as an open limitation. Phase 3 does not try to recover information from
   those entries.

---

## 3. Controlled benchmark

### 3.1 Grid

| Factor | Values |
|---|---|
| width n (logical qubits) | 4, 8, 12, 16, 20, 25 |
| target logical depth d | 10, 30, 100, 200 |
| instances per cell | K = 20 (pilot: 2) |
| backends | Hanoi, Brisbane, Sherbrooke, Strasbourg (section 5) |
| optimization level | 3 (section 6) |
| transpiler seeds | 3 per instance (section 6) |

Six widths x four depths x 20 instances = 480 base circuits per track, 1,920 compiled circuits
per transpiler seed, 5,760 with three seeds.

### 3.2 Circuit construction

Depth is controlled at the logical level by building circuits layer by layer, not by sampling
`random_circuit` and reading `depth()` back. One layer = a single-qubit gate on every qubit
followed by two-qubit gates on a random perfect matching of a random subset of the qubits
(two-qubit density parameter p2 fixed at 0.5 so that every layer contains about n/4 two-qubit
gates; p2 is logged and is a secondary factor if time permits). Logical depth is therefore
2d layers of gates; compiled depth is recorded separately and is the quantity ESP actually
sees.

Two tracks share the grid and differ only in the gate set:

| Track | Gate set | Ground truth | Simulation | Widths |
|---|---|---|---|---|
| A: generic | 1q: random U3; 2q: cx | exact output probabilities, success probability of the mirror | density matrix (exact, no shot noise) | 4, 8, 12 only (section 8) |
| B: Clifford | 1q: random 1q Clifford; 2q: cx (or cz) | known target bitstring of the Clifford mirror | stabilizer with Pauli-approximated noise, sampled | 4, 8, 12, 16, 20, 25 |

Track A also includes the existing-family circuits (ghz_chain, qft_like, qpe_like, wstate_like,
dj_like, layered_entangler, cnot_chain_rot) at widths 4, 8, 12 from `circuits/`, since the
audit validated no structured family at all. Their depth is whatever the family gives; they
are analysed as a separate stratum.

Both tracks are mirrored (section 4). Track A and B overlap at widths 4, 8 and 12, where the
two simulation methods are cross-checked on identical Clifford circuits (density matrix with
the exact noise model versus stabilizer with the approximated one).

### 3.3 Logged per compiled circuit

Everything in section 1.1 plus: track, n, d, instance id, p2, backend, route (R0/R1),
transpiler seed, compiled depth, compiled 2q count, number of active physical qubits, number
of swaps inserted (2q count minus logical 2q count), physical layout, wall time.

---

## 4. Scalable validation: mirror circuits

### 4.1 Why mirror circuits

The audit's main objection to Hellinger fidelity was that it compresses the regime where ESP
collapses into 0.2-0.8 and has no scalar success notion. A mirror circuit C = U . P . U^-1
(with P a layer of Paulis chosen so that the ideal output is a known bitstring s) turns the
ground truth into one number, the **success probability** SP = Pr(measured string = s), which
is exactly the quantity ESP claims to estimate. SP has no distribution-shape floor: a fully
scrambled output gives SP = 2^-n, which is 6e-2 at n = 4 and 3e-8 at n = 25. ESP and SP are
then compared on the same scale, including in log space.

### 4.2 Making sure the transpiler does not cancel the mirror

Probe 3 confirmed the failure mode and the fix:

| Construction | 2q gates after transpile (6q test) |
|---|---|
| U . U^-1 built logically, then level 3 | 0 (everything cancelled) |
| U . barrier . U^-1 logically, then level 3 | 40 (kept) |
| compile U at level 3 to U_c, then U_c . barrier . U_c^-1, translated only | 40 (kept), verified equal to identity on the active qubits |

The design uses the **physical mirror**: compile U alone at level 3 with route R1, obtain
U_c on physical qubits, then form U_c . barrier . P . barrier . U_c^-1, where U_c^-1 is
obtained by `QuantumCircuit.inverse()` and translated to the native basis with a level-0,
layout-preserving pass (`layout_method="trivial"`, `routing_method="none"`). This keeps the
layout, the routing and the two-qubit count of the first half, doubles the gate count
exactly, and guarantees that ESP is computed on the circuit that is simulated. The barrier is
removed before scoring and simulation only if scheduling needs it; ESP already skips barriers.

Checks applied to every mirror: the second half has the same 2q count as the first; the
whole circuit (without P) is the identity on its active qubits (checked exactly up to 10
active qubits with `Operator`, and as a Clifford for Track B at any size); the Pauli layer P
is drawn from a fixed seed and logged.

### 4.3 Clifford track details

Probe 2 found that level-3 compilation of a Clifford circuit yields one-qubit runs that are
not individually Clifford (4 of 50 runs at 8 qubits, 28 of 234 at 16 qubits) although the
whole circuit is: the one-qubit resynthesis and commutation passes redistribute phases in
units of pi/4. Qiskit's `Clifford` class and Aer's stabilizer method both reject the result.

Fix verified in probe 2: a **hybrid pass manager** that takes the layout and routing stages
from the level-3 preset and the init, translation, optimization and scheduling stages from
the level-0 preset:

    pm3 = generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=s)
    pm  = generate_preset_pass_manager(optimization_level=0, backend=backend, seed_transpiler=s)
    pm.layout, pm.routing = pm3.layout, pm3.routing

Result on 8/12/16-qubit random Cliffords: every `rz` angle is an exact multiple of pi/2, zero
non-Clifford runs, faulty edges avoided, at the cost of 15-19% more two-qubit gates than full
level 3 (no `cx` cancellation stage). The compiled circuit stays in the native basis
(rz, sx, x, cx or ecr), so ESP is computed on it unchanged; for simulation the same circuit is
rewritten with `rz(k pi/2) -> s, z, sdg` (zero-error, zero-duration gates in both forms).

Consequence for the comparison between tracks: Track B uses level-3 placement and routing but
not level-3 gate optimisation. This is recorded as a controlled difference, and the Track A /
Track B overlap at widths 4-12 includes a Track-A run of the same Clifford circuits compiled
with the hybrid pass manager so the effect of the missing optimisation stage is measured
directly.

### 4.4 Other benchmark families considered

- **Random non-mirrored circuits with Hellinger fidelity** (the Phase 2 instrument): kept only
  as a secondary metric in Track A for continuity with `ef_esp_simulation_results.csv`.
- **Clifford circuits without mirroring**: the ideal output is a stabilizer state, which is
  generally a uniform distribution over an affine subspace; SP is then undefined and one is
  back to distribution distances. Not used.
- **Quantum volume style circuits**: heavy-output probability is another scalar, but it is
  defined only for square circuits and does not give the depth sweep. Not used.
- **Pauli twirling / randomized compiling** of the benchmark circuits: would make the Aer
  noise model closer to Pauli noise, but it changes the circuit ESP sees. Deferred.

---

## 5. Backend selection and its limitations

Initial set: **Hanoi (27q Falcon r5.11, snapshot 2025-02), Brisbane (127q Eagle r3, 2025-02),
Sherbrooke (127q Eagle r3, 2025-02), Strasbourg (127q Eagle r3, 2026-04)**. Chosen because
the audit showed that within this group the wins are spread (25,365 / 12,276 / 24,152 /
22,659 per-combination wins for Sherbrooke / Brisbane / Hanoi / Strasbourg), so device
selection is a real decision, unlike any set containing Boston.

Limitations to document with the results:

1. **Hanoi is 27 qubits.** The 25-qubit cells use 93% of the device; routing pressure and
   layout freedom are not comparable to the 127-qubit devices. Hanoi results at n = 20 and 25
   measure "a nearly full device", which is a legitimate but different condition. The
   analysis reports widths 4-16 for all four devices and 20-25 both with and without Hanoi.
2. **Two-qubit gate differs.** Hanoi uses `cx` (about 300-500 ns), the Eagle devices use `ecr`
   (about 500-660 ns). ESP treats both as "the two-qubit gate with its calibrated error and
   duration"; any systematic difference between cx and ecr noise structure is invisible to
   ESP and is one of the things the simulation will or will not reveal.
3. **Snapshot dates differ** (2025-02 versus 2026-04 for Strasbourg). Within-generation
   comparisons mix device and calibration day. No offline source of multiple snapshots per
   device exists in `qiskit-ibm-runtime`, so calibration drift cannot be studied here
   (section 10).
4. **Faulty entries** are present on all four (section 2). Route R1 removes them from the
   compiler's view, but the fraction of each device excluded differs (Sherbrooke loses 9 of
   144 `ecr` entries, Strasbourg loses a whole qubit).
5. **Four devices give coarse rank statistics.** Spearman over four items takes only a few
   values (section 7). Conclusions rest on aggregation over instances, not on per-circuit
   correlations.
6. **Same vendor, same noise-model generator.** All four noise models are produced by the same
   `NoiseModel.from_backend` code from the same kind of calibration file; agreement between ESP
   and simulation on these devices says nothing about devices with other error structures.
7. **Hanoi is retired hardware**; its snapshot cannot be compared with a live device
   (section 10).

Boston, Fez and Torino are excluded from the main grid but are kept as a planned extension:
once the four-device analysis is complete, the same pipeline is run on the Heron trio to test
whether the conclusions depend on the error scale.

---

## 6. Compilation settings

- Qiskit 2.6.2 preset pass managers; `optimization_level=3` for Track A, the hybrid pass
  manager of section 4.3 for Track B. Route R1 (filtered target) for both.
- `seed_transpiler` in {1, 2, 3} for every instance. Level-3 layout and routing are stochastic
  (SABRE trials); the three seeds give three compiled circuits per instance and backend. ESP is
  computed for each; the spread of `log10_ESP` across seeds for a fixed instance and backend
  is the compiler-induced uncertainty of ESP and is compared with the between-device gaps
  (section 7.4).
- Scheduling: `scheduling_method="asap"` with delays inserted, as in
  `simulate_ef_esp_vs_noise.schedule_in_place`, which also asserts that scheduling changes
  neither the active qubit set nor the two-qubit count. The scheduled circuit is what Aer
  runs so that idle-time relaxation is applied; ESP is computed from the unscheduled circuit
  with `estimate_duration`, which was verified in Phase 2 to agree with the scheduled
  duration.
- Measurements on active qubits only (`ef_esp_metrics._ensure_measurements`).

---

## 7. Evaluation metrics

All metrics are computed per cell (n, d, track) over the K instances and reported as a
function of n and d. Ground truth SP comes from section 8; the estimate is `log10_ESP`.

### 7.1 Within-circuit rank agreement across devices

For each instance i and transpiler seed s, the four devices are ranked by `log10_ESP` and by
`log10_SP`. Reported:

- Spearman rho over the four devices (takes values in {-1, -0.8, -0.6, -0.4, -0.2, 0, 0.2,
  ..., 1}); its distribution per cell, not just its mean.
- Kendall tau, equivalently the **pairwise concordance**: of the six device pairs, the fraction
  ordered the same way by ESP and by SP. This is the primary rank statistic because it is
  interpretable with four items and aggregates cleanly across instances (overall concordance
  = correct pairs / all pairs over the cell).
- Pairs whose SP values are not distinguishable at the simulation's uncertainty (section 7.4)
  are excluded from concordance and counted as "unresolved pairs"; their fraction per cell is
  itself a result (it is where ESP cannot be validated by this instrument).

### 7.2 Best-device selection accuracy

Chosen device = argmax `log10_ESP`; true best = argmax `log10_SP`. Accuracy per cell = fraction
of (instance, seed) where they coincide. A tolerant variant counts a choice as correct when
SP(chosen) >= SP(best) x (1 - eps) with eps set from the SP uncertainty, so that near-ties in
the ground truth are not scored as errors.

### 7.3 Selection regret

- Absolute regret: SP(best) - SP(chosen), in probability units.
- Log regret: log10 SP(best) - log10 SP(chosen), the number of decades of success probability
  lost by trusting ESP.
- Relative regret: 1 - SP(chosen) / SP(best).

Reported as mean, median and 90th percentile per cell, with the distribution over instances.
Regret is the metric that matters for device selection; accuracy without regret hides whether
wrong picks are harmless near-ties or large losses.

### 7.4 Uncertainty

Three sources, estimated separately and never pooled:

| Source | How estimated | Applies to |
|---|---|---|
| Shot noise of the ground truth (Track B only; Track A is exact) | R = 5 simulator seeds per compiled circuit, plus a binomial interval from the shot count; SP below 10/shots is reported as "unresolved" | SP, concordance, accuracy, regret |
| Compiler stochasticity | 3 transpiler seeds per instance; spread of `log10_ESP` and of `log10_SP` across seeds | ESP itself, and the between-device gap it must resolve |
| Instance sampling | K instances per cell; bootstrap (1,000 resamples over instances) for every per-cell statistic | all cell-level numbers |

A between-device gap in ESP is called **resolvable** when it exceeds the compiler-seed spread
of both devices; a gap in SP is resolvable when the two intervals from the shot-noise source
do not overlap. Rank metrics are reported on all pairs and on resolvable pairs only.

### 7.5 Scale agreement (secondary)

Because ESP and SP are on the same scale in this design, a calibration plot of `log10_ESP`
against `log10_SP` per cell is reported with its slope and intercept. A slope of 1 and
intercept 0 would mean ESP is an unbiased estimate; the audit's EF-versus-ESP comparison
suggests the decay term will push ESP below SP for long circuits. This is reported, not
corrected, in this phase.

---

## 8. Simulation feasibility

### 8.1 Noise channels available

`NoiseModel.from_backend(fake_backend)` (probe 4) produces, per native gate instance:
depolarising error with the calibrated gate error, thermal relaxation with the calibrated
T1/T2 and gate duration (a Kraus channel), relaxation on `delay` instructions, and classical
readout error per qubit. Its instruction list for Hanoi is `cx, id, measure, reset, sx, x`.
No crosstalk, no coherent (over-rotation) errors, no leakage, no state-dependent readout.
`rz`, `s`, `z`, `sdg` carry no noise, consistent with ESP treating `rz` as error-free.

### 8.2 Simulation methods and limits on this machine (36 GB RAM, 14 cores)

| Method | Noise accepted | Cost | Practical limit |
|---|---|---|---|
| density matrix | full model incl. Kraus | 4^n x 16 B memory; gates O(4^n) | 14 active qubits (4.3 GB), 15 at most (17 GB); Phase 2 measured 20-50 s for 12 logical / 14 active qubits at 4,000-11,000 gates |
| statevector with noise sampling | full model | 2^n x 16 B per trajectory, one trajectory per shot | memory fine to 25 qubits, but time = shots x gates: Phase 2 measured 31 min for one 12-logical / 20-active-qubit circuit at 10,000 shots |
| matrix product state | full model | depends on entanglement | random circuits at depth >= 30 are volume-law; not usable for the grid |
| stabilizer | Pauli, reset, readout only; rejects Kraus (probe 4) | polynomial in n | any width in the grid |
| extended stabilizer | few non-Clifford gates | exponential in the non-Clifford count | not usable (compiled random circuits have hundreds) |

The decisive constraint is the **active physical qubit count after routing**, not the logical
width: in the dataset, 12 logical qubits routed to 15-20 physical qubits on these devices, and
25 logical qubits to 31-42. Density matrix is therefore limited to the n = 4, 8 cells and to
those n = 12 instances whose routing stays within 14-15 active qubits; the rest of the n = 12
cell falls back to statevector sampling with a time budget. This is why Track A stops at
n = 12 and Track B carries widths 16-25.

### 8.3 Noise model for the stabilizer track

Aer cannot run the exact model in the stabilizer method. Two Clifford-compatible
approximations are available and the pilot compares them against the exact density-matrix
result on the overlap cells:

1. **`qiskit_aer.utils.approximate_noise_model(model, operator_string="pauli")`**: solves a
   small convex problem per channel to find the closest Pauli channel. Requires `cvxpy`, which
   is not installed in `.venv`; installing it is a one-line change to the research
   environment, not to production code.
2. **Analytic Pauli twirl** built directly from the calibration tables: for each gate instance
   of duration t on qubit q, a Pauli channel with p_x = p_y = (1 - e^(-t/T1)) / 4 and
   p_z = (1 - e^(-t/T2)) / 2 - (1 - e^(-t/T1)) / 4, composed with the calibrated depolarising
   error; readout error unchanged. This is the standard twirled form of thermal relaxation and
   needs no solver. It is built by a research script from the same `calibration_tables` ESP
   uses.

Both discard the non-Pauli part of amplitude damping (the drift toward |0>), which is also the
part that made Hellinger fidelity drop below the uniform-noise value in Phase 2. The overlap
cells (n = 4, 8, 12) quantify what this costs: SP from the exact model versus SP from each
approximation on identical circuits. The approximation is accepted for n >= 16 only if the
overlap agreement in `log10_SP` is within the shot-noise interval; otherwise widths 16-25 are
reported with the approximation flagged as the instrument's known bias.

### 8.4 Ground-truth resolution

- Track A: `save_probabilities` on the density matrix gives SP exactly, no shot noise, down to
  the float limit of the simulator (1e-16 or so in practice).
- Track B: sampled; with S shots, SP below about 10/S is not resolved. S = 100,000 is
  affordable in the stabilizer method and puts the floor near 1e-4. The random-guess floor
  2^-n is 6e-2 at n = 4 and 3e-8 at n = 25, so for wide deep cells the ground truth itself will
  saturate at "unresolved" for every device. **That is an expected finding, not a failure**:
  it marks the region where no sampling-based instrument can validate a ranking, and the
  design records the fraction of unresolved (instance, device) pairs per cell as a primary
  output (section 7.1).

### 8.5 Budget estimate

| Item | Count | Unit cost | Total |
|---|---|---|---|
| Compilations (both tracks, 3 seeds, R1) | 5,760 + R0 pilot extras | 0.01-5 s | about 2 h |
| Track A density-matrix runs (n = 4, 8; part of 12) | about 2,000 | 1-50 s | about 10 h |
| Track A statevector fallback (rest of n = 12) | about 900 | up to 30 min with a 10-min cap | up to 2 days if uncapped; capped at about 6 h with early abandonment logged |
| Track B stabilizer runs, 5 seeds, 100k shots | 5,760 x 5 | 0.1-5 s | about 10 h |
| Family stratum (7 families x 3 widths x 10 instances x 4 backends x 3 seeds) | 2,520 | as Track A | about 5 h |

Everything runs resumably in the background, in the same style as the existing scripts
(append to CSV, skip rows already present, log failures and continue).

---

## 9. Pilot experiment

Run before anything else; its purpose is to make every go/no-go decision above with numbers.

| Pilot item | Size | Decision it informs |
|---|---|---|
| P1 Log-space ESP cross-check | 132 audit combinations + 20 new compiled circuits | section 1.2 verification passes |
| P2 Route R0 vs R1 | n in {4, 12, 25}, d in {10, 100}, 2 instances, 4 backends, 1 seed (48 compilations each route) | how often level 3 still hits a faulty gate on these backends; 2q-gate cost of R1 |
| P3 Mirror integrity | the same 48 circuits mirrored | identity check passes; second half 2q count equals first; no cancellation |
| P4 Hybrid pass manager | Track B circuits for the same cells | zero non-Clifford runs on all backends (probe 2 covered Hanoi only); 2q overhead versus level 3 |
| P5 Noise approximation | n in {4, 8} (and 12 where routing permits), d in {10, 30}, 2 instances, 4 backends: exact density matrix vs `approximate_noise_model` vs analytic twirl | which approximation Track B uses, and its bias in `log10_SP` |
| P6 Statevector fallback timing | 4 n = 12 instances that route beyond 14 active qubits | the time cap for section 8.5 |
| P7 Resolution map | Track B, every cell, 2 instances, 1 seed, 100k shots | which cells have SP above the sampling floor for at least one device |
| P8 Metric pipeline | all pilot rows | concordance, accuracy, regret and bootstrap code produce sensible output on a handful of cells |

Expected pilot cost: under 3 hours of compute. Output: `research/esp_investigation/results/
pilot_*.csv` and a short `pilot_report.md` with the eight decisions. The full benchmark starts
only after the pilot report is reviewed.

---

## 10. Simulated noise versus real hardware

This phase validates ESP **against a noise model built from the same calibration file ESP
reads**. The two instruments share gate errors, readout errors, T1, T2 and durations. A
positive result therefore means: "the product-and-decay formula is a faithful summary of a
depolarising-plus-relaxation-plus-readout model with these parameters, at these widths and
depths, and the ranking it induces survives the compiler's choices". A negative result at
large n or d means the formula fails even on its own assumptions, which is the stronger and
more useful kind of negative result.

What the simulation cannot test, and what only hardware can:

| Effect | In the simulation? | In ESP? | Hardware needed? |
|---|---|---|---|
| gate depolarising error, readout error, T1/T2 relaxation incl. idle | yes | yes | no |
| coherent errors (over-rotation, phase drift) and their cancellation or accumulation in mirror circuits | no | no | yes |
| crosstalk, simultaneous-gate errors | no | no | yes |
| leakage | no | no | yes |
| calibration drift between the snapshot and the run | no (single snapshot) | no | yes |
| state-dependent readout, measurement-induced decay on neighbours | no | no | yes |

Hardware validation would require: IBM Quantum access to devices whose current calibration
can be pulled at run time (Brisbane, Sherbrooke and Strasbourg may still be available; Hanoi
is retired), computing ESP from that live calibration rather than from the fake snapshot,
running the same mirror circuits with enough shots to resolve SP down to about 1e-3, and
repeating across days to capture drift. Hardware runs are out of scope for this phase; the
design keeps every artefact (circuits, compiled circuits, Pauli layers, seeds) so that the same
benchmark can be submitted to hardware later without regeneration. Results from the two
instruments will be labelled "simulated-noise validation" and "hardware validation" and
never merged into one number.

---

## 11. Reuse map and feasibility probes

### 11.1 Existing code reused unchanged

| Need | Existing component |
|---|---|
| backend objects, calibration tables | `calibration_data.get_backend`, `compute_esp_all_levels.calibration_tables` |
| compiled-circuit parsing, ASAP critical path, EF/ESP sums | `compute_esp_all_levels.read_gates`, `ef_esp_fast` (loop copied into the log-space variant) |
| reference ESP for cross-checks | `ef_esp_metrics.expected_fidelity`, `estimated_success_probability`, `_ensure_measurements` |
| scheduling with delays and the invariance assertion | `simulate_ef_esp_vs_noise.schedule_in_place` |
| noise model and ideal/noisy runs, resumable CSV loop | `simulate_ef_esp_vs_noise.noisy_simulator`, `run` |
| rank and selection statistics, breakdown tables | `evaluate_ef_esp_results.spearman`, `selection_accuracy`, `table` (extended with concordance and regret) |
| audit statistics and zero classification | `research/esp_investigation/scripts/audit_stats.py`, `classify_zeros.py` |
| structured circuit families | `circuits/` and `extract_circuit_features.family` |

New research-side scripts (to be written in the pilot): `log_esp.py`, `filtered_target.py`,
`hybrid_passmanager.py`, `mirror.py`, `benchmark_circuits.py`, `twirled_noise.py`,
`run_pilot.py`, `metrics.py`.

### 11.2 Feasibility probes run for this design (all on FakeHanoiV2, seconds each)

| Probe | Result |
|---|---|
| 1 Filtered Target | `properties().faulty_gates()` is empty; entries with error 1.0 are `cx` (5,8) and (19,20). Filtered Target drops them; `transpile` (level 3, 5 seeds) and `estimate_duration` behave identically on original and filtered targets for a 12q test circuit; level 3 avoided the edges on both, level 0 crossed them 17-25 times per circuit. |
| 2 Clifford-ness | Level 3 on an 8q random Clifford: `rz` angles at odd multiples of pi/4, 4 of 50 one-qubit runs non-Clifford, whole circuit Clifford. Hybrid pass manager (level-3 layout/routing + level-0 rest): all `rz` exact multiples of pi/2, 0 non-Clifford runs at 8, 12, 16 qubits, 2q count +19%, +14%, +14%. |
| 3 Mirror | Logical U.U^-1 at level 3 cancels to 0 two-qubit gates; with a barrier 40 are kept; the physical mirror U_c.barrier.U_c^-1 keeps 40, equals the identity on its 6 active qubits, and is not reduced by a further level-3 pass when the barrier is present. |
| 4 Stabilizer noise | `NoiseModel.from_backend` contains Kraus channels; Aer stabilizer rejects it ("invalid instructions kraus"), density matrix accepts it; `approximate_noise_model` needs `cvxpy` (absent). Named Clifford gates `s`, `z`, `sdg` carry no noise, consistent with `rz`. |

The `filtered_target` construction used in probe 1:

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

---

## 12. Outputs of the phase

- `results/benchmark_circuits/`: generated circuits, Pauli layers, seeds (QASM 3 + JSON).
- `results/compiled_index.csv`: one row per compiled circuit with the section 3.3 columns.
- `results/log_esp.csv`: section 1.1 columns per compiled circuit.
- `results/ground_truth.csv`: SP (and Hellinger fidelity where applicable) per compiled
  circuit, simulation method, noise-model variant, simulator seed, shots, wall time.
- `results/metrics_by_cell.csv` and `phase3_report.md`: section 7 statistics per cell with
  bootstrap intervals, the resolution map, the approximation-bias table, and the limitations of
  sections 5, 8 and 10 restated with the measured numbers.

## 13. Open decisions deferred to the pilot report

1. Which Pauli approximation Track B uses, and whether widths 16-25 are reported with or
   without a bias flag (P5).
2. Whether the n = 12 statevector fallback is run or the cell is restricted to instances that
   route within 15 active qubits (P6).
3. Whether R0 is dropped entirely after the pilot or carried through the full grid as a
   second route (P2).
4. Whether p2 (two-qubit density) is added as a factor or fixed at 0.5.
