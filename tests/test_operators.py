"""Offline checks using five original prompts checked into the benchmark inputs."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import operators

ROOT = Path(__file__).resolve().parents[1]


def originals(filename):
    return {row["task_id"]: row["prompt"] for row in
            (json.loads(line) for line in (ROOT / "data" / filename).read_text().splitlines())
            if row["variant_id"] == "original"}


MBPP = originals("paired_variants.jsonl")
HUMAN = originals("confirmatory_humaneval_variants.jsonl")
CASES = [(MBPP["Mbpp/126"], "mbpp_plus"), (MBPP["Mbpp/172"], "mbpp"),
         (HUMAN["HumanEval/0"], "humaneval_plus"),
         (HUMAN["HumanEval/1"], "humaneval"), (HUMAN["HumanEval/10"], "humaneval_plus")]


class OperatorTests(unittest.TestCase):
    def test_identity_is_exact_on_five_real_prompts(self):
        for prompt, dataset in CASES:
            with self.subTest(dataset=dataset):
                self.assertEqual(operators.OPERATORS["identity"].apply(prompt, dataset), prompt)
                self.assertTrue(operators.check_signature_preserved(prompt, prompt, dataset))

    def test_scope_limit_preserves_code_examples_and_is_idempotent(self):
        for prompt, dataset in CASES:
            with self.subTest(dataset=dataset):
                op = operators.OPERATORS["scope_limit"]
                result = op.apply(prompt, dataset)
                self.assertIn("Return only the function, no explanation.", result)
                self.assertTrue(operators.check_signature_preserved(prompt, result, dataset))
                self.assertEqual(op.apply(result, dataset), result)

    def test_filler_on_real_task_with_conversational_wrapper(self):
        original = MBPP["Mbpp/126"]
        wrapped = original.replace("Write a python function to", "Please, could you write a python function to")
        result = operators.OPERATORS["drop_filler"].apply(wrapped, "mbpp")
        self.assertEqual(result, original)
        wrapped = original.replace("Write a python function to", "I want a function that can")
        self.assertIn("Implement a function that can", operators.OPERATORS["drop_filler"].apply(wrapped, "mbpp"))

    def test_imperative_rule_and_already_imperative(self):
        original = MBPP["Mbpp/126"]
        question = original.replace("Write a python function to", "Could you write a python function to").replace("numbers.", "numbers?")
        with patch("scripts.operators._llm", side_effect=AssertionError("unexpected LLM")):
            self.assertEqual(operators.OPERATORS["to_imperative"].apply(question, "mbpp"), original)
            self.assertEqual(operators.OPERATORS["to_imperative"].apply(original, "mbpp"), original)

    def test_complexity_rule_and_idempotence(self):
        original = MBPP["Mbpp/172"]
        op = operators.OPERATORS["complexity_hint"]
        with patch("scripts.operators._llm", side_effect=AssertionError("unexpected LLM")):
            result = op.apply(original, "mbpp")
            self.assertIn("O(n)", result)
            self.assertTrue(operators.check_signature_preserved(original, result, "mbpp"))
            self.assertEqual(op.apply(result, "mbpp"), result)

    def test_signature_check_rejects_code_and_example_changes(self):
        original = HUMAN["HumanEval/0"]
        for result in (original.replace("has_close_elements", "renamed"),
                       original.replace("threshold: float", "threshold: int"),
                       original.replace("from typing import List", "from typing import Tuple"),
                       original.replace("    False", "    True"),
                       original + "    pass\n"):
            self.assertFalse(operators.check_signature_preserved(original, result, "humaneval"))
        helper = HUMAN["HumanEval/10"]
        self.assertFalse(operators.check_signature_preserved(helper, helper.replace("return string ==", "return string !="), "humaneval"))
        mbpp = MBPP["Mbpp/126"]
        self.assertFalse(operators.check_signature_preserved(mbpp, mbpp.replace("sum(10,15)", "other(10,15)"), "mbpp"))
        self.assertFalse(operators.check_signature_preserved(mbpp, mbpp.replace("== 6", "== 7"), "mbpp"))

    def test_llm_rewrites_only_target_prose_and_fallback(self):
        for name in ("compress_doc", "io_spec", "edge_cases", "complexity_hint"):
            original = HUMAN["HumanEval/10"]
            with self.subTest(name=name), patch("scripts.operators._llm", return_value=operators._split(original, "humaneval").text + "\nAdditional wording.") as call:
                result = operators.OPERATORS[name].apply(original, "humaneval")
                self.assertTrue(operators.check_signature_preserved(original, result, "humaneval"))
                self.assertNotIn("def make_palindrome", call.call_args.args[1])
                self.assertNotIn(">>>", call.call_args.args[1])
        question = MBPP["Mbpp/126"].replace("Write a python function to", "What function can").replace("numbers.", "numbers?")
        with patch("scripts.operators._llm", return_value="Find the sum of common divisors of two numbers.") as call:
            operators.OPERATORS["to_imperative"].apply(question, "mbpp")
            call.assert_called_once()

    def test_llm_code_and_delimiter_injection_rejected(self):
        for response in ('def renamed():\n    pass', 'Description\n"""\nimport os', '```python\npass\n```'):
            with patch("scripts.operators._llm", return_value=response):
                with self.assertRaises(ValueError):
                    operators.OPERATORS["compress_doc"].apply(HUMAN["HumanEval/0"], "humaneval")

    def test_ollama_contract(self):
        import io
        def opener(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(payload["model"], "qwen2.5-coder:14b")
            self.assertEqual(payload["options"]["temperature"], 0)
            self.assertEqual(payload["options"]["seed"], 0)
            self.assertIn(operators.TEMPLATE_VERSION, payload["prompt"])
            self.assertEqual(timeout, 600)
            return io.BytesIO(b'{"response":"Find the sum of common divisors of two numbers."}')
        with patch("scripts.operators.urllib.request.urlopen", side_effect=opener):
            result = operators.OPERATORS["compress_doc"].apply(MBPP["Mbpp/126"], "mbpp")
            self.assertTrue(operators.check_signature_preserved(MBPP["Mbpp/126"], result, "mbpp"))

    def test_registry_and_unsupported_dataset(self):
        self.assertEqual(len(operators.OPERATORS), 8)
        for name, op in operators.OPERATORS.items():
            self.assertEqual(name, op.name)
            self.assertIn(op.type, ("rule", "llm"))
            with self.assertRaises(ValueError):
                op.apply("prompt", "unknown")


if __name__ == "__main__":
    unittest.main()


class ConservativeRuleTests(unittest.TestCase):
    def test_filler_does_not_remove_task_literals_or_modal_requirements(self):
        for text in ("Count the word 'please' in the input.",
                     'Return a result if possible; otherwise return None.',
                     'Replace maybe with perhaps in the string.'):
            self.assertEqual(operators._drop_filler(text), text)

    def test_capture_retains_actual_provider_usage(self):
        import io
        response = {'response': 'Find the sum of common divisors of two given numbers.',
                    'prompt_eval_count': 99, 'eval_count': 12, 'done_reason': 'stop'}
        with operators.capture_calls() as calls, patch('scripts.operators.urllib.request.urlopen', return_value=io.BytesIO(json.dumps(response).encode())):
            operators.OPERATORS['compress_doc'].apply(MBPP['Mbpp/126'], 'mbpp')
        self.assertEqual(calls[0]['response']['prompt_eval_count'], 99)
        self.assertEqual(calls[0]['response']['eval_count'], 12)
        self.assertIn(operators.TEMPLATE_VERSION, calls[0]['request']['prompt'])

    def test_capture_keeps_failed_request_visible(self):
        with operators.capture_calls() as calls, patch('scripts.operators.urllib.request.urlopen', side_effect=OSError('offline')):
            with self.assertRaises(OSError):
                operators.OPERATORS['compress_doc'].apply(MBPP['Mbpp/126'], 'mbpp')
        self.assertIn('offline', calls[0]['error'])


class EdgeConventionTests(unittest.TestCase):
    def test_rejects_invented_empty_behavior(self):
        original=MBPP['Mbpp/126']
        prose=operators._split(original,'mbpp').text
        with patch('scripts.operators._llm',return_value=prose+' Edge case: For empty input return None.'):
            with self.assertRaisesRegex(ValueError,'unspecified'):
                operators.OPERATORS['edge_cases'].apply(original,'mbpp')

    def test_keeps_explicit_empty_requirement(self):
        text='Return zero for empty input.'
        operators.validate_additions('edge_cases',text,text+' An empty input returns zero.')
