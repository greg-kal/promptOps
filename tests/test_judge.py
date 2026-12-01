import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import eval_judge
import judge
from scripts import make_label_set

ROOT = Path(__file__).resolve().parents[1]
ROWS = [json.loads(line) for line in (ROOT / 'data/variants.jsonl').read_text().splitlines()]
ORIGINAL = ROWS[0]['original']
REWRITE = ORIGINAL.replace('Write a python function to find', 'Find')


class JudgeTests(unittest.TestCase):
    def test_identity_shortcut_does_not_call_model(self):
        with patch('judge.call_judge', side_effect=AssertionError('unexpected model call')):
            result = judge.judge_pair(ORIGINAL, ORIGINAL, 'mbpp_plus')
        self.assertTrue(result['accepted'])
        self.assertEqual(result['method'], 'identity')

    def test_structural_rejection_does_not_call_model(self):
        with patch('judge.call_judge', side_effect=AssertionError('unexpected model call')):
            result = judge.judge_pair(ORIGINAL, ORIGINAL.replace('sum(10,15)', 'renamed(10,15)'), 'mbpp_plus')
        self.assertFalse(result['accepted'])
        self.assertEqual(result['verdict'], 'changed')

    def test_equivalent_changed_uncertain_and_error(self):
        for verdict in judge.VERDICTS:
            with patch('judge.call_judge', return_value={'verdict': verdict, 'reason': 'fixture', 'differences': []}):
                result = judge.judge_pair(ORIGINAL, REWRITE, 'mbpp_plus')
            self.assertEqual(result['accepted'], verdict == 'equivalent')
        with patch('judge.call_judge', side_effect=ValueError('bad JSON')):
            result = judge.judge_pair(ORIGINAL, REWRITE, 'mbpp_plus')
        self.assertFalse(result['accepted'])
        self.assertEqual(result['verdict'], 'uncertain')
        self.assertIn('bad JSON', result['error'])

    def test_request_schema_temperature_and_reported_tokens(self):
        def opener(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(payload['model'], 'llama3.1')
            self.assertEqual(payload['format'], judge.SCHEMA)
            self.assertEqual(payload['options']['temperature'], 0)
            self.assertEqual(payload['options']['seed'], 0)
            self.assertIn(judge.JUDGE_VERSION, payload['prompt'])
            self.assertEqual(timeout, 600)
            return io.BytesIO(json.dumps({'response': json.dumps({'verdict': 'equivalent', 'reason': 'Same task.', 'differences': []}), 'prompt_eval_count': 10, 'eval_count': 5}).encode())
        result = judge.call_judge(ORIGINAL, REWRITE, 'mbpp_plus', 'llama3.1', opener)
        self.assertEqual(result['input_tokens'], 10)
        self.assertEqual(result['output_tokens'], 5)

    def test_invalid_and_contradictory_model_responses(self):
        for body in ({'response': 'invalid'}, {'response': '{}'},
                     {'response': json.dumps({'verdict': 'equivalent', 'reason': 'yes', 'differences': ['changed']})},
                     {'response': json.dumps({'verdict': 'changed', 'reason': 'no', 'differences': []})},
                     {'done_reason': 'length', 'response': '{}'}):
            def opener(*args, **kwargs):
                return io.BytesIO(json.dumps(body).encode())
            with self.assertRaises(ValueError):
                judge.call_judge(ORIGINAL, REWRITE, 'mbpp_plus', 'llama3.1', opener)

    def test_label_set_deduplicates_is_reproducible_and_unlabeled(self):
        first = make_label_set.make_label_set(ROWS, 20, 0, 5)
        self.assertEqual(first, make_label_set.make_label_set(ROWS, 20, 0, 5))
        self.assertEqual(len({r['id'] for r in first}), 20)
        self.assertEqual(sum(r['sample_kind'] == 'synthetic_control' for r in first), 5)
        self.assertTrue(all(r['label'] is None and r['reviewer'] is None for r in first))
        self.assertTrue(all('operator' not in r and 'judge' not in r for r in first))

    def test_eval_confusion_abstention_and_no_gold(self):
        labels = make_label_set.make_label_set(ROWS, 4, 0)
        predictions = []
        for index, row in enumerate(labels):
            row.update(label=('equivalent' if index < 2 else 'changed'), label_source='human', reviewer='test-fixture')
            verdict = ('equivalent', 'changed', 'equivalent', 'uncertain')[index]
            predictions.append({**row, 'judge': {'pair_id': row['id'], 'verdict': verdict, 'signature_ok': True,
                                               'accepted': verdict == 'equivalent', 'latency_ms': index + 1, 'method': 'fixture'}})
        report = eval_judge.evaluate(labels, predictions)
        self.assertEqual(report['confusion'], {'true_equivalent': 1, 'true_changed': 0, 'false_equivalent': 1, 'false_changed': 1})
        self.assertEqual(report['coverage'], .75)
        self.assertAlmostEqual(report['conditional_accuracy'], 1/3)
        self.assertEqual(report['false_acceptance_rate_among_changed'], .5)
        for row in labels:
            row.update(label=None, reviewer=None, label_source=None)
        self.assertIsNone(eval_judge.evaluate(labels, predictions)['conditional_accuracy'])

    def test_eval_rejects_fake_gold_and_mismatched_pairs(self):
        labels = make_label_set.make_label_set(ROWS, 1, 0)
        labels[0].update(label='equivalent', label_source='model', reviewer='LLM')
        with self.assertRaises(ValueError):
            eval_judge.evaluate(labels, [])
        labels[0].update(label=None, label_source=None, reviewer=None)
        decision = judge.judge_pair(labels[0]['original'], labels[0]['original'], 'mbpp_plus')
        with self.assertRaises(ValueError):
            eval_judge.evaluate(labels, [{**labels[0], 'judge': {**decision, 'pair_id': 'wrong'}}])

    def test_force_llm_and_bad_inputs(self):
        with patch('judge.call_judge', return_value={'verdict': 'equivalent', 'reason': 'fixture', 'differences': []}) as call:
            judge.judge_pair(ORIGINAL, ORIGINAL, 'mbpp_plus', force_llm=True)
            call.assert_called_once()
        self.assertEqual(judge.judge_pair(ORIGINAL, REWRITE, 'unknown')['verdict'], 'uncertain')
        with self.assertRaises(ValueError):
            make_label_set.make_label_set(ROWS, 100, 0)


if __name__ == '__main__':
    unittest.main()


class JudgeFailureEvidenceTests(unittest.TestCase):
    def test_malformed_response_keeps_raw_usage_and_rejects(self):
        import io
        from unittest.mock import patch
        original='Write a function to add two numbers.\nassert add(1,2)==3\n'
        rewritten=original.replace('Write a function to add','Add')
        body={'response':'not JSON','prompt_eval_count':22,'eval_count':3,'done_reason':'stop'}
        with judge.capture_calls() as calls, patch('judge.urllib.request.urlopen',return_value=io.BytesIO(json.dumps(body).encode())):
            decision=judge.judge_pair(original,rewritten,'mbpp')
        self.assertFalse(decision['accepted'])
        self.assertEqual(decision['verdict'],'uncertain')
        self.assertIsNotNone(decision['error'])
        self.assertEqual(calls[0]['response']['prompt_eval_count'],22)

    def test_network_failure_keeps_error_and_rejects(self):
        from unittest.mock import patch
        import urllib.error
        original='Write a function to add two numbers.\nassert add(1,2)==3\n'
        with judge.capture_calls() as calls, patch('judge.urllib.request.urlopen',side_effect=urllib.error.URLError('offline')):
            decision=judge.judge_pair(original,original.replace('Write a function to add','Add'),'mbpp')
        self.assertFalse(decision['accepted'])
        self.assertEqual(decision['verdict'],'uncertain')
        self.assertIn('offline',calls[0]['error'])
