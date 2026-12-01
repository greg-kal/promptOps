#!/usr/bin/env python3
"""Verify the final report evidence and replay its statistics offline."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace

from scripts import eval_judge
from scripts import evaluate_frozen_holdout as holdout
from scripts import inspect_outputs
import promptops
from scripts import review_sheet
from scripts.coffe_stress_worker import summarize
from scripts import sensitivity
from scripts import verify_humaneval_artifacts


MANIFEST = Path("data/final_artifact_manifest.json")


def read_json(path):
    return json.loads(Path(path).read_bytes())


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verify_benchmarks(comparisons):
    with tempfile.TemporaryDirectory() as scratch, redirect_stdout(io.StringIO()):
        for index, entry in enumerate(comparisons):
            saved = read_json(entry["analysis"])
            output = Path(scratch) / f"{index}.json"
            promptops.command_analyze(SimpleNamespace(
                original=Path(entry["original"]), normalized=Path(entry["rewritten"]),
                margin=saved["margin"], output=output,
            ))
            require(read_json(output) == saved, f"analysis differs: {entry['analysis']}")


def verify_reviews():
    pilot_labels = promptops.read_jsonl(Path("data/adjudicated_semantic_labels.jsonl"))
    predictions = promptops.read_jsonl(Path("data/week3_qwen_judge_predictions.jsonl"))
    require(sum(r["greg_initial_label"] == r["max_initial_label"] for r in pilot_labels) == 45,
            "pilot reviewer agreement differs")
    pilot_counts = {}
    for saved, field in (("evaluation", "greg_initial_label"),
                         ("evaluation_adjudicated", "targeted_readjudication_prior_label")):
        earlier = [{**row, "label": row.get(field, row["label"])} for row in pilot_labels]
        result = eval_judge.evaluate(earlier, predictions)
        expect = read_json(f"data/week3_qwen_judge_{saved}.json")
        require(result["confusion"] == expect["confusion"], f"pilot {saved} differs")
        pilot_counts[saved] = dict(Counter(row["label"] for row in earlier))

    folder = Path("data/review/compress-prefix-59")
    config = read_json("data/study_config.json")
    agreement, _ = review_sheet.agree(folder, config)
    final, summary = review_sheet.merge(folder, config)
    require(agreement == read_json(folder / "agreement.json"), "prefix agreement differs")
    require(summary == read_json(folder / "summary.json"), "prefix summary differs")
    require(final == promptops.read_jsonl(folder / "final.jsonl"), "prefix final labels differ")

    folder = Path("data/judge-v4-fresh-holdout-v1")
    labels_path = folder / "labels.csv"
    labels, source, freeze = holdout.validate_integrity(labels_path, folder / "source.jsonl", folder / "manifest.json")
    predictions = promptops.read_jsonl(folder / "predictions.jsonl")
    require(Counter(row["pair_id"] for row in predictions) == Counter(row["id"] for row in source),
            "holdout prediction coverage differs")
    rebuilt = holdout.build_report(labels, source, predictions, freeze,
                                   holdout.sha256_file(labels_path), freeze["rewrite_model_digest"])
    require(rebuilt == read_json(folder / "report.json"), "judge v4 report differs")
    return {"pilot_labels": pilot_counts["evaluation_adjudicated"],
            "pilot_labels_after_targeted_review": dict(Counter(row["label"] for row in pilot_labels)),
            "holdout_pairs": len(predictions), "prefix_reviews": agreement["items"]}


def verify_coffe(baseline, rewritten):
    folder = Path("data/confirmatory/humaneval-coffe-stress-v1")
    sample, results, audit = (read_json(folder / name) for name in
                              ("sample.json", "results.json", "reference-check.json"))
    job = read_json(folder / "jobs.json")
    require(job["task_id"] == audit["task_id"] and job["entry_point"] == audit["entry_point"]
            and audit["case"] <= len(job["cases"]), "COFFE replay input differs")
    tasks = results["tasks"]
    require([t["task_id"] for t in tasks] == sample["task_ids"], "COFFE sample differs")
    require({t["task_id"]: len(t["cases"]) for t in tasks} == sample["cases_per_task"],
            "COFFE case counts differ")
    require(summarize(tasks) == results["summary"], "COFFE summary differs")
    disputed = [(t["task_id"], c) for t in tasks for c in t["cases"]
                if c["original"]["status"] != "pass" or c["rewrite"]["status"] != "pass"]
    require(len(disputed) == 1, "COFFE audit requires one flagged case")
    task_id, case = disputed[0]
    require(task_id == audit["task_id"] and case["case"] == audit["case"]
            and case["original"]["status"] == case["rewrite"]["status"] == "wrong_answer",
            "COFFE audit does not match the flagged case")
    answers = audit["observed_in_docker"]
    require(answers == {"reference": {"status": "ok", "answer": True},
                        "original": {"status": "ok", "answer": False},
                        "rewrite": {"status": "ok", "answer": False}}
            and audit["expected_from_task_specification"] is False, "COFFE reference correction differs")
    require(sample["worker_sha256"] == sha256(Path("scripts/coffe_stress_worker.py").read_bytes()).hexdigest(),
            "COFFE worker differs from the archived run")
    ids = set(sample["task_ids"])
    eligible = {row["task_id"] for row in baseline if row["passed"]} & {
        row["task_id"] for row in rewritten if row["passed"]
    }
    require(len(eligible) == sample["eligible_tasks"] and
            promptops.stable_sample(eligible, len(ids), sample["seed"]) == sample["task_ids"],
            "COFFE sample does not match the jointly passing HumanEval+ population")
    tokens = [sum(row["total_tokens"] for row in rows if row["task_id"] in ids)
              for rows in (baseline, rewritten)]
    corrected = {
        arm: results["summary"]["case_outcomes"][arm]["pass"] + 1
        for arm in ("original", "rewrite")
    }
    return {"raw": results["summary"], "case_passes_after_reference_correction": corrected,
            "generation_tokens": tokens,
            "generation_token_change_pct": 100 * (tokens[1] / tokens[0] - 1)}


def verify():
    manifest = read_json(MANIFEST)
    for name, expected in manifest["sha256"].items():
        require(sha256(Path(name).read_bytes()).hexdigest() == expected, f"hash mismatch: {name}")
    verify_benchmarks(manifest["paired_comparisons"])
    folder = verify_humaneval_artifacts.DEFAULT
    verify_humaneval_artifacts.verify(folder)
    baseline = promptops.read_jsonl(folder / "baseline.jsonl")
    rewritten = promptops.read_jsonl(folder / "canonical-evaluated.jsonl")
    require(sensitivity.analyze(baseline, rewritten) == read_json(folder / "sensitivity.json"),
            "HumanEval+ sensitivity differs")
    features = inspect_outputs.compare({r["task_id"]: r for r in baseline},
                                       {r["task_id"]: r for r in rewritten})
    require(features == read_json("data/deterministic/humaneval-qwen-scope-output-features.json")[
        "canonical-evaluated.jsonl"], "HumanEval+ output features differ")
    return {"verified_files": len(manifest["sha256"]),
            "replayed_benchmark_comparisons": len(manifest["paired_comparisons"]),
            "reviews": verify_reviews(), "coffe": verify_coffe(baseline, rewritten)}


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"error: {exc}") from None
