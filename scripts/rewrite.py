#!/usr/bin/env python3
"""Generate operator variants using promptops' pinned dataset loader.

Token counts are Ollama provider-reported prompt_eval_count, obtained through
promptops.call_ollama with a one-token output budget. They include the harness's
system instruction and model template, not just the description. The optional --token-counting cl100k_base mode uses tiktoken to estimate
prompt-text tokens only (no system instruction or model template). These are
not Ollama/Llama token counts; this mode was authorized for the rule-only smoke run. Identical prompts share a count within this run. Counting
requires a running Ollama server and an installed model (default: qwen2.5-coder:14b).

The JSONL includes the harness-required task_id, variant_id, operator, and prompt
fields alongside research fields. prompt equals rewritten; failed operators use
null, making those rows unsuitable for harness generation until filtered out.
Operator exceptions are recorded rather than silently replaced with identity.
The output is created exclusively: existing files are never overwritten.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from scripts import operators
import promptops

DATASET_NAMES = {"mbpp": "mbpp_plus", "humaneval": "humaneval_plus"}
OPERATOR_VERSION = operators.TEMPLATE_VERSION


def selected_operators(value: str) -> list[operators.Operator]:
    names = list(operators.OPERATORS) if value == "all" else [name.strip() for name in value.split(",")]
    unknown = set(names) - operators.OPERATORS.keys()
    if unknown or not names:
        raise ValueError(f"unknown operators: {', '.join(sorted(unknown))}; available: {', '.join(operators.OPERATORS)}")
    if len(set(names)) != len(names):
        raise ValueError("operator list contains duplicates")
    return [operators.OPERATORS[name] for name in names]


class TokenCounter:
    def __init__(self, model: str, method: str = "ollama"):
        self.model = model
        self.method = method
        self.encoding = None
        if method == "cl100k_base":
            try:
                import tiktoken
            except ImportError:
                raise RuntimeError("cl100k_base estimates require: python -m pip install tiktoken") from None
            self.encoding = tiktoken.get_encoding("cl100k_base")
        self.cache: dict[str, int] = {}

    def count(self, prompt: str) -> int:
        if prompt not in self.cache:
            if self.encoding is not None:
                count = len(self.encoding.encode(prompt, disallowed_special=()))
            else:
                result = promptops.call_ollama(prompt, self.model, max_output_tokens=1)
                count = result["input_tokens"]
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise RuntimeError("Ollama did not report a valid prompt_eval_count")
            self.cache[prompt] = count
        return self.cache[prompt]


def run(args) -> list[dict]:
    if args.limit < 1:
        raise ValueError("--limit must be positive")
    if args.out.exists():
        raise FileExistsError(f"refusing to overwrite {args.out}")
    chosen = selected_operators(args.operators)
    dataset = DATASET_NAMES[args.dataset]
    tasks, dataset_hash = promptops.load_dataset(dataset)
    # Same deterministic sampling utility as the harness; seed 0 is fixed here.
    task_ids = promptops.stable_sample(tasks, min(args.limit, len(tasks)), seed=0)
    model_info = promptops.ollama_model_info(args.token_model) if args.token_counting == "ollama" else None
    counter = TokenCounter(args.token_model, args.token_counting)
    rows = []
    token_failures = 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        for index, task_id in enumerate(task_ids, 1):
            original = tasks[task_id]["prompt"]
            orig_tokens, original_error = None, None
            try:
                orig_tokens = counter.count(original)
            except Exception as exc:
                original_error = f"{type(exc).__name__}: {exc}"
            for operator in chosen:
                rewritten, signature_ok, error = None, False, None
                try:
                    rewritten = operator.apply(original, dataset)
                    signature_ok = operators.check_signature_preserved(original, rewritten, dataset)
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                new_tokens, token_error = None, original_error
                if rewritten is not None:
                    try:
                        new_tokens = counter.count(rewritten)
                    except Exception as exc:
                        token_error = "; ".join(filter(None, (token_error, f"{type(exc).__name__}: {exc}")))
                row = {
                    "task_id": task_id, "dataset": dataset,
                    "dataset_hash": dataset_hash,
                    "operator": operator.name, "operator_version": OPERATOR_VERSION,
                    "variant_id": f"{operator.name}_{OPERATOR_VERSION}",
                    "prompt": rewritten, "original": original, "rewritten": rewritten,
                    "orig_tokens": orig_tokens, "new_tokens": new_tokens,
                    "signature_ok": signature_ok, "error": error,
                    "token_error": token_error,
                    "token_method": ("Ollama prompt_eval_count via promptops.call_ollama; num_predict=1"
                                     if model_info else "tiktoken cl100k_base estimate; prompt text only"),
                    "token_model": args.token_model if model_info else None,
                    "token_model_digest": model_info["digest"] if model_info else None,
                }
                token_failures += token_error is not None
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                rows.append(row)
            print(f"Rewrote {index}/{len(task_ids)} tasks", file=sys.stderr, flush=True)
    print("operator | n | mean token change | % signature failures")
    print("---------|---|-------------------|---------------------")
    for operator in chosen:
        group = [row for row in rows if row["operator"] == operator.name]
        changes = [row["new_tokens"] - row["orig_tokens"] for row in group
                   if row["orig_tokens"] is not None and row["new_tokens"] is not None]
        mean = f"{sum(changes) / len(changes):+.2f}" if changes else "n/a"
        failures = sum(not row["signature_ok"] for row in group)
        print(f"{operator.name} | {len(group)} | {mean} | {100 * failures / len(group):.1f}%")
    print(f"Wrote {len(rows)} variants to {args.out}; "
          f"signature failures/rejected rewrites: {sum(not row['signature_ok'] for row in rows)}; "
          f"operator errors: {sum(row['error'] is not None for row in rows)}; "
          f"token-count errors: {token_failures}.")
    if token_failures:
        print("Token-change means exclude rows with missing counts.")
    return rows


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--dataset", choices=tuple(DATASET_NAMES), required=True)
    result.add_argument("--limit", type=int, default=20)
    result.add_argument("--operators", default="all", help="all or comma-separated operator names")
    result.add_argument("--out", type=Path, default=Path("data/variants.jsonl"))
    result.add_argument("--token-counting", choices=("ollama", "cl100k_base"), default="ollama",
                        help="provider counts (default) or explicitly selected prompt-text estimates")
    result.add_argument("--token-model", default=operators.MODEL,
                        help="installed Ollama model for provider token counts (default: qwen2.5-coder:14b)")
    return result


def main() -> None:
    try:
        run(parser().parse_args())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
