"""Compare the code-only paraphrase with saved Mistral HumanEval+ outputs."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import promptops
from scripts import deterministic_ops, model_expansion as expansion, report, sensitivity

MODEL = "mistral:7b"
DATASET = "humaneval_plus"
ARM = "paraphrase_suffix_v1"
BASELINE = Path("data/confirmatory/humaneval-scope-expansion-v1/mistral-7b")
OUTPUT = Path("runs/model-expansion/humaneval-paraphrase/mistral-7b")


def frozen_inputs():
    dataset_hash, _, scope_jobs = expansion.jobs_for(expansion.HUMANEVAL_PROTOCOL, MODEL)
    prompt_hashes = {(row["variant_id"], row["task_id"]): hashlib.sha256(row["prompt"].encode()).hexdigest()
                     for row in scope_jobs}
    scope_plan = json.loads((BASELINE / "plan.json").read_text())
    scope_summary = json.loads((BASELINE / "summary.json").read_text())
    if (scope_plan != scope_summary["plan"] or scope_plan["digest"] != expansion.HUMANEVAL_DIGESTS[MODEL]
            or scope_plan["dataset_hash"] != dataset_hash or scope_plan["jobs_sha256"] != expansion.signature(scope_jobs)):
        raise ValueError("saved Mistral scope run does not match the frozen design")
    excluded = {row["task_id"] for row in scope_summary.get("incomplete_generations", [])}
    expected = {row["task_id"] for row in scope_jobs} - excluded
    if len(expected) != 160:
        raise ValueError("expected the 160 complete Mistral scope pairs")

    reference = {}
    hashes = {}
    for arm in ("original", "scope_limit_v1"):
        path = BASELINE / f"{arm}-canonical.jsonl"
        rows = promptops.read_jsonl(path)
        expansion.validate_scores(rows, expected)
        if any(row["variant_id"] != arm or row["model"] != MODEL or row["model_digest"] != scope_plan["digest"]
               or row["dataset_hash"] != dataset_hash or row["prompt_sha256"] != prompt_hashes[(arm, row["task_id"])]
               for row in rows):
            raise ValueError(f"reference rows do not match the frozen {arm} prompts")
        reference[arm] = rows
        hashes[arm] = hashlib.sha256(path.read_bytes()).hexdigest()

    originals = [row for row in scope_jobs if row["variant_id"] == "original" and row["task_id"] in expected]
    variants, _, _ = deterministic_ops.build(originals, [ARM], DATASET)
    if len(variants) != len(expected) or {row["task_id"] for row in variants} != expected:
        raise ValueError("paraphrase did not pass structural validation on every matched task")
    jobs = promptops.seeded_shuffle(variants, scope_plan["order_seed"])
    plan = {**scope_plan, "protocol": "humaneval-paraphrase", "jobs_sha256": expansion.signature(jobs),
            "reference_sha256": hashes}
    return plan, reference, jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="verify inputs and count calls offline")
    args = parser.parse_args()
    plan, reference, jobs = frozen_inputs()
    print(f"{MODEL} {ARM}: {len(jobs)} calls using the saved original and scope scores", flush=True)
    if args.plan:
        return
    with expansion.exclusive(OUTPUT):
        if promptops.ollama_model_info(MODEL)["digest"] != plan["digest"]:
            raise ValueError("Mistral digest differs from the saved scope run")
        if plan["system"] != promptops.INSTRUCTIONS or plan["options"] != {"seed": 0, "temperature": 0, "num_predict": 1024}:
            raise ValueError("generation settings differ from the saved scope run")
        subprocess.run([promptops.docker_cli(), "image", "inspect", plan["eval_image"]],
                       stdout=subprocess.DEVNULL, check=True)
        if plan["eval_image"] != promptops.DEFAULT_EVALPLUS_IMAGE or promptops.load_dataset(DATASET)[1] != plan["dataset_hash"]:
            raise ValueError("evaluator or dataset differs from the saved scope run")
        expansion.freeze_plan(OUTPUT, plan)
        rows = expansion.collect(expansion.HUMANEVAL_PROTOCOL, MODEL, plan["digest"], plan["dataset_hash"],
                                 jobs, OUTPUT, None, dataset=DATASET)
        if promptops.ollama_model_info(MODEL)["digest"] != plan["digest"]:
            raise ValueError("model tag changed during collection; quarantine this run")
        incomplete = [row["task_id"] for row in rows if row["total_tokens"] is None]
        scored = expansion.score([row for row in rows if row["total_tokens"] is not None], ARM, OUTPUT, dataset=DATASET)
        task_ids = {row["task_id"] for row in scored}
        comparisons = {}
        for arm, baseline in reference.items():
            paired = [row for row in baseline if row["task_id"] in task_ids]
            comparisons[arm] = {**report.compare(paired, scored), "sensitivity": sensitivity.analyze(paired, scored)}
        summary = {"plan": plan, "incomplete_tasks": incomplete, "comparisons": comparisons}
        temp = OUTPUT / "summary.tmp"
        temp.write_text(json.dumps(summary, indent=2) + "\n")
        temp.replace(OUTPUT / "summary.json")
        print(OUTPUT / "summary.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
