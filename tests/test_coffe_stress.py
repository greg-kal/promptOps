import hashlib
import subprocess
import unittest
from unittest.mock import Mock, patch

from scripts.coffe_stress import matched_jobs
from scripts.coffe_stress_worker import attempt, evaluate, summarize


class CoffeStressTests(unittest.TestCase):
    def test_timeout_kills_worker_process_group(self):
        process = Mock(pid=123, returncode=-9)
        process.communicate.side_effect = [subprocess.TimeoutExpired("worker", 0.01), ("", "")]
        task = {"cases": ["[1]"], "entry_point": "f", "reference": "", "original": "", "rewrite": ""}

        with patch("scripts.coffe_stress_worker.subprocess.Popen", return_value=process) as popen, \
             patch("scripts.coffe_stress_worker.os.killpg") as killpg:
            self.assertEqual(attempt(task, "original", 0, 0.01), {"status": "timeout"})

        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        killpg.assert_called_once_with(123, 9)
        self.assertEqual(process.communicate.call_count, 2)

    def test_matches_only_joint_passes_with_exact_prompt_identity(self):
        prompt = "def f(x):\n    "
        original = {"task_id": "HumanEval/1", "passed": True, "generated_code": "base",
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}
        rewritten = {**original, "generated_code": "rewrite"}
        meta = {"dataset": "openai_humaneval", "task_id": "HumanEval/1", "prompt": prompt,
                "final_prompt": "stress key", "entry_point": "f", "canonical_solution": "return x\n"}
        cases = {"stress key": [{"input": "[10]"}]}
        job = matched_jobs([original], [rewritten], [meta], cases)["HumanEval/1"]
        self.assertEqual(job["reference"], "def f(x):\n    return x\n")
        self.assertEqual(job["cases"], ["[10]"])
        self.assertEqual(matched_jobs([original], [{**rewritten, "passed": False}], [meta], cases), {})
        with self.assertRaisesRegex(ValueError, "prompt differs"):
            matched_jobs([original], [rewritten], [{**meta, "prompt": "different"}], cases)

    def test_recognizes_wrong_answer_timeout_and_missing_reference(self):
        task = {
            "task_id": "test",
            "entry_point": "f",
            "cases": ["[random.randint(10, 100)]", "[0]", "[None]"],
            "reference": "def f(x): return x + 1",
            "original": "def f(x): return x + 1",
            "rewrite": "def f(x):\n    while x == 0: pass\n    return x\n",
        }
        evaluated = evaluate(task, 1)
        result = summarize([evaluated])
        self.assertEqual(result["case_outcomes"]["original"], {"pass": 2, "not_evaluated": 1})
        self.assertEqual(result["case_outcomes"]["rewrite"],
                         {"wrong_answer": 1, "timeout": 1, "not_evaluated": 1})
        self.assertEqual(result["reference_unscored"], 1)
        self.assertEqual(result["paired_task_outcomes"]["unscored"], 1)
        scored = {**evaluated, "cases": evaluated["cases"][:2]}
        self.assertEqual(summarize([scored])["paired_task_outcomes"]["original_only"], 1)
