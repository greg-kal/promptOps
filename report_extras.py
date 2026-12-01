#!/usr/bin/env python3
"""Model-free report additions computed from the saved final-report evidence.

Reads the comparisons listed in data/final_artifact_manifest.json and writes,
without any generation or evaluation:

  extras.json    cost per correct solution for every comparison, task-level
                 flip overlap between rewrite rules and content-free controls
                 on MBPP+, and the HumanEval+ scope-limit outcome breakdown
  tradeoff.svg   pass-rate change against total-token change (slides)
  tradeoff.tex   the same figure as a pgfplots snippet (report)

All values are descriptive. Flip overlap counts observed outcome changes; it
does not establish why a task changed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts import outcome_breakdown
import promptops

MANIFEST = Path("data/final_artifact_manifest.json")
CONTROLS = ("format_only_v1", "neutral_suffix_v1", "paraphrase_suffix_v1", "verb_swap_v1")
RULES = ("normalize_instruction_v1", "compress_prefix_v1", "scope_limit_v1")
LABELS = {
    "normalize_instruction_v1": "Normalization", "compress_prefix_v1": "Prefix compression",
    "scope_limit_v1": "Scope limit", "format_only_v1": "Format only",
    "neutral_suffix_v1": "Neutral suffix", "paraphrase_suffix_v1": "Paraphrase suffix",
    "verb_swap_v1": "Verb swap",
}
MODELS = {"qwen2.5-coder:14b": "Qwen 14B", "llama3.1:8b": "Llama 8B"}


def read_json(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def by_task(rows: list[dict]) -> dict[str, dict]:
    result = {row["task_id"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("duplicate task ids")
    return result


def cost_per_correct(entry: dict) -> dict:
    """Total generation tokens divided by passing tasks, from a saved analysis."""
    saved = read_json(entry["analysis"])
    original = saved["total_tokens"]["original_total"] / saved["original_passed"]
    rewritten = saved["total_tokens"]["normalized_total"] / saved["normalized_passed"]
    return {
        "model": entry["model"], "dataset": entry["dataset"], "variant": entry["variant"],
        "tasks": saved["tasks"],
        "passes": [saved["original_passed"], saved["normalized_passed"]],
        "pass_rate_difference_pp": 100 * saved["risk_difference"],
        "ci_90_pp": [100 * x for x in saved["confidence_interval"]],
        "total_token_change_pct": 100 * saved["total_tokens"]["difference_total"]
        / saved["total_tokens"]["original_total"],
        "tokens_per_correct": [original, rewritten],
        "tokens_per_correct_change_pct": 100 * (rewritten - original) / original,
    }


def flip_overlap(baseline: dict[str, dict], arms: dict[str, dict[str, dict]]) -> dict:
    """Which tasks change outcome under each arm, and how many also change under a control."""
    for name, rows in arms.items():
        if rows.keys() != baseline.keys():
            raise ValueError(f"{name} does not cover the baseline task set")
    flipped = {name: {t for t in baseline if rows[t]["passed"] != baseline[t]["passed"]}
               for name, rows in arms.items()}
    controls = set().union(*(flipped[c] for c in CONTROLS if c in flipped))
    histogram: dict[str, int] = {}
    for task in baseline:
        count = sum(task in tasks for tasks in flipped.values())
        histogram[str(count)] = histogram.get(str(count), 0) + 1
    return {
        "tasks": len(baseline), "arms": sorted(arms),
        "tasks_by_number_of_arms_flipping": dict(sorted(histogram.items(), key=lambda kv: int(kv[0]))),
        "never_flip": histogram.get("0", 0),
        "flip_under_any_arm": len(baseline) - histogram.get("0", 0),
        "flip_under_any_control": len(controls),
        "rules": {rule: {"flips": len(flipped[rule]), "also_flipped_by_a_control": len(flipped[rule] & controls),
                         "not_flipped_by_any_control": len(flipped[rule] - controls)}
                  for rule in RULES if rule in flipped},
    }


def build(manifest: dict) -> dict:
    comparisons = manifest["paired_comparisons"]
    result = {"interpretation": "descriptive; computed from saved files without model calls",
              "cost_per_correct": [cost_per_correct(e) for e in comparisons], "flip_overlap": {}}
    for model in MODELS:
        entries = [e for e in comparisons if e["model"] == model and e["dataset"] == "mbpp_plus"]
        originals = {e["original"] for e in entries}
        if len(originals) != 1:
            raise ValueError(f"{model} MBPP+ comparisons do not share one baseline")
        baseline = by_task(promptops.read_jsonl(Path(originals.pop())))
        arms = {e["variant"]: by_task(promptops.read_jsonl(Path(e["rewritten"]))) for e in entries}
        result["flip_overlap"][model] = flip_overlap(baseline, arms)
    scope = [e for e in comparisons if e["dataset"] == "humaneval_plus" and e["variant"] == "scope_limit_v1"]
    if len(scope) != 1:
        raise ValueError("expected one HumanEval+ scope-limit comparison")
    result["humaneval_scope_outcome_breakdown"] = outcome_breakdown.breakdown(
        promptops.read_jsonl(Path(scope[0]["original"])), promptops.read_jsonl(Path(scope[0]["rewritten"])))
    return result


def _points(extras: dict, model: str) -> list[dict]:
    return [r for r in extras["cost_per_correct"] if r["model"] == model and r["dataset"] == "mbpp_plus"]


def tradeoff_svg(extras: dict) -> str:
    """Two panels (Qwen, Llama) of MBPP+ arms: x = total-token change %, y = pass-rate change pp with 90% CI."""
    width, panel_w, panel_h, left, top = 760, 300, 300, 64, 88
    x_lo, x_hi, y_lo, y_hi = -14.0, 14.0, -6.0, 6.0
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {width} {top + panel_h + 96}' "
           "font-family='Helvetica, Arial, sans-serif' font-size='12'>",
           f"<rect width='{width}' height='{top + panel_h + 96}' fill='white'/>",
           "<text x='24' y='30' font-size='15' font-weight='600'>Only prefix compression saves tokens on both models"
           " without a pass-rate cost</text>",
           "<text x='24' y='48' font-size='11.5' fill='#555'>MBPP+, 358 tasks per arm. Points: rewrite minus original;"
           " bars: paired 90% CI. Shaded band: the ±5 pp threshold.</text>"]
    for p, model in enumerate(MODELS):
        x0 = left + p * (panel_w + 56)
        X = lambda v: x0 + (v - x_lo) / (x_hi - x_lo) * panel_w
        Y = lambda v: top + (y_hi - v) / (y_hi - y_lo) * panel_h
        out.append(f"<rect x='{x0}' y='{Y(5):.1f}' width='{panel_w}' height='{Y(-5) - Y(5):.1f}' fill='#eef3fb'/>")
        for v in range(-12, 13, 4):
            out.append(f"<line x1='{X(v):.1f}' x2='{X(v):.1f}' y1='{top}' y2='{top + panel_h}' stroke='#e3e3e3'/>")
            out.append(f"<text x='{X(v):.1f}' y='{top + panel_h + 16}' text-anchor='middle' fill='#555'>{v:+d}</text>")
        for v in range(-6, 7, 2):
            out.append(f"<text x='{x0 - 6}' y='{Y(v) + 4:.1f}' text-anchor='end' fill='#555'>{v:+d}</text>")
        out.append(f"<line x1='{X(0):.1f}' x2='{X(0):.1f}' y1='{top}' y2='{top + panel_h}' stroke='#888'/>")
        out.append(f"<line x1='{x0}' x2='{x0 + panel_w}' y1='{Y(0):.1f}' y2='{Y(0):.1f}' stroke='#888'/>")
        out.append(f"<rect x='{x0}' y='{top}' width='{panel_w}' height='{panel_h}' fill='none' stroke='#888'/>")
        out.append(f"<text x='{x0 + panel_w / 2}' y='{top - 8}' text-anchor='middle' font-weight='600'>"
                   f"{MODELS[model]}</text>")
        out.append(f"<text x='{x0 + panel_w / 2}' y='{top + panel_h + 34}' text-anchor='middle'>"
                   "Total generation tokens, % change</text>")
        for r in _points(extras, model):
            x, y = X(r["total_token_change_pct"]), Y(r["pass_rate_difference_pp"])
            lo, hi = Y(r["ci_90_pp"][0]), Y(r["ci_90_pp"][1])
            control = r["variant"] in CONTROLS
            color = "#888" if control else {"compress_prefix_v1": "#1b7837", "scope_limit_v1": "#2166ac",
                                            "normalize_instruction_v1": "#b2182b"}[r["variant"]]
            out.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{lo:.1f}' y2='{hi:.1f}' stroke='{color}'/>")
            shape = (f"<rect x='{x - 4:.1f}' y='{y - 4:.1f}' width='8' height='8' fill='white' stroke='{color}'/>"
                     if control else f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5' fill='{color}'/>")
            out.append(shape)
    out.append(f"<text transform='translate(20 {top + panel_h / 2}) rotate(-90)' text-anchor='middle'>"
               "Pass@1 change, pp</text>")
    ky = top + panel_h + 64
    keys = [("Normalization", "#b2182b", False), ("Prefix compression", "#1b7837", False),
            ("Scope limit", "#2166ac", False), ("Controls (4)", "#888", True)]
    for i, (name, color, control) in enumerate(keys):
        kx = left + i * 170
        out.append(f"<rect x='{kx - 4}' y='{ky - 8}' width='8' height='8' fill='white' stroke='{color}'/>" if control
                   else f"<circle cx='{kx}' cy='{ky - 4}' r='5' fill='{color}'/>")
        out.append(f"<text x='{kx + 12}' y='{ky}'>{name}</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def tradeoff_tex(extras: dict) -> str:
    """pgfplots version of the figure; needs \\usepackage{pgfplots} and \\usepgfplotslibrary{groupplots}."""
    styles = {"normalize_instruction_v1": "color=red!70!black, mark=*", "compress_prefix_v1": "color=green!50!black, mark=*",
              "scope_limit_v1": "color=blue!70!black, mark=*"}
    lines = ["% Generated by report_extras.py; requires \\usepackage{pgfplots} and \\usepgfplotslibrary{groupplots}.",
             "\\begin{figure*}[t]", "\\centering", "\\begin{tikzpicture}",
             "\\begin{groupplot}[group style={group size=2 by 1, horizontal sep=1.6cm}, width=0.44\\textwidth,"
             " height=5.2cm, xmin=-14, xmax=14, ymin=-6, ymax=6, xlabel={Total tokens, \\% change},"
             " grid=major, grid style={gray!20}]"]
    for i, model in enumerate(MODELS):
        ylabel = ", ylabel={Pass@1 change, pp}" if i == 0 else ""
        lines.append(f"\\nextgroupplot[title={{{MODELS[model]}}}{ylabel}]")
        lines.append("\\fill[blue!6] (axis cs:-14,-5) rectangle (axis cs:14,5);")
        lines.append("\\draw[gray] (axis cs:-14,0) -- (axis cs:14,0); \\draw[gray] (axis cs:0,-6) -- (axis cs:0,6);")
        for r in _points(extras, model):
            style = styles.get(r["variant"], "color=gray, mark=square*, mark options={fill=white}")
            d = r["pass_rate_difference_pp"]
            plus, minus = r["ci_90_pp"][1] - d, d - r["ci_90_pp"][0]
            lines.append(f"\\addplot[only marks, {style}, error bars/.cd, y dir=both, y explicit] coordinates {{({r['total_token_change_pct']:.2f},{d:.2f}) "
                         f"+= (0,{plus:.2f}) -= (0,{minus:.2f})}}; % {r['variant']}")
    lines += ["\\end{groupplot}", "\\end{tikzpicture}",
              "\\caption{Pass@1 change against total generation-token change for each MBPP+ rule (filled) and"
              " control (open squares), with paired 90\\% intervals. The shaded band is $\\pm5$ points."
              " Green: prefix compression; blue: scope limit; red: normalization.}",
              "\\label{fig:tradeoff}", "\\end{figure*}"]
    return "\n".join(lines) + "\n"


def write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        extras = build(read_json(args.manifest))
        promptops.write_json(args.output_dir / "extras.json", extras)
        write_new(args.output_dir / "tradeoff.svg", tradeoff_svg(extras))
        write_new(args.output_dir / "tradeoff.tex", tradeoff_tex(extras))
        print(json.dumps({k: extras[k] for k in ("flip_overlap", "humaneval_scope_outcome_breakdown")}, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
