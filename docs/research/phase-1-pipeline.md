# Phase 1 pipeline: experiment harness

> **Scope notice — October 25, 2026:** Historical Week 1 design. Its judge/COFFE/weekly roadmap is superseded by the October 25 pivot; data contracts and frozen settings remain historical references. Read [current scope](../project/current-scope.md) for current planning.


Owner: Greg  
Timeline: Week 1, October 5-11, 2026  
Milestone: Sampling, execution, and token logging for MBPP+/HumanEval+; COFFE setup

## Goal

Build the smallest reproducible harness that can take an original or rewritten prompt, generate code, run the dataset tests safely, and save one analysis-ready record. Week 2 should only need to supply prompt variants; Week 3 should be able to compare correctness and token use without changing the harness.

HumanEval+ stays available as a held-out evaluation set for Week 5. Phase 1 uses a deterministic MBPP+ pilot subset while proving that the same loader contract works for HumanEval+. MBPP+ does not publish a training split; use original MBPP IDs 601-974 if a true training split is required.

## Pipeline

```mermaid
flowchart LR
    A[MBPP+ pilot subset<br/>HumanEval+ smoke sample] --> B[Dataset adapter]
    B --> C[Seeded sampler<br/>sample_manifest.json]
    C --> D[Prompt variants JSONL]
    X[Max: rewrite generator<br/>and equivalence judge] --> D
    D --> E[Model runner<br/>fixed generation config]
    E --> F[Token and latency logger]
    E --> G[Isolated test executor<br/>no network + resource limits]
    F --> H[One canonical JSONL record]
    G --> H
    H --> I[Week 2: MBPP+ pilot]
    H --> J[Week 3: effect sizes<br/>token/runtime comparison]

    K[COFFE adapter + one smoke task] --> L[Week 4: instruction-count<br/>runtime measurements]
```

## Minimal contracts

### Prompt-variant input

One JSON object per line:

```json
{
  "task_id": "mbpp_123",
  "variant_id": "original",
  "operator": "original",
  "prompt": "..."
}
```

The harness joins tests and entry-point metadata from the pinned dataset by `task_id`; generated-code execution never trusts tests supplied by a prompt variant.

### Run record

Append one JSON object per model response:

```json
{
  "run_id": "...",
  "task_id": "mbpp_123",
  "variant_id": "original",
  "dataset": "mbpp_plus",
  "dataset_version": "...",
  "model": "...",
  "model_digest": "...",
  "seed": 0,
  "generation_config": {},
  "prompt_sha256": "...",
  "input_tokens": 0,
  "output_tokens": 0,
  "latency_ms": 0,
  "generated_code": "...",
  "passed": false,
  "tests_passed": 0,
  "tests_total": 0,
  "execution_ms": 0,
  "timed_out": false,
  "error_type": null
}
```

Use JSONL as the source of truth. CSV tables and figures are derived artifacts, not another storage format the harness must keep synchronized.

## Build order

1. Pin dataset revisions and define a normalized task object: `task_id`, prompt, entry point, and trusted tests.
2. Write a seeded sampler that emits a checked-in manifest of task IDs. Sampling must not depend on dataset iteration order.
3. Accept the prompt-variant JSONL contract above. Start with `original`; Max's operators can use the same interface in Week 2.
4. Add one model call path with fixed decoding parameters and provider-reported token counts. Preserve the raw response and exact model identifier.
5. Execute generated code in a disposable environment with no network, a read-only base filesystem, wall-time and memory limits, and captured stdout/stderr.
6. Append the canonical run record even when generation or execution fails.
7. Add a COFFE loader and validate one smoke task. Defer full instruction-count measurement to Week 4.

## Week 1 acceptance checks

- The same seed and dataset revision produce the same sample manifest.
- Every run records the installed Ollama model digest and quantization metadata.
- One MBPP+ task completes end to end and writes a valid run record.
- A known passing solution passes; a known failing solution fails; an infinite loop times out.
- Generation failures and executor failures still produce records with distinct `error_type` values.
- Token counts come from the provider response when available; the record says when they are unavailable rather than estimating silently.
- The HumanEval+ adapter loads a smoke task, but no held-out evaluation results are used to tune operators.
- The COFFE adapter loads a smoke task and records the metadata needed for Week 4.

## Current repository shape

```text
promptops.py           # sample -> generate -> export -> Docker evaluation
tests/
  test_promptops.py    # dataset, model, validation, and Docker command checks
data/
  sample_manifest.json
  pilot_config.json
  humaneval_smoke_manifest.json
runs/                 # ignored generated JSONL records
```

## Frozen pilot configuration

- The checked-in source of truth is `data/pilot_config.json`.
- Use 20 pinned MBPP+ tasks sampled with seed 0.
- Use local `qwen2.5-coder:14b`, digest `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`, Q4_K_M quantization, temperature 0, generation seed 0, and a 1024-token output limit.
- Shuffle prompt-variant generation order with seed 42. The run record stores this seed.
- Use Ollama's provider-reported input and output token counts.
- Use MBPP+ pass@1 as the primary correctness measure with a paired 10-percentage-point non-inferiority margin selected before the run.
- Use the digest-pinned EvalPlus Docker image recorded in the pilot configuration.
- COFFE measurements will run on one consistent Linux host with Docker and Linux perf-event access. The macOS adapter is load-only; EvalPerf is an explicit fallback, not an automatic substitution.

## Explicitly deferred

No database, workflow framework, dashboard, parallel runner, retry policy, multi-provider abstraction, or full COFFE benchmark in Week 1. Add one only when a later milestone requires it.

## Confirmatory correctness design

`data/confirmatory_config.json` freezes the follow-up analysis before generation. It excludes the 20 inspected MBPP+ pilot tasks, uses all 358 remaining tasks with no interim testing, and excludes the inspected HumanEval+ smoke task from held-out confirmation. At alpha 0.05, non-inferiority requires the paired 90% interval's lower bound to exceed -10 percentage points; equivalence requires the whole interval to lie inside -10 to +10 points. The same fresh MBPP+ task set is repeated with a second model to test whether the result generalizes beyond Qwen.
