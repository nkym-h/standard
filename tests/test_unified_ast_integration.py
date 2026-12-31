"""Integration tests for unified structural observations."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_changes import analyze_event


class UnifiedAstIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        subprocess.run(["git", "-C", str(self.repo), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "test@example.invalid"], check=True)

    def commit(self, source):
        (self.repo / "sample.c").write_text(source, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "sample.c"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "test"], check=True)
        return subprocess.check_output(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
            text=True,
        ).strip()

    def test_c_function_body_change(self):
        base = self.commit("int f(){return 1;}\n")
        head = self.commit("int f(){return 2;}\n")
        payload = {
            "before": base,
            "after": head,
            "ref": "refs/heads/main",
            "repository": {"full_name": "example/project"},
        }
        record = analyze_event(self.repo, "push", payload)
        result = record["structural_observations"]["sample.c"]
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["common"]["definitions"]["functions"]["modified"], 1)
        self.assertEqual(result["common"]["structure"]["delta"]["functions"], 0)


if __name__ == "__main__":
    unittest.main()
