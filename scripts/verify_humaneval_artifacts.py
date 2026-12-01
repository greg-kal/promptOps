#!/usr/bin/env python3
"""Check the frozen HumanEval+ scope-limit artifact offline."""
import argparse
import hashlib
import json
from pathlib import Path

import promptops
from scripts import report

DEFAULT = Path("data/confirmatory/humaneval-scope-qwen-v1")
REQUIRED = {"manifest.json", "baseline.jsonl", "generations.jsonl", "canonical-evaluated.jsonl", "analysis.json"}


def verify(folder):
    manifest = json.loads((folder / "artifact-manifest.json").read_text())
    hashes = manifest["sha256"]
    if not REQUIRED <= hashes.keys():
        raise ValueError("artifact manifest lacks required files")
    for name, expected in hashes.items():
        if Path(name).name != name or hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"artifact hash mismatch: {name}")
    ids_list = json.loads((folder / "manifest.json").read_text())["task_ids"]
    ids = set(ids_list)
    if not ids or len(ids) != len(ids_list):
        raise ValueError("manifest task IDs must be non-empty and unique")
    rows = [promptops.read_jsonl(folder / name) for name in
            ("baseline.jsonl", "generations.jsonl", "canonical-evaluated.jsonl")]
    if any(len(part) != len(ids) or {r["task_id"] for r in part} != ids for part in rows):
        raise ValueError("artifact task IDs do not match the manifest")
    original, generations, rewritten = rows
    for row in original + generations + rewritten:
        if (any(type(row.get(k)) is not int or row[k] < 0 for k in ("input_tokens", "output_tokens", "total_tokens"))
                or row["total_tokens"] != row["input_tokens"] + row["output_tokens"]
                or row.get("error") or row.get("done_reason") != "stop"):
            raise ValueError("incomplete generation or invalid token counts")
    if any(row.get("execution_error_type") or row.get("execution_error") for row in original + rewritten):
        raise ValueError("evaluation contains execution errors")
    summary = report.compare(original, rewritten)
    saved = json.loads((folder / "analysis.json").read_text())
    for actual, expected in (("tasks", "tasks"), ("passed_original", "original_passed"),
                             ("passed_rewritten", "normalized_passed"), ("improvements", "improvements"),
                             ("regressions", "regressions")):
        if summary[actual] != saved[expected]:
            raise ValueError(f"analysis mismatch: {expected}")
    for field in ("input_tokens", "output_tokens", "total_tokens"):
        if (sum(r[field] for r in original) != saved[field]["original_total"] or
                sum(r[field] for r in rewritten) != saved[field]["normalized_total"]):
            raise ValueError(f"analysis mismatch: {field}")
    return {"verified": True, "files": len(hashes), "tasks": len(ids),
            "passed_original": summary["passed_original"], "passed_rewritten": summary["passed_rewritten"],
            "tokens_original": summary["tokens_original"], "tokens_rewritten": summary["tokens_rewritten"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.dir), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
