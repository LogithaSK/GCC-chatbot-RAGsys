
# backend/scripts/prepare_chatbot.py

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

STEPS = [
    "validate_faqs.py",
    "build_kb.py",
    "train_retrieval.py",
    "verify_kb.py"
]


def run_step(script_name):
    script = (
        BACKEND_DIR
        / "scripts"
        / script_name
    )

    print("\n" + "=" * 60)
    print("RUNNING:", script_name)
    print("=" * 60)

    result = subprocess.run(
        [
            sys.executable,
            str(script)
        ],
        cwd=BACKEND_DIR,
        check=False
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{script_name} failed."
        )


def main():
    for step in STEPS:
        run_step(step)

    print("\nCHATBOT PREPARATION SUCCESSFUL")


if __name__ == "__main__":
    main()
