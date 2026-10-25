# promptOps

Local experiment harness for the Kalman–Kemper semantic prompt-optimization project. It samples pinned coding benchmarks, generates code through Ollama, evaluates untrusted code in Docker, and writes analysis-ready JSONL records.

- [Phase 1 pipeline](docs/research/phase-1-pipeline.md)
- [Dataset and model decisions](docs/research/dataset-and-model-decisions.md)
- [Current project readout](docs/project/project-readout.md)

## Path conventions

Run every command from the repository root—the directory containing `promptops.py`. Paths passed to the CLI are interpreted relative to the current directory.

```text
promptOps/
├── promptops.py                 # CLI and pipeline implementation
├── *.py                         # small, directly runnable research utilities
├── data/                        # checked-in, path-stable experiment inputs/evidence
│   ├── confirmatory/            # frozen Qwen and exploratory Llama evidence
│   └── *.json[l]                # manifests and stage evidence, hash-verified in place
├── docs/
│   ├── guides/                  # operating and reproduction guides
│   ├── research/                # study design and dataset/model decisions
│   ├── reports/                 # stage reports and measurement status
│   ├── project/                 # planning, audit, and handoff materials
│   ├── presentation/            # slide-ready figures and provenance note
│   └── proposal/                # proposal PDF and LaTeX source
├── artifacts/
│   ├── adjudication/            # label-adjudication workbook
│   └── reviews/                 # saved review data and static viewers
├── gui/                         # local review application assets
├── scripts/                     # host checks for external measurement environments
├── tests/
│   ├── test_promptops.py
│   └── fixtures/                # checked-in pass/fail/timeout inputs
├── runs/                        # ignored generated code and evaluation results
└── .cache/                      # ignored downloaded benchmark data
```

Use `data/` for inputs that another contributor must receive after cloning or forking. Use `runs/` for generated outputs, local reports, and temporary smoke experiments. Both `runs/` and `.cache/` are created as needed and ignored by Git.

The CLI refuses to overwrite output files or evaluation work directories. Choose a new run name when repeating an experiment, for example `runs/pilot-2.jsonl` instead of `runs/pilot.jsonl`.

## What is outside the repository

Ollama models and Docker images are managed by those applications, not stored under this project. A fork receives the code, manifests, variants, tests, and documentation, but not:

- files under `runs/`;
- downloaded files under `.cache/`;
- the local Ollama model;
- the EvalPlus Docker image.

Each contributor must pull the model and image locally.

## Setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .

ollama pull qwen2.5-coder:14b
docker pull ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740
```

The harness has no runtime Python dependencies. The virtual environment only installs the `promptops` command.

## Run the checked-in MBPP+ pilot

Generate code from the checked-in manifest and variants:

```bash
promptops generate \
  --manifest data/sample_manifest.json \
  --variants data/paired_variants.jsonl \
  --model qwen2.5-coder:14b \
  --expected-model-digest 9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849 \
  --max-output-tokens 1024 \
  --order-seed 42 \
  --output runs/pilot-qwen14b.jsonl
```

Evaluate each variant into a separate work directory and canonical result file:

```bash
promptops evaluate \
  --dataset mbpp_plus \
  --runs runs/pilot-qwen14b.jsonl \
  --variant-id original \
  --work-dir runs/pilot-original-eval \
  --output runs/pilot-original-canonical.jsonl

promptops evaluate \
  --dataset mbpp_plus \
  --runs runs/pilot-qwen14b.jsonl \
  --variant-id normalize_instruction_v1 \
  --work-dir runs/pilot-normalized-eval \
  --output runs/pilot-normalized-canonical.jsonl
```

The generation file contains model responses and token metadata. Each canonical file preserves those fields and adds EvalPlus correctness and execution-error fields.
Generation prints `XX% complete | X/X failed` after each model response. Evaluation streams EvalPlus progress and prints the same summary when results are available.

For large or adversarial runs, add `--batch-size 50`. If generated code terminates an EvalPlus worker, the harness recursively splits only that batch until it isolates and records the crashing program as one failed task.

## How Docker paths work

For an evaluation such as `--work-dir runs/pilot-original-eval`, the harness creates:

```text
runs/pilot-original-eval/
├── samples.jsonl
├── samples_eval_results.json
└── evalplus-cache/              # isolated copy of only the selected tasks
```

Docker receives the absolute form of that work directory as `/app`. The isolated `evalplus-cache/` subdirectory is mounted at `/root/.cache/evalplus` inside the container. Generated code cannot see the rest of the repository. The container also has no network, a read-only base filesystem, dropped Linux capabilities, and CPU, memory, process, and temporary-storage limits.

## Create other inputs

Create a deterministic sample that should remain local:

```bash
promptops sample \
  --dataset mbpp_plus \
  --count 20 \
  --seed 1 \
  --output runs/sample-seed-1.json
```

If the sample becomes a shared experiment input, move it into `data/` and commit it deliberately.

Create paired original and normalized variants for a new manifest:

```bash
promptops variants \
  --manifest runs/sample-seed-1.json \
  --output runs/variants-seed-1.jsonl
```

Load one pinned COFFE prompt without attempting instruction measurement on macOS:

```bash
promptops coffe-smoke --index 0 --output runs/coffe-smoke.json
```

COFFE instruction measurements require one consistent Linux host with Docker, Python 3.10+, and Linux perf-event access. The macOS command only verifies dataset loading and records the environment contract.

Provision and validate the dedicated Linux host with the [COFFE host guide](docs/guides/coffe-linux-host.md). Do not use Docker Desktop on macOS as a substitute for the required Linux perf-event check.

## Dataset cache override

By default, EvalPlus releases are cached under `.cache/evalplus/` and COFFE prompts under `.cache/coffe/`. To place both under another cache root, point `PROMPTOPS_CACHE_DIR` at its EvalPlus subdirectory:

```bash
PROMPTOPS_CACHE_DIR=/path/to/promptops-cache/evalplus promptops sample \
  --dataset mbpp_plus \
  --count 3 \
  --seed 0 \
  --output runs/sample-3.json
```

COFFE will use the sibling directory `/path/to/promptops-cache/coffe/`.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Paired correctness analysis

Compare completed canonical files with the predeclared 10-point margin:

```bash
promptops analyze \
  --original runs/pilot-original-canonical.jsonl \
  --normalized runs/pilot-normalized-canonical.jsonl \
  --margin 0.10 \
  --output runs/pilot-analysis.json
```

The analysis reports a paired 90% profile-likelihood interval for the pass-rate difference. Non-inferiority requires its lower bound to exceed `-0.10`; equivalence requires the entire interval to lie inside `[-0.10, 0.10]`. A nonsignificant McNemar test alone is not treated as evidence of equality.

## Week 3 results

The completed Qwen MBPP+ and HumanEval+ confirmatory records are preserved under
`data/confirmatory/`. [Week 3 report](docs/reports/week-3.md) records the paired correctness and token
results, the 73-pair human semantic audit, and the full judge calibration.

The confirmatory `normalize_instruction_v1` variant met the predeclared
correctness-equivalence criterion on both datasets. Total generation tokens
increased 1.59% on MBPP+ and decreased 11.11% on HumanEval+, so the result does
not establish universal token savings. A later joint adjudication produced 57
equivalent, five changed, and 11 uncertain labels across the 73-pair pilot. The
Qwen equivalence judge falsely accepted all five definite changed prompts and
must not be used as an automatic semantic filter.

To test a more conservative ledger, counterexample, and second-review judge
without changing that frozen evidence, run a separately named calibration:

```bash
python3 calibrate_judge.py \
  --labels data/adjudicated_semantic_labels.jsonl \
  --out runs/judge-ledger-calibration.jsonl \
  --report runs/judge-ledger-calibration-report.json
```

It creates a deterministic, stratified development/held-out split, saves both
model passes, and reports false equivalences separately. Tune prompts or models
only against the development partition; treat the held-out report as the result.

The later frozen judge-v4 holdout is separate from both the original failed
calibration and the post-error readjudication. Reproduce that one-shot run only
with new output paths; the checked-in evidence already records its completed
execution:

```bash
python3 evaluate_frozen_holdout.py \
  --labels data/judge-v4-fresh-holdout-v1-labeled.csv \
  --source runs/judge-v4-fresh-holdout-v1-source.jsonl \
  --manifest runs/judge-v4-fresh-holdout-v1-manifest.json \
  --labeled-copy data/judge-v4-fresh-holdout-v1-labeled-reproduction.csv \
  --predictions runs/judge-v4-fresh-holdout-v1-predictions-reproduction.jsonl \
  --report runs/judge-v4-fresh-holdout-v1-report-reproduction.json
```

On the frozen 60-row, two-person-reviewed (`GM`) holdout, `ledger-counterexample-audit-v4`
with `qwen2.5-coder:14b` digest
`9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`
automatically accepted 20/60 rows (33.3%) and no human-changed rows (0/30).
All 20 acceptances were human-equivalent. This passes the predeclared limited
research gate for conservative triage, not a production-readiness or semantic-
equivalence proof; 0/30 false acceptances still has an approximately 9.5%
one-sided 95% upper bound.

The exploratory Llama 3.1 8B MBPP+ transfer records are also preserved under
`data/confirmatory/`. They met the same predeclared correctness-equivalence
criterion but did not show meaningful generation-token savings; see the
[project readout](docs/project/project-readout.md) for scope and limitations.
