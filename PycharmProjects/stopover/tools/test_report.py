#!/usr/bin/env python3
"""Run the test suites and write docs/implementation/Test-Report.txt.

Run:  python tools/test_report.py            (unit + integration + coverage)
      python tools/test_report.py --e2e      (additionally the browser test; needs Playwright + Chromium)
"""
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "implementation" / "Test-Report.txt"


def run(cmd, env=None):
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**os.environ, **(env or {})})
    return f"$ {' '.join(cmd)}\n{proc.stdout}{proc.stderr}\n(exit code {proc.returncode})\n"


def main():
    parts = [f"StopOver - test report, created {dt.datetime.now():%Y-%m-%d %H:%M}\n" + "=" * 70 + "\n"]
    parts.append("1. Unit, integration and flow tests with coverage\n" + "-" * 70)
    parts.append(run([sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider",
                      "--cov=trips", "--cov=pois", "--cov-report=term-missing"]))
    if "--e2e" in sys.argv:
        parts.append("2. Browser end-to-end test (Playwright, Chromium)\n" + "-" * 70)
        parts.append(run([sys.executable, "-m", "pytest", "-m", "e2e", "-v", "-p", "no:cacheprovider"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"written {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
