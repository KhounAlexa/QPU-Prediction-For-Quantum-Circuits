"""QPU selection: compatibility, compilation, direct ESP, ranking and result files."""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import time

from direct_esp_selector.circuit_io import check_compatibility, circuit_features, load_circuit
from direct_esp_selector.compile import DEFAULT_IONQ_LEVELS, DEFAULT_LEVELS, compile_all
from direct_esp_selector.esp import log_esp
from direct_esp_selector.profiles import Profile, build_target, load_all_profiles

COLUMNS = ["rank", "qpu", "technology", "compile_config", "compiled_depth", "gate_count", "n_2q",
           "ESP", "log10_ESP", "est_duration_s", "compile_time_s", "esp_time_s", "calibration_source",
           "status", "equivalence", "values_are"]


def select_qpu(circuit_path: str, profiles: list[Profile] | None = None, levels=DEFAULT_LEVELS, seed: int = 42,
               filter_faulty: bool = False, ionq_rewrite: bool = True, check_equiv: bool = True,
               max_equiv_qubits: int = 10, out_dir: str | None = None, tag: str | None = None,
               verbose: bool = True, ionq_levels=DEFAULT_IONQ_LEVELS, keep_circuits: bool = False) -> dict:
    """Rank the profiles for one circuit file. keep_circuits adds result['compiled_circuits'],
    a {(qpu, compile_config): QuantumCircuit} dict kept in memory only (never written to disk)."""
    t_start = time.perf_counter()
    compiled_circuits = {}
    profiles = profiles if profiles is not None else load_all_profiles()
    qc = load_circuit(circuit_path)
    feats = circuit_features(qc)
    circuit_name = os.path.splitext(os.path.basename(circuit_path))[0]

    per_qpu, incompatible, unscorable, all_configs = [], [], [], []
    for prof in profiles:
        reasons = check_compatibility(qc, feats, prof)
        if reasons:
            incompatible.append({"qpu": prof.name, "technology": prof.technology, "reason": "; ".join(reasons)})
            continue
        target = build_target(prof, filter_faulty=filter_faulty)
        rows = []
        for c in compile_all(qc, prof, target, levels, seed, ionq_rewrite, check_equiv, max_equiv_qubits, ionq_levels):
            if keep_circuits:
                compiled_circuits[(prof.name, c.config)] = c.circuit
            row = {"qpu": prof.name, "technology": prof.technology, "compile_config": c.config,
                   "compile_time_s": c.compile_time_s, "equivalence": c.equivalence,
                   "calibration_source": prof.calibration_source, "values_are": prof.values_are}
            if c.circuit is None:
                row.update(status="unscorable", reason=f"compilation failed: {c.error}", ESP=None, log10_ESP=None,
                           esp_time_s=0.0)
            else:
                r = log_esp(c.circuit, prof)
                row.update(status=r["status"], reason=r["reason"], ESP=r["ESP"], log10_ESP=r["log10_ESP"],
                           esp_time_s=r["esp_time_s"])
                if r["status"] != "unscorable":
                    row.update(compiled_depth=r["depth"], gate_count=r["gate_count"], n_1q=r["n_1q"], n_2q=r["n_2q"],
                               est_duration_s=r["duration_s"], duration_excludes_readout=r["duration_excludes_readout"], EF=r["EF"], log10_EF_gates=r["log10_EF_gates"],
                               log10_EF_meas=r["log10_EF_meas"], log10_decay=r["log10_decay"],
                               log10_ESP_valid_part=r["log10_ESP_valid_part"],
                               n_faulty_gate_uses=r["n_faulty_gate_uses"], n_faulty_meas=r["n_faulty_meas"],
                               active_qubits=r["active_qubits"])
            rows.append(row)
        all_configs += rows
        scored = [r for r in rows if r["status"] != "unscorable"]
        if not scored:
            unscorable.append({"qpu": prof.name, "technology": prof.technology,
                               "reason": "; ".join(sorted({r["reason"] for r in rows})) or "no configuration scored",
                               "missing_calibration": prof.missing[:5]})
            continue
        best = max(scored, key=_rank_key)          # best ESP among the tested configurations
        best = dict(best, n_configs_tested=len(rows), n_configs_scored=len(scored))
        per_qpu.append(best)

    per_qpu.sort(key=_rank_key, reverse=True)
    for i, r in enumerate(per_qpu, 1):
        r["rank"] = i
    recommended = per_qpu[0] if per_qpu and per_qpu[0]["status"] != "calibration_zero" else None
    cross_tech = len({r["technology"] for r in per_qpu}) > 1
    result = {
        "circuit": circuit_name, "circuit_path": circuit_path, "features": feats,
        "settings": {"levels": list(levels), "ionq_levels": list(ionq_levels), "seed": seed, "filter_faulty": filter_faulty, "ionq_rewrite": ionq_rewrite,
                     "check_equivalence": check_equiv, "max_equiv_qubits": max_equiv_qubits,
                     "profiles": [os.path.relpath(p.path, os.path.dirname(os.path.dirname(p.path))) for p in profiles],
                     "snapshot_hashes": {p.name: p.data.get("snapshot_hash") for p in profiles}},
        "recommended": recommended["qpu"] if recommended else None,
        "recommendation_note": _note(per_qpu, cross_tech),
        "ranking": per_qpu, "incompatible": incompatible, "unscorable": unscorable, "all_configs": all_configs,
        "selection_time_s": time.perf_counter() - t_start, "run_at": dt.datetime.now().isoformat(timespec="seconds"),
        "note": "All durations and probabilities are estimates from calibration snapshots; nothing was executed.",
    }
    if keep_circuits:
        result["compiled_circuits"] = compiled_circuits
    if out_dir:
        write_results(result, out_dir, tag)
    if verbose:
        print_table(result)
    return result


def _rank_key(r: dict):
    """Descending log-space ESP; calibration zeros (log10 -inf) rank below any finite value."""
    v = r.get("log10_ESP")
    return -math.inf if v is None else v


def _note(per_qpu: list[dict], cross_tech: bool) -> str:
    if not per_qpu:
        return "no scorable device"
    notes = []
    if per_qpu[0]["status"] == "calibration_zero":
        notes.append("every scorable device uses a faulty calibration entry (ESP exactly 0); no recommendation")
    if cross_tech:
        avg = sorted({r["qpu"] for r in per_qpu if r["values_are"] == "average"})
        notes.append(f"cross-technology ranking: {avg} are scored from published device averages, the IBM devices "
                     f"from per-qubit snapshots; compare with the assumptions listed in those profiles")
    return "; ".join(notes)


# ----------------------------------------------------------------------------- output
def _fmt(v, kind):
    if v is None:
        return ""
    if kind == "sci":
        return f"{v:.3e}"
    if kind == "f3":
        return f"{v:.3f}"
    if kind == "f6":
        return f"{v:.6f}"
    if kind == "dur":
        return f"{v * 1e6:.1f} us" if v < 1e-3 else f"{v * 1e3:.2f} ms"
    return str(v)


def print_table(res: dict) -> None:
    f = res["features"]
    print(f"\ncircuit {res['circuit']}: {f['width']} qubits, depth {f['depth']}, {f['gate_count']} gates "
          f"({f['n_2q']} two-qubit), ops {f['ops']}")
    hdr = f"{'rank':>4} {'QPU':<16} {'tech':<15} {'config':<28} {'depth':>6} {'gates':>7} {'2q':>6} " \
          f"{'ESP':>10} {'log10ESP':>10} {'duration':>10} {'compile':>8} {'esp':>8} {'status':<16} {'equiv':<10}"
    print(hdr)
    print("-" * len(hdr))
    for r in res["ranking"]:
        print(f"{r['rank']:>4} {r['qpu']:<16} {r['technology']:<15} {r['compile_config']:<28} "
              f"{_fmt(r.get('compiled_depth'), 'i'):>6} {_fmt(r.get('gate_count'), 'i'):>7} {_fmt(r.get('n_2q'), 'i'):>6} "
              f"{_fmt(r['ESP'], 'sci'):>10} {_fmt(r['log10_ESP'], 'f3'):>10} {_fmt(r.get('est_duration_s'), 'dur'):>10} "
              f"{_fmt(r['compile_time_s'], 'f3'):>7}s {_fmt(r['esp_time_s'], 'f6'):>7}s {r['status']:<16} {r['equivalence']:<10}")
    print(f"recommended: {res['recommended']}" + (f"  ({res['recommendation_note']})" if res["recommendation_note"] else ""))
    if res["incompatible"]:
        print("incompatible:")
        for r in res["incompatible"]:
            print(f"  {r['qpu']:<16} {r['reason']}")
    if res["unscorable"]:
        print("unscorable:")
        for r in res["unscorable"]:
            print(f"  {r['qpu']:<16} {r['reason']}")
    print(f"end-to-end selection time: {res['selection_time_s']:.2f} s (estimates only, nothing executed)")


def write_results(res: dict, out_dir: str, tag: str | None = None) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    stem = res["circuit"] + (f"_{tag}" if tag else "")
    csv_path, json_path = os.path.join(out_dir, stem + "_ranking.csv"), os.path.join(out_dir, stem + ".json")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in res["ranking"]:
            w.writerow({k: r.get(k) for k in COLUMNS})
        for r in res["incompatible"]:
            w.writerow({"qpu": r["qpu"], "technology": r["technology"], "status": "incompatible: " + r["reason"]})
        for r in res["unscorable"]:
            w.writerow({"qpu": r["qpu"], "technology": r["technology"], "status": "unscorable: " + r["reason"]})
    with open(json_path, "w") as f:
        json.dump({k: v for k, v in res.items() if k != "compiled_circuits"}, f, indent=1, default=_json_default)
    return csv_path, json_path


def _json_default(o):
    if isinstance(o, float) and (math.isinf(o) or math.isnan(o)):
        return str(o)
    return str(o)
