import subprocess
import sys
import unittest


class OldNameTests(unittest.TestCase):
    def test_old_commands_and_imports(self):
        for args in (["-m", "agentshield", "--check"],
                     ["-m", "agentshield.ledger", "--help"],
                     ["-m", "agentshield.review", "--help"],
                     ["-c", "import agentshield.api; from agentshield.extended import extended_cases;"
                            "from agentshield import cases, decide, __version__"]):
            with self.subTest(args=args):
                proc = subprocess.run([sys.executable, *args], capture_output=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
