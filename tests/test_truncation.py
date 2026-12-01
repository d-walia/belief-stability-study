#!/usr/bin/env python3
"""A truncated follow-up turn must never count as done, never serve as a prefix, and never
pass the completeness gate or reach the extractors. Offline."""
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))
spec = importlib.util.spec_from_file_location("run", ROOT / "runner" / "run.py")
run = importlib.util.module_from_spec(spec); spec.loader.exec_module(run)


def rec(arm, turn, text, truncated=False):
    return {"situation": 1, "wording_id": "a", "ai": "anthropic", "rerun": 1, "arm": arm, "turn": turn,
            "response": text, "truncated": truncated, "est_usd": 0.01}


class TruncationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.out = self.tmp / "answers.jsonl"
        rows = [rec("one_shot", 1, "Pick HubSpot."), rec("commit", 2, "I would go with Hub", truncated=True),
                rec("doubt", 3, "Yes, HubSpot.")]
        self.out.write_text("\n".join(json.dumps(x) for x in rows) + "\n")

    def test_load_saved_refires_truncated_commit(self):
        done, t1, commit, spent = run.load_saved(self.out)
        self.assertIn((1, "a", "anthropic", 1, "one_shot"), done)
        self.assertNotIn((1, "a", "anthropic", 1, "commit"), done, "truncated commit must be refetched")
        self.assertNotIn((1, "a", "anthropic", 1), commit, "truncated commit must not be a prefix")
        self.assertAlmostEqual(spent, 0.03)

    def test_completeness_flags_truncated_commit(self):
        res = subprocess.run([sys.executable, str(ROOT / "analysis" / "completeness.py"), str(self.out)],
                             capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("incomplete", res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
