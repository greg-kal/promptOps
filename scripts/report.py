#!/usr/bin/env python3
"""Gate, Pareto frontier and paired comparison tables for the v2 study.

Model-free: reads saved canonical rows and labels, never calls Ollama or Docker.
The report lists a frontier of non-dominated methods and each method's gate
failures; it never names a winner.

Command:
  replay   rebuild the dev (MBPP+) table, frontier and strata from the saved runs
           listed in study_config.json -> dev_replay
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from scripts import ledger
import promptops
from scripts import spec

NOTES = (
    "Dev variants were chosen by hand after inspecting MBPP+ results; that search is not charged to the ledger.",
    "Deterministic rewrites make no model call: rewrite, search and review stages are zero, human review time is not in tokens.",
    "No review labels exist for these variants (population-review.csv reviewer columns are blank), so material-change bounds are unavailable and every gate reads 'no review labels'.",
    "Strata are heuristic tags; per-stratum cells are descriptive point estimates with no intervals.",
    "The frontier compares point estimates; pass-rate gaps of 1-3 tasks lie inside the paired 90% intervals, so frontier membership is not a ranking.",
)


def cp_upper(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided (1-alpha) upper confidence bound for a rate after k events in n trials."""
    if not 0 <= k <= n or n == 0:
        raise ValueError("need 0 <= k <= n and n > 0")
    if k == n:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(80):
        middle = (low + high) / 2
        if sum(math.comb(n, i) * middle**i * (1 - middle) ** (n - i) for i in range(k + 1)) > alpha:
            low = middle
        else:
            high = middle
    return high


def n_required(k: int, ceiling: float = 0.05, alpha: float = 0.05) -> int:
    """Fewest reviewed rewrites for which k material changes still leave the upper bound <= ceiling."""
    n = k + 1
    while cp_upper(k, n, alpha) > ceiling:
        n += 1
    return n


def gate(material: int, reviewed: int, critical: int, total_tokens: int, objective: dict) -> dict:
    """`material` must already include 'uncertain' and 'critical' labels; `reviewed` counts changed prompts only."""
    reasons, upper = [], None
    if reviewed == 0:
        reasons.append("no review labels")
    else:
        if critical > objective["max_critical_changes"]:
            reasons.append(f"{critical} critical change(s)")
        upper = cp_upper(material, reviewed, objective["one_sided_alpha"])
        if upper > objective["material_change_ceiling"]:
            reasons.append(f"material-change upper bound {upper:.3f} > {objective['material_change_ceiling']}; "
                           f"needs n >= {n_required(material, objective['material_change_ceiling'], objective['one_sided_alpha'])}, has {reviewed}")
    budget = objective["total_token_budget"]
    if budget is None:
        reasons.append("token budget not set")
    elif total_tokens > budget:
        reasons.append(f"total tokens {total_tokens} > budget {budget}")
    return {"eligible": not reasons, "reasons": reasons, "material_upper": upper}


def pareto(points: list[dict], axes: dict[str, str]) -> dict:
    """Non-dominated set. axes maps name -> 'max' | 'min'; points with a None axis are unscored."""
    scored = [p for p in points if all(p.get(axis) is not None for axis in axes)]

    def dominates(a, b):
        better = [(a[axis] >= b[axis]) if goal == "max" else (a[axis] <= b[axis]) for axis, goal in axes.items()]
        strict = [(a[axis] > b[axis]) if goal == "max" else (a[axis] < b[axis]) for axis, goal in axes.items()]
        return all(better) and any(strict)

    dominated = {b["name"]: [a["name"] for a in scored if dominates(a, b)] for b in scored}
    return {"frontier": [name for name, by in dominated.items() if not by],
            "dominated": {name: by for name, by in dominated.items() if by},
            "unscored": [p["name"] for p in points if p not in scored]}


def _by_task(rows: list[dict]) -> dict:
    tasks = {row["task_id"]: row for row in rows}
    if len(tasks) != len(rows) or not tasks:
        raise ValueError("rows must be non-empty and duplicate-free by task_id")
    if any(not isinstance(row.get("passed"), bool) for row in rows):
        raise ValueError("all rows need a boolean passed result")
    return tasks


def compare(original_rows: list[dict], rewritten_rows: list[dict], tags: dict | None = None) -> dict:
    """Paired pass-rate comparison and total-token change; `tags` maps task_id -> strata tags."""
    before, after = _by_task(original_rows), _by_task(rewritten_rows)
    if before.keys() != after.keys():
        raise ValueError("original and rewritten rows must cover the same tasks")
    tasks = sorted(before)
    up = sum(not before[t]["passed"] and after[t]["passed"] for t in tasks)
    down = sum(before[t]["passed"] and not after[t]["passed"] for t in tasks)
    estimate, low, high = promptops.paired_profile_likelihood_ci(up, down, len(tasks), 0.90)
    cost_before = ledger.totals(ledger.generation_rows(original_rows, "original"))
    cost_after = ledger.totals(ledger.generation_rows(rewritten_rows, "rewritten"))
    if cost_before["unknown_rows"] or cost_after["unknown_rows"] or not cost_before["total"]:
        raise ValueError("paired token comparison requires complete counts and a nonzero original total")
    result = {
        "tasks": len(tasks),
        "passed_original": sum(before[t]["passed"] for t in tasks),
        "passed_rewritten": sum(after[t]["passed"] for t in tasks),
        "improvements": up, "regressions": down,
        "risk_difference": estimate, "ci90": [low, high],
        "tokens_original": cost_before["total"], "tokens_rewritten": cost_after["total"],
        "token_change": cost_after["total"] / cost_before["total"] - 1,
        "unknown_token_rows": cost_before["unknown_rows"] + cost_after["unknown_rows"],
        "by_stage_rewritten": cost_after["by_stage"],
    }
    if tags:
        cells: dict[str, dict] = {}
        for t in tasks:
            for tag, value in tags[t].items():
                cell = cells.setdefault(f"{tag}={value}", {"n": 0, "up": 0, "down": 0})
                cell["n"] += 1
                cell["up"] += not before[t]["passed"] and after[t]["passed"]
                cell["down"] += before[t]["passed"] and not after[t]["passed"]
        result["strata"] = {key: {**cell, "risk_difference": (cell["up"] - cell["down"]) / cell["n"]}
                            for key, cell in sorted(cells.items())}
    return result


def replay(config: dict, prompts_path: Path) -> dict:
    plan = config["dev_replay"]
    originals = {row["task_id"]: row["prompt"] for row in promptops.read_jsonl(prompts_path) if row["variant_id"] == "original"}
    tags = {task_id: spec.strata(spec.parse(prompt, config["splits"]["dev"]["dataset"])) for task_id, prompt in originals.items()}
    report = {"models": {}, "notes": list(NOTES)}
    for model, files in plan["models"].items():
        baseline = promptops.read_jsonl(Path(files["baseline"]))
        entry = {"variants": {}}
        points = [{"name": "original", "pass_rate": sum(r["passed"] for r in baseline) / len(baseline),
                   "total_tokens": ledger.totals(ledger.generation_rows(baseline, "original"))["total"]}]
        for variant, path in files["variants"].items():
            rows = promptops.read_jsonl(Path(path))
            result = compare(baseline, rows, tags)
            result["role"] = "control" if variant in plan["controls"] else "candidate"
            result["gate"] = gate(0, 0, 0, result["tokens_rewritten"], config["objective"])
            entry["variants"][variant] = result
            if variant in plan["candidates"]:
                points.append({"name": variant, "pass_rate": result["passed_rewritten"] / result["tasks"],
                               "total_tokens": result["tokens_rewritten"]})
        entry["frontier"] = pareto(points, {"pass_rate": "max", "total_tokens": "min"})
        entry["points"] = points
        report["models"][model] = entry
    return report


def markdown(report: dict) -> str:
    lines = []
    for model, entry in report["models"].items():
        lines += [f"### {model}", "",
                  "| Variant | Role | Passes | Diff, pp (90% CI) | Up/down | Total tokens | Change | On frontier |",
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |"]
        base = entry["points"][0]
        tasks = next(iter(entry["variants"].values()))["tasks"]
        lines.append(f"| original | baseline | {round(base['pass_rate'] * tasks)}/{tasks} | | | {base['total_tokens']} | | "
                     f"{'yes' if 'original' in entry['frontier']['frontier'] else 'no'} |")
        for variant, r in entry["variants"].items():
            low, high = r["ci90"]
            frontier = "-" if r["role"] == "control" else "yes" if variant in entry["frontier"]["frontier"] else "no"
            lines.append(f"| {variant} | {r['role']} | {r['passed_rewritten']}/{r['tasks']} | "
                         f"{r['risk_difference'] * 100:+.2f} [{low * 100:+.2f}, {high * 100:+.2f}] | "
                         f"{r['improvements']}/{r['regressions']} | {r['tokens_rewritten']} | {r['token_change'] * 100:+.2f}% | {frontier} |")
        lines += [""]
    lines += ["Notes:", *[f"- {note}" for note in report["notes"]]]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    r = commands.add_parser("replay")
    r.add_argument("--config", type=Path, default=Path("data/study_config.json"))
    r.add_argument("--output", type=Path, required=True, help="JSON report; refuses to overwrite")
    args = parser.parse_args()
    try:
        raw = args.config.read_bytes()
        config = json.loads(raw)
        report = replay(config, Path(config["dev_replay"]["prompts"]))
        report["config_sha256"] = hashlib.sha256(raw).hexdigest()
        promptops.write_json(args.output, report)
        print(markdown(report))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
