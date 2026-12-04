# Final report evidence

From the repository root, run the offline check with Python 3. The checker
compares the saved artifacts against their SHA-256 hashes and rebuilds all 16
paired benchmark analyses, the HumanEval+ sensitivity and output-feature
analyses, the review summaries, the judge holdout report, and the COFFE totals.
It uses saved generations, verdicts, and annotations.

```bash
python3 verify_final_artifacts.py
```

The [artifact manifest](../../data/final_artifact_manifest.json) lists one record
per benchmark comparison with the original and rewritten canonical inputs and
the corresponding analysis. It also records the model digests, dataset
releases, evaluator image and platform, and the pinned COFFE revision.

| Report evidence | Saved sources |
| --- | --- |
| Frozen normalization, three comparisons | [Analysis plan](../../data/confirmatory_config.json), [MBPP+ Qwen](../../data/confirmatory/confirmatory-mbpp-qwen-analysis.json), [HumanEval+ Qwen](../../data/confirmatory/confirmatory-humaneval-qwen-analysis.json), [MBPP+ Llama](../../data/confirmatory/confirmatory-mbpp-llama3.1-analysis.json) |
| MBPP+ operators and controls, 12 comparisons | [Deterministic analyses](../../data/deterministic/), with per-arm paths in the manifest |
| HumanEval+ scope limit, 161 paired tasks | [Frozen run](../../data/confirmatory/humaneval-scope-qwen-v1/), [paired analysis](../../data/confirmatory/humaneval-scope-qwen-v1/analysis.json), [sensitivity](../../data/confirmatory/humaneval-scope-qwen-v1/sensitivity.json), [output features](../../data/deterministic/humaneval-qwen-scope-output-features.json), [preflight and reproduction](humaneval-scope-preflight.md) |
| HumanEval+ scope-limit model expansion and Mistral control | [Plans, summaries and canonical scores](../../data/confirmatory/humaneval-scope-expansion-v1/), [results and Mistral error audit](humaneval-scope-expansion.md) |
| Secondary analyses: tokens per pass, control overlap, and HumanEval+ outcome groups | [Saved analysis](../../data/deterministic/report-extras.json), [trade-off plot](../presentation/tradeoff.svg) |
| Pilot semantic review and judge v2 | [Adjudicated labels with initial labels](../../data/adjudicated_semantic_labels.jsonl), [judge predictions](../../data/week3_qwen_judge_predictions.jsonl), [first reviewer comparison](../../data/week3_qwen_judge_evaluation.json), [initial adjudicated comparison](../../data/week3_qwen_judge_evaluation_adjudicated.json) |
| Prefix-compression review, 59 changed pairs | [Agreement](../../data/review/compress-prefix-59/agreement.json), [final labels](../../data/review/compress-prefix-59/final.jsonl), [adjudication summary](../../data/review/compress-prefix-59/summary.json) |
| Judge v4 holdout, 60 pairs | [Frozen labels, inputs, predictions, and hashes](judge-v4-holdout-hashes.md), [saved report](../../data/judge-v4-fresh-holdout-v1/report.json) |
| COFFE, 20 jointly passing pairs and 100 large inputs | [Sample](../../data/confirmatory/humaneval-coffe-stress-v1/sample.json), [raw results](../../data/confirmatory/humaneval-coffe-stress-v1/results.json), [reference diagnosis](../../data/confirmatory/humaneval-coffe-stress-v1/reference-check.json) |

The [presentation evidence](../presentation/README.md) maps the headline values
to these sources and identifies the scope of the historical checkpoint deck.
Run `python3 report_extras.py --output-dir runs/report-extras` with a fresh
output directory to regenerate the secondary analyses and trade-off plot.

## Replay the COFFE reference check

With Docker running and the pinned EvalPlus image installed, run the command
below from the repository root. It runs archived HumanEval/95 case 2 in the
same restricted container used for the original evaluation. The archived job
contains the fixed stress input, the reference implementation, and the two
saved model outputs. The command checks the three returned values against the
recorded observation. The check requires neither model inference nor a COFFE
download.

```bash
python3 - <<'PY'
import json
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from promptops import docker_cli
from scripts.coffe_stress import docker_command

archive = Path("data/confirmatory/humaneval-coffe-stress-v1")
Path("runs").mkdir(exist_ok=True)
with TemporaryDirectory(dir="runs") as scratch:
    work = Path(scratch)
    work.chmod(0o755)
    for filename in ("inspect_case.py", "jobs.json"):
        copyfile(archive / filename, work / filename)
    copyfile("scripts/coffe_stress_worker.py", work / "worker.py")
    command = docker_command(docker_cli(), work)
    command[-2:] = ["/work/inspect_case.py", "/work/jobs.json"]
    observed = json.loads(subprocess.check_output(command, text=True))
expected = json.loads((archive / "reference-check.json").read_text())
if observed != expected["observed_in_docker"]:
    raise SystemExit(f"Unexpected results: {observed}")
print(json.dumps(observed, indent=2))
PY
```

The raw COFFE score is 99/100 cases in each arm. The reference returned
`True` for a dictionary with lowercase and uppercase keys, for which the
task specifies `False`. Both saved programs returned `False`. Applying
that single post-hoc correction gives 100/100 in each arm. All other
expectations come from the supplied references. For the full stress-run
command, see the [COFFE guide](../guides/coffe-linux-host.md#large-input-check-on-macos).
