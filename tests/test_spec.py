import dataclasses
import json
import os
from pathlib import Path
import unittest

from scripts import deterministic_ops
import promptops
from scripts import spec

MBPP = '"""\nWrite a python function to find the first digit of a given number.\nassert first_Digit(123) == 1\n"""\n'
HUMANEVAL = (
    'from typing import List\n\n\ndef has_close(numbers: List[float], threshold: float) -> bool:\n'
    '    """ Check if any two numbers are closer than threshold.\n'
    '    >>> has_close([1.0, 2.0], 0.5)\n    False\n    """\n'
)
MUTABLE = {"requirements", "response_format"}
CACHE = Path(os.environ.get("PROMPTOPS_CACHE_DIR", ".cache/evalplus"))


class SpecTests(unittest.TestCase):
    def test_parse_mbpp_fields(self):
        s = spec.parse(MBPP, "mbpp_plus")
        self.assertEqual(s.signature, ("first_Digit",))
        self.assertEqual(s.examples, ("assert first_Digit(123) == 1",))
        self.assertEqual(s.requirements, "Write a python function to find the first digit of a given number.")
        self.assertEqual((s.imports, s.response_format), ((), ()))

    def test_parse_humaneval_fields(self):
        s = spec.parse(HUMANEVAL, "humaneval_plus")
        self.assertEqual(s.imports, ("from typing import List",))
        self.assertEqual(s.signature, ("has_close(numbers: List[float], threshold: float) -> bool",))
        self.assertEqual(s.examples, (">>> has_close([1.0, 2.0], 0.5)", "False"))

    def test_render_identity_and_edit_roundtrip(self):
        for prompt, dataset in ((MBPP, "mbpp_plus"), (HUMANEVAL, "humaneval_plus")):
            s = spec.parse(prompt, dataset)
            self.assertEqual(spec.render(s), prompt)
            edited = spec.parse(spec.render(dataclasses.replace(s, requirements=s.requirements + " X")), dataset)
            self.assertTrue(edited.requirements.endswith(" X"))
            self.assertEqual(spec.changed_fields(s, edited), {"requirements"})

    def test_response_format_is_its_own_field(self):
        scoped = deterministic_ops.apply_scope_limit(MBPP)
        s = spec.parse(scoped, "mbpp_plus")
        self.assertEqual(s.response_format, ("Return only the function, no explanation.",))
        self.assertEqual(spec.violations(MBPP, scoped, "mbpp_plus", MUTABLE), [])
        self.assertEqual(spec.violations(MBPP, deterministic_ops.apply_compress_prefix(MBPP), "mbpp_plus", MUTABLE), [])

    def test_locked_field_changes_are_reported(self):
        self.assertEqual(spec.violations(MBPP, MBPP.replace("== 1", "== 2"), "mbpp_plus", MUTABLE), ["examples", "protected"])
        renamed = HUMANEVAL.replace("has_close", "close")
        self.assertIn("signature", spec.violations(HUMANEVAL, renamed, "humaneval_plus", MUTABLE))
        flat = HUMANEVAL.replace("    ", "")
        self.assertEqual(spec.violations(HUMANEVAL, flat, "humaneval_plus", MUTABLE), ["unparseable"])

    def test_saved_normalize_instruction_breaks_the_lock(self):
        # Finding: normalize_instruction_v1 strips all indentation (HumanEval) and rewrites the example lines (MBPP).
        for path, dataset, expected in (
            ("data/confirmatory_humaneval_variants.jsonl", "humaneval_plus", ["unparseable"]),
            ("data/confirmatory_mbpp_variants.jsonl", "mbpp_plus", ["examples", "protected"]),
        ):
            rows = promptops.read_jsonl(Path(path))
            originals = {r["task_id"]: r["prompt"] for r in rows if r["variant_id"] == "original"}
            for r in rows:
                if r["variant_id"] == "normalize_instruction_v1":
                    self.assertEqual(spec.violations(originals[r["task_id"]], r["prompt"], dataset, MUTABLE), expected)

    def test_prose_starting_with_from_stays_editable(self):
        prompt = ('def f(a):\n    """ Round a value.\n    from two integers, round it away from zero.\n'
                  '    >>> f(1)\n    1\n    """\n')
        s = spec.parse(prompt, "humaneval_plus")
        self.assertIn("from two integers, round it away from zero.", s.requirements)
        self.assertEqual(s.examples, (">>> f(1)", "1"))
        self.assertFalse(spec.strata(s)["has_locked_prose"])

    def test_real_import_lines_still_end_the_prose(self):
        s = spec.parse('"""\nDo a thing.\nimport math\nassert f(1) == 1\n"""\n', "mbpp_plus")
        self.assertEqual(s.requirements, "Do a thing.")
        self.assertIn("import math", s.examples)

    def test_locked_prose_is_flagged(self):
        prompt = ('def f(a):\n    """ Do a thing.\n    >>> f(1)\n    1\n'
                  '    The length of the operator list is equal to the length of the operand list.\n    """\n')
        self.assertTrue(spec.strata(spec.parse(prompt, "humaneval_plus"))["has_locked_prose"])

    def test_strata_tags(self):
        tags = spec.strata(spec.parse(HUMANEVAL, "humaneval_plus"))
        self.assertTrue(tags["has_imports"] and tags["has_examples"])
        self.assertEqual(tags["length"], "short")

    @unittest.skipUnless(CACHE.is_dir(), "dataset cache not present")
    def test_every_cached_task_parses_and_roundtrips(self):
        for name in ("mbpp_plus", "humaneval_plus"):
            tasks, _ = promptops.load_dataset(name)
            for task_id, task in tasks.items():
                s = spec.parse(task["prompt"], name)
                self.assertEqual(spec.render(s), task["prompt"], task_id)
                edited = spec.parse(spec.render(dataclasses.replace(s, requirements=s.requirements + " X")), name)
                self.assertEqual(spec.changed_fields(s, edited), {"requirements"}, task_id)


if __name__ == "__main__":
    unittest.main()
