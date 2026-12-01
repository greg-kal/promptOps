#!/usr/bin/env python3
"""Model-free prompt operators with a pattern guard, plus population review.

Routine operation makes no model call. Each operator either applies a fixed rule
to a prompt that matches its guard or passes the prompt through unchanged; a
pass-through is never an error. Every changed prompt is written to a review file
so the full population of outputs can be read by a person, instead of judging
each pair with a model.

Commands:
  build     create variants (changed prompts only) and a review CSV
  assemble  merge generated canonical rows with the original's rows for
            pass-through tasks, giving a complete paired file for `promptops analyze`
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import re
import tokenize

from scripts import operators
import promptops

VERSION = "deterministic-ops-v1"
DATASET = "mbpp_plus"
# Only "Write a (python) function to ..." is stripped. "that"/"which" clauses
# need grammatical rewriting, so they are deliberately left alone.
PREFIX = re.compile(r"^Write a (?:python )?function to (?P<rest>\S.*)$", re.S | re.I)


def compress_prefix(text: str) -> str | None:
    """Drop the boilerplate framing words and capitalize; None if the guard fails."""
    match = PREFIX.match(text)
    if not match:
        return None
    rest = match.group("rest")
    return rest[0].upper() + rest[1:]


def apply_compress_prefix(prompt: str, dataset: str = DATASET) -> str:
    prose = operators._split(prompt, dataset)
    rewritten = compress_prefix(prose.text)
    if rewritten is None or rewritten == prose.text:
        return prompt
    candidate = prose.render(rewritten)
    if not operators.check_signature_preserved(prompt, candidate, dataset):
        raise ValueError("rewrite changed protected content")
    return candidate


def apply_scope_limit(prompt: str, dataset: str = DATASET) -> str:
    return operators.OPERATORS["scope_limit"].apply(prompt, dataset)


def apply_format_only(prompt: str, dataset: str = DATASET) -> str:
    """Null-perturbation control: normalize_instruction_v1 without the verb swap."""
    lines = [line.strip() for line in prompt.strip().splitlines() if line.strip() != '"""']
    return "\n".join(f"Example: {line}" if line.startswith("assert ") else line for line in lines)


NEUTRAL_SENTENCE = "Read the task description carefully, then solve it."
PARAPHRASE_SENTENCE = "Output code only."
VERB_SWAP = re.compile(r"^Write a (?:python )?function\b", re.I)


def _append_sentence(prompt: str, sentence: str, dataset: str = DATASET) -> str:
    """Append one sentence inside the editable prose, exactly as scope_limit does."""
    prose = operators._split(prompt, dataset)
    if sentence in prose.text:
        return prompt
    candidate = prose.render(prose.text + "\n" + sentence)
    if not operators.check_signature_preserved(prompt, candidate, dataset):
        raise ValueError("rewrite changed protected content")
    return candidate


def apply_neutral_suffix(prompt: str, dataset: str = DATASET) -> str:
    """Control: an extra sentence of similar length with no output-format content."""
    return _append_sentence(prompt, NEUTRAL_SENTENCE, dataset)


def apply_paraphrase_suffix(prompt: str, dataset: str = DATASET) -> str:
    """Control: the scope_limit directive in different, shorter words."""
    return _append_sentence(prompt, PARAPHRASE_SENTENCE, dataset)


def apply_verb_swap(prompt: str, dataset: str = DATASET) -> str:
    """Control: only the 'Write a function' -> 'Implement a function' wording change."""
    prose = operators._split(prompt, dataset)
    rewritten = VERB_SWAP.sub("Implement a function", prose.text, count=1)
    if rewritten == prose.text:
        return prompt
    candidate = prose.render(rewritten)
    if not operators.check_signature_preserved(prompt, candidate, dataset):
        raise ValueError("rewrite changed protected content")
    return candidate


OPERATORS = {
    "compress_prefix_v1": apply_compress_prefix,
    "scope_limit_v1": apply_scope_limit,
    "format_only_v1": apply_format_only,
    "neutral_suffix_v1": apply_neutral_suffix,
    "paraphrase_suffix_v1": apply_paraphrase_suffix,
    "verb_swap_v1": apply_verb_swap,
}


def build(source_rows: list[dict], names: list[str] | None = None, dataset: str = DATASET) -> tuple[list[dict], list[dict], dict]:
    originals = {row["task_id"]: row["prompt"] for row in source_rows if row["variant_id"] == "original"}
    if len(originals) != sum(row["variant_id"] == "original" for row in source_rows):
        raise ValueError("duplicate original prompts")
    variants, review, counts = [], [], Counter()
    for task_id in sorted(originals):
        original = originals[task_id]
        for variant_id, apply in OPERATORS.items():
            if names and variant_id not in names:
                continue
            try:
                operators._split(original, dataset)
                rewritten = apply(original, dataset)
                if dataset == "humaneval_plus" and not operators.check_signature_preserved(original, rewritten, dataset):
                    raise ValueError("rewrite changed protected content or is invalid Python")
            except (ValueError, SyntaxError, tokenize.TokenError, StopIteration, UnicodeError) as exc:
                counts[(variant_id, "rejected")] += 1
                review.append({"task_id": task_id, "variant_id": variant_id, "original": original,
                               "rewritten": "", "reviewer_verdict": "rejected", "reviewer": "",
                               "note": f"{type(exc).__name__}: {exc}"})
                continue
            counts[(variant_id, "changed" if rewritten != original else "passthrough")] += 1
            if rewritten == original:
                continue
            variants.append({"task_id": task_id, "variant_id": variant_id, "operator": variant_id, "prompt": rewritten})
            review.append({"task_id": task_id, "variant_id": variant_id, "original": original,
                           "rewritten": rewritten, "reviewer_verdict": "", "reviewer": "", "note": ""})
    summary = {"version": VERSION, "dataset": dataset, "tasks": len(originals),
               "counts": {f"{variant}:{status}": n for (variant, status), n in sorted(counts.items())}}
    return variants, review, summary


def assemble(original_rows: list[dict], generated_rows: list[dict], variant_id: str,
             changed_task_ids: set[str]) -> list[dict]:
    """One row per task: the generated row if the prompt changed, else the original's row."""
    generated = {row["task_id"]: row for row in generated_rows if row.get("variant_id") == variant_id}
    if len(generated) != sum(row.get("variant_id") == variant_id for row in generated_rows):
        raise ValueError("duplicate generated rows")
    originals = {row["task_id"]: row for row in original_rows}
    if not set(generated) <= set(originals):
        raise ValueError("generated rows contain tasks missing from the original")
    if set(generated) != changed_task_ids:
        raise ValueError("generated rows do not match changed variant tasks")
    return [generated.get(task_id) or {**originals[task_id], "variant_id": variant_id, "operator": variant_id,
                                       "reused_original": True}
            for task_id in sorted(originals)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--source", type=Path, required=True, help="variants JSONL containing original prompts")
    b.add_argument("--variants", type=Path, required=True)
    b.add_argument("--review", type=Path, required=True)
    b.add_argument("--summary", type=Path, required=True)
    b.add_argument("--operators", nargs="+", choices=sorted(OPERATORS), help="restrict to these operators")
    b.add_argument("--dataset", choices=("mbpp_plus", "humaneval_plus"), default=DATASET)
    a = commands.add_parser("assemble")
    a.add_argument("--original", type=Path, required=True, help="original canonical JSONL")
    a.add_argument("--generated", type=Path, required=True, help="canonical JSONL of generated variant rows")
    a.add_argument("--variants", type=Path, required=True, help="changed prompt variants JSONL from build")
    a.add_argument("--variant-id", required=True)
    a.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            for path in (args.variants, args.review, args.summary):
                if path.exists():
                    raise FileExistsError(f"refusing to overwrite {path}")
            variants, review, summary = build(promptops.read_jsonl(args.source), args.operators, args.dataset)
            promptops.write_jsonl(args.variants, variants)
            args.review.parent.mkdir(parents=True, exist_ok=True)
            with args.review.open("x", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=["task_id", "variant_id", "original", "rewritten", "reviewer_verdict", "reviewer", "note"])
                writer.writeheader()
                writer.writerows(review)
            promptops.write_json(args.summary, summary)
            print(json.dumps(summary, indent=2))
        else:
            changed = {row["task_id"] for row in promptops.read_jsonl(args.variants)
                       if row.get("variant_id") == args.variant_id}
            rows = assemble(promptops.read_jsonl(args.original), promptops.read_jsonl(args.generated),
                            args.variant_id, changed)
            promptops.write_jsonl(args.output, rows)
            print(f"Wrote {len(rows)} rows to {args.output}")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
