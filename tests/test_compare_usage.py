import unittest
from unittest.mock import patch
from scripts import compare_usage


class UsageTests(unittest.TestCase):
    def test_missing_counts_are_never_estimated(self):
        with patch('promptops.call_ollama', return_value={'input_tokens': None, 'output_tokens': 10}):
            with self.assertRaises(ValueError):
                compare_usage.measure('prompt', 'model', 2048)

    def test_truncation_is_not_complete(self):
        response = {'input_tokens': 10, 'output_tokens': 20, 'total_tokens': 30,
                    'done_reason': 'length', 'generated_code': 'def f():'}
        with patch('promptops.call_ollama', return_value=response):
            self.assertFalse(compare_usage.measure('prompt', 'model', 20)['complete'])

    def test_real_counts_are_retained(self):
        response = {'input_tokens': 10, 'output_tokens': 20, 'total_tokens': 30,
                    'done_reason': 'stop', 'generated_code': 'def f(): return 1'}
        with patch('promptops.call_ollama', return_value=response):
            result = compare_usage.measure('prompt', 'model', 2048)
        self.assertTrue(result['complete'])
        self.assertEqual(result['total_tokens'], 30)


class AlignmentTests(unittest.TestCase):
    def test_defaults_match_gregs_checked_in_pilot(self):
        import json
        from pathlib import Path
        from scripts import operators
        import judge
        from scripts import rewrite
        config = json.loads((Path(__file__).resolve().parents[1] / 'data/pilot_config.json').read_text())
        args = compare_usage.parser().parse_args(['--variants', 'input.jsonl', '--out', 'output.jsonl'])
        self.assertEqual(args.model, config['model']['name'])
        self.assertEqual(args.max_output_tokens, config['generation']['max_output_tokens'])
        self.assertEqual(operators.MODEL, args.model)
        self.assertEqual(judge.MODEL, args.model)
        rewrite_args = rewrite.parser().parse_args(['--dataset', 'mbpp'])
        self.assertEqual(rewrite_args.token_model, args.model)


class ScreeningTests(unittest.TestCase):
    def test_explicit_exclusion_is_rejected_before_model_access(self):
        import argparse
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'input.jsonl'
            source.write_text(json.dumps({'original':'Write a function.','rewritten':'Write a function.','dataset':'mbpp','usable_for_generation':False})+'\n')
            args=argparse.Namespace(variants=source,out=Path(folder)/'out.jsonl',max_output_tokens=1024,limit=20)
            with patch('promptops.ollama_model_info',side_effect=AssertionError('must not call model')):
                with self.assertRaises(ValueError):compare_usage.run(args)
