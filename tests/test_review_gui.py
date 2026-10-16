import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import review_gui as gui


class ReviewGUITests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.app=gui.App(Path(self.folder.name))

    def tearDown(self):
        self.app.executor.shutdown(wait=True)
        self.folder.cleanup()

    def test_saved_benchmark_data_is_joined_without_inventing_measurements(self):
        data=self.app.data()
        self.assertEqual(len(data['rows']),160)
        self.assertEqual(sum(bool(r['comparison']) for r in data['rows']),144)
        excluded=next(r for r in data['rows'] if not r['usable_for_generation'])
        self.assertIsNone(excluded['comparison'])
        self.assertEqual(excluded['judge_status'],'not run on this pair')
        pair=next(r for r in data['rows'] if r['task_id']=='Mbpp/126' and r['operator']=='compress_doc')
        self.assertEqual(pair['comparison']['original_usage']['total_tokens'],189)
        self.assertEqual(pair['comparison']['rewritten_usage']['total_tokens'],184)

    def test_review_persists_after_restart_and_keeps_exact_pair(self):
        row=self.app.rows[0]
        body={'task_id':row['task_id'],'operator':row['operator'],'reviewer':'Unit-test fixture','label':'uncertain','notes':'Synthetic persistence test in a temporary directory.'}
        saved=self.app.save_review(body)
        body['notes']='Second revision';self.app.save_review(body)
        reopened=gui.App(Path(self.folder.name))
        try:
            latest=reopened.reviews()[saved['pair_id']]
            self.assertEqual(latest['notes'],'Second revision')
            self.assertEqual(latest['original'],row['original'])
            self.assertEqual(len(gui.read_rows(Path(self.folder.name)/'reviews.jsonl')),2)
        finally:reopened.executor.shutdown(wait=True)

    def test_rejected_pair_and_missing_reviewer_cannot_be_labeled(self):
        row=next(r for r in self.app.rows if r['rewritten'] is None)
        with self.assertRaises(ValueError):self.app.save_review({'task_id':row['task_id'],'operator':row['operator'],'reviewer':'test','label':'equivalent'})
        with self.assertRaises(ValueError):self.app.save_review({'task_id':'Mbpp/126','operator':'identity','reviewer':''})

    def test_custom_run_records_rule_and_model_usage_separately(self):
        key='a'*32
        self.app.jobs[key]={'id':key,'status':'queued','prompt':'Please write a function to return one.\nassert f()==1\n','dataset':'mbpp','operators':['drop_filler','compress_doc'],'results':[]}
        info={'digest':self.app.config['model']['digest']}
        with patch('promptops.ollama_model_info',return_value=info),patch('operators._llm',side_effect=ValueError('mock rejected response')):
            self.app.work(key)
        job=self.app.job(key)
        self.assertEqual(job['status'],'complete')
        self.assertTrue(job['results'][0]['signature_ok'])
        self.assertEqual(job['results'][0]['input_tokens'],0)
        self.assertIn('mock rejected',job['results'][1]['error'])
        self.assertTrue((Path(self.folder.name)/f'experiment-{key}.json').exists())
        with self.assertRaises(ValueError):self.app.job('../../data')

    def test_diff_preserves_exact_text_and_marks_changes(self):
        a='Keep <this> & that.\n';b='Keep <this> & more.\n'
        parts=gui.diff_parts(a,b)
        self.assertEqual(''.join(p['text'] for p in parts['original']),a)
        self.assertEqual(''.join(p['text'] for p in parts['rewritten']),b)
        self.assertTrue(any(p['kind']=='added' for p in parts['rewritten']))
