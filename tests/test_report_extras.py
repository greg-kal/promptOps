import json
from pathlib import Path
import tempfile
import unittest

import report_extras


def rows(passed):
    return {f"t{i}": {"task_id": f"t{i}", "passed": p, "total_tokens": 10} for i, p in enumerate(passed)}


class FlipOverlapTest(unittest.TestCase):
    def test_counts_rule_flips_shared_with_controls(self):
        baseline = rows([True, True, False, False])
        arms = {
            "scope_limit_v1": rows([False, True, True, False]),   # flips t0, t2
            "neutral_suffix_v1": rows([False, True, False, False]),  # flips t0
        }
        result = report_extras.flip_overlap(baseline, arms)
        self.assertEqual(result["never_flip"], 2)
        self.assertEqual(result["flip_under_any_arm"], 2)
        self.assertEqual(result["tasks_by_number_of_arms_flipping"], {"0": 2, "1": 1, "2": 1})
        self.assertEqual(result["rules"]["scope_limit_v1"],
                         {"flips": 2, "also_flipped_by_a_control": 1, "not_flipped_by_any_control": 1})

    def test_rejects_mismatched_task_sets(self):
        with self.assertRaises(ValueError):
            report_extras.flip_overlap(rows([True, False]), {"scope_limit_v1": rows([True])})


class CostPerCorrectTest(unittest.TestCase):
    def test_divides_total_tokens_by_passes(self):
        analysis = {"tasks": 4, "original_passed": 2, "normalized_passed": 4, "risk_difference": 0.5,
                    "confidence_interval": [0.1, 0.9],
                    "total_tokens": {"original_total": 100, "normalized_total": 120, "difference_total": 20}}
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "analysis.json"
            path.write_text(json.dumps(analysis))
            result = report_extras.cost_per_correct(
                {"analysis": path, "model": "m", "dataset": "d", "variant": "v"})
        self.assertEqual(result["tokens_per_correct"], [50.0, 30.0])
        self.assertAlmostEqual(result["tokens_per_correct_change_pct"], -40.0)
        self.assertAlmostEqual(result["total_token_change_pct"], 20.0)


class SavedEvidenceTest(unittest.TestCase):
    def test_reproduces_reported_flip_counts(self):
        extras = report_extras.build(report_extras.read_json(report_extras.MANIFEST))
        qwen = extras["flip_overlap"]["qwen2.5-coder:14b"]
        self.assertEqual((qwen["never_flip"], qwen["flip_under_any_arm"]), (289, 69))
        groups = extras["humaneval_scope_outcome_breakdown"]["groups"]
        self.assertEqual([groups[g]["tasks"] for g in ("pass_pass", "fail_pass", "pass_fail", "fail_fail")],
                         [120, 12, 7, 22])


if __name__ == "__main__":
    unittest.main()
