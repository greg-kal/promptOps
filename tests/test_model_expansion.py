import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import promptops
from scripts import agent_chat, model_expansion as expansion


class ModelExpansionTests(unittest.TestCase):
    def test_frozen_inputs_and_unchanged_tasks(self):
        for protocol, expected in (("generate", 2449), ("chat", 44)):
            _, _, jobs = expansion.jobs_for(protocol, "llama3.1:8b")
            self.assertEqual(len(jobs), expected)
        _, _, passthrough = expansion.jobs_for("chat", "gemma2:2b")
        self.assertEqual({r["variant_id"] for r in passthrough}, {"original"})

    def test_humaneval_pairs_match_frozen_prompts(self):
        protocol = expansion.HUMANEVAL_PROTOCOL
        _, arms, jobs = expansion.jobs_for(protocol, expansion.MODELS[0])
        self.assertEqual(arms, ["scope_limit_v1"])
        self.assertEqual(len(jobs), 322)
        baseline = promptops.read_jsonl(expansion.HUMANEVAL_RUN / "baseline.jsonl")
        expected = {row["task_id"]: row["prompt_sha256"] for row in baseline}
        originals = {row["task_id"]: hashlib.sha256(row["prompt"].encode()).hexdigest()
                     for row in jobs if row["variant_id"] == "original"}
        self.assertEqual(originals, expected)
        self.assertEqual({row["task_id"] for row in jobs if row["variant_id"] == arms[0]},
                         set(expected))
        self.assertEqual(expansion.jobs_for(protocol, expansion.MODELS[1])[2], jobs)

    def test_humaneval_excludes_both_arms_if_usage_is_missing(self):
        protocol = expansion.HUMANEVAL_PROTOCOL
        model = expansion.MODELS[0]
        dataset_hash, arms, frozen = expansion.jobs_for(protocol, model)
        task_ids = {frozen[0]["task_id"], next(r["task_id"] for r in frozen if r["task_id"] != frozen[0]["task_id"])}
        jobs = [r for r in frozen if r["task_id"] in task_ids]
        complete = {"generated_code": "pass", "input_tokens": 11, "output_tokens": 7,
                    "total_tokens": 18, "done_reason": "stop"}
        incomplete = {**complete, "input_tokens": None, "output_tokens": None,
                      "total_tokens": None, "done_reason": None}

        def score(rows, arm, folder, *, dataset):
            self.assertEqual(dataset, "humaneval_plus")
            self.assertEqual(len(rows), 1)
            self.assertNotEqual(rows[0]["task_id"], jobs[0]["task_id"])
            return [{**rows[0], "passed": True}]

        with tempfile.TemporaryDirectory() as temp:
            args = SimpleNamespace(protocol=protocol, output=Path(temp), pull=False)
            with (patch.object(promptops, "ollama_model_info", return_value={"digest": expansion.HUMANEVAL_DIGESTS[model]}),
                  patch.object(promptops, "call_ollama", side_effect=[incomplete, complete, complete, complete]),
                  patch.object(expansion, "score", side_effect=score)):
                expansion.run_model(args, model, "humaneval_plus", dataset_hash, arms, jobs)
            summary_file = args.output / protocol / model.replace(":", "-") / "summary.json"
            summary = json.loads(summary_file.read_text())
            self.assertEqual(summary["comparisons"][arms[0]]["tasks"], 1)
            self.assertEqual(summary["incomplete_generations"], [
                {"task_id": jobs[0]["task_id"], "variant_id": jobs[0]["variant_id"], "done_reason": None}
            ])

    def test_interrupted_chat_collection_resumes_without_regenerating(self):
        _, _, jobs = expansion.jobs_for("chat", "llama3.1:8b")
        reply = agent_chat.Reply("def f(): return 3", 11, 7, "stop")
        with tempfile.TemporaryDirectory() as temp:
            args = ("chat", "llama3.1:8b", "digest", "dataset-hash", jobs[:2],
                    Path(temp), agent_chat.system_message("python", "function"))
            with patch.object(agent_chat, "reply", side_effect=[reply, RuntimeError("offline")]):
                with self.assertRaisesRegex(RuntimeError, "offline"):
                    expansion.collect(*args)
            with patch.object(agent_chat, "reply", return_value=reply) as provider:
                rows = expansion.collect(*args)
                provider.assert_called_once()
                self.assertEqual(len(rows), 2)
                self.assertTrue(all(row["total_tokens"] == 18 for row in rows))
                self.assertEqual(provider.call_args.args[0], "llama3.1:8b")
                self.assertEqual(provider.call_args.args[2], agent_chat.PAIRED_OPTIONS)

    def test_empty_completed_answer_is_scored_as_a_failure(self):
        row = {"task_id": "a", "generated_code": "", "total_tokens": 14}
        with tempfile.TemporaryDirectory() as temp:
            scores = expansion.score([row], "original", Path(temp))
            self.assertFalse(scores[0]["passed"])
            self.assertEqual(scores[0]["total_tokens"], 14)

    def test_interrupted_scoring_reuses_completed_batches(self):
        rows = [{"task_id": f"Mbpp/{i}", "variant_id": "original", "generated_code": "pass"}
                for i in range(expansion.SCORE_BATCH_SIZE + 1)]
        evaluated = []

        def evaluate(args, *, show_progress):
            batch = promptops.read_jsonl(args.runs)
            evaluated.append([r["task_id"] for r in batch])
            if len(evaluated) == 2:
                raise KeyboardInterrupt
            promptops.write_jsonl(args.output, [{**r, "passed": True} for r in batch])

        with tempfile.TemporaryDirectory() as temp, patch.object(promptops, "command_evaluate", evaluate):
            folder = Path(temp)
            with self.assertRaises(KeyboardInterrupt):
                expansion.score(rows, "original", folder)
            self.assertTrue((folder / "original-batches" / "0001.jsonl").exists())
            self.assertFalse((folder / "original-canonical.jsonl").exists())
            scores = expansion.score(rows, "original", folder)
            self.assertEqual(evaluated, [[r["task_id"] for r in rows[:-1]],
                                         [rows[-1]["task_id"]], [rows[-1]["task_id"]]])
            self.assertEqual(len(scores), len(rows))
            self.assertTrue((folder / "original-canonical.jsonl").exists())

    def test_score_requires_a_verdict_for_every_record(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = folder / "original-canonical.jsonl"
            path.write_text(json.dumps({"task_id": "a", "passed": None}) + "\n")
            with self.assertRaisesRegex(ValueError, "verdict"):
                expansion.score([{"task_id": "a"}], "original", folder)
            with self.assertRaisesRegex(ValueError, "task set"):
                expansion.score([{"task_id": "b"}], "original", folder)
