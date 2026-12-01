#!/usr/bin/env python3
"""Describe paired token changes by observed correctness outcome."""
import argparse
import json
from pathlib import Path

import promptops
from scripts import report


def breakdown(original_rows, rewritten_rows):
    original, rewritten = report._by_task(original_rows), report._by_task(rewritten_rows)
    if original.keys() != rewritten.keys():
        raise ValueError("original and rewritten rows must cover the same tasks")
    groups = {name: [] for name in ("pass_pass", "fail_pass", "pass_fail", "fail_fail")}
    for task in original:
        a, b = original[task], rewritten[task]
        if any(type(row.get("total_tokens")) is not int or row["total_tokens"] < 0 for row in (a, b)):
            raise ValueError("all rows require non-negative total token counts")
        name = f"{'pass' if a['passed'] else 'fail'}_{'pass' if b['passed'] else 'fail'}"
        groups[name].append(b["total_tokens"] - a["total_tokens"])
    return {"tasks": len(original), "interpretation": "descriptive; groups are defined by observed outcomes",
            "groups": {name: {"tasks": len(values), "mean_token_change": sum(values) / len(values) if values else None}
                       for name, values in groups.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--rewritten", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = breakdown(promptops.read_jsonl(args.original), promptops.read_jsonl(args.rewritten))
        promptops.write_json(args.output, result)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
