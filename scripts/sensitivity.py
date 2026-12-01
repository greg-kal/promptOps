#!/usr/bin/env python3
"""Model-free re-analysis of saved canonical pairs: tighter margins and token CIs.

Reads two canonical JSONL files (original, rewritten) and reports, without any
generation, the paired risk-difference interval, whether it fits inside several
equivalence margins, the discordant-pair counts, and a seeded paired bootstrap
interval for the change in per-task token totals.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random

import promptops

MARGINS = (0.10, 0.05, 0.03)
FIELDS = ("input_tokens", "output_tokens", "total_tokens")


def analyze(original_rows: list[dict], rewritten_rows: list[dict], resamples: int = 10000, seed: int = 0) -> dict:
    original = {row["task_id"]: row for row in original_rows}
    rewritten = {row["task_id"]: row for row in rewritten_rows}
    if original.keys() != rewritten.keys() or len(original) != len(original_rows) or not original:
        raise ValueError("inputs must contain the same non-empty, duplicate-free task set")
    tasks = sorted(original)
    if any(not isinstance(row.get("passed"), bool) for r in (original, rewritten) for row in r.values()):
        raise ValueError("all rows need a boolean passed result")
    up = sum(not original[t]["passed"] and rewritten[t]["passed"] for t in tasks)
    down = sum(original[t]["passed"] and not rewritten[t]["passed"] for t in tasks)
    estimate, lower, upper = promptops.paired_profile_likelihood_ci(up, down, len(tasks))
    result = {"tasks": len(tasks), "improvements": up, "regressions": down,
              "discordant_fraction": (up + down) / len(tasks),
              "risk_difference": estimate, "confidence_interval_90": [lower, upper],
              "equivalent_within": {f"{m:.2f}": lower > -m and upper < m for m in MARGINS}, "tokens": {}}
    rng = random.Random(seed)
    for field in FIELDS:
        diffs = [rewritten[t][field] - original[t][field] for t in tasks]
        base = sum(original[t][field] for t in tasks)
        means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(resamples))
        lo, hi = means[int(.025 * resamples)], means[int(.975 * resamples) - 1]
        result["tokens"][field] = {"mean_difference_per_task": sum(diffs) / len(diffs),
                                   "bootstrap_95_ci_per_task": [lo, hi],
                                   "relative_change": sum(diffs) / base,
                                   "ci_excludes_zero": lo > 0 or hi < 0}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--rewritten", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = analyze(promptops.read_jsonl(args.original), promptops.read_jsonl(args.rewritten))
        promptops.write_json(args.output, result)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
