# Dataset preparation report: Approaches A, B and C

Branch `ml/qpu-prediction-dataset`, 2026-12-11. Implements the reviewed plan
(`dataset_plan.md`) under the ten review decisions. No model was trained, ESP is unchanged,
nothing was recompiled, no label was rebalanced. Everything is reproduced by two scripts run
from the repository root:

| Script | Writes | Runtime |
|---|---|---|
| `scripts/build_datasets.py` | `data/circuits.csv`, `targets.csv`, `hardware.csv`, `dataset_A.csv`, `dataset_B.csv`, `dataset_C.csv.gz`, `feature_sets.json`, `eval_configs.json` | about 2 min |
| `scripts/verify_datasets.py` | `data/verification.md` (45 assertions, all passing) | about 1 min |

## 1. Files

| File | Rows x columns | Content |
|---|---|---|
| `circuits.csv` | 21,113 x 56 | `circuit_id`, `family`, `num_qubits`, `qbin`, `feature_group`, `split`, the 50 features of `circuit_features.csv` (same names, order and values) |
| `targets.csv` | 147,791 x 7 | one row per circuit-device pair: `y_log10_ESP` (best over levels 0-3, unclipped, NaN for 44 pairs), `target_status` (`finite` / `no_finite_level`), `n_finite_levels`, `best_level` (metadata, -1 when none), `best_level_zero_kind` (`nonzero` / `underflow` / `calibration_zero`) |
| `hardware.csv` | 7 x 32 | 28 `hw_*` numeric device features plus `backend`, `generation`, `processor`, `calibration_date` |
| `dataset_A.csv` | 21,113 x 64 | circuits + `y_best_backend` (seven devices) and `y_best_backend_no_boston` (six devices) + `meta_runner_up`, `meta_best_log10_ESP`, `meta_margin_decades` for both candidate sets |
| `dataset_B.csv` | 21,113 x 70 | circuits + `y_<backend>` for the seven devices (NaN where no finite level) + `status_<backend>` |
| `dataset_C.csv.gz` | 147,791 x 93 | circuits x devices: 50 circuit features + 28 `hw_*` features + `meta_generation`, `meta_processor`, `meta_calibration_date` + `y_log10_ESP`, `target_status`, `n_finite_levels`, `best_level`, `best_level_zero_kind` |
| `feature_sets.json` | - | input / target / metadata columns per approach and per evaluation configuration |
| `eval_configs.json` | - | split definition, candidate sets, selection and inference rules, metrics, unseen-device protocols |

## 2. How each decision was applied

1. **Approach A retained** as the classification baseline (`dataset_A.csv`), with the
   majority-device baseline recorded in `eval_configs.json`.
2. **Targets unclipped.** `y_log10_ESP` is the best log-space ESP over levels 0-3: log10 of
   the stored ESP where it is nonzero (146,591 pairs, identical to the linear pipeline's best
   level) and the audit's recovered value where every nonzero level is absent but a level
   underflowed (1,156 pairs). Range -0.00067 to -1,048 decades. Robust losses are left to the
   training phase.
3. **Shared split** 70/15/15 by circuit, stratified by family x qubit bin, seed 20261211;
   verified identical to the reviewed `results/split_proposal.csv`. Actual fractions 0.694 /
   0.152 / 0.155.
4. **Identical feature vectors grouped, circuits preserved.** `feature_group` numbers the
   17,067 distinct 50-feature vectors; a group never spans two splits. All 21,113 circuits are
   kept; the column is a leakage precaution and does not assert that the circuits are the same.
5. **Features.** The 50 existing circuit features are the inputs of every approach; Approach C
   adds 28 hardware features from the fake-backend targets (qubit count, two-qubit gate type as
   three indicators, edge count and degree, two-qubit / single-qubit / readout error summaries,
   durations, T1 / T2 summaries, min(T1, T2), T2/T1, faulty-qubit and faulty-edge fractions, dt).
6. **Identity excluded as inputs.** `backend`, `meta_generation`, `meta_processor` and
   `meta_calibration_date` are present in `dataset_C.csv.gz` for joining, grouping and fold
   construction only; `feature_sets.json` lists them under `excluded_as_inputs` for the primary
   unseen-device evaluation. Note that the two-qubit gate indicators (cx / ecr / cz) coincide
   with the generation on this device set; they are physical properties and are kept, but a
   leave-one-generation-out fold will see an unseen gate type.
7. **44 non-finite targets preserved** (Sherbrooke 43, Fez 1) with `target_status =
   no_finite_level` and NaN `y`; `status_<backend>` in B. The inference rule in
   `eval_configs.json` scores every candidate without a validity mask; choosing such a pair
   counts as a wrong pick with infinite log regret.
8. **Best level is metadata** (`best_level`, `best_level_zero_kind`, `n_finite_levels`) and is
   listed under `excluded_as_inputs`.
9. **Verification** (`data/verification.md`): dimensions, the 50 feature columns and values
   against `circuit_features.csv`, target values against the linear ESP table, best-level
   consistency, NaN counts (exactly the 44 targets, nothing else), seven devices per circuit,
   Nighthawk absent, no circuit, feature group or identical feature vector in two splits, every
   device row of a circuit in its circuit's split, split equal to the proposal, A labels equal
   to the argmax of the targets for both candidate sets.
10. **Two candidate sets** in `eval_configs.json`: `full7` and `no_boston` (Boston unavailable).
    Labels for both are in `dataset_A.csv`; for B and C the candidate set is applied at
    evaluation time by restricting the argmax.

## 3. Label distribution per split (no rebalancing)

| Candidate set | split | winners |
|---|---|---|
| full7 | train | Boston 14,573, Torino 70, Fez 2 |
| full7 | val | Boston 3,192, Torino 13 |
| full7 | test | Boston 3,245, Torino 17, Fez 1 |
| no_boston | train | Fez 8,313, Torino 6,329, Hanoi 2, Sherbrooke 1 |
| no_boston | val | Fez 1,814, Torino 1,391 |
| no_boston | test | Fez 1,884, Torino 1,379 |

Majority baselines on the test split: Boston 0.9945 (full7); Fez 0.5774 (no_boston). The
no-Boston configuration is a two-class problem between the remaining Heron devices and is
the configuration in which a selector can show skill; the four Falcon / Eagle devices never
win in either set (3 wins in training, 0 in test).

## 4. Notes for the training phase

- Train/val/test must be read from `split` and never re-drawn; bootstrap and cross-validation
  must group by `feature_group`.
- Approach B training masks the NaN targets through `status_<backend>`; Approach C drops the
  44 rows from the loss. Neither mask exists at inference.
- The structured families contribute 24 distinct feature vectors each (one per qubit count);
  their test rows measure generalisation across qubit counts and are reported separately.
- The unseen-device protocols (leave-one-device-out over seven folds, leave-one-generation-out
  over three) use the test split for circuits as well; the in-split variant is reported
  alongside. With seven devices this tests interpolation between similar devices only.
