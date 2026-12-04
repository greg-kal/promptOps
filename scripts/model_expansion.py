"""Evaluate the expanded models on MBPP+ or HumanEval+, or check the chat CLI."""

import argparse
from collections import Counter
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time

import promptops
from scripts import agent_chat, deterministic_ops, report, sensitivity

MODELS = ("qwen2.5-coder:7b", "gemma2:2b", "mistral:7b")
HUMANEVAL_PROTOCOL = "humaneval-scope"
HUMANEVAL_RUN = Path("data/confirmatory/humaneval-scope-qwen-v1")
HUMANEVAL_SEED = 42
HUMANEVAL_DIGESTS = {
    "qwen2.5-coder:7b": "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364",
    "gemma2:2b": "8ccf136fdd5298f3ffe2d69862750ea7fb56555fa4d5b18c04e3fa4d82ee09d7",
    "mistral:7b": "6577803aa9a036369e481d648a2baebb381ebc6e897f2bb9a766a2aa7bfbc1cf",
}
SEED = 161803
SCORE_BATCH_SIZE = 50
MANIFEST = Path("data/confirmatory_mbpp_manifest.json")
DATA = Path("data/deterministic")


def jobs_for(protocol, model):
    if protocol == HUMANEVAL_PROTOCOL:
        manifest = json.loads((HUMANEVAL_RUN / "manifest.json").read_text())
        task_ids = set(manifest["task_ids"])
        originals = [
            row for row in promptops.read_jsonl(Path("data/confirmatory_humaneval_variants.jsonl"))
            if row["variant_id"] == "original" and row["task_id"] in task_ids
        ]
        rewritten = promptops.read_jsonl(HUMANEVAL_RUN / "variants.jsonl")
        if (len(task_ids) != 161
                or any(len(rows) != 161 or {row["task_id"] for row in rows} != task_ids
                for rows in (originals, rewritten))
                or {row["variant_id"] for row in rewritten} != {"scope_limit_v1"}):
            raise ValueError("HumanEval+ inputs do not match the frozen 161-task pairs")
        return manifest["dataset_hash"], ["scope_limit_v1"], promptops.seeded_shuffle(
            originals + rewritten, HUMANEVAL_SEED
        )

    manifest = json.loads(MANIFEST.read_text())
    tasks = manifest["task_ids"]
    originals = [r for r in promptops.read_jsonl(Path("data/confirmatory_mbpp_variants.jsonl"))
                 if r["variant_id"] == "original"]
    if len(originals) != 358 or {r["task_id"] for r in originals} != set(tasks):
        raise ValueError("the original records do not match the frozen 358-task manifest")
    if protocol == "generate":
        jobs = list(originals)
        for filename in ("variants.jsonl", "variants-controls.jsonl"):
            jobs.extend(promptops.read_jsonl(DATA / filename))
        arms = list(deterministic_ops.OPERATORS)
        counts = Counter(r["variant_id"] for r in jobs)
        expected = {arm: 358 for arm in ["original", *arms]}
        expected.update(compress_prefix_v1=307, verb_swap_v1=352)
        if counts != expected:
            raise ValueError("archived arm counts differ from the frozen study")
    else:
        selected = set(promptops.stable_sample(tasks, 24, SEED))
        jobs = []
        arms = ["cli_prefix"]
        for row in originals:
            if row["task_id"] not in selected:
                continue
            text = row["prompt"].strip()
            if not (text.startswith('"""') and text.endswith('"""')):
                raise ValueError(f"unexpected MBPP+ wrapper in {row['task_id']}")
            text = text[3:-3].strip()
            jobs.append({**row, "prompt": text})
            edited, _ = agent_chat.prepare(text, "python", model, True)
            if edited != text:
                jobs.append({**row, "variant_id": arms[0], "operator": arms[0], "prompt": edited})
    if (any(r["task_id"] not in tasks for r in jobs)
            or len({(r["task_id"], r["variant_id"]) for r in jobs}) != len(jobs)):
        raise ValueError("duplicate or unknown task in run inputs")
    return manifest["dataset_hash"], arms, promptops.seeded_shuffle(jobs, SEED)


def signature(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


@contextmanager
def exclusive(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"another process is using {folder}") from exc
        yield


def collect(protocol, model, digest, dataset_hash, jobs, folder, system, *, dataset="mbpp_plus"):
    # Commit each successful request before starting the next one. An interrupted
    # request can be repeated, while earlier completed calls stay on disk.
    db = sqlite3.connect(folder / "calls.sqlite")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS calls (task TEXT, arm TEXT, row TEXT, PRIMARY KEY(task, arm))")
        saved = {(task, arm): json.loads(row) for task, arm, row in db.execute("SELECT * FROM calls")}
        for i, job in enumerate(jobs, 1):
            key = (job["task_id"], job["variant_id"])
            if key in saved:
                continue
            text = job["prompt"]
            started = time.monotonic()
            if protocol != "chat":
                result = promptops.call_ollama(text, model, 1024, retain_empty=True)
            else:
                response = agent_chat.reply(model, [system, {"role": "user", "content": text}], agent_chat.PAIRED_OPTIONS, retain_empty=True)
                result = {"generated_code": promptops.extract_code(response.content), "raw_reply": response.content,
                          "input_tokens": response.input_tokens, "output_tokens": response.output_tokens,
                          "total_tokens": response.total, "done_reason": response.done_reason}
            if result.get("model", model) != model:
                raise ValueError(f"changed model on {key}; previous calls are checkpointed")
            if result["total_tokens"] is None:
                if protocol != HUMANEVAL_PROTOCOL:
                    raise ValueError(f"missing usage on {key}; previous calls are checkpointed")
                print(f"{model} {key}: missing token counts; recording incomplete generation", flush=True)
            row = {**result, "task_id": key[0], "variant_id": key[1], "operator": job["operator"],
                   "model": model, "model_digest": digest, "dataset": dataset, "dataset_hash": dataset_hash,
                   "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
                   "latency_ms": round((time.monotonic() - started) * 1000)}
            with db:
                db.execute("INSERT INTO calls VALUES (?, ?, ?)", (*key, json.dumps(row)))
            saved[key] = row
            if i % promptops.PROGRESS_INTERVAL == 0 or i == len(jobs):
                print(f"{model} {i}/{len(jobs)} calls", flush=True)
        return [saved[(j["task_id"], j["variant_id"])] for j in jobs]
    finally:
        db.close()


def score_batch(rows, arm, path, dataset):
    expected = {r["task_id"] for r in rows}
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
            temp = Path(scratch)
            promptops.write_jsonl(temp / "rows.jsonl", rows)
            args = promptops.parser().parse_args([
                "evaluate", "--dataset", dataset, "--variant-id", arm, "--runs", str(temp / "rows.jsonl"),
                "--output", str(temp / "scores.jsonl"), "--work-dir", str(temp / "eval"),
                "--memory", "4g", "--pids-limit", "512", "--batch-size", str(SCORE_BATCH_SIZE),
            ])
            args.run(args, show_progress=False)
            scores = promptops.read_jsonl(args.output)
            validate_scores(scores, expected)
            args.output.replace(path)
            return scores
    scores = promptops.read_jsonl(path)
    validate_scores(scores, expected)
    return scores


def score(rows, arm, folder, *, dataset="mbpp_plus"):
    path = folder / f"{arm}-canonical.jsonl"
    expected = {r["task_id"] for r in rows}
    if not expected:
        return []
    if not path.exists():
        usable = [r for r in rows if r["generated_code"]]
        scores = [{**r, "base_status": "empty_output", "plus_status": "empty_output",
                   "base_passed": False, "passed": False} for r in rows if not r["generated_code"]]
        checkpoints = folder / f"{arm}-batches"
        checkpoints.mkdir(exist_ok=True)
        print(f"Scoring {arm}: {len(rows)} tasks", flush=True)
        for start in range(0, len(usable), SCORE_BATCH_SIZE):
            previous = len(scores)
            batch = usable[start:start + SCORE_BATCH_SIZE]
            batch_path = checkpoints / f"{start // SCORE_BATCH_SIZE + 1:04d}.jsonl"
            scores.extend(score_batch(batch, arm, batch_path, dataset))
            promptops.print_progress(len(scores), len(rows), sum(not r["passed"] for r in scores),
                                     previous=previous)
        if not usable:
            promptops.print_progress(len(scores), len(rows), len(scores))
        validate_scores(scores, expected)
        with tempfile.TemporaryDirectory(dir=folder) as scratch:
            complete = Path(scratch) / "complete.jsonl"
            promptops.write_jsonl(complete, scores)
            complete.replace(path)
    scores = promptops.read_jsonl(path)
    validate_scores(scores, expected)
    return scores


def validate_scores(scores, expected):
    if len(scores) != len(expected) or {r["task_id"] for r in scores} != expected:
        raise ValueError("incomplete evaluation task set")
    if any(not isinstance(r.get("passed"), bool) for r in scores):
        raise ValueError("missing evaluator verdict; see evaluator diagnostics")


def freeze_plan(folder, plan):
    pin = folder / "plan.json"
    if pin.exists():
        if json.loads(pin.read_text()) != plan:
            raise ValueError(f"frozen configuration changed in {folder}; use a new output directory")
    else:
        temp_pin = folder / "plan.tmp"
        temp_pin.write_text(json.dumps(plan, indent=2))
        temp_pin.replace(pin)


def run_model(args, model, dataset, dataset_hash, arms, jobs):
    folder = args.output / args.protocol / model.replace(":", "-")
    with exclusive(folder):
        if args.pull:
            env = dict(os.environ, OLLAMA_HOST=os.environ.get("PROMPTOPS_OLLAMA_BASE_URL", promptops.OLLAMA_BASE_URL))
            # Only fetch missing models. A resume must not update an installed tag.
            try:
                promptops.ollama_model_info(model)
            except RuntimeError as exc:
                if "not installed" not in str(exc):
                    raise
                subprocess.run(["ollama", "pull", model], env=env, check=True)
        digest = promptops.ollama_model_info(model)["digest"]
        order_seed = SEED
        if args.protocol == HUMANEVAL_PROTOCOL:
            if digest != HUMANEVAL_DIGESTS[model]:
                raise ValueError(f"{model} digest differs from the MBPP+ expansion run")
            order_seed = HUMANEVAL_SEED
        system = agent_chat.system_message("python", "function") if args.protocol == "chat" else None
        plan = {"protocol": args.protocol, "model": model, "digest": digest, "dataset_hash": dataset_hash,
                "jobs_sha256": signature(jobs), "order_seed": order_seed, "options": agent_chat.PAIRED_OPTIONS,
                "system": system["content"] if system else promptops.INSTRUCTIONS,
                "eval_image": promptops.DEFAULT_EVALPLUS_IMAGE}
        freeze_plan(folder, plan)
        rows = collect(args.protocol, model, digest, dataset_hash, jobs, folder, system, dataset=dataset)
        if promptops.ollama_model_info(model)["digest"] != digest:
            raise ValueError("model tag changed during collection; quarantine this run")
        incomplete = [
            {"task_id": row["task_id"], "variant_id": row["variant_id"], "done_reason": row["done_reason"]}
            for row in rows if row["total_tokens"] is None
        ]
        excluded = {row["task_id"] for row in incomplete}
        if excluded:
            rows = [row for row in rows if row["task_id"] not in excluded]
            print(f"{model}: excluding {len(excluded)} incomplete pairs", flush=True)
        base = score([r for r in rows if r["variant_id"] == "original"], "original", folder, dataset=dataset)
        summary = {}
        for arm in arms:
            subset = [r for r in rows if r["variant_id"] == arm]
            scored = score(subset, arm, folder, dataset=dataset)
            paired = deterministic_ops.assemble(base, scored, arm, {r["task_id"] for r in subset})
            summary[arm] = {"changed": len(subset), **report.compare(base, paired),
                            "sensitivity": sensitivity.analyze(base, paired)}
        temp = folder / "summary.tmp"
        result = {"plan": plan, "comparisons": summary}
        if incomplete:
            result["incomplete_generations"] = incomplete
        temp.write_text(json.dumps(result, indent=2))
        temp.replace(folder / "summary.json")
        for arm, result in summary.items():
            print(f"{model} {arm}: {result['passed_original']} -> {result['passed_rewritten']} passes, "
                  f"{result['token_change']:+.2%} total tokens")
        print(folder / "summary.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", choices=("generate", "chat", HUMANEVAL_PROTOCOL), default="generate")
    parser.add_argument("--model", action="append", choices=(*MODELS, *sorted(agent_chat.STUDIED_MODELS)))
    parser.add_argument("--plan", action="store_true", help="verify frozen inputs and count calls offline")
    parser.add_argument("--pull", action="store_true", help="pull each missing model before its run")
    parser.add_argument("--output", type=Path, default=Path("runs/model-expansion"))
    args = parser.parse_args()
    models = args.model or (sorted(agent_chat.STUDIED_MODELS) if args.protocol == "chat" else MODELS)
    dataset = "humaneval_plus" if args.protocol == HUMANEVAL_PROTOCOL else "mbpp_plus"
    if args.protocol == HUMANEVAL_PROTOCOL and any(model not in HUMANEVAL_DIGESTS for model in models):
        parser.error("humaneval-scope requires a model from the MBPP+ expansion")
    if not args.plan:
        # Detect unreachable Ollama before downloading data or starting the evaluator.
        try:
            promptops.ollama_model_info(models[0])
        except RuntimeError as exc:
            if not (args.pull and "not installed" in str(exc)):
                raise
        subprocess.run([promptops.docker_cli(), "image", "inspect", promptops.DEFAULT_EVALPLUS_IMAGE],
                       stdout=subprocess.DEVNULL, check=True)
        _, local_hash = promptops.load_dataset(dataset)
    for model in models:
        dataset_hash, arms, jobs = jobs_for(args.protocol, model)
        print(model, dict(Counter(r["variant_id"] for r in jobs)), f"= {len(jobs)} calls", flush=True)
        if not args.plan:
            if local_hash != dataset_hash:
                raise ValueError("dataset release hash differs from frozen manifest")
            run_model(args, model, dataset, dataset_hash, arms, jobs)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
