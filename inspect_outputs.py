#!/usr/bin/env python3
"""Model-free comparison of generated-code features between an original run and variants.

Counts comment lines, docstrings, top-level statements that are not definitions or
imports (echoed tests and prints), lines, characters, and output tokens per code
character, so a token change can be attributed to code size versus surrounding text.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from statistics import mean
import warnings

import promptops

FEATURES = ("comment_lines", "docstrings", "toplevel_extra", "lines", "chars")


def features(code: str | None) -> dict:
    code = code or ""
    result = dict.fromkeys(FEATURES, 0)
    result["chars"], result["lines"] = len(code), len(code.splitlines())
    result["comment_lines"] = sum(line.strip().startswith("#") for line in code.splitlines())
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return result
    result["docstrings"] = sum(bool(ast.get_docstring(node)) for node in ast.walk(tree)
                               if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)))
    result["toplevel_extra"] = sum(not isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom))
                                   for node in tree.body)
    return result


def compare(original: dict[str, dict], variant: dict[str, dict]) -> dict:
    tasks = sorted(set(original) & set(variant))
    out = {"tasks": len(tasks)}
    for name in FEATURES:
        first = [features(original[t]["generated_code"])[name] for t in tasks]
        second = [features(variant[t]["generated_code"])[name] for t in tasks]
        out[name] = {"original_mean": mean(first), "variant_mean": mean(second),
                     "original_tasks_nonzero": sum(x > 0 for x in first),
                     "variant_tasks_nonzero": sum(x > 0 for x in second)}
    ratio = lambda rows: mean(rows[t]["output_tokens"] / max(1, len(rows[t]["generated_code"] or "")) for t in tasks)
    out["output_tokens_per_code_char"] = {"original": ratio(original), "variant": ratio(variant)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--variant", type=Path, nargs="+", required=True, help="canonical JSONL files")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        original = {r["task_id"]: r for r in promptops.read_jsonl(args.original)}
        result = {path.name: compare(original, {r["task_id"]: r for r in promptops.read_jsonl(path)})
                  for path in args.variant}
        promptops.write_json(args.output, result)
        print(json.dumps(result, indent=1))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
