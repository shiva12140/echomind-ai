#!/usr/bin/env python3
"""
EchoMind AI Master Test Suite Runner
Uses an isolated temporary database so real local data is never touched.
"""
import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

TEMP_DIR = tempfile.mkdtemp(prefix="echomind_test_")
os.environ["ECHOMIND_DB_PATH"] = str(Path(TEMP_DIR) / "test_echomind.db")

sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    print("=" * 60)
    print("🧪 Running EchoMind AI Automated Test Suite (Isolated DB)")
    print("=" * 60)

    try:
        loader = unittest.TestLoader()
        suite = loader.discover(start_dir=str(Path(__file__).parent), pattern="test_*.py")

        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)

        print("\n" + "=" * 60)
        if result.wasSuccessful():
            print(f"✅ ALL {result.testsRun} TESTS PASSED SUCCESSFULLY!")
            print("=" * 60)
            sys.exit(0)
        else:
            print(f"❌ {len(result.failures)} FAILURES, {len(result.errors)} ERRORS.")
            print("=" * 60)
            sys.exit(1)
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
