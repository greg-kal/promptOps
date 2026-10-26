# Stage 3 reproduction and measurement design

> **Scope notice — October 25, 2026:** Historical Stage 3 reproduction protocol. Reproduction is distinct from the current task list; do not launch models or repeat completed experiments merely because commands are documented here. Read [current scope](../project/current-scope.md) for current planning.


Run from the repository root with local Ollama and the model pinned in
`data/week1_alignment_config.json`. These commands do not execute generated code.
Do not change historical label files or protected harness files.

## Execution paths

`stage3_judge_smoke.py` is the small live judge execution check. It uses
`equivalence-v2`, five actual model calls and two shortcuts. It saves exact
requests/responses and does not calculate accuracy. Existing output is never
overwritten; use a new output name in the script for an intentional new smoke run.
Malformed responses, all verdict handling, truncation and network failures are
covered separately by automated tests with simulated responses.

`stage3_generation.py` is the canonical Stage 3 collector. It reuses Greg's
`promptops.call_ollama`, preserving the full provider response via an opener
wrapper. It verifies model digest, dataset hash, exact originals, screened input,
and resume metadata. No token estimates or one-token probes are involved.

```sh
python3 -m unittest discover -s tests
python3 stage3_judge_smoke.py
python3 stage3_generation.py --max-calls 2
# Inspect the saved original/compress_doc pilot pair before continuing:
python3 stage3_generation.py
python3 stage3_report.py
```

The collector is resumable. Already recorded calls, including failures, are not
silently retried or overwritten. A retry must be a separate recorded experiment.
If a request is interrupted before its final response is saved, its token usage
is unknown and must not be invented. A truncated call remains in raw usage but
is excluded from complete-pair comparisons.

## Fixed design

Input is `data/week1_qwen_candidates_v3.jsonl`: 144 screened candidate variants
across 20 MBPP+ tasks. The 16 Stage 2 exclusions are not generated. This source
contains 93 exact distinct prompt texts: 20 originals and 73 changed rewrites.
The generation plan makes one actual model call per distinct text. All 144
comparisons reference these measurements by SHA-256. The 71 unchanged pairs
share their original's measured completion and have zero delta by construction;
they are not independent repeated generations or evidence of timing equality.

The first two calls are an original and compress_doc rewrite for Mbpp/126, serving
as the live pilot. Remaining unique prompt hashes are sorted then shuffled with
seed 42. This is documented order control, not a paired repeated-trial study.

Generation uses qwen2.5-coder:14b, full digest
9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849,
temperature 0, seed 0, output budget 1024, and exactly Greg's harness system text.
These match his recorded model/decoding settings. Hardware and unspecified
runtime options have not been established as identical to Greg's.

## Reading the outputs

- `data/stage3_qwen_judge_smoke_v2.jsonl`: live judge smoke cases and raw calls.
- `data/stage3_qwen_generations_v1.jsonl`: full prompt-level raw generation journal.
- `data/stage3_qwen_comparisons_v1.jsonl`: 144 comparison records referencing calls.
- `data/stage3_qwen_usage_summary_v1.json`: overall coverage and per-operator totals.

Actual experiment usage sums the 93 distinct calls once, including failed or
truncated calls when counts are reported. Comparison-weighted totals may reference
one original multiple times; they are not actual experiment cost. Per-operator
comparisons use only complete original/rewrite pairs on the same available tasks.
Screening changes task coverage for some operators; the report makes no claim
that different operators were evaluated on identical subsets.

Changed-text-only results exclude shared unchanged measurements. Every comparison
is code-generation usage only. Rewrite costs, unchanged-review costs, judge-smoke
costs and diagnostic trial costs remain separate. No total pipeline savings,
code correctness, equivalence accuracy or generated-program runtime improvement
is established by this stage. Timings include cache/load/runtime effects and
are not a controlled performance comparison. Local tokens are not billing.

Provider output-token counts cover the full raw response, including any fences,
comments or explanation, before harness code extraction. Both raw text and
extracted code are retained. A normal stop confirms generation completion,
not syntactic validity or benchmark correctness.
