#!/usr/bin/env python3
"""Chat with a local model, preview prompt edits, or run the PromptOps benchmark harness."""

from __future__ import annotations

import argparse
import difflib
from collections import defaultdict, deque
import gzip
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import tokenize
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist


OLLAMA_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_URL = f"{OLLAMA_BASE_URL}/api/generate"
OLLAMA_TAGS_URL = f"{OLLAMA_BASE_URL}/api/tags"
DEFAULT_MODEL = "qwen2.5-coder:14b"
DEFAULT_EVALPLUS_IMAGE = "ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740"
COFFE_REVISION = "7979acb4f2b11cba6c81f3149f64f14a7931955f"
COFFE_PROMPTS_URL = f"https://raw.githubusercontent.com/JohnnyPeng18/Coffe/{COFFE_REVISION}/datasets/function/prompts.json"
INSTRUCTIONS = "Return only complete Python code that satisfies the requested function and tests."
DATASETS = {
    "mbpp_plus": (
        "https://github.com/evalplus/mbppplus_release/releases/download/v0.2.0/MbppPlus.jsonl.gz",
        "MbppPlus-v0.2.0.jsonl",
    ),
    "humaneval_plus": (
        "https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus.jsonl.gz",
        "HumanEvalPlus-v0.1.10.jsonl",
    ),
}


def load_dataset(name: str):
    if name not in DATASETS:
        raise ValueError(f"unsupported dataset: {name}")
    url, filename = DATASETS[name]
    path = Path(os.environ.get("PROMPTOPS_CACHE_DIR", ".cache/evalplus")) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not path.exists():
            with urllib.request.urlopen(url, timeout=60) as response:
                data = gzip.decompress(response.read())
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"could not download {name}: {exc.reason}") from exc

    data = path.read_bytes()
    rows = read_jsonl(path)
    tasks = {row["task_id"]: row for row in rows}
    if len(tasks) != len(rows):
        raise ValueError(f"dataset contains duplicate task IDs: {name}")
    # Match EvalPlus release hashes; this identifies data, not trustworthiness.
    return tasks, hashlib.md5(data).hexdigest()


def load_coffe_prompts() -> tuple[list[str], str]:
    path = Path(os.environ.get("PROMPTOPS_CACHE_DIR", ".cache/evalplus")).parent / "coffe" / f"prompts-{COFFE_REVISION}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not path.exists():
            with urllib.request.urlopen(COFFE_PROMPTS_URL, timeout=60) as response:
                data = response.read()
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"could not download COFFE prompts: {exc.reason}") from exc
    data = path.read_bytes()
    prompts = json.loads(data)
    if not isinstance(prompts, list) or not prompts or not all(isinstance(prompt, str) and prompt for prompt in prompts):
        raise ValueError("COFFE function prompts must be a non-empty list of strings")
    return prompts, hashlib.sha256(data).hexdigest()


def stable_sample(task_ids, count: int, seed: int) -> list[str]:
    ids = sorted(task_ids)
    if not 1 <= count <= len(ids):
        raise ValueError(f"count must be between 1 and {len(ids)}")
    return sorted(random.Random(seed).sample(ids, count))


def seeded_shuffle(rows, seed: int) -> list:
    rows = list(rows)
    random.Random(seed).shuffle(rows)
    return rows


PROGRESS_INTERVAL = 250


def print_progress(completed: int, total: int, failed: int, *, previous: int | None = None) -> None:
    previous = completed - 1 if previous is None else previous
    if 0 < completed < total and previous // PROGRESS_INTERVAL == completed // PROGRESS_INTERVAL:
        return
    percent = round(completed / total * 100)
    print(f"\r{percent}% complete | {failed}/{total} failed", end="\n" if completed == total else "", flush=True)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
    return rows


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")


def normalize_instruction(prompt: str) -> str:
    lines = [line.strip() for line in prompt.strip().splitlines() if line.strip() != '"""']
    if not lines:
        raise ValueError("cannot normalize an empty prompt")
    lines[0] = re.sub(r"^Write a (?:python )?function", "Implement a function", lines[0], flags=re.IGNORECASE)
    return "\n".join(f"Example: {line}" if line.startswith("assert ") else line for line in lines)


def command_sample(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    tasks, dataset_hash = load_dataset(args.dataset)
    excluded = set()
    if args.exclude_manifest:
        exclusion = json.loads(args.exclude_manifest.read_text(encoding="utf-8"))
        if exclusion.get("dataset") != args.dataset or exclusion.get("dataset_hash") != dataset_hash:
            raise ValueError("exclusion manifest must use the same dataset and hash")
        excluded = set(exclusion.get("task_ids", []))
        if missing := excluded - set(tasks):
            raise ValueError(f"exclusion manifest contains unknown task IDs: {sorted(missing)}")
    eligible = set(tasks) - excluded
    manifest = {
        "dataset": args.dataset,
        "dataset_hash": dataset_hash,
        "seed": args.seed,
        "task_ids": stable_sample(eligible, args.count, args.seed),
    }
    if args.exclude_manifest:
        manifest["excluded_manifest"] = str(args.exclude_manifest)
    write_json(args.output, manifest)
    print(f"Wrote {len(manifest['task_ids'])} task IDs to {args.output}")


def command_variants(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    tasks, dataset_hash = load_dataset(manifest["dataset"])
    if dataset_hash != manifest["dataset_hash"]:
        raise RuntimeError("dataset hash changed; create a new manifest")
    missing = set(manifest["task_ids"]) - set(tasks)
    if missing:
        raise ValueError(f"manifest contains unknown task IDs: {sorted(missing)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        for task_id in manifest["task_ids"]:
            prompt = tasks[task_id]["prompt"]
            for variant_id, operator, text in (
                ("original", "original", prompt),
                ("normalize_instruction_v1", "normalize_instruction_v1", normalize_instruction(prompt)),
            ):
                stream.write(json.dumps({
                    "task_id": task_id,
                    "variant_id": variant_id,
                    "operator": operator,
                    "prompt": text,
                }) + "\n")
    print(f"Wrote {len(manifest['task_ids']) * 2} prompt variants to {args.output}")


def command_coffe_smoke(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    prompts, dataset_hash = load_coffe_prompts()
    if not 0 <= args.index < len(prompts):
        raise ValueError(f"index must be between 0 and {len(prompts) - 1}")
    prompt = prompts[args.index]
    write_json(args.output, {
        "benchmark": "coffe_function",
        "revision": COFFE_REVISION,
        "source_url": COFFE_PROMPTS_URL,
        "dataset_sha256": dataset_hash,
        "prompt_count": len(prompts),
        "smoke_task_id": f"coffe_function/{args.index}",
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "prompt": prompt,
        "measurement": {
            "mode": "load_only",
            "metric": "instruction_count",
            "required_host": "Linux",
            "required_tools": ["Docker", "Python >=3.10", "Linux perf-event access"],
            "current_host": sys.platform,
            "instruction_measurement_attempted": False,
        },
    })
    print(f"Loaded 1 of {len(prompts)} COFFE function prompts into {args.output}")


def load_variants(path: Path | None, manifest: dict, tasks: dict) -> list[dict]:
    task_ids = set(manifest["task_ids"])
    if path is None:
        return [
            {
                "task_id": task_id,
                "variant_id": "original",
                "operator": "original",
                "prompt": tasks[task_id]["prompt"],
            }
            for task_id in manifest["task_ids"]
        ]

    variants = read_jsonl(path)
    if not variants:
        raise ValueError(f"variants file is empty: {path}")
    seen = set()
    for row in variants:
        if not isinstance(row, dict):
            raise ValueError("each variant must be a JSON object")
        missing = {"task_id", "variant_id", "operator", "prompt"} - row.keys()
        if missing:
            raise ValueError(f"variant is missing fields: {sorted(missing)}")
        if row["task_id"] not in task_ids:
            raise ValueError(f"variant task is not in manifest: {row['task_id']}")
        for field in ("variant_id", "operator", "prompt"):
            if not isinstance(row[field], str) or not row[field].strip():
                raise ValueError(f"variant field must be a non-empty string: {field}")
        key = (row["task_id"], row["variant_id"])
        if key in seen:
            raise ValueError(f"duplicate variant: {key}")
        seen.add(key)
    return variants


def extract_code(text: str) -> str:
    match = re.search(r"```(?:python)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    return (match.group(1) if match else text).strip()


def ollama_model_info(model: str, opener=urllib.request.urlopen) -> dict:
    base_url = os.environ.get("PROMPTOPS_OLLAMA_BASE_URL", OLLAMA_BASE_URL).rstrip("/")
    request = urllib.request.Request(f"{base_url}/api/tags")
    try:
        with opener(request, timeout=10) as raw:
            models = json.load(raw).get("models", [])
    except urllib.error.URLError as exc:
        raise RuntimeError(f"could not reach Ollama at {base_url}: {exc.reason}") from exc

    names = {model, f"{model}:latest"} if ":" not in model else {model}
    info = next((item for item in models if names & {item.get("name"), item.get("model")}), None)
    if info is None:
        raise RuntimeError(f"Ollama model is not installed: {model}; run: ollama pull {model}")
    return info


def call_ollama(prompt: str, model: str, max_output_tokens: int, opener=urllib.request.urlopen, *, retain_empty=False):
    payload = {
        "model": model,
        "system": INSTRUCTIONS,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": max_output_tokens},
    }
    base_url = os.environ.get("PROMPTOPS_OLLAMA_BASE_URL", OLLAMA_BASE_URL).rstrip("/")
    request = urllib.request.Request(
        f"{base_url}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener(request, timeout=600) as raw:
            response = json.load(raw)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"Ollama returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"could not reach Ollama at {request.full_url}: {exc.reason}") from exc

    text = response.get("response", "")
    if not text and not retain_empty:
        raise RuntimeError("Ollama response contained no output text")
    generated_code = extract_code(text)
    if not generated_code and not retain_empty:
        raise RuntimeError("Ollama response contained no code")
    input_tokens = response.get("prompt_eval_count")
    output_tokens = response.get("eval_count")
    return {
        "model": response.get("model", model),
        "generated_code": generated_code,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens if input_tokens is not None and output_tokens is not None else None,
        "provider_duration_ms": round(response.get("total_duration", 0) / 1_000_000),
        "done_reason": response.get("done_reason"),
    }


def command_generate(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    missing_fields = {"dataset", "dataset_hash", "task_ids"} - manifest.keys()
    if missing_fields:
        raise ValueError(f"manifest is missing fields: {sorted(missing_fields)}")
    if not isinstance(manifest["task_ids"], list) or not all(isinstance(task_id, str) for task_id in manifest["task_ids"]):
        raise ValueError("manifest task_ids must be a list of strings")
    if len(manifest["task_ids"]) != len(set(manifest["task_ids"])):
        raise ValueError("manifest contains duplicate task IDs")
    tasks, dataset_hash = load_dataset(manifest["dataset"])
    if dataset_hash != manifest["dataset_hash"]:
        raise RuntimeError("dataset hash changed; create a new manifest")
    missing_tasks = set(manifest["task_ids"]) - set(tasks)
    if missing_tasks:
        raise ValueError(f"manifest contains unknown task IDs: {sorted(missing_tasks)}")
    model_info = ollama_model_info(args.model)
    if args.expected_model_digest and model_info["digest"] != args.expected_model_digest:
        raise RuntimeError(
            f"model digest changed: expected {args.expected_model_digest}, got {model_info['digest']}"
        )
    variants = load_variants(args.variants, manifest, tasks)
    if args.order_seed is not None:
        variants = seeded_shuffle(variants, args.order_seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]

    with args.output.open("x", encoding="utf-8") as stream:
        failures = 0
        print_progress(0, len(variants), failures)
        for completed, variant in enumerate(variants, 1):
            started = time.monotonic()
            record = {
                "run_id": run_id,
                "task_id": variant["task_id"],
                "variant_id": variant["variant_id"],
                "operator": variant["operator"],
                "dataset": manifest["dataset"],
                "dataset_hash": dataset_hash,
                "model": args.model,
                "model_digest": model_info["digest"],
                "model_size_bytes": model_info.get("size"),
                "model_details": model_info.get("details"),
                "variant_order_seed": args.order_seed,
                "generation_config": {
                    "system": INSTRUCTIONS,
                    "num_predict": args.max_output_tokens,
                    "temperature": 0,
                    "seed": 0,
                },
                "prompt_sha256": hashlib.sha256(variant["prompt"].encode()).hexdigest(),
                "generated_code": None,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "error_type": None,
                "error": None,
            }
            try:
                record.update(call_ollama(variant["prompt"], args.model, args.max_output_tokens))
            except Exception as exc:  # Preserve failed calls as analysis rows.
                record["error_type"] = type(exc).__name__
                record["error"] = str(exc)
                failures += 1
            record["latency_ms"] = round((time.monotonic() - started) * 1000)
            stream.write(json.dumps(record) + "\n")
            stream.flush()
            print_progress(completed, len(variants), failures)
    print(f"Wrote {len(variants)} generation records to {args.output}")


def variant_records(path: Path, variant_id: str, dataset: str | None = None) -> list[dict]:
    records = [row for row in read_jsonl(path) if row.get("variant_id") == variant_id]
    if not records:
        raise ValueError(f"no generation records for variant {variant_id!r}")
    task_ids = set()
    for row in records:
        task_id = row.get("task_id")
        code = row.get("generated_code")
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("generation records must contain non-empty task_id values")
        if task_id in task_ids:
            raise ValueError(f"generation records contain duplicate task ID: {task_id}")
        if code is not None and not isinstance(code, str):
            raise ValueError("generated_code must be a string or null")
        if dataset is not None and row.get("dataset") not in (None, dataset):
            raise ValueError(f"generation record dataset does not match {dataset}")
        task_ids.add(task_id)
    return records


def command_export(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    samples = [
        {"task_id": row["task_id"], "solution": row["generated_code"]}
        for row in variant_records(args.runs, args.variant_id)
        if row.get("generated_code")
    ]
    if not samples:
        raise ValueError(f"no successful generations for variant {args.variant_id!r}")
    write_jsonl(args.output, samples)
    print(f"Wrote {len(samples)} EvalPlus samples to {args.output}")


def canonical_records(records: list[dict], evaluation: dict | None = None, execution_error: str | None = None) -> list[dict]:
    results = defaultdict(deque)
    if evaluation:
        for task_id, task_results in evaluation.get("eval", {}).items():
            results[task_id].extend(task_results)

    canonical = []
    for source in records:
        row = dict(source)
        row.update({
            "base_status": None,
            "plus_status": None,
            "base_passed": None,
            "passed": None,
            "base_fail_tests": None,
            "plus_fail_tests": None,
            "tests_passed": None,
            "tests_total": None,
            "execution_ms": None,
            "timed_out": None,
            "execution_error_type": None,
            "execution_error": None,
        })
        if not source.get("generated_code"):
            row["execution_error_type"] = "GenerationUnavailable"
            row["execution_error"] = source.get("error") or "generation produced no code"
        elif execution_error:
            row["execution_error_type"] = "DockerEvaluationError"
            row["execution_error"] = execution_error
        elif results[source["task_id"]]:
            result = results[source["task_id"]].popleft()
            base_status = result.get("base_status")
            plus_status = result.get("plus_status")
            row.update({
                "base_status": base_status,
                "plus_status": plus_status,
                "base_passed": base_status == "pass",
                "passed": plus_status == "pass",
                "base_fail_tests": result.get("base_fail_tests", []),
                "plus_fail_tests": result.get("plus_fail_tests", []),
                # EvalPlus reports explicit task timeouts, but per-test limits collapse to fail.
                "timed_out": True if "timeout" in (base_status, plus_status) else False if plus_status == "pass" else None,
            })
        else:
            row["execution_error_type"] = "MissingEvaluationResult"
            row["execution_error"] = "EvalPlus returned no result for this generation"
        canonical.append(row)
    if unexpected := {task_id: len(task_results) for task_id, task_results in results.items() if task_results}:
        raise ValueError(f"EvalPlus returned unexpected results: {unexpected}")
    return canonical


def paired_profile_likelihood_ci(improvements: int, regressions: int, total: int, confidence: float = 0.90):
    if not 0 < confidence < 1 or min(improvements, regressions, total - improvements - regressions) < 0:
        raise ValueError("invalid paired counts or confidence level")

    def term(count, probability):
        return 0.0 if count == 0 else count * math.log(probability) if probability > 0 else -math.inf

    concordant = total - improvements - regressions
    estimate = (improvements - regressions) / total
    maximum = sum(term(count, count / total) for count in (improvements, regressions, concordant))
    cutoff = NormalDist().inv_cdf((1 + confidence) / 2) ** 2

    def profile(difference):
        low, high = abs(difference), 1.0

        def likelihood(discordance):
            return (
                term(improvements, (discordance + difference) / 2)
                + term(regressions, (discordance - difference) / 2)
                + term(concordant, 1 - discordance)
            )

        for _ in range(100):
            left = low + (high - low) / 3
            right = high - (high - low) / 3
            if likelihood(left) < likelihood(right):
                low = left
            else:
                high = right
        return likelihood((low + high) / 2)

    def included(difference):
        return 2 * (maximum - profile(difference)) <= cutoff

    def boundary(low, high, lower):
        for _ in range(100):
            middle = (low + high) / 2
            if included(middle) == lower:
                high = middle
            else:
                low = middle
        return high if lower else low

    lower = -1.0 if included(-1.0) else boundary(-1.0, estimate, True)
    upper = 1.0 if included(1.0) else boundary(estimate, 1.0, False)
    return estimate, lower, upper


def exact_mcnemar_p(improvements: int, regressions: int) -> float:
    discordant = improvements + regressions
    if not discordant:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(improvements, regressions) + 1)) / 2**discordant
    return min(1.0, 2 * tail)


def command_analyze(args) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    original_rows = read_jsonl(args.original)
    normalized_rows = read_jsonl(args.normalized)
    original = {row["task_id"]: row for row in original_rows}
    normalized = {row["task_id"]: row for row in normalized_rows}
    if len(original) != len(original_rows) or len(normalized) != len(normalized_rows):
        raise ValueError("analysis inputs contain duplicate task IDs")
    if original.keys() != normalized.keys() or not original:
        raise ValueError("analysis inputs must contain the same non-empty task set")
    pairs = [(original[task_id], normalized[task_id]) for task_id in sorted(original)]
    if any(not isinstance(row.get("passed"), bool) for pair in pairs for row in pair):
        raise ValueError("all paired rows must have a boolean passed result")

    improvements = sum(not first["passed"] and second["passed"] for first, second in pairs)
    regressions = sum(first["passed"] and not second["passed"] for first, second in pairs)
    estimate, lower, upper = paired_profile_likelihood_ci(improvements, regressions, len(pairs))

    def measure(field):
        first = [row[field] for row, _ in pairs]
        second = [row[field] for _, row in pairs]
        return {
            "original_total": sum(first),
            "normalized_total": sum(second),
            "difference_total": sum(second) - sum(first),
            "original_mean": sum(first) / len(first),
            "normalized_mean": sum(second) / len(second),
        }

    result = {
        "method": "paired profile-likelihood risk-difference interval",
        "alpha": 0.05,
        "confidence_level": 0.90,
        "margin": args.margin,
        "tasks": len(pairs),
        "original_passed": sum(row["passed"] for row, _ in pairs),
        "normalized_passed": sum(row["passed"] for _, row in pairs),
        "improvements": improvements,
        "regressions": regressions,
        "risk_difference": estimate,
        "confidence_interval": [lower, upper],
        "mcnemar_exact_p": exact_mcnemar_p(improvements, regressions),
        "noninferiority_established": lower > -args.margin,
        "equivalence_established": lower > -args.margin and upper < args.margin,
        "input_tokens": measure("input_tokens"),
        "output_tokens": measure("output_tokens"),
        "total_tokens": measure("total_tokens"),
        "latency_ms": measure("latency_ms"),
    }
    write_json(args.output, result)
    print(json.dumps(result, indent=2))


def write_dataset_subset(dataset_path: Path, samples_path: Path, output_path: Path) -> None:
    task_ids = {row.get("task_id") for row in read_jsonl(samples_path)}
    if not task_ids or None in task_ids:
        raise ValueError("samples must contain task_id values")
    rows = [row for row in read_jsonl(dataset_path) if row["task_id"] in task_ids]
    found = {row["task_id"] for row in rows}
    if missing := task_ids - found:
        raise ValueError(f"samples contain unknown task IDs: {sorted(missing)}")
    with output_path.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")


def docker_cli() -> str:
    installed = shutil.which("docker")
    desktop = Path.home() / ".docker/bin/docker"
    if installed:
        return installed
    if desktop.is_file():
        return str(desktop)
    raise RuntimeError("Docker Desktop is required for isolated execution")


def docker_eval_command(
    dataset: str,
    work_dir: Path,
    image: str,
    docker: str = "docker",
    memory: str = "2g",
    pids_limit: int = 256,
    *,
    container_name: str | None = None,
) -> list[str]:
    evalplus_name = {"mbpp_plus": "mbpp", "humaneval_plus": "humaneval"}[dataset]
    name_flags = ["--name", container_name] if container_name else []
    return [
        docker, "run", "--rm", *name_flags, "--pull=never", "--platform=linux/amd64",
        "--network=none", "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=512m",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        f"--memory={memory}", "--cpus=1", f"--pids-limit={pids_limit}",
        "-v", f"{work_dir.resolve()}:/app",
        "-v", f"{(work_dir / 'evalplus-cache').resolve()}:/root/.cache/evalplus",
        image,
        "python", "-m", "evalplus.evaluate", evalplus_name, "--samples", "/app/samples.jsonl",
        "--parallel", "1",
    ]


def bisect_batch(batch):
    middle = len(batch) // 2
    return batch[:middle], batch[middle:]


def command_evaluate(args, *, show_progress: bool = True) -> None:
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    records = variant_records(args.runs, args.variant_id, args.dataset)
    samples = [
        {"task_id": row["task_id"], "solution": row["generated_code"]}
        for row in records if row.get("generated_code")
    ]
    if not samples:
        write_jsonl(args.output, canonical_records(records))
        raise RuntimeError("no generated code was available to evaluate")

    try:
        docker = docker_cli()
    except RuntimeError as exc:
        write_jsonl(args.output, canonical_records(records, execution_error=str(exc)))
        raise
    inspect = subprocess.run([docker, "image", "inspect", args.image], capture_output=True, text=True)
    if inspect.returncode:
        detail = inspect.stderr.strip() or "no diagnostic from Docker"
        error = f"Docker could not inspect image {args.image}: {detail}"
        write_jsonl(args.output, canonical_records(records, execution_error=error))
        raise RuntimeError(error)
    load_dataset(args.dataset)
    _, dataset_filename = DATASETS[args.dataset]
    dataset_path = Path(os.environ.get("PROMPTOPS_CACHE_DIR", ".cache/evalplus")) / dataset_filename
    args.work_dir.mkdir(parents=True, exist_ok=False)
    batch_size = args.batch_size or len(records)
    if batch_size < 1:
        raise ValueError("batch size must be positive")
    batches = [records[index:index + batch_size] for index in range(0, len(records), batch_size)]
    pending = deque((batch, f"{number:04d}") for number, batch in enumerate(batches, 1))
    batched = args.batch_size is not None
    canonical = []
    if show_progress:
        print_progress(0, len(records), 0)
        print()

    while pending:
        batch, batch_label = pending.popleft()
        previous = len(canonical)
        batch_dir = args.work_dir if not batched else args.work_dir / f"batch-{batch_label}"
        if batched:
            batch_dir.mkdir()
        batch_samples = [
            {"task_id": row["task_id"], "solution": row["generated_code"]}
            for row in batch if row.get("generated_code")
        ]
        if not batch_samples:
            canonical.extend(canonical_records(batch))
            if show_progress:
                print_progress(len(canonical), len(records), sum(row["passed"] is not True for row in canonical),
                               previous=previous)
            continue
        samples_path = batch_dir / "samples.jsonl"
        write_jsonl(samples_path, batch_samples)
        run_cache = batch_dir / "evalplus-cache"
        run_cache.mkdir()
        write_dataset_subset(dataset_path, samples_path, run_cache / dataset_filename)
        container_name = f"promptops-eval-{uuid.uuid4().hex}"
        process = subprocess.Popen(
            docker_eval_command(args.dataset, batch_dir, args.image, docker, args.memory, args.pids_limit,
                                container_name=container_name),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        process_output = []
        worker_crash = False
        assert process.stdout is not None
        with process.stdout:
            for line in process.stdout:
                if not batched:
                    print(line, end="", flush=True)
                process_output.append(line)
                if line.startswith("concurrent.futures.process.BrokenProcessPool:"):
                    # EvalPlus's progress thread can keep the container alive after this traceback.
                    worker_crash = True
                    try:
                        stop = subprocess.run([docker, "kill", container_name], capture_output=True,
                                              text=True, timeout=10)
                    except subprocess.TimeoutExpired as exc:
                        raise RuntimeError(f"timed out stopping evaluator container {container_name}") from exc
                    if stop.returncode and "No such container" not in stop.stderr:
                        raise RuntimeError(f"could not stop evaluator container {container_name}: {stop.stderr.strip()}")
                    break
        try:
            returncode = process.wait(timeout=10) if worker_crash else process.wait()
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Docker client did not exit after stopping evaluator container {container_name}") from exc
        error = "".join(process_output).strip()
        if returncode or worker_crash:
            error = error or f"Docker exited with status {returncode}"
            worker_crash = "BrokenProcessPool" in error or returncode in (137, 139)
            if worker_crash and len(batch) > 1:
                shutil.rmtree(batch_dir)
                if not batched:
                    args.work_dir.mkdir()
                    batched = True
                first, second = bisect_batch(batch)
                pending.appendleft((second, batch_label + "b"))
                pending.appendleft((first, batch_label + "a"))
                print(f"Evaluator worker crashed; splitting {len(batch)} tasks into {len(first)} and {len(second)}")
                continue
            if worker_crash:
                failed = canonical_records(batch, execution_error=error)
                failed[0].update({
                    "base_passed": False,
                    "passed": False,
                    "execution_error_type": "EvaluatorWorkerCrash",
                })
                canonical.extend(failed)
                print(f"Evaluator worker crashed for {batch[0]['task_id']}; counted as failed", file=sys.stderr)
            else:
                remaining = batch + [row for remaining_batch, _ in pending for row in remaining_batch]
                write_jsonl(args.output, canonical + canonical_records(remaining, execution_error=error))
                raise RuntimeError(error)
        else:
            result_path = batch_dir / "samples_eval_results.json"
            if not result_path.is_file():
                error = f"EvalPlus did not create {result_path.name}"
                remaining = batch + [row for remaining_batch, _ in pending for row in remaining_batch]
                write_jsonl(args.output, canonical + canonical_records(remaining, execution_error=error))
                raise RuntimeError(error)
            evaluation = json.loads(result_path.read_text(encoding="utf-8"))
            canonical.extend(canonical_records(batch, evaluation=evaluation))
        if show_progress:
            print_progress(len(canonical), len(records), sum(row["passed"] is not True for row in canonical),
                           previous=previous)

    write_jsonl(args.output, canonical)
    if show_progress:
        print(f"Wrote {len(records)} canonical records to {args.output}")


def command_preview(args) -> None:
    from scripts import deterministic_ops, operators, preview_selection as selection

    ranking, sources, rows = {}, {}, {}
    if args.dataset == "mbpp_plus" and not args.experimental_function_only:
        ranking, sources, rows = selection.load_evidence(args.model)
    task_id = None
    if args.task:
        task_id = "Mbpp/" + args.task.split("/", 1)[1] if args.task.lower().startswith("mbpp/") else args.task
        if task_id not in sources:
            raise ValueError(f"no saved MBPP+ task: {args.task}")
        prompt = sources[task_id]
    elif args.prompt_file is not None:
        prompt = sys.stdin.read() if str(args.prompt_file) == "-" else args.prompt_file.read_text(encoding="utf-8")
    else:
        prompt = args.prompt
    if not prompt.strip():
        raise ValueError("prompt must not be empty")
    if args.experimental_selection and args.dataset != "mbpp_plus":
        raise ValueError("experimental selection requires MBPP+ evidence")
    extra_output = selection.EXTRA_OUTPUT.search(prompt)
    try:
        rewritten = deterministic_ops.apply_compress_prefix(prompt, args.dataset)
        reason = "Guarded prefix removed." if rewritten != prompt else "Unchanged: description does not start with 'Write a (python) function to '."
    except (ValueError, SyntaxError, tokenize.TokenError, StopIteration):
        rewritten = prompt
        reason = "Unchanged: could not locate a safe editable description."
    rule = selection.PREFIX if rewritten != prompt else "original"
    candidates = {"original": prompt}
    if args.experimental_function_only:
        rewritten = deterministic_ops.apply_scope_limit(rewritten, args.dataset)
        rule = selection.SUFFIX
        reason = "Experimental: scope_limit_v1 was explicitly requested and may conflict with output requirements."
    elif ranking and rule != "original":
        candidates[selection.PREFIX] = rewritten
        if args.experimental_selection and not extra_output:
            suffix = deterministic_ops.apply_scope_limit(prompt, args.dataset)
            if suffix != prompt:
                candidates[selection.SUFFIX] = suffix
        rule = next(rule for rule, (_, _, _, _, equivalent) in ranking.items()
                    if rule in candidates and (rule == "original" or equivalent))
        rewritten = candidates[rule]
        reason = "Lowest aggregate tokens among eligible rules under the MBPP+ paired ±10 percentage-point correctness margin."
    if not operators.check_signature_preserved(prompt, rewritten, args.dataset):
        raise ValueError("rewrite changed protected content")
    print(f"Model: {args.model}\nSelected rule: {rule}\n{reason}")
    if ranking:
        review = "Original retained." if rule == "original" else (
            "Experimental suffix." if rule == selection.SUFFIX else "Guarded prefix with incomplete population review.")
        print(f"Semantic eligibility: {review}")
        if args.experimental_selection and extra_output:
            print("Suffix excluded by the wording heuristic for additional output.")
    if extra_output:
        print(f'Generation system instruction: "{INSTRUCTIONS}"')
        if not args.experimental_function_only:
            print("The preview preserves the task's output request in the prompt.")
        print("The code-only system instruction can suppress separate prose. If requested, generation of an explanation is unverified.")
    for line in difflib.unified_diff(prompt.splitlines(), rewritten.splitlines(), fromfile="original", tofile="rewritten", lineterm=""):
        print(line)
    if ranking and task_id is None:
        task_id = next((key for key, value in sources.items() if value == prompt), None)
    if task_id:
        print("\nAggregate MBPP+ ranking by input + output tokens (358 paired tasks, 90% CI, ±10 pp margin):")
        for name, (total, passed, low, high, equivalent) in ranking.items():
            print(f"  {name}: {total:,} tokens, {passed}/358, CI [{low * 100:+.2f}, {high * 100:+.2f}] pp, "
                  f"within margin: {'yes' if equivalent else 'no'}, "
                  f"eligible for preview: {'yes' if name in candidates else 'no'}")
        selection.print_replay(args.model, task_id, rule, prompt, rewritten, rows)
    print("\nResult:\n" + rewritten)


def parser() -> argparse.ArgumentParser:
    from scripts import agent_chat

    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)

    agent_chat.add_command(commands)

    preview = commands.add_parser("preview", help="preview deterministic edits; no model call")
    preview.add_argument("--model", choices=("qwen2.5-coder:14b", "llama3.1:8b"), required=True)
    source = preview.add_mutually_exclusive_group(required=True)
    source.add_argument("--prompt")
    source.add_argument("--prompt-file", type=Path, help="UTF-8 prompt file, or - for multiline stdin")
    source.add_argument("--task", help="replay a saved MBPP+ task such as MBPP/100")
    preview.add_argument("--dataset", choices=("mbpp_plus", "humaneval_plus"), default="mbpp_plus")
    mode = preview.add_mutually_exclusive_group()
    mode.add_argument("--experimental-selection", action="store_true", help="let the selector consider the function-only suffix")
    mode.add_argument("--experimental-function-only", action="store_true", help="explicitly append the suffix after prefix preview")
    preview.set_defaults(run=command_preview)

    sample = commands.add_parser("sample", help="create a deterministic task manifest")
    sample.add_argument("--dataset", choices=("mbpp_plus", "humaneval_plus"), default="mbpp_plus")
    sample.add_argument("--count", type=int, default=20)
    sample.add_argument("--seed", type=int, default=0)
    sample.add_argument("--exclude-manifest", type=Path)
    sample.add_argument("--output", type=Path, required=True)
    sample.set_defaults(run=command_sample)

    variants = commands.add_parser("variants", help="create paired original and normalized prompts")
    variants.add_argument("--manifest", type=Path, required=True)
    variants.add_argument("--output", type=Path, required=True)
    variants.set_defaults(run=command_variants)

    coffe = commands.add_parser("coffe-smoke", help="load one pinned COFFE prompt without measuring it")
    coffe.add_argument("--index", type=int, default=0)
    coffe.add_argument("--output", type=Path, required=True)
    coffe.set_defaults(run=command_coffe_smoke)

    generate = commands.add_parser("generate", help="generate code with local Ollama and log token counts")
    generate.add_argument("--manifest", type=Path, required=True)
    generate.add_argument("--variants", type=Path)
    generate.add_argument("--model", default=DEFAULT_MODEL)
    generate.add_argument("--expected-model-digest")
    generate.add_argument("--order-seed", type=int)
    generate.add_argument("--max-output-tokens", type=int, default=4096)
    generate.add_argument("--output", type=Path, required=True)
    generate.set_defaults(run=command_generate)

    export = commands.add_parser("export-evalplus", help="export one variant for EvalPlus")
    export.add_argument("--runs", type=Path, required=True)
    export.add_argument("--variant-id", default="original")
    export.add_argument("--output", type=Path, required=True)
    export.set_defaults(run=command_export)

    evaluate = commands.add_parser("evaluate", help="run EvalPlus in an existing Docker image")
    evaluate.add_argument("--dataset", choices=("mbpp_plus", "humaneval_plus"), required=True)
    evaluate.add_argument("--runs", type=Path, required=True)
    evaluate.add_argument("--variant-id", default="original")
    evaluate.add_argument("--work-dir", type=Path, required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    evaluate.add_argument("--image", default=DEFAULT_EVALPLUS_IMAGE)
    evaluate.add_argument("--memory", default="2g")
    evaluate.add_argument("--pids-limit", type=int, default=256)
    evaluate.add_argument("--batch-size", type=int)
    evaluate.set_defaults(run=command_evaluate)

    analyze = commands.add_parser("analyze", help="compare paired canonical correctness and usage")
    analyze.add_argument("--original", type=Path, required=True)
    analyze.add_argument("--normalized", type=Path, required=True)
    analyze.add_argument("--margin", type=float, default=0.10)
    analyze.add_argument("--output", type=Path, required=True)
    analyze.set_defaults(run=command_analyze)
    return root


def main() -> None:
    args = parser().parse_args()
    try:
        args.run(args)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
