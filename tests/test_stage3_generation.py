import io
import json
from argparse import Namespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import stage3_generation as generation
from scripts import stage3_judge_smoke as judge_smoke


class GenerationTests(unittest.TestCase):
    def test_system_instruction_mismatch_is_rejected(self):
        args=Namespace(variants=Path('data/week1_qwen_candidates_v3.jsonl'),out=Path('unused'),max_calls=1)
        with patch.object(generation.promptops,'INSTRUCTIONS','mismatched'):
            with self.assertRaisesRegex(ValueError,'system instruction'):
                generation.run(args)

    def test_exact_prompt_reuse_and_pilot_pair(self):
        original='Write a function.\nassert f()==1\n'
        changed='Return one.\nassert f()==1\n'
        rows=[{'task_id':'t','operator':op,'original':original,'rewritten':text,'dataset':'mbpp','error':None,'usable_for_generation':True} for op,text in [('identity',original),('compress_doc',changed),('drop_filler',original)]]
        plan=generation.make_plan(rows)
        self.assertEqual(len(plan),2)
        self.assertEqual(plan[0]['prompt'],original)
        self.assertEqual(plan[1]['prompt'],changed)
        self.assertEqual(len(plan[0]['uses']),5)

    def test_excluded_source_rejected(self):
        with self.assertRaises(ValueError):generation.make_plan([{'error':'excluded'}])

    def test_truncated_response_retains_usage_and_raw_output(self):
        raw={'model':'m','response':'def f():','prompt_eval_count':10,'eval_count':20,'done':True,'done_reason':'length'}
        with patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps(raw).encode())):
            result=generation.generate({'measurement_id':'id','prompt':'task','uses':[]},'m',20)
        self.assertFalse(result['complete']);self.assertTrue(result['truncated'])
        self.assertEqual(result['total_tokens'],30)
        self.assertEqual(result['raw_response'],raw)

    def test_missing_counts_are_error_not_estimate(self):
        raw={'model':'m','response':'def f(): return 1','done':True,'done_reason':'stop'}
        with patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps(raw).encode())):
            result=generation.generate({'measurement_id':'id','prompt':'task','uses':[]},'m',1024)
        self.assertIsNotNone(result['error']);self.assertFalse(result['complete'])
        self.assertIsNone(result['input_tokens'])


class JudgeSmokeTests(unittest.TestCase):
    def test_model_digest_mismatch_is_rejected(self):
        config=Path('data/week1_alignment_config.json')
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'smoke.jsonl'
            paths={'data/stage3_qwen_judge_smoke_v2.jsonl':out,'data/week1_alignment_config.json':config}
            with patch.object(judge_smoke,'Path',side_effect=lambda value: paths[str(value)]), \
                 patch.object(judge_smoke.promptops,'ollama_model_info',return_value={'digest':'mismatched'}):
                with self.assertRaisesRegex(ValueError,'model digest'):
                    judge_smoke.run()


class ComparisonTests(unittest.TestCase):
    def test_reuse_is_explicit_and_truncated_pairs_have_no_delta(self):
        from scripts import stage3_report
        row={'task_id':'t','operator':'identity','dataset':'mbpp','original':'same','rewritten':'same'}
        key=generation.digest('same')
        record={'input_tokens':10,'output_tokens':20,'total_tokens':30,'complete':True,'error':None}
        result=stage3_report.compare(row,{key:record})
        self.assertTrue(result['shared_identical_measurement'])
        self.assertEqual(result['delta_rewritten_minus_original']['total_tokens'],0)
        result=stage3_report.compare(row,{key:{**record,'complete':False,'done_reason':'length'}})
        self.assertFalse(result['comparison_valid'])
        self.assertIsNone(result['delta_rewritten_minus_original'])

    def test_report_refuses_to_overwrite_outputs(self):
        from scripts import stage3_report
        with tempfile.TemporaryDirectory() as directory:
            pairs = Path(directory) / 'pairs.jsonl'
            pairs.write_text('keep me')
            args = Namespace(variants=Path('data/week1_qwen_candidates_v3.jsonl'),
                             generations=Path('data/stage3_qwen_generations_v1.jsonl'),
                             pairs=pairs, summary=Path(directory) / 'summary.json')
            with self.assertRaisesRegex(FileExistsError, 'overwrite'):
                stage3_report.build(args)
