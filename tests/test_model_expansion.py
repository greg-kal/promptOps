import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import agent_chat, model_expansion as expansion


class ModelExpansionTests(unittest.TestCase):
    def test_frozen_inputs_and_unchanged_tasks(self):
        for protocol, expected in (("generate", 2449), ("chat", 44)):
            _, _, jobs = expansion.jobs_for(protocol, "llama3.1:8b")
            self.assertEqual(len(jobs), expected)
        _, _, passthrough = expansion.jobs_for("chat", "gemma2:2b")
        self.assertEqual({r["variant_id"] for r in passthrough}, {"original"})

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

    def test_score_requires_a_verdict_for_every_record(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = folder / "original-canonical.jsonl"
            path.write_text(json.dumps({"task_id": "a", "passed": None}) + "\n")
            with self.assertRaisesRegex(ValueError, "verdict"):
                expansion.score([{"task_id": "a"}], "original", folder)
            with self.assertRaisesRegex(ValueError, "task set"):
                expansion.score([{"task_id": "b"}], "original", folder)
