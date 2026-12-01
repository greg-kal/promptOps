import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import deterministic_ops
import promptops
from scripts import review_sheet as rs

CONFIG = json.loads(Path("data/study_config.json").read_text())


def prompts(count):
    originals = {f"Mbpp/{i}": f'"""\nWrite a function to double {i}.\nassert f({i}) == {2 * i}\n"""\n' for i in range(count)}
    variants = [{"task_id": t, "variant_id": m, "prompt": deterministic_ops.OPERATORS[m](p)}
                for t, p in originals.items() for m in ("compress_prefix_v1", "scope_limit_v1")]
    return originals, variants


class ExportTests(unittest.TestCase):
    def test_sheet_hides_method_and_task(self):
        originals, variants = prompts(4)
        sheet, key = rs.export(originals, variants, ["compress_prefix_v1", "scope_limit_v1"], "mbpp_plus", "hash")
        self.assertEqual(len(sheet), 8)
        self.assertEqual({k for item in sheet for k in item}, {"item_id", "dataset", "original", "rewritten", "rubric_sha256"})
        self.assertNotIn("compress_prefix", json.dumps(sheet))
        self.assertNotIn("Mbpp/", json.dumps(sheet))
        self.assertEqual(set(key["items"]), {item["item_id"] for item in sheet})

    def test_sample_size_and_determinism(self):
        originals, variants = prompts(20)
        first = rs.export(originals, list(variants), ["scope_limit_v1"], "mbpp_plus", "hash", n_per_method=7, seed=3)
        second = rs.export(originals, list(variants), ["scope_limit_v1"], "mbpp_plus", "hash", n_per_method=7, seed=3)
        self.assertEqual(first, second)
        self.assertEqual(len(first[0]), 7)
        self.assertEqual(first[1]["population"]["scope_limit_v1"], {"changed": 20, "sampled": 7})

    def test_changed_rubric_is_refused(self):
        rs.load_rubric(CONFIG)
        with self.assertRaises(ValueError):
            rs.load_rubric({"review": {**CONFIG["review"], "rubric_sha256": "0" * 64}})

    def test_export_checks_both_destinations_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "key.json").write_text("existing")
            with patch("sys.argv", ["review_sheet.py", "export", "--originals", "missing.jsonl",
                                    "--variants", "missing.jsonl", "--methods", "compress_prefix_v1",
                                    "--dataset", "mbpp_plus", "--dir", str(folder)]):
                with self.assertRaises(SystemExit):
                    rs.main()
            self.assertFalse((folder / "sheet.jsonl").exists())


class KappaTests(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(rs.cohen_kappa(list("aabb"), list("abbb")), 0.5)
        self.assertIsNone(rs.cohen_kappa(["a", "a"], ["a", "a"]))


class WorkflowTests(unittest.TestCase):
    def test_label_agree_adjudicate_merge(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            _, digest = rs.load_rubric(CONFIG)
            originals, variants = prompts(3)
            sheet, key = rs.export(originals, variants, ["compress_prefix_v1"], "mbpp_plus", digest)
            promptops.write_jsonl(folder / "sheet.jsonl", sheet)
            promptops.write_json(folder / "key.json", key)
            ids = [item["item_id"] for item in sheet]

            def save(app, item_id, label):
                app.save_review({"item_id": item_id, "label": label, "elapsed_ms": 2000})

            greg, max_ = rs.App(folder, "Greg", CONFIG), rs.App(folder, "Max", CONFIG)
            for item_id in ids:
                save(greg, item_id, "none")
            with self.assertRaisesRegex(ValueError, "Max has 3 of 3"):
                rs.agree(folder, CONFIG)
            for item_id, label in zip(ids, ["none", "minor", "critical"]):
                save(max_, item_id, label)
            save(max_, ids[2], "material")  # the latest label wins
            self.assertEqual(max_.state()["saved"][ids[2]]["label"], "material")
            self.assertNotIn("Greg", json.dumps(max_.state()["items"]))

            result, disagreements = rs.agree(folder, CONFIG)
            self.assertEqual((result["items"], result["disagreements"]), (3, 2))
            self.assertAlmostEqual(result["five_labels"]["raw_agreement"], 1 / 3)
            with self.assertRaisesRegex(ValueError, "2 disagreements"):
                rs.merge(folder, CONFIG)
            promptops.write_jsonl(folder / "disagreements.jsonl", disagreements)
            joint = rs.App(folder, "joint", CONFIG)
            save(joint, ids[1], "none")
            save(joint, ids[2], "uncertain")

            final, summary = rs.merge(folder, CONFIG)
            method = summary["methods"]["compress_prefix_v1"]
            self.assertEqual((method["reviewed"], method["material_for_gate"], method["critical"]), (3, 1, 0))
            self.assertFalse(method["passes_semantic_gate"])
            self.assertEqual(method["n_required"], 93)
            self.assertAlmostEqual(summary["review_time"]["Max"]["total_minutes"], 8000 / 60000)
            self.assertEqual(sorted(r["source"] for r in final), ["adjudicated", "adjudicated", "agreed"])

    def test_bad_labels_and_reviewers_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            _, digest = rs.load_rubric(CONFIG)
            originals, variants = prompts(1)
            sheet, _ = rs.export(originals, variants, ["compress_prefix_v1"], "mbpp_plus", digest)
            promptops.write_jsonl(folder / "sheet.jsonl", sheet)
            with self.assertRaises(ValueError):
                rs.App(folder, "Other", CONFIG)
            app = rs.App(folder, "Greg", CONFIG)
            good = {"item_id": sheet[0]["item_id"], "label": "none", "elapsed_ms": 1}
            for bad in ({"label": "equivalent"}, {"item_id": "x"}, {"elapsed_ms": -1}, {"fields_affected": ["code"]}):
                with self.assertRaises(ValueError):
                    app.save_review({**good, **bad})
            self.assertFalse(app.path.exists())


if __name__ == "__main__":
    unittest.main()
