#!/usr/bin/env python3
"""Evaluate saved judge decisions against human labels and report measured latency.

Unlabeled pairs support speed reporting only, never accuracy claims. Predictions
are joined by SHA-256 of the exact original/rewritten/dataset tuple. Errors and
uncertain decisions are abstentions; report both coverage and conditional
accuracy. False acceptance (changed labeled equivalent) is reported explicitly.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import mean

import judge
import promptops


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _percentile(values, quantile):
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * quantile
    lower, upper = math.floor(index), math.ceil(index)
    return values[lower] + (values[upper] - values[lower]) * (index - lower)


def evaluate(labels: list[dict], predictions: list[dict]) -> dict:
    references = {}
    for row in labels:
        original, rewritten, dataset = judge.pair_fields(row)
        key = judge.pair_id(original, rewritten, dataset)
        if row.get("id", key) != key or key in references:
            raise ValueError("label set has a wrong pair ID or duplicate pair")
        label = row.get("label")
        if label not in (None, "equivalent", "changed", "uncertain"):
            raise ValueError("labels must be equivalent, changed, uncertain, or null")
        if label is not None and (row.get("label_source") != "human"
                                  or not isinstance(row.get("reviewer"), str) or not row["reviewer"].strip()):
            raise ValueError("gold labels require label_source=human and an identified reviewer")
        references[key] = row
    if not references:
        raise ValueError("empty label set")
    seen, paired = set(), []
    for row in predictions:
        original, rewritten, dataset = judge.pair_fields(row)
        key = judge.pair_id(original, rewritten, dataset)
        decision = row.get("judge", {})
        if key in seen or key not in references or decision.get("pair_id") != key:
            raise ValueError("predictions must be unique, match their pair IDs, and belong to the label set")
        if decision.get("verdict") not in judge.VERDICTS:
            raise ValueError("invalid prediction verdict")
        duration = decision.get("latency_ms")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration < 0:
            raise ValueError("predictions require nonnegative finite latency_ms")
        if decision.get("verdict") == "equivalent" and (decision.get("signature_ok") is not True
                                                         or decision.get("accepted") is not True or decision.get("error")):
            raise ValueError("equivalent prediction must be structurally safe, accepted, and error-free")
        seen.add(key)
        paired.append((references[key], decision))
    gold = [(row, decision) for row, decision in paired if row.get("label") in ("equivalent", "changed")]
    decided = [(row, decision) for row, decision in gold if decision["verdict"] != "uncertain" and not decision.get("error")]
    tp = sum(row["label"] == "equivalent" and d["verdict"] == "equivalent" for row, d in decided)
    tn = sum(row["label"] == "changed" and d["verdict"] == "changed" for row, d in decided)
    fp = sum(row["label"] == "changed" and d["verdict"] == "equivalent" for row, d in decided)
    fn = sum(row["label"] == "equivalent" and d["verdict"] == "changed" for row, d in decided)
    durations = [d["latency_ms"] for _, d in paired]
    by_method = {}
    for method in sorted({d.get("method", "unknown") for _, d in paired}):
        values = [d["latency_ms"] for _, d in paired if d.get("method", "unknown") == method]
        by_method[method] = {"n": len(values), "mean_ms": mean(values), "p50_ms": _percentile(values, .5), "p95_ms": _percentile(values, .95)}
    return {
        "label_pairs": len(references), "predicted_pairs": len(paired), "missing_predictions": len(references) - len(seen),
        "human_binary_labels_total": sum(row.get("label") in ("equivalent", "changed") for row in references.values()),
        "human_binary_labels_evaluated": len(gold),
        "human_uncertain_labels": sum(row.get("label") == "uncertain" for row in references.values()),
        "unlabeled_pairs": sum(row.get("label") is None for row in references.values()),
        "coverage": _ratio(len(decided), len(gold)),
        "conditional_accuracy": _ratio(tp + tn, len(decided)),
        "accuracy_counting_abstentions_as_incorrect": _ratio(tp + tn, len(gold)),
        "equivalence_precision": _ratio(tp, tp + fp),
        "equivalence_recall": _ratio(tp, sum(row["label"] == "equivalent" for row, _ in gold)),
        "equivalence_f1": _ratio(2 * tp, tp + fp + sum(row["label"] == "equivalent" for row, _ in gold)),
        "false_acceptance_rate_among_changed": _ratio(fp, sum(row["label"] == "changed" for row, _ in gold)),
        "confusion": {"true_equivalent": tp, "true_changed": tn, "false_equivalent": fp, "false_changed": fn},
        "abstentions_on_labeled_pairs": len(gold) - len(decided),
        "prediction_errors": sum(bool(d.get("error")) for _, d in paired),
        "speed": {"mean_ms": mean(durations) if durations else None, "p50_ms": _percentile(durations, .5),
                  "p95_ms": _percentile(durations, .95), "by_method": by_method,
                  "note": "Saved per-pair latency; includes model load on the first live call. Shortcuts are separate."},
        "sample_kinds": {kind: sum(row.get("sample_kind", "observed") == kind for row, _ in gold)
                         for kind in sorted({row.get("sample_kind", "observed") for row, _ in gold})},
        "limitations": "Null accuracy means no human-labeled decisions. Synthetic controls do not establish accuracy on real rewrites.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.exists():
            raise FileExistsError(f"refusing to overwrite {args.out}")
        report = evaluate(promptops.read_jsonl(args.labels), promptops.read_jsonl(args.predictions))
        # Exclusive output even if another process races the initial existence check.
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
