"""Append-only token ledger: one row per model call, tagged with the stage that spent it.

Stages: rewrite (proposing a rewrite, including rejected and unchanged ones),
search (tuning calls), review (model-based review; human time is tracked
elsewhere and never converted to tokens), generation (code generation from the
prompt actually sent). Tokens are provider-reported ints; None means unknown and
is counted separately, never estimated.
"""
from __future__ import annotations

import json
from pathlib import Path

import promptops

STAGES = ("rewrite", "search", "review", "generation")


def row(stage, method, model, task_id, input_tokens, output_tokens, outcome="ok", **extra) -> dict:
    if stage not in STAGES:
        raise ValueError(f"unknown stage: {stage}")
    for tokens in (input_tokens, output_tokens):
        if tokens is not None and (type(tokens) is not int or tokens < 0):
            raise ValueError("tokens must be a non-negative int or None; estimates are forbidden")
    return {"stage": stage, "method": method, "model": model, "task_id": task_id,
            "input_tokens": input_tokens, "output_tokens": output_tokens, "outcome": outcome, **extra}


def append(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        for item in rows:
            stream.write(json.dumps(item) + "\n")


def read(path: Path) -> list[dict]:
    return promptops.read_jsonl(path)


def generation_rows(canonical: list[dict], method: str) -> list[dict]:
    """Generation spend of canonical rows; rows reused from the original are charged as sent."""
    return [row("generation", method, r.get("model"), r["task_id"], r.get("input_tokens"), r.get("output_tokens"))
            for r in canonical]


def rows_from_calls(calls: list[dict], stage: str, method: str, model: str, task_id: str, outcome: str) -> list[dict]:
    """One row per captured Ollama call (operators.capture_calls); `outcome` is the proposal's fate
    (accepted / rejected / unchanged), so rejected and unchanged rewrites still carry their cost."""
    rows = []
    for call in calls:
        response = call.get("response") or {}
        used = [response.get("prompt_eval_count"), response.get("eval_count")]
        ok = all(type(count) is int for count in used)
        rows.append(row(stage, method, model, task_id, *(used if ok else (None, None)),
                        outcome=outcome if ok else "error"))
    return rows


def totals(rows: list[dict]) -> dict:
    by_stage = {stage: 0 for stage in STAGES}
    unknown = 0
    for item in rows:
        counts = (item["input_tokens"], item["output_tokens"])
        if None in counts:
            unknown += 1
        else:
            by_stage[item["stage"]] += sum(counts)
    return {"by_stage": by_stage, "total": sum(by_stage.values()), "unknown_rows": unknown}
