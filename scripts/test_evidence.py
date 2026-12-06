"""
test_evidence.py -- Runs a targeted pytest file and records verifiable output in docs/TEST_EVIDENCE.md.
"""
import argparse
import datetime
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(description="Run one test file and write docs/TEST_EVIDENCE.md")
    parser.add_argument("--test", default="tests/test_validators.py", help="Pytest target file")
    args = parser.parse_args()

    ts = datetime.datetime.now().isoformat(timespec="seconds")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", args.test, "-v"],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
    )
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    md = [
        "# Test Execution Evidence",
        "",
        f"- **Timestamp:** `{ts}`",
        f"- **Command:** `py -3.14 -m pytest {args.test} -v`",
        f"- **Exit Code:** `{proc.returncode}`",
        "",
        "## Output",
        "```text",
        out.strip(),
        "```",
        "",
    ]
    out_path = os.path.join(BASE_DIR, "docs", "TEST_EVIDENCE.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Wrote {out_path} (exit={proc.returncode})")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
