"""Heuristic QPU selection by direct ESP calculation (no ML).

Modules:
    profiles    local JSON QPU profiles and the Qiskit Targets built from them
    circuit_io  OpenQASM 2/3 loading, circuit features, compatibility and equivalence checks
    compile     target-specific compilation configurations (IBM Qiskit O2/O3, IonQ native)
    esp         log-space ESP of a compiled circuit against a profile
    select      ranking, recommendation and result files
    cli         command line entry point
"""
