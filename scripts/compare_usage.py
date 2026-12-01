#!/usr/bin/env python3
"""Generate paired original/rewrite completions and record real Ollama usage.

This independent-pair runner is retained for separate experiments. The full
Stage 3 workflow uses stage3_generation.py for pinned, resumable exact-text
measurement reuse and raw-response retention.

No tokenizer estimates and no one-token probes. Generated code is saved, never
executed. Semantic equivalence and generated-code correctness require separate
evaluation. Existing files are never overwritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import time

from scripts import operators
import promptops

VERSION = "paired-usage-v1"


def measure(prompt, model, budget):
    started = time.monotonic()
    result = promptops.call_ollama(prompt, model, budget)
    for key in ("input_tokens", "output_tokens"):
        count = result.get(key)
        if type(count) is not int or count < 0:
            raise ValueError(f"Ollama returned no valid {key}; estimates are forbidden")
    result["latency_ms"] = round((time.monotonic() - started) * 1000)
    result["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
    result["complete"] = result.get("done_reason") == "stop"
    return result


def run(args):
    if args.out.exists():
        raise FileExistsError(f"refusing to overwrite {args.out}")
    if args.max_output_tokens < 1 or args.limit < 1:
        raise ValueError("limit and output budget must be positive")
    rows = [json.loads(line) for line in args.variants.read_text().splitlines() if line.strip()]
    selected = []
    seen = set()
    for row in rows:
        original, rewritten = row.get("original"), row.get("rewritten")
        if not isinstance(original, str) or not isinstance(rewritten, str):
            raise ValueError("input contains missing/failed prompts; explicitly filter failures first")
        if row.get("error") or row.get("usable_for_generation") is False or not operators.check_signature_preserved(original, rewritten, row["dataset"]):
            raise ValueError("input contains failed or structurally unsafe rewrites")
        key = (row["task_id"], row["operator"])
        if key in seen:
            raise ValueError(f"duplicate task/operator: {key}")
        seen.add(key)
        if not args.changed_only or original != rewritten:
            selected.append(row)
    selected = selected[:args.limit]
    if not selected:
        raise ValueError("no matching pairs")
    info = promptops.ollama_model_info(args.model)
    if args.expected_model_digest and args.expected_model_digest != info["digest"]:
        raise ValueError("model digest differs from the expected digest")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(0)
    with args.out.open("x") as stream:
        for index, row in enumerate(selected, 1):
            order = ["original", "rewritten"]
            rng.shuffle(order)
            result = {"version": VERSION, "task_id": row["task_id"],
                      "operator": row["operator"], "dataset": row["dataset"],
                      "dataset_hash": row.get("dataset_hash"),
                      "operator_version": row.get("operator_version"),
                      "model": args.model, "model_digest": info["digest"],
                      "generation_config": {"system": promptops.INSTRUCTIONS,
                          "temperature": 0, "seed": 0, "num_predict": args.max_output_tokens},
                      "call_order": order, "text_changed": row["original"] != row["rewritten"],
                      "measurement": "live Ollama provider counts; two independent full generations",
                      "scope": "code generation only; excludes rewrite and judge usage",
                      "correctness": "not evaluated", "error": None}
            for side in order:
                try:
                    result[side] = {"prompt": row[side], **measure(row[side], args.model, args.max_output_tokens)}
                except Exception as exc:
                    result[side] = {"error": f"{type(exc).__name__}: {exc}"}
                    result["error"] = "one or more generation calls failed"
            valid = not result["error"] and all(result[side]["complete"] for side in order)
            result["comparison_valid"] = valid
            result["delta_rewritten_minus_original"] = {
                key: result["rewritten"][key] - result["original"][key]
                for key in ("input_tokens", "output_tokens", "total_tokens")
            } if valid else None
            stream.write(json.dumps(result) + "\n")
            stream.flush()
            print(f"Measured {index}/{len(selected)} pairs; complete={valid}", flush=True)
    return args.out


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--variants", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", default=promptops.DEFAULT_MODEL)
    p.add_argument("--expected-model-digest")
    p.add_argument("--limit", type=int, default=20, help="maximum number of variant pairs")
    p.add_argument("--changed-only", action="store_true")
    p.add_argument("--max-output-tokens", type=int, default=1024,
                   help="matches Greg's checked-in pilot and confirmatory configurations")
    return p


if __name__ == "__main__":
    run(parser().parse_args())
