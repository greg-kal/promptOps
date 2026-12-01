"""Reproduce the six MBPP+ conditions on new models, or evaluate the chat CLI."""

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
SEED = 161803
SCORE_BATCH_SIZE = 50
MANIFEST = Path("data/confirmatory_mbpp_manifest.json")
DATA = Path("data/deterministic")


def jobs_for(protocol, model):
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


def collect(protocol, model, digest, dataset_hash, jobs, folder, system):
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
            if protocol == "generate":
                result = promptops.call_ollama(text, model, 1024, retain_empty=True)
            else:
                response = agent_chat.reply(model, [system, {"role": "user", "content": text}], agent_chat.PAIRED_OPTIONS, retain_empty=True)
                result = {"generated_code": promptops.extract_code(response.content), "raw_reply": response.content,
                          "input_tokens": response.input_tokens, "output_tokens": response.output_tokens,
                          "total_tokens": response.total, "done_reason": response.done_reason}
            if result.get("model", model) != model or result["total_tokens"] is None:
                raise ValueError(f"missing usage or changed model on {key}; previous calls are checkpointed")
            row = {**result, "task_id": key[0], "variant_id": key[1], "operator": job["operator"],
                   "model": model, "model_digest": digest, "dataset": "mbpp_plus", "dataset_hash": dataset_hash,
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


def score_batch(rows, arm, path):
    expected = {r["task_id"] for r in rows}
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
            temp = Path(scratch)
            promptops.write_jsonl(temp / "rows.jsonl", rows)
            args = promptops.parser().parse_args([
                "evaluate", "--dataset", "mbpp_plus", "--variant-id", arm, "--runs", str(temp / "rows.jsonl"),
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


def score(rows, arm, folder):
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
            scores.extend(score_batch(batch, arm, checkpoints / f"{start // SCORE_BATCH_SIZE + 1:04d}.jsonl"))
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


def run_model(args, model, dataset_hash, arms, jobs):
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
        system = agent_chat.system_message("python", "function") if args.protocol == "chat" else None
        plan = {"protocol": args.protocol, "model": model, "digest": digest, "dataset_hash": dataset_hash,
                "jobs_sha256": signature(jobs), "order_seed": SEED, "options": agent_chat.PAIRED_OPTIONS,
                "system": system["content"] if system else promptops.INSTRUCTIONS,
                "eval_image": promptops.DEFAULT_EVALPLUS_IMAGE}
        pin = folder / "plan.json"
        if pin.exists():
            if json.loads(pin.read_text()) != plan:
                raise ValueError(f"frozen configuration changed in {folder}; use a new output directory")
        else:
            temp_pin = folder / "plan.tmp"
            temp_pin.write_text(json.dumps(plan, indent=2))
            temp_pin.replace(pin)
        rows = collect(args.protocol, model, digest, dataset_hash, jobs, folder, system)
        if promptops.ollama_model_info(model)["digest"] != digest:
            raise ValueError("model tag changed during collection; quarantine this run")
        base = score([r for r in rows if r["variant_id"] == "original"], "original", folder)
        summary = {}
        for arm in arms:
            subset = [r for r in rows if r["variant_id"] == arm]
            scored = score(subset, arm, folder)
            paired = deterministic_ops.assemble(base, scored, arm, {r["task_id"] for r in subset})
            summary[arm] = {"changed": len(subset), **report.compare(base, paired),
                            "sensitivity": sensitivity.analyze(base, paired)}
        temp = folder / "summary.tmp"
        temp.write_text(json.dumps({"plan": plan, "comparisons": summary}, indent=2))
        temp.replace(folder / "summary.json")
        for arm, result in summary.items():
            print(f"{model} {arm}: {result['passed_original']} -> {result['passed_rewritten']} passes, "
                  f"{result['token_change']:+.2%} total tokens")
        print(folder / "summary.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", choices=("generate", "chat"), default="generate")
    parser.add_argument("--model", action="append", choices=(*MODELS, *sorted(agent_chat.STUDIED_MODELS)))
    parser.add_argument("--plan", action="store_true", help="verify frozen inputs and count calls offline")
    parser.add_argument("--pull", action="store_true", help="pull each missing model before its run")
    parser.add_argument("--output", type=Path, default=Path("runs/model-expansion"))
    args = parser.parse_args()
    models = args.model or (MODELS if args.protocol == "generate" else sorted(agent_chat.STUDIED_MODELS))
    if not args.plan:
        # Detect unreachable Ollama before downloading data or starting the evaluator.
        try:
            promptops.ollama_model_info(models[0])
        except RuntimeError as exc:
            if not (args.pull and "not installed" in str(exc)):
                raise
        subprocess.run([promptops.docker_cli(), "image", "inspect", promptops.DEFAULT_EVALPLUS_IMAGE],
                       stdout=subprocess.DEVNULL, check=True)
        _, local_hash = promptops.load_dataset("mbpp_plus")
    for model in models:
        dataset_hash, arms, jobs = jobs_for(args.protocol, model)
        print(model, dict(Counter(r["variant_id"] for r in jobs)), f"= {len(jobs)} calls", flush=True)
        if not args.plan:
            if local_hash != dataset_hash:
                raise ValueError("dataset release hash differs from frozen manifest")
            run_model(args, model, dataset_hash, arms, jobs)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
