from pathlib import Path
import tempfile
import unittest

from scripts import review_gui as gui


class ReviewGUITests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = gui.App(Path(self.folder.name))

    def tearDown(self):
        self.folder.cleanup()

    def test_annotation_dataset_contains_only_changed_screened_pairs(self):
        data = self.app.data()
        self.assertEqual(len(data['rows']), 73)
        self.assertEqual(data['reviewers'], ['Greg', 'Max'])
        self.assertTrue(all(row['comparison'] and row['original'] != row['rewritten'] for row in data['rows']))
        pair = next(row for row in data['rows'] if row['task_id'] == 'Mbpp/126' and row['operator'] == 'compress_doc')
        self.assertEqual(pair['comparison']['original_usage']['total_tokens'], 189)
        self.assertEqual(pair['comparison']['rewritten_usage']['total_tokens'], 184)

    def test_reviewer_files_are_separate_and_persist(self):
        row = self.app.data()['rows'][0]
        body = {'task_id': row['task_id'], 'operator': row['operator'], 'reviewer': 'Greg', 'label': 'uncertain', 'notes': 'First pass'}
        saved = self.app.save_review(body)
        body['notes'] = 'Second pass'
        self.app.save_review(body)
        self.app.save_review({**body, 'reviewer': 'Max', 'label': 'equivalent', 'notes': 'Independent review'})

        self.assertEqual(len(gui.read_rows(Path(self.folder.name) / 'reviews-greg.jsonl')), 2)
        self.assertEqual(len(gui.read_rows(Path(self.folder.name) / 'reviews-max.jsonl')), 1)
        reopened = gui.App(Path(self.folder.name))
        self.assertEqual(reopened.reviews('Greg')[saved['pair_id']]['notes'], 'Second pass')
        self.assertEqual(reopened.reviews('Max')[saved['pair_id']]['label'], 'equivalent')

    def test_only_named_reviewers_and_changed_candidates_can_be_saved(self):
        changed = self.app.data()['rows'][0]
        with self.assertRaises(ValueError):
            self.app.save_review({'task_id': changed['task_id'], 'operator': changed['operator'], 'reviewer': 'Other', 'label': 'equivalent'})
        with self.assertRaises(ValueError):
            self.app.save_review({'task_id': 'Mbpp/126', 'operator': 'identity', 'reviewer': 'Greg', 'label': 'equivalent'})
        with self.assertRaises(ValueError):
            self.app.save_review({'task_id': changed['task_id'], 'operator': changed['operator'], 'reviewer': 'Greg', 'label': ''})

    def test_diff_preserves_exact_text_and_marks_changes(self):
        original = 'Keep <this> & that.\n'
        rewritten = 'Keep <this> & more.\n'
        parts = gui.diff_parts(original, rewritten)
        self.assertEqual(''.join(part['text'] for part in parts['original']), original)
        self.assertEqual(''.join(part['text'] for part in parts['rewritten']), rewritten)
        self.assertTrue(any(part['kind'] == 'added' for part in parts['rewritten']))


if __name__ == '__main__':
    unittest.main()
