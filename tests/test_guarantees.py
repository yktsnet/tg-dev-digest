import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class GuaranteeListTest(unittest.TestCase):
    def test_guarantee_list_is_up_to_date(self):
        done = subprocess.run(
            [sys.executable, REPO / ".claude/scripts/guarantees.py", "list", "--check"],
            cwd=REPO,
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
