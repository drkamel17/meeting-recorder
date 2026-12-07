#!/usr/bin/env python3
"""
run_tests.py — discover and run the Phase 9 unittest suite, then the
five legacy regression scripts (they are plain scripts, not unittest
modules, so they must be invoked as subprocesses).

Exit code = 0 only if everything passes. Any failure aborts and returns 1.
"""

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent


def run_unittest_suite():
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(REPO_ROOT / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2, buffer=True)
    result = runner.run(suite)
    return result.wasSuccessful()


def run_legacy_scripts():
    scripts = [
        "test_windows_tasks.py",
        "test_recording.py",
        "test_telegram.py",
        "test_meeting_ended.py",
        "test_migration.py",
    ]
    for script in scripts:
        path = REPO_ROOT / script
        if not path.exists():
            print(f"\n❌  Legacy script missing: {script}")
            return False
        print(f"\n{'=' * 60}")
        print(f"Running legacy regression: {script}")
        print(f"{'=' * 60}")
        proc = subprocess.run([sys.executable, str(path)], cwd=REPO_ROOT)
        if proc.returncode != 0:
            print(f"\n❌  {script} exited with code {proc.returncode}")
            return False
    return True


def main():
    print("Running Phase 9 structured unittest suite…")
    ok = run_unittest_suite()
    if not ok:
        print("\n❌  Structured tests FAILED")
        return 1

    print("\n\nRunning legacy regression suites…")
    if not run_legacy_scripts():
        return 1

    print("\n✅  All tests passed (structured + legacy)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
