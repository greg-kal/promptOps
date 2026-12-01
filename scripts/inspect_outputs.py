#!/usr/bin/env python3
"""Model-free comparison of generated-code features between an original run and variants.

Counts comment lines, docstrings, top-level statements that are not definitions or
imports (echoed tests and prints), lines, characters, and output tokens per code
character, to describe how generated output differs between runs.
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
        result["docstrings"] = result["toplevel_extra"] = None
        return result
    result["docstrings"] = sum(bool(ast.get_docstring(node)) for node in ast.walk(tree)
                               if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)))
    result["toplevel_extra"] = sum(not isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom))
                                   for node in tree.body)
    return result


def compare(original: dict[str, dict], variant: dict[str, dict]) -> dict:
    if not original or original.keys() != variant.keys():
        raise ValueError("inputs must contain the same non-empty task set")
    tasks = sorted(original)
    if any(not isinstance(row.get("generated_code"), str) or not row["generated_code"].strip()
           or type(row.get("output_tokens")) is not int or row["output_tokens"] < 0
           for rows in (original, variant) for row in rows.values()):
        raise ValueError("all rows require non-empty code and non-negative output token counts")
    first_features = {t: features(original[t]["generated_code"]) for t in tasks}
    second_features = {t: features(variant[t]["generated_code"]) for t in tasks}
    parsed = [t for t in tasks if first_features[t]["docstrings"] is not None
              and second_features[t]["docstrings"] is not None]
    out = {"tasks": len(tasks), "parsed_original": sum(first_features[t]["docstrings"] is not None for t in tasks),
           "parsed_variant": sum(second_features[t]["docstrings"] is not None for t in tasks),
           "parsed_pairs": len(parsed)}
    for name in FEATURES:
        selected = parsed if name in ("docstrings", "toplevel_extra") else tasks
        first = [first_features[t][name] for t in selected]
        second = [second_features[t][name] for t in selected]
        out[name] = {"pairs": len(selected), "original_mean": mean(first) if first else None, "variant_mean": mean(second) if second else None,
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
        def by_task(path):
            rows = promptops.read_jsonl(path)
            indexed = {row["task_id"]: row for row in rows}
            if len(indexed) != len(rows):
                raise ValueError(f"duplicate task IDs in {path}")
            return indexed
        original = by_task(args.original)
        result = {path.name: compare(original, by_task(path))
                  for path in args.variant}
        promptops.write_json(args.output, result)
        print(json.dumps(result, indent=1))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
