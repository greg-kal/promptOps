#!/usr/bin/env python3
"""Run COFFE large-input checks on saved, paired HumanEval+ solutions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

import promptops
import verify_humaneval_artifacts


COFFE_FILES = {
    "data.json": "8624cae7b5309bbc7c2a53689f56e95cd944635d9f6e600af3c94541c3d2cc12",
    "stressful_testcases.json": "0fcefc0e69fba1aac29ee95e737e6df4b32a57b6712586aeb337de140672fd0b",
}
CACHE = Path(".cache/coffe") / promptops.COFFE_REVISION
WORKER = Path(__file__).resolve().parent / "scripts/coffe_stress_worker.py"
SEED = 0
TIMEOUT_SECONDS = 10


def load_coffe_file(name):
    path = CACHE / name
    if path.exists():
        data = path.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/JohnnyPeng18/Coffe/{promptops.COFFE_REVISION}/datasets/function/{name}"
        with urlopen(url, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != COFFE_FILES[name]:
        raise ValueError(f"COFFE file hash mismatch: {path}")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp.write(data)
        Path(temp.name).replace(path)
    return json.loads(data)


def matched_jobs(original, rewritten, metadata, stress_cases):
    """Match by upstream task ID and the exact prompt hash from generation."""
    pairs = {
        row["task_id"]: row for row in original if row["passed"] is True
    }
    rewrites = {
        row["task_id"]: row for row in rewritten if row["passed"] is True
    }
    jobs = {}
    for row in metadata:
        if row["dataset"] != "openai_humaneval":
            continue
        task_id = row["task_id"]
        if task_id not in pairs or task_id not in rewrites:
            continue
        prompt = row["prompt"]
        if hashlib.sha256(prompt.encode()).hexdigest() != pairs[task_id]["prompt_sha256"]:
            raise ValueError(f"COFFE prompt differs from the baseline for {task_id}")
        if task_id in jobs:
            raise ValueError(f"duplicate COFFE match for {task_id}")
        cases = stress_cases.get(row["final_prompt"], [])
        if not cases:
            continue
        expressions = [case["input"] for case in cases]
        if any(not isinstance(expr, str) for expr in expressions):
            raise ValueError(f"unsupported COFFE input format for {task_id}")
        jobs[task_id] = {
            "task_id": task_id,
            "entry_point": row["entry_point"],
            "cases": expressions,
            "reference": prompt + row["canonical_solution"],
            "original": pairs[task_id]["generated_code"],
            "rewrite": rewrites[task_id]["generated_code"],
        }
    return jobs


def docker_command(docker, work_dir):
    return [
        docker, "run", "--rm", "--init", "--pull=never", "--platform=linux/amd64",
        "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--user=65534:65534",
        "--memory=2g", "--cpus=1", "--pids-limit=64",
        "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777",
        "--mount", f"type=bind,source={work_dir.resolve()},target=/work,readonly",
        "--workdir=/tmp", "--env", "PYTHONHASHSEED=0", "--entrypoint=python",
        promptops.DEFAULT_EVALPLUS_IMAGE, "-B", "/work/worker.py", "/work/jobs.json",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tasks", type=int, default=20, help="number of matched tasks to sample")
    args = parser.parse_args()
    try:
        if args.tasks < 1:
            raise ValueError("--tasks must be positive")
        if args.output_dir.exists():
            raise FileExistsError(f"refusing to overwrite {args.output_dir}")
        docker = promptops.docker_cli()
        subprocess.run([docker, "image", "inspect", promptops.DEFAULT_EVALPLUS_IMAGE],
                       stdout=subprocess.DEVNULL, check=True)

        snapshot = verify_humaneval_artifacts.DEFAULT
        verify_humaneval_artifacts.verify(snapshot)
        original = promptops.read_jsonl(snapshot / "baseline.jsonl")
        rewritten = promptops.read_jsonl(snapshot / "canonical-evaluated.jsonl")
        jobs = matched_jobs(original, rewritten, load_coffe_file("data.json"),
                            load_coffe_file("stressful_testcases.json"))
        sample = promptops.stable_sample(jobs, args.tasks, SEED)
        manifest = {
            "coffe_revision": promptops.COFFE_REVISION,
            "coffe_file_sha256": COFFE_FILES,
            "snapshot_manifest_sha256": hashlib.sha256((snapshot / "artifact-manifest.json").read_bytes()).hexdigest(),
            "worker_sha256": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
            "image": promptops.DEFAULT_EVALPLUS_IMAGE,
            "platform": "linux/amd64",
            "eligible_tasks": len(jobs),
            "seed": SEED,
            "cases_per_task": {task: len(jobs[task]["cases"]) for task in sample},
            "timeout_seconds_per_attempt": TIMEOUT_SECONDS,
            "task_ids": sample,
        }
        args.output_dir.mkdir(parents=True)
        promptops.write_json(args.output_dir / "sample.json", manifest)
        print(f"Recorded {len(sample)} tasks in {args.output_dir / 'sample.json'}", flush=True)

        with tempfile.TemporaryDirectory(dir=args.output_dir) as directory:
            work_dir = Path(directory)
            work_dir.chmod(0o755)
            shutil.copyfile(WORKER, work_dir / "worker.py")
            promptops.write_json(work_dir / "jobs.json", {
                "timeout_seconds": TIMEOUT_SECONDS,
                "tasks": [jobs[task] for task in sample],
            })
            for name in ("worker.py", "jobs.json"):
                (work_dir / name).chmod(0o644)
            process = subprocess.run(docker_command(docker, work_dir),
                                     stdout=subprocess.PIPE, text=True, check=True)
        results = json.loads(process.stdout)
        if [row["task_id"] for row in results["tasks"]] != sample:
            raise ValueError("worker returned an unexpected task set")
        promptops.write_json(args.output_dir / "results.json", results)
        print(json.dumps(results["summary"], indent=2))
        print(f"Results: {args.output_dir / 'results.json'}")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
