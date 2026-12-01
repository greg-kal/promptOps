import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts import outcome_breakdown
import promptops
from scripts import report
from scripts import verify_humaneval_artifacts


def row(task, passed, tokens):
    return {"task_id": task, "passed": passed, "input_tokens": 2, "output_tokens": tokens - 2,
            "total_tokens": tokens, "done_reason": "stop", "error": None}


class ArtifactToolTests(unittest.TestCase):
    def test_outcome_groups_and_missing_tokens(self):
        original = [row("a", True, 10), row("b", False, 10), row("c", True, 10)]
        rewritten = [row("a", True, 7), row("b", True, 9), row("c", False, 12)]
        result = outcome_breakdown.breakdown(original, rewritten)
        self.assertEqual(result["groups"]["pass_pass"], {"tasks": 1, "mean_token_change": -3})
        self.assertEqual(result["groups"]["fail_pass"]["mean_token_change"], -1)
        self.assertIsNone(result["groups"]["fail_fail"]["mean_token_change"])
        rewritten[0]["total_tokens"] = None
        with self.assertRaises(ValueError):
            outcome_breakdown.breakdown(original, rewritten)

    def test_verify_accepts_consistent_data_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            before, after = [row("a", True, 10), row("b", False, 12)], [row("a", True, 8), row("b", True, 10)]
            promptops.write_json(folder / "manifest.json", {"task_ids": ["a", "b"]})
            for name, rows in (("baseline.jsonl", before), ("generations.jsonl", after),
                               ("canonical-evaluated.jsonl", after)):
                promptops.write_jsonl(folder / name, rows)
            compared = report.compare(before, after)
            analysis = {"tasks": 2, "original_passed": 1, "normalized_passed": 2,
                        "improvements": compared["improvements"], "regressions": compared["regressions"]}
            for field in ("input_tokens", "output_tokens", "total_tokens"):
                analysis[field] = {"original_total": sum(r[field] for r in before),
                                   "normalized_total": sum(r[field] for r in after)}
            promptops.write_json(folder / "analysis.json", analysis)
            hashes = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                      for name in verify_humaneval_artifacts.REQUIRED}
            promptops.write_json(folder / "artifact-manifest.json", {"sha256": hashes})
            self.assertTrue(verify_humaneval_artifacts.verify(folder)["verified"])
            (folder / "analysis.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify_humaneval_artifacts.verify(folder)


if __name__ == "__main__":
    unittest.main()
