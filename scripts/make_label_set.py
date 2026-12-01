#!/usr/bin/env python3
"""Create an unlabeled, deterministic, blinded human-review sample.

No labels are invented. Reviewers fill label (equivalent/changed/uncertain),
label_source (human), reviewer, and notes in a separate copy. Synthetic negative
controls are optional and remain unlabeled. They are not natural rewrites and
must be reported separately when interpreting accuracy.
"""
import argparse
import json
from pathlib import Path
import random

import judge
from scripts import operators
import promptops


def make_label_set(rows: list[dict], limit: int, seed: int, controls: int = 0) -> list[dict]:
    if limit < 1 or controls < 0 or controls > limit:
        raise ValueError("require limit >= 1 and 0 <= controls <= limit")
    candidates, seen, originals = [], set(), {}
    for row in rows:
        try:
            original, rewritten, dataset = judge.pair_fields(row)
        except ValueError:
            continue
        key = judge.pair_id(original, rewritten, dataset)
        if key not in seen:
            candidates.append({"id": key, "task_id": row.get("task_id"), "dataset": dataset,
                               "original": original, "rewritten": rewritten, "sample_kind": "observed"})
            seen.add(key)
        originals[(dataset, row.get("task_id"), original)] = original
    rng = random.Random(seed)
    rng.shuffle(candidates)
    wanted = limit - controls
    if len(candidates) < wanted:
        raise ValueError(f"only {len(candidates)} unique observed pairs, requested {wanted}")
    selected = candidates[:wanted]
    possible = list(originals)
    rng.shuffle(possible)
    added = 0
    for dataset, task_id, original in possible:
        if added == controls:
            break
        try:
            prose = operators._split(original, dataset)
            rewritten = prose.render(prose.text + "\nAdditional requirement: return None for every input.")
            if not operators.check_signature_preserved(original, rewritten, dataset):
                continue
        except (ValueError, SyntaxError):
            continue
        selected.append({"id": judge.pair_id(original, rewritten, dataset), "task_id": task_id,
                         "dataset": dataset, "original": original, "rewritten": rewritten,
                         "sample_kind": "synthetic_control"})
        added += 1
    if added < controls:
        raise ValueError(f"only {added} structurally valid synthetic controls available")
    rng.shuffle(selected)
    for row in selected:
        row.update(label=None, label_source=None, reviewer=None, notes="", sample_seed=seed)
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--controls", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.exists():
            raise FileExistsError(f"refusing to overwrite {args.out}")
        rows = make_label_set(promptops.read_jsonl(args.variants), args.limit, args.seed, args.controls)
        promptops.write_jsonl(args.out, rows)
        print(f"Wrote {len(rows)} unlabeled pairs ({args.controls} synthetic controls) to {args.out}")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
