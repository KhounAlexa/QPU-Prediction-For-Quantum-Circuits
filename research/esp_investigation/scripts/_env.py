"""Path bootstrap for the research scripts: repository root (production modules) and this
directory (pilot modules) on sys.path; working directory = repository root."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RESULTS = os.path.join(HERE, "..", "results")
for p in (HERE, ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(ROOT)
