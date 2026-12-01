import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import promptops
from scripts import agent_chat


class ChatTests(unittest.TestCase):
    def invoke(self, argv, stdin="", terminal=False):
        args = promptops.parser().parse_args(["chat", *argv])
        source = io.StringIO(stdin)
        output, errors = io.StringIO(), io.StringIO()
        with patch("sys.stdin", source), patch.object(source, "isatty", return_value=terminal):
            with redirect_stdout(output), redirect_stderr(errors):
                args.run(args)
        return output.getvalue(), errors.getvalue()

    def test_python_dry_run_preserves_rest_and_works_without_backend(self):
        prompt = "Write a function to square n. Explain the result.\ndef square(n): ...\nassert square(3) == 9\n"
        with patch.object(agent_chat, "reply", side_effect=AssertionError):
            output, errors = self.invoke(["--dry-run", "--task", "python"], prompt)
        self.assertEqual(output, "Square n." + prompt.split("square n.", 1)[1])
        self.assertIn("MBPP+", errors)
        self.assertIn("requested tests or explanation", errors)

    def test_passthrough_for_other_tasks_unknown_models_and_quoted_code(self):
        prompt = "Write a function to add two numbers.\n"
        for args in ([], ["--task", "explain"], ["--task", "review"], ["--task", "python", "--model", "other"]):
            with self.subTest(args=args):
                self.assertEqual(self.invoke([*args, "--dry-run"], prompt)[0], prompt)
        quoted = 'def example():\n    """Write a function to return a string."""\n'
        self.assertEqual(self.invoke(["--task", "python", "--dry-run"], quoted)[0], quoted)

    def test_file_and_empty_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "question.txt"
            path.write_text("Explain café.\n", encoding="utf-8")
            self.assertEqual(self.invoke(["--file", str(path), "--dry-run"])[0], "Explain café.\n")
        with self.assertRaisesRegex(ValueError, "nonempty"):
            self.invoke(["--dry-run"], "  ")

    def test_transport_preserves_prose_and_server_configuration(self):
        body = {"message": {"role": "assistant", "content": "A reason.\n```python\nx = 1\n```"}, "done": True}
        with patch.dict(os.environ, PROMPTOPS_OLLAMA_BASE_URL="http://example.invalid:1234/"):
            with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as send:
                output, _ = self.invoke(["--task", "explain", "Why?"])
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "http://example.invalid:1234/api/chat")
        payload = json.loads(request.data)
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["messages"], [
            {"role": "system", "content": agent_chat.TASKS["explain"]},
            {"role": "user", "content": "Why?"},
        ])
        self.assertEqual(output, body["message"]["content"] + "\n")

    def test_interactive_history_success_failure_and_reset(self):
        with patch.object(agent_chat, "reply", side_effect=[agent_chat.Reply("first", 1, 2, "stop"), RuntimeError("offline"),
                                                        agent_chat.Reply("third", 1, 2, "stop"), agent_chat.Reply("fresh", 1, 2, "stop")]) as send:
            output, errors = self.invoke(["--task", "python"],
                "Write a function to count.\nfailed\nWrite a function to explain.\n/reset\nWrite a function to restart.\n/exit\n", True)
        self.assertEqual(output, "first\nthird\nfresh\n")
        self.assertIn("offline", errors)
        self.assertEqual([m["content"] for m in send.call_args_list[2].args[1][1:]],
                         ["Count.", "first", "Write a function to explain."])
        self.assertEqual([m["content"] for m in send.call_args_list[3].args[1][1:]], ["Restart."])

    def test_compare_matches_settings_and_uses_reported_counts(self):
        with patch.object(agent_chat, "reply", side_effect=[
            agent_chat.Reply("a", 12, 23, "stop"), agent_chat.Reply("b", 9, 29, "stop"),
        ]) as send:
            out, err = self.invoke(["--compare", "--task", "python", "--deliver", "function+tests",
                                    "Write a function to count words."])
        first, second = [entry.args for entry in send.call_args_list]
        self.assertEqual(first[2], second[2])
        self.assertEqual(first[1][0], second[1][0])
        self.assertIn("executable tests", first[1][0]["content"])
        self.assertEqual(second[1][-1]["content"], "Count words.")
        self.assertIn("Prepared reply", out)
        self.assertIn("+3 total tokens", err)

    def test_comparison_reuses_unchanged_prompt_and_reports_missing_stats(self):
        with patch.object(agent_chat, "reply", return_value=agent_chat.Reply("a", None, 2, "stop")) as send:
            _, err = self.invoke(["--compare", "Hello"])
        send.assert_called_once()
        self.assertIn("total=unavailable", err)
        self.assertIn("reused original", err)

    def test_invalid_backend_reply_fails_single_request(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b'{"message": {}}')):
            with self.assertRaisesRegex(ValueError, "assistant message"):
                self.invoke(["hello"])
