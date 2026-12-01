import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import operators
from scripts import build_stage2_report
from scripts import stage2_rewrites


class CollectionTests(unittest.TestCase):
    def test_resume_rejects_model_or_template_mismatch_before_inference(self):
        config=json.loads(Path('data/week1_alignment_config.json').read_text())
        manifest=json.loads(Path('data/sample_manifest.json').read_text())
        task=manifest['task_ids'][0]
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'rows.jsonl'
            out.write_text(json.dumps({'task_id':task,'operator':'identity','operator_version':'wrong','model_digest':config['model']['digest'],'original':'text'})+'\n')
            with patch('promptops.ollama_model_info',return_value={'digest':config['model']['digest']}), patch('promptops.load_dataset',return_value=({task:{'prompt':'text'}},manifest['dataset_hash'])):
                with self.assertRaisesRegex(ValueError,'resume'):
                    stage2_rewrites.collect(out)

    def test_rule_calls_have_no_inference(self):
        with operators.capture_calls() as calls:
            original='Write a function to find a minimum.\nassert minimum(1,2)==1\n'
            self.assertEqual(operators.OPERATORS['identity'].apply(original,'mbpp'),original)
        self.assertEqual(calls,[])

    def test_report_refuses_to_overwrite_any_output(self):
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory) / 'report'
            Path(str(prefix) + '.html').write_text('keep me')
            with self.assertRaisesRegex(FileExistsError, 'overwrite'):
                build_stage2_report.build(Path('data/week1_qwen_variants_v3.jsonl'),
                                          Path('data/week1_unchanged_reviews_v3.jsonl'), prefix)
