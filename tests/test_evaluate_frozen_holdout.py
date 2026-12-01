import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import calibrate_judge
from scripts import evaluate_frozen_holdout as holdout
import judge


OPERATORS = ("compress_doc", "scope_limit", "required_complexity_control",
             "contradictory_return_control")


class FrozenHoldoutTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source_path = self.root / "source.jsonl"
        self.labels_path = self.root / "labels.csv"
        self.manifest_path = self.root / "manifest.json"
        self.source = []
        self.labels = []
        for number, operator in enumerate(OPERATORS, 1):
            original = f'"""\nWrite f{number}.\nassert f{number}(1) == 1\n"""\n'
            rewritten = original.replace("Write", "Implement")
            pair_id = judge.pair_id(original, rewritten, "mbpp_plus")
            self.source.append({"id": pair_id, "task_id": f"Mbpp/{number}", "dataset": "mbpp_plus",
                                "dataset_hash": "fixture", "operator": operator,
                                "original": original, "rewritten": rewritten})
            label = "equivalent" if number < 3 else "changed"
            self.labels.append({"id": pair_id, "task_id": f"Mbpp/{number}", "dataset": "mbpp_plus",
                                "original": original, "rewritten": rewritten, "label": label,
                                "rationale": "", "reviewer": "M", "final_label": label})
        self._write_source(self.source)
        self._write_labels(self.labels)
        self._write_manifest()

    def tearDown(self):
        self.temporary.cleanup()

    def _write_source(self, rows):
        self.source_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def _write_labels(self, rows):
        with self.labels_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.labels[0]))
            writer.writeheader()
            writer.writerows(rows)

    def _write_manifest(self, **changes):
        manifest = {
            "version": "fixture-v1",
            "rows": len(self.source),
            "distinct_tasks": len(self.source),
            "judge_version_to_evaluate_after_labeling": calibrate_judge.VERSION,
            "judge_source_sha256": holdout.sha256_file(Path(calibrate_judge.__file__)),
            "source_sha256": hashlib.sha256(self.source_path.read_bytes()).hexdigest(),
            "rewrite_model": holdout.EXPECTED_MODEL,
            "rewrite_model_digest": "pinned",
        }
        manifest.update(changes)
        self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_rejects_duplicate_or_mismatched_ids(self):
        with self.subTest("duplicate"):
            self._write_labels([self.labels[0], *self.labels])
            with self.assertRaisesRegex(ValueError, "duplicate ID"):
                holdout.validate_integrity(self.labels_path, self.source_path, self.manifest_path)
        with self.subTest("mismatch"):
            rows = [dict(row) for row in self.labels]
            rows[0]["id"] = "not-locked"
            self._write_labels(rows)
            with self.assertRaisesRegex(ValueError, "different ID sets"):
                holdout.validate_integrity(self.labels_path, self.source_path, self.manifest_path)

    def test_rejects_immutable_prompt_change(self):
        rows = [dict(row) for row in self.labels]
        rows[0]["rewritten"] += "changed"
        self._write_labels(rows)
        with self.assertRaisesRegex(ValueError, "immutable field rewritten"):
            holdout.validate_integrity(self.labels_path, self.source_path, self.manifest_path)

    def test_rejects_invalid_conflicting_labels_and_missing_reviewer(self):
        for field, value, message in (("label", "bad", "invalid label"),
                                      ("final_label", "changed", "conflict"),
                                      ("reviewer", "", "missing reviewer")):
            with self.subTest(field=field):
                rows = [dict(row) for row in self.labels]
                rows[0][field] = value
                self._write_labels(rows)
                with self.assertRaisesRegex(ValueError, message):
                    holdout.read_labeled_csv(self.labels_path)

    def test_uses_final_duplicate_review_columns(self):
        header = ["id", "task_id", "dataset", "original", "rewritten", "label", "rationale", "reviewer",
                  "label", "rationale", "reviewer", "final_label"]
        row = self.labels[0]
        with self.labels_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerow([row[name] for name in header[:5]] + ["changed", "old", "G",
                            row["label"], row["rationale"], "M", row["final_label"]])
        loaded = holdout.read_labeled_csv(self.labels_path)
        self.assertEqual((loaded[0]["label"], loaded[0]["reviewer"]), ("equivalent", "M"))
        self.assertEqual(loaded[0]["reviewer_provenance"], "GM")

    def test_model_input_excludes_labels_and_operator_metadata(self):
        seen, prompts = [], []
        primary = {"verdict": "equivalent", "reason": "same", "original_requirements": ["output"],
                   "rewritten_requirements": ["output"], "changes": [], "counterexample": "", "uncertainties": []}
        audit = {"verdict": "equivalent", "reason": "same", "missed_requirements": [], "disagreements": []}
        replies = [primary, audit]

        def opener(request, timeout):
            body = json.loads(request.data)
            prompts.append(json.loads(body["prompt"]))
            return io.BytesIO(json.dumps({"response": json.dumps(replies.pop(0)), "done_reason": "stop"}).encode())

        def assessor(row, model):
            seen.append(row)
            return calibrate_judge.assess_pair(row, model, opener)

        holdout.evaluate(self.labels[:1], self.source, "pinned", assessor)
        self.assertEqual(set(seen[0]), {"id", "task_id", "dataset", "dataset_hash", "original", "rewritten"})
        self.assertTrue(all(not ({"label", "final_label", "reviewer", "rationale", "operator"} & row.keys()) for row in seen))
        self.assertEqual(set(prompts[0]), {"version", "dataset", "original", "rewritten"})
        self.assertEqual(set(prompts[1]), {"version", "dataset", "original", "rewritten", "primary_review"})

    def test_grouping_and_confusion_metrics(self):
        verdicts = ("equivalent", "changed", "equivalent", "uncertain")
        predictions = []
        for row, verdict in zip(self.source, verdicts):
            predictions.append({"pair_id": row["id"], "task_id": row["task_id"],
                                "judge_version": calibrate_judge.VERSION, "model": holdout.EXPECTED_MODEL,
                                "model_digest": "pinned", "signature_ok": True, "primary": None, "audit": None,
                                "verdict": verdict, "accepted": verdict == "equivalent", "error": None,
                                "input_tokens": 2, "output_tokens": 1, "latency_ms": 10})
        manifest = json.loads(self.manifest_path.read_text())
        report = holdout.build_report(self.labels, self.source, predictions, manifest, "labels", "pinned")
        overall = report["groups"]["overall"]
        self.assertEqual(overall["confusion"], {"true_equivalent": 1, "true_changed": 0,
                                                "false_equivalent": 1, "false_changed": 1})
        self.assertEqual(overall["binary_decision_coverage"], .75)
        self.assertEqual(report["groups"]["rewrite_candidates"]["rows"], 2)
        self.assertEqual(report["groups"]["constructed_changed_risk_controls"]["rows"], 2)

    def test_output_overwrite_protection_precedes_inference(self):
        predictions = self.root / "predictions.jsonl"
        predictions.write_text("occupied", encoding="utf-8")
        with patch("scripts.evaluate_frozen_holdout.promptops.ollama_model_info") as preflight:
            with self.assertRaisesRegex(FileExistsError, "refusing to overwrite"):
                holdout.execute(self.labels_path, self.source_path, self.manifest_path,
                                self.root / "copy.csv", predictions, self.root / "report.json")
        preflight.assert_not_called()

    def test_model_or_judge_hash_mismatch_stops_before_inference(self):
        with self.subTest("judge hash"):
            self._write_manifest(judge_source_sha256="wrong")
            with self.assertRaisesRegex(ValueError, "calibrate_judge.py"):
                holdout.validate_integrity(self.labels_path, self.source_path, self.manifest_path)
        with self.subTest("model digest"):
            self._write_manifest()
            with patch("scripts.evaluate_frozen_holdout.promptops.ollama_model_info", return_value={"digest": "wrong"}), \
                    patch("scripts.evaluate_frozen_holdout.evaluate") as inference:
                with self.assertRaisesRegex(RuntimeError, "model digest"):
                    holdout.execute(self.labels_path, self.source_path, self.manifest_path,
                                    self.root / "copy.csv", self.root / "predictions.jsonl", self.root / "report.json")
            inference.assert_not_called()


if __name__ == "__main__":
    unittest.main()
