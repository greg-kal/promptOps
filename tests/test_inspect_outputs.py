import unittest

from scripts import inspect_outputs


class OutputAnalysisTests(unittest.TestCase):
    def test_invalid_python_is_excluded_from_ast_counts_on_both_sides(self):
        original = {"1": {"generated_code": 'def f():\n    """doc"""\n    pass', "output_tokens": 8},
                    "2": {"generated_code": "def broken(:", "output_tokens": 3}}
        variant = {"1": {"generated_code": "def f():\n    pass", "output_tokens": 4},
                   "2": {"generated_code": '"""module doc"""', "output_tokens": 3}}
        result = inspect_outputs.compare(original, variant)
        self.assertEqual((result["parsed_original"], result["parsed_variant"], result["parsed_pairs"]), (1, 2, 1))
        self.assertEqual(result["docstrings"]["original_mean"], 1)
        self.assertEqual(result["docstrings"]["variant_mean"], 0)
        self.assertEqual(result["lines"]["pairs"], 2)

    def test_rejects_mismatched_or_missing_data(self):
        row = {"generated_code": "pass", "output_tokens": 1}
        with self.assertRaises(ValueError):
            inspect_outputs.compare({"1": row}, {"2": row})
        with self.assertRaises(ValueError):
            inspect_outputs.compare({"1": row}, {"1": {"generated_code": None, "output_tokens": 0}})
