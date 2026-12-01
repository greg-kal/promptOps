"""Container worker. Run each reference and candidate case in a fresh process."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import json
import os
from pathlib import Path
import random
import signal
import subprocess
import sys


ARMS = ("original", "rewrite")


def execute_case():
    case = json.load(sys.stdin)
    try:
        random.seed(case["seed"])
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            args = eval(case["expression"], {"random": random})
            if not isinstance(args, (list, tuple)):
                raise ValueError("stress input must produce positional arguments")
            namespace = {"__name__": "submission"}
            exec(case["code"], namespace)
            answer = namespace[case["entry_point"]](*args)
            # JSON normalizes tuples to lists and limits outputs to ordinary data.
            answer = json.loads(json.dumps(answer, allow_nan=False))
        result = {"status": "ok", "answer": answer}
    except (Exception, SystemExit) as exc:
        result = {"status": "error", "error": type(exc).__name__}
    print(json.dumps(result))


def attempt(task, arm, index, timeout):
    request = {
        "expression": task["cases"][index],
        "entry_point": task["entry_point"],
        "code": task[arm],
        "seed": 1024 + index,
    }
    process = subprocess.Popen(
        [sys.executable, "-B", __file__, "--case"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, start_new_session=True,
    )
    try:
        stdout, _ = process.communicate(json.dumps(request), timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
        return {"status": "timeout"}
    if process.returncode:
        return {"status": "error", "error": f"process exit {process.returncode}"}
    try:
        return json.loads(stdout)
    except ValueError:
        return {"status": "error", "error": "invalid worker output"}


def evaluate(task, timeout):
    cases = []
    for index in range(len(task["cases"])):
        reference = attempt(task, "reference", index, timeout)
        row = {"case": index + 1, "reference": {k: v for k, v in reference.items() if k != "answer"}}
        for arm in ARMS:
            if reference["status"] != "ok":
                row[arm] = {"status": "not_evaluated"}
                continue
            result = attempt(task, arm, index, timeout)
            if result["status"] == "ok":
                result = {"status": "pass" if result["answer"] == reference["answer"] else "wrong_answer"}
            row[arm] = result
        cases.append(row)
    return {"task_id": task["task_id"], "cases": cases}


def summarize(tasks):
    cases = [case for task in tasks for case in task["cases"]]
    paired = dict.fromkeys(("both_pass", "original_only", "rewrite_only", "neither_pass", "unscored"), 0)
    for task in tasks:
        if any(case["reference"]["status"] != "ok" for case in task["cases"]):
            paired["unscored"] += 1
            continue
        outcome = tuple(all(case[arm]["status"] == "pass" for case in task["cases"]) for arm in ARMS)
        label = {(True, True): "both_pass", (True, False): "original_only",
                 (False, True): "rewrite_only", (False, False): "neither_pass"}[outcome]
        paired[label] += 1
    return {
        "tasks": len(tasks),
        "cases": len(cases),
        "reference_unscored": sum(case["reference"]["status"] != "ok" for case in cases),
        "case_outcomes": {arm: dict(Counter(case[arm]["status"] for case in cases)) for arm in ARMS},
        "paired_task_outcomes": paired,
    }


if __name__ == "__main__":
    if sys.argv[1] == "--case":
        execute_case()
    else:
        jobs = json.loads(Path(sys.argv[1]).read_text())
        tasks = []
        for index, task in enumerate(jobs["tasks"], 1):
            tasks.append(evaluate(task, jobs["timeout_seconds"]))
            print(f"{index}/{len(jobs['tasks'])} tasks completed", file=sys.stderr, flush=True)
        print(json.dumps({"summary": summarize(tasks), "tasks": tasks}))
