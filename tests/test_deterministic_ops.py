import unittest

from scripts import deterministic_ops as d

PROMPT = '"""\nWrite a python function to find the first digit of a given number.\nassert first_Digit(123) == 1\n"""\n'


class DeterministicOpsTests(unittest.TestCase):
    def test_compress_prefix_strips_and_preserves_code(self):
        out = d.apply_compress_prefix(PROMPT)
        self.assertEqual(out, '"""\nFind the first digit of a given number.\nassert first_Digit(123) == 1\n"""\n')

    def test_guard_passes_through_other_phrasing(self):
        other = PROMPT.replace("Write a python function to find", "Write a function that takes in")
        self.assertEqual(d.apply_compress_prefix(other), other)

    def test_compress_is_idempotent(self):
        once = d.apply_compress_prefix(PROMPT)
        self.assertEqual(d.apply_compress_prefix(once), once)

    def test_scope_limit_appends_once(self):
        once = d.apply_scope_limit(PROMPT)
        self.assertIn("Return only the function, no explanation.", once)
        self.assertEqual(d.apply_scope_limit(once), once)

    def test_format_only_keeps_wording(self):
        out = d.apply_format_only(PROMPT)
        self.assertIn("Write a python function to find", out)
        self.assertIn("Example: assert first_Digit(123) == 1", out)

    def test_build_skips_passthrough_and_assemble_fills_it(self):
        odd = PROMPT.replace("Write a python function to find", "Write a function that takes in")
        source = [{"task_id": "Mbpp/1", "variant_id": "original", "operator": "original", "prompt": PROMPT},
                  {"task_id": "Mbpp/2", "variant_id": "original", "operator": "original", "prompt": odd}]
        variants, review, summary = d.build(source)
        compress = [v for v in variants if v["variant_id"] == "compress_prefix_v1"]
        self.assertEqual([v["task_id"] for v in compress], ["Mbpp/1"])
        self.assertEqual(summary["counts"]["compress_prefix_v1:passthrough"], 1)
        originals = [{"task_id": "Mbpp/1", "passed": True}, {"task_id": "Mbpp/2", "passed": False}]
        generated = [{"task_id": "Mbpp/1", "variant_id": "compress_prefix_v1", "passed": True}]
        merged = d.assemble(originals, generated, "compress_prefix_v1", {"Mbpp/1"})
        self.assertEqual(len(merged), 2)
        self.assertTrue(merged[1]["reused_original"])
        with self.assertRaisesRegex(ValueError, "do not match"):
            d.assemble(originals, [], "compress_prefix_v1", {"Mbpp/1"})

    def test_suffix_controls_and_verb_swap(self):
        self.assertIn(d.NEUTRAL_SENTENCE, d.apply_neutral_suffix(PROMPT))
        self.assertIn("Output code only.", d.apply_paraphrase_suffix(PROMPT))
        self.assertEqual(d.apply_neutral_suffix(d.apply_neutral_suffix(PROMPT)), d.apply_neutral_suffix(PROMPT))
        swapped = d.apply_verb_swap(PROMPT)
        self.assertEqual(swapped, PROMPT.replace("Write a python function", "Implement a function"))
        self.assertEqual(d.apply_verb_swap(swapped), swapped)

    def test_build_can_restrict_operators(self):
        source = [{"task_id": "Mbpp/1", "variant_id": "original", "operator": "original", "prompt": PROMPT}]
        variants, _, summary = d.build(source, ["verb_swap_v1"])
        self.assertEqual({v["variant_id"] for v in variants}, {"verb_swap_v1"})
        self.assertEqual(list(summary["counts"]), ["verb_swap_v1:changed"])

    def test_humaneval_preserves_signature_and_examples_and_records_rejection(self):
        prompt = 'from typing import List\n\ndef example(x: List[int]) -> int:\n    """Return the sum.\n\n    >>> example([1, 2])\n    3\n    """\n'
        source = [{"task_id": "HumanEval/1", "variant_id": "original", "prompt": prompt}]
        variants, review, summary = d.build(source, ["scope_limit_v1", "format_only_v1"], "humaneval_plus")
        self.assertEqual([row["variant_id"] for row in variants], ["scope_limit_v1"])
        self.assertIn(">>> example([1, 2])\n    3", variants[0]["prompt"])
        self.assertEqual(summary["counts"]["format_only_v1:rejected"], 1)
        self.assertEqual(next(row for row in review if row["variant_id"] == "format_only_v1")["reviewer_verdict"], "rejected")


if __name__ == "__main__":
    unittest.main()
