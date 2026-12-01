import io
import json
import unittest

from scripts import calibrate_judge
import judge


def row(number, label):
    original = f"Write a function f{number}(x).\nassert f{number}(1) == 1\n"
    rewritten = original.replace("Write a function", "Implement a function")
    return {"id": judge.pair_id(original, rewritten, "mbpp"), "task_id": f"Mbpp/{number}", "dataset": "mbpp",
            "original": original, "rewritten": rewritten, "label": label, "label_source": "human", "reviewer": "GM"}


class CalibrationTests(unittest.TestCase):
    def test_unspecified_constraints_are_removed_from_comparison(self):
        prompt = json.loads(calibrate_judge._pair_prompt(
            "Task\n", "Input: x\nConstraints: Unspecified.\nOutput: y\n", "mbpp"))
        self.assertEqual(prompt["original"], "Task\n")
        self.assertEqual(prompt["rewritten"], "Input: x\nOutput: y\n")

    def test_split_is_reproducible_and_stratified(self):
        rows = [row(index, label) for index, label in enumerate(["equivalent"] * 6 + ["changed"] * 3 + ["uncertain"] * 3)]
        first = calibrate_judge.split_rows(rows, 19, .3)
        self.assertEqual(first, calibrate_judge.split_rows(rows, 19, .3))
        self.assertEqual(sum(value == "test" for value in first.values()), 4)
        self.assertEqual({first[item["id"]] for item in rows if item["label"] == "changed"}, {"development", "test"})

    def test_two_pass_requires_unanimous_equivalence(self):
        primary = {"verdict": "equivalent", "reason": "same", "original_requirements": ["output"],
                   "rewritten_requirements": ["output"], "changes": [], "counterexample": "", "uncertainties": []}
        audit = {"verdict": "uncertain", "reason": "method wording", "missed_requirements": ["method"], "disagreements": ["unsafe"]}
        replies = [primary, audit]

        def opener(request, timeout):
            reply = replies.pop(0)
            return io.BytesIO(json.dumps({"response": json.dumps(reply), "done_reason": "stop"}).encode())

        decision = calibrate_judge.assess_pair(row(1, "equivalent"), "fixture", opener)
        self.assertEqual(decision["verdict"], "uncertain")
        self.assertFalse(decision["accepted"])

    def test_metrics_expose_false_equivalence(self):
        rows = [row(1, "equivalent"), row(2, "changed")]
        for item, verdict in zip(rows, ("equivalent", "equivalent")):
            item["calibration"] = {"verdict": verdict}
        result = calibrate_judge.metrics(rows)
        self.assertEqual(result["automatic_acceptances"], 2)
        self.assertEqual(result["automatic_acceptance_rate"], 1)
        self.assertEqual(result["automatic_acceptance_precision"], .5)
        self.assertEqual(result["equivalent_recall"], 1)
        self.assertEqual(result["changed_recall"], 0)
        self.assertEqual(result["false_equivalent"], 1)
        self.assertEqual(result["false_acceptance_rate_among_changed"], 1)

