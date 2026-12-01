#!/usr/bin/env python3
"""Evaluate an already-frozen, human-labeled judge holdout exactly once."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import mean, median
import shutil

from scripts import calibrate_judge
import judge
import promptops


EXPECTED_MODEL = "qwen2.5-coder:14b"
REWRITE_OPERATORS = {"compress_doc", "scope_limit"}
CONTROL_OPERATORS = {"required_complexity_control", "contradictory_return_control"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_labeled_csv(path: Path) -> list[dict]:
    """Read the final occurrence of duplicated review columns from a CSV export."""
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise ValueError("empty label CSV") from exc
        positions = {name: [index for index, value in enumerate(header) if value == name]
                     for name in set(header)}
        required = {"id", "task_id", "dataset", "original", "rewritten", "label",
                    "rationale", "reviewer", "final_label"}
        if missing := required - positions.keys():
            raise ValueError(f"label CSV is missing columns: {sorted(missing)}")
        if any(len(positions[name]) != 1 for name in ("id", "task_id", "dataset", "original", "rewritten", "final_label")):
            raise ValueError("immutable and final-label columns must occur exactly once")
        selected = {name: indexes[-1] for name, indexes in positions.items() if name in required}
        rows = []
        for line_number, values in enumerate(reader, 2):
            if len(values) != len(header):
                raise ValueError(f"label CSV row {line_number} has the wrong number of columns")
            row = {name: values[index] for name, index in selected.items()}
            if row["label"] not in calibrate_judge.VERDICTS or row["final_label"] not in calibrate_judge.VERDICTS:
                raise ValueError(f"invalid label on CSV row {line_number}")
            if row["label"] != row["final_label"]:
                raise ValueError(f"label and final_label conflict on CSV row {line_number}")
            if not row["reviewer"].strip():
                raise ValueError(f"missing reviewer on CSV row {line_number}")
            reviewers = list(dict.fromkeys(values[index].strip() for index in positions["reviewer"]
                                            if values[index].strip()))
            row["reviewer_provenance"] = "".join(reviewers)
            rows.append(row)
    if not rows:
        raise ValueError("empty label CSV")
    return rows


def _unique_by_id(rows: list[dict], description: str) -> dict[str, dict]:
    indexed = {}
    for row in rows:
        key = row.get("id")
        if not isinstance(key, str) or not key or key in indexed:
            raise ValueError(f"{description} has a missing or duplicate ID")
        indexed[key] = row
    return indexed


def validate_integrity(labels_path: Path, source_path: Path, manifest_path: Path) -> tuple[list[dict], list[dict], dict]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("judge_version_to_evaluate_after_labeling") != calibrate_judge.VERSION:
        raise ValueError("frozen judge version differs from the holdout manifest")
    if sha256_file(Path(calibrate_judge.__file__)) != manifest.get("judge_source_sha256"):
        raise ValueError("calibrate_judge.py SHA-256 differs from the holdout manifest")
    if sha256_file(source_path) != manifest.get("source_sha256"):
        raise ValueError("source JSONL SHA-256 differs from the holdout manifest")

    labels = read_labeled_csv(labels_path)
    source = promptops.read_jsonl(source_path)
    label_by_id = _unique_by_id(labels, "label CSV")
    source_by_id = _unique_by_id(source, "source JSONL")
    if set(label_by_id) != set(source_by_id):
        raise ValueError("label CSV and source JSONL have different ID sets")
    if len(labels) != manifest.get("rows") or len({row["task_id"] for row in labels}) != manifest.get("distinct_tasks"):
        raise ValueError("label CSV row or distinct-task count differs from the manifest")
    for key, label in label_by_id.items():
        locked = source_by_id[key]
        if key != judge.pair_id(locked["original"], locked["rewritten"], locked["dataset"]):
            raise ValueError(f"locked source has an invalid pair ID: {key}")
        for field in ("task_id", "dataset", "original", "rewritten"):
            if label[field] != locked.get(field):
                raise ValueError(f"immutable field {field} differs for {key}")
    return labels, source, manifest


def _percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * quantile
    lower, upper = math.floor(index), math.ceil(index)
    return values[lower] + (values[upper] - values[lower]) * (index - lower)


def _prediction(decision: dict, task_id: str, model_digest: str) -> dict:
    calls = [call for call in (decision.get("primary"), decision.get("audit")) if call]
    return {
        "pair_id": decision["pair_id"],
        "task_id": task_id,
        "judge_version": decision["version"],
        "model": decision["model"],
        "model_digest": model_digest,
        "signature_ok": decision["signature_ok"],
        "primary": decision["primary"],
        "audit": decision["audit"],
        "verdict": decision["verdict"],
        "accepted": decision["accepted"],
        "error": decision["error"],
        "input_tokens": sum(call.get("input_tokens") or 0 for call in calls),
        "output_tokens": sum(call.get("output_tokens") or 0 for call in calls),
        "latency_ms": sum(call.get("latency_ms") or 0 for call in calls),
    }


def group_metrics(rows: list[dict]) -> dict:
    base = calibrate_judge.metrics(rows)
    predictions = [row["calibration"] for row in rows]
    latencies = [row["latency_ms"] for row in predictions]
    base["judge_verdict_counts"] = dict(Counter(row["verdict"] for row in predictions))
    base["binary_decision_coverage"] = base.pop("coverage")
    base["false_equivalent_count"] = base.pop("false_equivalent")
    base["false_changed_count"] = base.pop("false_changed")
    base["model_error_count"] = sum(bool(row["error"]) for row in predictions)
    base["latency_ms"] = {
        "mean": mean(latencies) if latencies else None,
        "median": median(latencies) if latencies else None,
        "p95": _percentile(latencies, .95),
    }
    base["input_tokens"] = sum(row["input_tokens"] for row in predictions)
    base["output_tokens"] = sum(row["output_tokens"] for row in predictions)
    return base


def build_report(labels: list[dict], source: list[dict], predictions: list[dict], manifest: dict,
                 labels_sha256: str, model_digest: str) -> dict:
    label_by_id = {row["id"]: row for row in labels}
    source_by_id = {row["id"]: row for row in source}
    merged = [{**label_by_id[prediction["pair_id"]], "operator": source_by_id[prediction["pair_id"]]["operator"],
               "calibration": prediction} for prediction in predictions]
    by_operator = {operator: group_metrics([row for row in merged if row["operator"] == operator])
                   for operator in sorted({row["operator"] for row in merged})}
    overall = group_metrics(merged)
    reviewers = sorted({row.get("reviewer_provenance", row["reviewer"]) for row in labels})
    false_acceptances = overall["false_equivalent_count"]
    accepted_equivalents = overall["confusion"]["true_equivalent"]
    if false_acceptances:
        gate = "fail: at least one human-changed row was automatically accepted"
    elif accepted_equivalents:
        gate = "pass: limited research gate for conservative triage"
    else:
        gate = "safe on this sample but operationally useless"
    changed = sum(row["label"] == "changed" for row in labels)
    return {
        "holdout_version": manifest["version"],
        "judge_version": calibrate_judge.VERSION,
        "model": EXPECTED_MODEL,
        "model_digest": model_digest,
        "temperature": 0,
        "seed": 0,
        "labels_sha256": labels_sha256,
        "source_sha256": manifest["source_sha256"],
        "judge_source_sha256": manifest["judge_source_sha256"],
        "reviewers": reviewers,
        "evidence": "two-person reviewed frozen holdout" if reviewers == ["GM"] else "reviewed frozen holdout",
        "rationales_present": sum(bool(row["rationale"].strip()) for row in labels),
        "label_counts": dict(Counter(row["label"] for row in labels)),
        "groups": {
            "overall": overall,
            "rewrite_candidates": group_metrics([row for row in merged if row["operator"] in REWRITE_OPERATORS]),
            "constructed_changed_risk_controls": group_metrics([row for row in merged if row["operator"] in CONTROL_OPERATORS]),
            "by_source_category": by_operator,
        },
        "go_no_go": gate,
        "zero_false_acceptance_one_sided_95_upper_bound":
            1 - .05 ** (1 / changed) if not false_acceptances and changed else None,
        "policy": "Only unanimous equivalent verdicts are accepted; every other outcome requires human review.",
        "limitations": [
            "The final labels are a two-person review (GM), not proof of semantic equivalence or production readiness.",
            "Constructed controls are reported separately and do not establish performance on natural semantic drift.",
        ],
    }


def evaluate(labels: list[dict], source: list[dict], model_digest: str, assessor=calibrate_judge.assess_pair,
             progress=None) -> list[dict]:
    source_by_id = {row["id"]: row for row in source}
    predictions = []
    for index, label in enumerate(labels, 1):
        locked = source_by_id[label["id"]]
        model_row = {field: locked[field] for field in ("id", "task_id", "dataset", "dataset_hash", "original", "rewritten")}
        prediction = _prediction(assessor(model_row, EXPECTED_MODEL), label["task_id"], model_digest)
        predictions.append(prediction)
        if progress:
            progress(index, len(labels), prediction)
    return predictions


def execute(labels_path: Path, source_path: Path, manifest_path: Path, labeled_copy: Path,
            predictions_path: Path, report_path: Path) -> dict:
    prediction_partial = predictions_path.with_suffix(predictions_path.suffix + ".partial")
    report_partial = report_path.with_suffix(report_path.suffix + ".partial")
    targets = (labeled_copy, predictions_path, report_path, prediction_partial, report_partial)
    if existing := [str(path) for path in targets if path.exists()]:
        raise FileExistsError(f"refusing to overwrite output: {', '.join(existing)}")
    labels, source, manifest = validate_integrity(labels_path, source_path, manifest_path)
    if manifest.get("rewrite_model") != EXPECTED_MODEL:
        raise ValueError("manifest model differs from the frozen evaluation model")
    model_info = promptops.ollama_model_info(EXPECTED_MODEL)
    expected_digest = manifest.get("rewrite_model_digest")
    if model_info.get("digest") != expected_digest:
        raise RuntimeError("model digest differs from the pinned holdout digest")

    labeled_copy.parent.mkdir(parents=True, exist_ok=True)
    with labels_path.open("rb") as source_stream, labeled_copy.open("xb") as destination:
        shutil.copyfileobj(source_stream, destination)
    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    with prediction_partial.open("x", encoding="utf-8") as stream:
        def save_progress(completed, total, prediction):
            stream.write(json.dumps(prediction, ensure_ascii=False) + "\n")
            stream.flush()
            print(f"holdout progress: {completed}/{total}", flush=True)

        predictions = evaluate(labels, source, expected_digest, progress=save_progress)
    report = build_report(labels, source, predictions, manifest, sha256_file(labels_path), expected_digest)
    with report_partial.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    os.replace(prediction_partial, predictions_path)
    os.replace(report_partial, report_path)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--labeled-copy", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = execute(args.labels, args.source, args.manifest, args.labeled_copy,
                         args.predictions, args.report)
        print(json.dumps(report, indent=2))
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
