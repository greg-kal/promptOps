import unittest

import deterministic_ops as d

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
        merged = d.assemble(originals, generated, "compress_prefix_v1")
        self.assertEqual(len(merged), 2)
        self.assertTrue(merged[1]["reused_original"])


if __name__ == "__main__":
    unittest.main()
