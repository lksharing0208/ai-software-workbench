from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_handoff.py"


class BuildHandoffIdentityTests(unittest.TestCase):
    def test_identity_verified_flag_is_rejected(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--task-id", "TASK-20261203-IDENTITY", "--last-identity-verified"],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("trusted provider/runtime evidence is required", result.stderr)

    def test_next_identity_verified_flag_is_rejected(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--task-id", "TASK-20261203-IDENTITY", "--next-identity-verified"],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("trusted provider/runtime evidence is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
