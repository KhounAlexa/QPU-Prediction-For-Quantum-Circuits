"""Validation experiment for the direct-ESP selector: Qiskit Aer noise simulations of the
selector's chosen compilation on every profile, compared with the ESP ranking.

    make_circuits.py    representative 2-10 qubit GHZ, QFT, QAOA and random circuits (QASM 3)
    noise_models.py     compaction, scheduling, Aer noise models (IBM from fake backends, IonQ from
                        the profile figures) and the density-matrix simulation
    run_validation.py   driver: selector -> simulate -> Hellinger fidelity -> rows.csv/summary.json
    analyze.py          ranking agreement metrics and the tables of the report

Nothing here changes the ESP formula or the selector's ranking; see validation_report.md.
"""
