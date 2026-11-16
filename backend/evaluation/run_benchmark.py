
# backend/evaluation/run_benchmark.py

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

script = (
    BACKEND_DIR
    / "evaluation"
    / "evaluate_retrieval.py"
)

subprocess.run(
    [
        sys.executable,
        str(script)
    ],
    cwd=BACKEND_DIR,
    check=True
)

