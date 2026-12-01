"""Select an MBPP+ preview rule and match saved replay records."""
import hashlib
import json
from pathlib import Path
import re

import promptops
from scripts import report

PREFIX = "compress_prefix_v1"
SUFFIX = "scope_limit_v1"
MARGIN = 0.10
RULES = ("original", PREFIX, SUFFIX)

# shortcut: wording screen, extend with reviewed examples before wider use.
EXTRA_OUTPUT = re.compile(
    r"\b(?:explain\w*|explanations?|tests?|testing|test[_ -]?cases?|assertions?|"
    r"doctests?|walkthroughs?|rationale|reasoning|commentary|prose|paragraphs?|justif\w*|describe|"
    r"(?:include|provide|show|return|write)\s+(?:\w+\s+){0,3}examples?)\b",
    re.IGNORECASE,
)


def load_evidence(model):
    plan = json.loads(Path("data/study_config.json").read_text())["dev_replay"]
    files = plan["models"][model]
    paths = {"original": files["baseline"], **files["variants"]}
    rows = {rule: promptops.read_jsonl(Path(paths[rule])) for rule in RULES}
    sources = {row["task_id"]: row["prompt"] for row in promptops.read_jsonl(Path(plan["prompts"]))
               if row["variant_id"] == "original"}
    if len(sources) != 358:
        raise ValueError("expected the saved 358-task MBPP+ prompt set")
    ranking = {}
    for rule, records in rows.items():
        if {row["task_id"] for row in records} != sources.keys() or any(
            row["model"] != model or row["dataset"] != "mbpp_plus" for row in records
        ):
            raise ValueError(f"{rule}: unexpected task set, model, or dataset")
        comparison = report.compare(rows["original"], records)
        low, high = comparison["ci90"]
        ranking[rule] = (comparison["tokens_rewritten"], comparison["passed_rewritten"],
                         low, high, low > -MARGIN and high < MARGIN)
    return dict(sorted(ranking.items(), key=lambda item: item[1][0])), sources, rows


def print_replay(model, task_id, rule, prompt, rewritten, rows):
    matched = []
    for label, variant, text in (("Original", "original", prompt), ("Selected", rule, rewritten)):
        row = next(r for r in rows[variant] if r["task_id"] == task_id)
        if row["prompt_sha256"] != hashlib.sha256(text.encode()).hexdigest():
            raise ValueError(f"saved prompt hash mismatch for {task_id} ({variant})")
        matched.append((label, variant, text, row))
    print(f"\nSaved replay: {task_id} / {model}")
    for label, variant, text, row in matched:
        print(f"\n{label} prompt ({variant}):\n{text}")
        print(f"Saved generated code:\n{row['generated_code']}")
        print(f"Saved tokens: input={row['input_tokens']}, output={row['output_tokens']}, total={row['total_tokens']}")
        print(f"Saved verdicts: base={row['base_status']}, plus={row['plus_status']}, passed={row['passed']}")
        print(f"Saved failing tests: base={row['base_fail_tests']}, plus={row['plus_fail_tests']}")
