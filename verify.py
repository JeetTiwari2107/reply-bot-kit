"""Run the local keyless regression checks."""

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate", action="store_true", help="include the held-out quality gate")
    args = parser.parse_args()
    commands = [
        [sys.executable, "-B", "-m", "unittest", "discover"],
        ["node", "--check", "static/app.js"],
        ["node", "--test", "test_chat_ui.js"],
    ]
    if args.evaluate:
        commands.append([sys.executable, "-B", "evaluate.py"])
    for command in commands:
        print(" ".join(command), flush=True)
        try:
            result = subprocess.run(command, cwd=ROOT, check=False)
        except FileNotFoundError:
            print("Node.js is required for the browser script checks.", file=sys.stderr)
            return 1
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
