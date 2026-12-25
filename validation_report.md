# Validation of the direct-ESP selector against Aer noise simulations

Branch `prototype/direct-esp-selector`. Code in `validation/`, results in
`results/direct_esp_validation/` (`rows.csv`, `per_circuit.csv`, `summary.json`, `metrics.json`,
`tables.md`, `run.txt`, the selector's own output per circuit under `selector/`), tests in
`tests/test_validation.py`. The ESP formula, the profiles and the selector's ranking rule are
unchanged; `select_qpu` only gained a `keep_circuits` option that hands the compiled circuits
back in memory, and the equivalence check was split into an alignment step plus the unitary
comparison so a randomized check can reuse the alignment.

## 1. What was done

For each of 18 circuits (2 to 10 qubits) the selector was run with its defaults (IBM: Qiskit O2
and O3, seed 42; IonQ: O2 with and without the qiskit-ionq rewrite pass; best ESP per profile).
The compilation the selector retained for every profile was then simulated with Qiskit Aer on a
noise model built from the same calibration snapshot, and the Hellinger fidelity of the simulated
output distribution to the exact ideal distribution was compared with the ESP ranking.

| | |
|---|---|
| circuits | GHZ chain 2/5/8, GHZ star 4/7/10 (nonlocal), inverse QFT on a Fourier state 3/5/8 (all-to-all), QAOA ring 4 (p=1) and 8 (p=2), QAOA on random 3-regular graphs 6/8/10 (nonlocal), random layered 3/6/8/10 (random CX pairs, nonlocal). Every circuit measures all qubits. |
| profiles | fake_hanoi, fake_brisbane, fake_sherbrooke, fake_strasbourg, fake_torino, fake_fez, fake_boston, ionq_aria_1 (retired; historical profile only), ionq_forte_1 |
| ideal distribution | exact, `Statevector` of the input circuit (feasible for every circuit here) |
| shots, seeds | 10,000 shots; Aer `seed_simulator` 1, 2, 3 |
| simulator | `AerSimulator(method="density_matrix")`: the noise channels are applied exactly, the seed affects only the sampling of the shots and the readout flips; the exact noisy distribution of the same run is recorded as well (`HF_exact`) |
| rows | 162 = 18 circuits x 9 profiles; 0 incompatible, 0 unscorable, 0 rejected |

The QFT circuits apply the inverse QFT to a prepared Fourier state (one layer of H and phase
gates), so the ideal output is a single bit string. A QFT applied to |0...0> has a uniform output
distribution that no noise can change, which makes the Hellinger fidelity blind to errors (first
attempt: fidelity 0.99 on every profile with ESP between 0.03 and 0.76).

### Simulation pipeline (validation/noise_models.py)

1. **Compaction.** The compiled circuit is squeezed onto the physical qubits it touches; the
   classical bits keep their registers, so bit strings are in the input circuit's qubit order.
   The noise-free compacted circuit is simulated exactly and compared with the ideal
   distribution (max abs difference over all 162 rows: 1e-8), which checks compaction, layout
   and bit order together.
2. **Scheduling.** ASAP schedule (Qiskit `ASAPScheduleAnalysis` + `PadDelay`) from the profile
   durations of the compact qubits. The padded delays are the idle times of the ESP formula:
   the total duration agrees with the selector's estimate to 3e-15 relative and the summed
   idle/min(T1,T2) agrees with the ESP decay term to 8e-15 on every row.
3. **Idle noise.** Aer `RelaxationNoisePass` puts the T1/T2 thermal-relaxation channel on every
   delay. T2 is capped at 2 T1 where a snapshot violates the bound (Aer's device model does the
   same for gate relaxation; 18 rows on fake_hanoi and fake_brisbane had one such qubit).
4. **Gate and readout noise.** IBM: `NoiseModel.from_backend(<fake backend>)`, restricted to the
   compact qubits with indices remapped. A test shows this equals Aer's own truncated run of the
   full-width circuit with the full model. IonQ: Aer's device model (`basic_device_gate_errors`,
   the function `from_backend` uses) applied to the profile figures, plus the published SPAM error
   as a symmetric readout assignment error; native gates are simulated as labelled unitaries of
   their own matrix so the noise stays attached to GPi, GPi2, MS and ZZ. A test shows the
   label route equals explicit `LocalNoisePass` insertion.
5. **Equivalence.** The selector's unitary check covers compilations that touch at most 10
   physical qubits (144 rows). For the 18 rows where routing through ancilla qubits spread the
   compilation over 11 to 13 physical qubits, the same aligned pair of circuits is evolved on
   4 Haar-random states and must agree up to global phase. No row was rejected; a rejected row
   would have been listed in `summary.json` and left out of the ranking comparison.

### Fidelity-to-noise conversion and assumptions

* Aer's device model for a gate with calibrated error e and duration d: thermal relaxation for
  d with the qubit's T1/T2, then a depolarizing channel whose strength makes the average gate
  infidelity of the composition equal to e. Relaxation during the gate is therefore part of e,
  not added on top (no double counting). For IonQ, relaxation alone accounts for 4.5e-5 of the
  2e-4 single-qubit error on Forte-1 (ZZ: 8.0e-4 of 4e-3; Aria-1 MS: 5.0e-4 of 6e-3), and the
  resulting model infidelities equal the profile errors to 1e-12 (`summary.json`,
  `ionq_noise_conversion`).
* Readout: IBM uses the fake backend's asymmetric assignment matrix; ESP uses the symmetric
  `readout_error` of the same snapshot. IonQ uses SPAM as a symmetric assignment error on every
  measured qubit, with no separate state-preparation error, so SPAM is counted once, as in the
  profile's ESP assumption.
* No relaxation is applied during measurement on either technology: `from_backend` attaches none
  to `measure`, and IonQ's readout duration is unpublished (set to 0 in the schedule; with all
  qubits measured once at the end this changes no idle time, the rule stated in the profile).
* IonQ figures are device-wide averages applied uniformly; the 2q error applies to every MS/ZZ
  regardless of angle; GPi and GPi2 share the 1q error and duration; T1 = 10 s (lower bound of the
  published range), T2 = 1 s.
* ESP models idle decay as exp(-idle/min(T1,T2)); the simulation applies the T1/T2 channel. The
  two are not the same quantity, and the comparison below is on rankings.
* Nothing was re-transpiled for the simulator: the selector's compiled circuits run as compiled.

## 2. Results

Metrics per circuit over the 9 profiles: top-1 agreement (ESP's best profile is also the best by
mean sampled Hellinger fidelity), Spearman rho, Kendall tau (pairwise ranking correlation) and the
fraction of profile pairs ordered the same way. The same restricted to the 7 IBM profiles
(per-qubit snapshots, same technology). Full tables: `results/direct_esp_validation/tables.md`.

| metric | all 9 profiles, sampled HF | all 9, exact HF | IBM only, sampled | IBM only, exact |
|---|---:|---:|---:|---:|
| top-1 agreement | 16/18 (0.89) | 17/18 (0.94) | 17/18 (0.94) | 18/18 (1.00) |
| Spearman rho, mean (min) | 0.95 (0.80) | 0.88 (0.42) | 0.92 (0.75) | 0.88 (0.54) |
| Kendall tau, mean (min) | 0.88 (0.61) | 0.78 (0.33) | 0.85 (0.62) | 0.79 (0.43) |
| pairwise agreement, mean (min) | 0.94 (0.81) | 0.89 (0.67) | 0.93 (0.81) | 0.90 (0.71) |
| HF lost by taking ESP's choice, max | 0.0026 | 0.0001 | 0.0000 | 0.0000 |

| circuit | q | ESP top | HF top | top-1 | Kendall | pairwise | IBM top-1 | IBM Kendall |
|---|---:|---|---|:---:|---:|---:|:---:|---:|
| ghz_chain_2q | 2 | fake_boston | fake_boston | yes | 0.83 | 0.92 | yes | 1.00 |
| ghz_chain_5q | 5 | fake_boston | fake_boston | yes | 0.78 | 0.89 | yes | 0.71 |
| ghz_chain_8q | 8 | fake_boston | fake_boston | yes | 0.89 | 0.94 | yes | 0.81 |
| ghz_star_4q | 4 | fake_boston | fake_boston | yes | 0.94 | 0.97 | yes | 0.90 |
| ghz_star_7q | 7 | fake_boston | fake_boston | yes | 0.83 | 0.92 | yes | 0.71 |
| ghz_star_10q | 10 | ionq_aria_1 | fake_boston | no | 0.72 | 0.86 | yes | 0.62 |
| qft_3q | 3 | fake_boston | fake_boston | yes | 0.94 | 0.97 | yes | 0.90 |
| qft_5q | 5 | fake_boston | fake_boston | yes | 0.83 | 0.92 | yes | 0.71 |
| qft_8q | 8 | fake_boston | fake_boston | yes | 0.89 | 0.94 | yes | 0.90 |
| qaoa_ring_4q_p1 | 4 | fake_boston | fake_boston | yes | 1.00 | 1.00 | yes | 1.00 |
| qaoa_ring_8q_p2 | 8 | fake_boston | fake_torino | no | 0.61 | 0.81 | no | 0.62 |
| qaoa_3reg_6q_p1 | 6 | fake_boston | fake_boston | yes | 0.89 | 0.94 | yes | 0.90 |
| qaoa_3reg_8q_p1 | 8 | fake_boston | fake_boston | yes | 0.94 | 0.97 | yes | 0.90 |
| qaoa_3reg_10q_p1 | 10 | fake_boston | fake_boston | yes | 1.00 | 1.00 | yes | 1.00 |
| random_3q_d6 | 3 | fake_boston | fake_boston | yes | 0.89 | 0.94 | yes | 0.81 |
| random_6q_d8 | 6 | fake_boston | fake_boston | yes | 0.94 | 0.97 | yes | 0.90 |
| random_8q_d5 | 8 | fake_boston | fake_boston | yes | 1.00 | 1.00 | yes | 1.00 |
| random_10q_d4 | 10 | fake_boston | fake_boston | yes | 0.94 | 0.97 | yes | 0.90 |

The two top-1 disagreements are within shot noise:

* **ghz_star_10q.** ESP prefers Aria-1 (ESP 0.859, 9 MS gates) over Boston (0.828, 30 CZ after
  routing); the sampled fidelities are 0.902 +- 0.006 and 0.905 +- 0.004, a gap of 0.6 standard
  deviations; by the exact noisy distribution Aria-1 is ahead (0.941 vs 0.938). Forte-1 is
  third on both sides.
* **qaoa_ring_8q_p2.** The ideal distribution of this instance is close to uniform, so every
  good profile reaches a fidelity near 1 (Boston 0.9937 +- 0.0004, Torino 0.9937 +- 0.0002; the
  exact values are 0.9999 and 0.9998) and the fidelity cannot separate them; the simulated top
  profile changes with the seed (Torino, Boston, Torino). ESP separates them clearly (0.68 vs
  0.39). This is a limit of the metric on such instances, not evidence against the ranking.

Other observations:

* **Exact vs sampled fidelity.** Rankings by the exact noisy distribution agree slightly less
  with ESP than rankings by the 10,000-shot samples (mean Kendall 0.78 vs 0.88). Sampling
  biases the Hellinger fidelity downwards by an amount that grows with the spread of the
  distribution, which penalises noisier profiles further; the sampled numbers therefore mix
  shot noise into the comparison. Both are reported; neither changes the top-1 picture.
* **Where the order differs.** The persistent swaps are between profiles with similar ESP
  (Forte-1 vs Aria-1 on GHZ circuits, Hanoi vs Sherbrooke/Brisbane/Strasbourg on the heavier
  circuits). Hanoi is the clearest systematic case: its mean ESP rank is 6.7 but its mean
  fidelity rank 5.9, because its 27-qubit coupling map keeps routed circuits short while its
  older readout and CX errors lower the ESP more than they lower the measured distribution.
* **GHZ circuits.** Phase errors leave the computational-basis distribution of a GHZ state
  unchanged, so the fidelity sees only bit-flip and relaxation errors while ESP counts every
  error. ESP therefore underestimates GHZ fidelity most (mean ESP minus exact fidelity over all
  rows: -0.25, down to -0.97 on heavy circuits), yet the ranking still agrees (Kendall 0.72 to
  0.94).
* **Cross-technology.** The IonQ profiles are scored from device-wide averages; the fidelity
  ranks them 2nd to 4th on most circuits, as ESP does (mean rank: Forte-1 2.6 by ESP, 2.9 by
  fidelity; Aria-1 3.2 and 3.2). Since the IonQ noise model is built from the same averages, this
  says the two calculations are consistent, not that the devices behave this way.
* **Absolute values.** ESP and Hellinger fidelity are different quantities: ESP is the
  probability that no error occurs, the fidelity is a distribution overlap that tolerates many
  errors. Pooled over the 162 rows the log-space correlation is 0.40 (Pearson) and the rank
  correlation 0.47, because the ESP-to-fidelity relation depends on the circuit. Only
  within-circuit rankings are comparable, and those are what the selector produces.
* **No special statuses occurred.** Every row was `ok`: no underflow, no calibration-zero
  (the selector's layouts avoided every faulty entry on these small circuits), no unscorable.

## 3. Runtime

Single machine, one process, no parallelism. Total 583 s for 162 rows.

| stage | time |
|---|---|
| selector (18 circuits, all profiles, equivalence checks on) | 171 s; 0.5 to 9 s per circuit up to 8 qubits, 52 and 77 s for the two 10-qubit circuits with routed layouts (the 10-qubit unitary equivalence checks dominate, compilation itself is 0.01 to 0.4 s per configuration) |
| noise models + simulation | 408 s; 2.5 s per row on average, 30 s at most (`qaoa_3reg_10q_p1` on fake_brisbane). IBM rows 1.2 s model preparation + 1.9 s for 3 density-matrix runs on average; IonQ rows 0.35 s. The first circuit includes about 25 s of one-off `NoiseModel.from_backend` construction for the seven fake backends (cached afterwards). |
| randomized equivalence (18 rows) | included in the simulation stage; under 1 s each |

## 4. What this validation does and does not show

The noise models are built from the same calibration snapshots the ESP formula reads: the
IBM models from the same fake-backend properties, the IonQ models from the same published
averages and the same assumptions (uniform device, SPAM as readout error, T2 = 1 s). The
experiment therefore checks that the selector's ranking is consistent with a standard
simulation model of that data, including the parts ESP simplifies (idle decay, readout
asymmetry, phase versus bit-flip errors, how errors propagate through the circuit). It is
not an independent validation on hardware: a wrong calibration value, a drift since the
snapshot date, crosstalk, leakage, or any effect absent from both the profile and Aer's device
model would be invisible here. IonQ's figures are in addition undated device-wide averages,
and Aria-1 is retired, so the trapped-ion rows are a consistency check of the profile
assumptions only.

Other limitations: 18 circuits of at most 10 qubits; one compilation seed; the Hellinger
fidelity is uninformative for circuits whose ideal distribution is near uniform (one QAOA
instance here) and insensitive to phase errors on GHZ states; 10,000 shots give a per-seed
spread of 0.001 to 0.01 in fidelity, comparable to the gaps between the best profiles on small
circuits, which is why the exact noisy distribution is reported alongside the samples.

## 5. Reproduce

    .venv/bin/python -m validation.make_circuits
    .venv/bin/python -m validation.run_validation        # about 10 min
    .venv/bin/python -m validation.analyze
    .venv/bin/python -m pytest tests -q                  # 36 tests
