import json
from pathlib import Path
import tempfile
import unittest

from scripts import ledger
from scripts import report

OBJECTIVE = {"material_change_ceiling": 0.05, "one_sided_alpha": 0.05, "max_critical_changes": 0, "total_token_budget": 1000}


def canonical(passes, tokens=(10, 5)):
    return [{"task_id": f"t{i}", "model": "m", "passed": passed, "input_tokens": tokens[0], "output_tokens": tokens[1]}
            for i, passed in enumerate(passes)]


class BoundTests(unittest.TestCase):
    def test_required_sample_sizes(self):
        self.assertEqual([report.n_required(k) for k in range(4)], [59, 93, 124, 153])

    def test_thirty_clean_rows_leave_the_known_bound(self):
        self.assertEqual(round(report.cp_upper(0, 30), 3), 0.095)  # the frozen-holdout figure in the README

    def test_gate(self):
        self.assertTrue(report.gate(0, 59, 0, 900, OBJECTIVE)["eligible"])
        self.assertIn("needs n >= 93", report.gate(1, 59, 0, 900, OBJECTIVE)["reasons"][0])
        self.assertIn("1 critical change(s)", report.gate(0, 59, 1, 900, OBJECTIVE)["reasons"])
        self.assertEqual(report.gate(0, 0, 0, 900, OBJECTIVE)["reasons"], ["no review labels"])
        self.assertIn("budget", report.gate(0, 59, 0, 1001, OBJECTIVE)["reasons"][0])
        self.assertIn("token budget not set", report.gate(0, 59, 0, 1, {**OBJECTIVE, "total_token_budget": None})["reasons"])


class ParetoTests(unittest.TestCase):
    def test_frontier_and_unscored(self):
        axes = {"pass_rate": "max", "total_tokens": "min"}
        points = [{"name": "a", "pass_rate": .8, "total_tokens": 100}, {"name": "b", "pass_rate": .8, "total_tokens": 90},
                  {"name": "c", "pass_rate": .9, "total_tokens": 120}, {"name": "d", "pass_rate": None, "total_tokens": 1}]
        result = report.pareto(points, axes)
        self.assertEqual(result["frontier"], ["b", "c"])
        self.assertEqual(result["dominated"], {"a": ["b"]})
        self.assertEqual(result["unscored"], ["d"])

    def test_equal_points_do_not_dominate_each_other(self):
        points = [{"name": "a", "x": 1}, {"name": "b", "x": 1}]
        self.assertEqual(report.pareto(points, {"x": "max"})["frontier"], ["a", "b"])


class LedgerTests(unittest.TestCase):
    def test_rejects_estimates_and_unknown_stage(self):
        with self.assertRaises(ValueError):
            ledger.row("generation", "m", "x", "t", 1.5, 2)
        with self.assertRaises(ValueError):
            ledger.row("tuning", "m", "x", "t", 1, 2)

    def test_rejected_and_unchanged_proposals_keep_their_cost(self):
        calls = [{"response": {"prompt_eval_count": 40, "eval_count": 10}}, {"response": None}]
        rows = ledger.rows_from_calls(calls, "rewrite", "structured", "m", "t1", "rejected")
        self.assertEqual([r["outcome"] for r in rows], ["rejected", "error"])
        totals = ledger.totals(rows)
        self.assertEqual((totals["by_stage"]["rewrite"], totals["unknown_rows"]), (50, 1))

    def test_append_and_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            ledger.append(path, [ledger.row("search", "s", "m", "t", 3, 4)])
            ledger.append(path, [ledger.row("review", "s", "m", "t", 1, 1)])
            self.assertEqual(ledger.totals(ledger.read(path))["total"], 9)


class CompareTests(unittest.TestCase):
    def test_paired_counts_and_tokens(self):
        result = report.compare(canonical([True, True, False, False]), canonical([True, False, True, True], (9, 5)))
        self.assertEqual((result["improvements"], result["regressions"]), (2, 1))
        self.assertAlmostEqual(result["risk_difference"], 0.25)
        self.assertAlmostEqual(result["token_change"], 14 / 15 - 1)

    def test_rejects_mismatched_tasks(self):
        with self.assertRaises(ValueError):
            report.compare(canonical([True, False]), canonical([True]))

    def test_rejects_incomplete_token_counts(self):
        original = canonical([True, False])
        original[0]["input_tokens"] = None
        with self.assertRaisesRegex(ValueError, "complete"):
            report.compare(original, canonical([True, False]))


class ReplayTests(unittest.TestCase):
    def test_replay_matches_published_readme_numbers(self):
        config = json.loads(Path("data/study_config.json").read_text())
        result = report.replay(config, Path(config["dev_replay"]["prompts"]))
        qwen = result["models"]["qwen2.5-coder:14b"]["variants"]
        self.assertEqual((qwen["compress_prefix_v1"]["passed_rewritten"], round(qwen["compress_prefix_v1"]["token_change"] * 100, 2)), (262, -2.36))
        self.assertEqual((qwen["scope_limit_v1"]["passed_rewritten"], round(qwen["scope_limit_v1"]["token_change"] * 100, 2)), (265, -10.83))
        llama = result["models"]["llama3.1:8b"]["variants"]
        self.assertEqual((llama["scope_limit_v1"]["passed_rewritten"], round(llama["scope_limit_v1"]["token_change"] * 100, 2)), (215, 4.39))
        self.assertTrue(all(not v["gate"]["eligible"] for m in result["models"].values() for v in m["variants"].values()))
        self.assertIn("has_constraints=True", qwen["scope_limit_v1"]["strata"])


if __name__ == "__main__":
    unittest.main()
