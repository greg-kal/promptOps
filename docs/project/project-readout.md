# Project readout: semantic prompt normalization for code generation

Status as of October 21, 2026.

## Bottom line

The project has established a narrow, reproducible result: the frozen
`normalize_instruction_v1` prompt transformation preserved code-generation
correctness within a predeclared +/-10 percentage-point margin on MBPP+ and
HumanEval+ with Qwen 2.5 Coder 14B. It did not show universal generation-token
savings. An LLM semantic judge was unsafe as an automatic filter, and
generated-program runtime remains unmeasured.

The exploratory Llama 3.1 8B transfer has now completed on MBPP+. It also met
the correctness-equivalence criterion, but it is one model/benchmark result
and does not establish an across-model improvement claim.

## Goal

The project asks whether a programming prompt can be made more direct without
changing the programming task, harming the correctness of the generated code,
or increasing the resources required to generate or run it.

The study keeps three questions distinct:

1. **Semantic preservation:** did the rewritten prompt retain the original
   programming requirements?
2. **Functional correctness:** does the generated program pass the benchmark's
   stronger test suite?
3. **Cost and efficiency:** how do provider-reported generation tokens,
   generation latency, and—only after fixed-host measurement—program execution
   efficiency change?

The work covers single-function code-generation benchmarks. It does not claim
repository-level compatibility, fewer corrective conversations, universal
prompt compression, or model-agnostic benefits.

## Design safeguards

- Original and normalized prompts are compared on the same task with fixed
  model, decoding, dataset, and evaluator settings.
- The primary Qwen model is `qwen2.5-coder:14b`, Q4_K_M, digest
  `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`.
- The primary analysis was frozen before the full generation run: temperature
  0, seed 0, a 1,024-token output cap, a fixed task order, and a paired 90%
  confidence interval with a +/-10 percentage-point equivalence margin.
- MBPP+ is the fresh primary task set after removing the inspected pilot tasks.
  HumanEval+ is held out from operator selection.
- Evaluations use isolated EvalPlus Docker executions. Generation latency is
  descriptive and is not program runtime.
- Human semantic review is retained as a gate. The project does not use an LLM
  judge as a substitute for that review.

## Work completed

### Foundation and pilot

The team built a local harness that pins benchmark inputs, stores exact prompts,
model metadata, completions, token counts, and failures, then evaluates
untrusted generated code in restricted Docker containers.

An eight-transformation pilot applied filler removal, imperative phrasing,
compression, I/O clarification, edge-case additions, response-scope limits,
complexity suggestions, and an identity control to 20 MBPP+ tasks.

- 160 task/transformation outcomes were recorded.
- 86 prompts changed, 71 stayed unchanged, and 3 were rejected by structural
  preservation checks.
- A further 13 changed outputs were explicitly excluded after inspection.
- The resulting candidate set has 73 changed and 71 unchanged pairs.

The pilot showed why the project needs semantic review: complexity hints and
edge-case additions can add requirements rather than restate an existing one.

### Qwen confirmatory experiment

The compact, versioned Qwen evidence contains 716 MBPP+ generation records and
326 HumanEval+ records. All completed normally with provider token counts and
without provider errors.

| Dataset | Original pass@1 | Normalized pass@1 | Paired difference, 90% CI | Total generation-token change |
| --- | ---: | ---: | ---: | ---: |
| MBPP+ | 264/358 | 267/358 | +0.84 pp [-1.58, +3.29] | +1.59% |
| HumanEval+ | 128/163 | 131/163 | +1.84 pp [-0.84, +4.85] | -11.11% |

Both intervals are inside the predeclared +/-10-point range. The correctness
result supports preservation for this frozen rule and configuration. The token
result is deliberately mixed: it does not support a universal savings claim and
does not include rewrite or human-review costs.

### Semantic review and judge calibration

Greg reviewed the 73 changed pilot pairs as 56 equivalent, 16 changed, and 1
uncertain. Max independently recorded 50 equivalent, 6 changed, and 17
uncertain. The reviewers agree on 45 pairs and disagree on 28.

Greg and Max jointly re-adjudicated the 28 disagreements. The resulting gold
set contains 57 equivalent, 5 changed, and 11 uncertain labels. The 45 initial
agreements remain unchanged; the joint review supplies the final label for each
prior disagreement. `compress_doc`, `io_spec`, and `scope_limit` are entirely
equivalent in this pilot; `complexity_hint` has 5 changed and 7 uncertain pairs;
and all 4 `edge_cases` pairs remain uncertain.

The Qwen equivalence judge returned decisions for all 73 pairs and has 91.9%
conditional accuracy across the 62 definite adjudicated labels. That headline
is unsafe: it falsely accepted all 5 adjudicated changed prompts. It is
therefore retained as a failed calibration result, not used as an automated
semantic filter.

After post-error readjudication and v4 development tuning, a new frozen
two-person-reviewed (`GM`) holdout supplied clean held-out evidence. Its 60 rows comprise
30 rewrite candidates and 30 constructed changed-risk controls, with 30 human-
equivalent and 30 human-changed labels. Frozen
`ledger-counterexample-audit-v4` on the pinned Qwen digest processed every row
without errors or abstentions. It automatically accepted 20/60 rows; all 20
were human-equivalent, and it accepted 0/30 human-changed rows. Overall
conditional accuracy was 50/60, equivalent recall was 20/30, and changed recall
was 30/30. Rewrite candidates accounted for every acceptance (20/30), while no
constructed control was accepted.

This passes the limited research gate for conservative triage but does not
establish production readiness or prove equivalence. The final labels are a
two-person review, the controls are not natural semantic drift, and 0/30 false
acceptances still permits an approximately 9.5% one-sided 95% upper bound.

### Exploratory Llama transfer

The new Llama run uses `llama3.1:8b`, Q4_K_M, digest
`46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`,
temperature 0, seed 0, a 1,024-token cap, and order seed 161803.

- All 716 MBPP+ task/variant records are present and unique: 358 original and
  358 normalized prompts.
- Generation had no provider errors.
- EvalPlus results were 220/358 original versus 214/358 normalized: -1.68
  percentage points with a paired 90% interval of [-3.74, +0.26].
- The interval stays inside the predeclared +/-10-point range, so the result
  meets the correctness-equivalence criterion.
- Total generation tokens changed by +42 across the full run, roughly +0.10%.

This is a controlled transfer check, not proof that normalization improves
Llama or every code model.

## What remains unanswered

### Program execution efficiency

COFFE was successfully smoke-tested only for prompt loading on macOS. That is
not an instruction-count or runtime result. Valid COFFE measurement requires
one Linux host with Docker, Python 3.10 or newer, and usable Linux performance
counters. Docker Desktop on macOS cannot substitute for that environment.

The repository includes `scripts/coffe-host-preflight.sh` and
`docs/guides/coffe-linux-host.md`. The preflight must pass before collection,
and the project must save host details, COFFE revision, commands, task subset,
repetitions, and exclusions with any result.

### Exploratory rewrite styles

The semantic gate is complete for this pilot. `compress_doc`, `scope_limit`,
and `io_spec` are eligible exploratory candidates. `complexity_hint` and
`edge_cases` remain negative controls: they demonstrate how helpful-looking
additions can change the task or remain too ambiguous to promote.

## Next steps

1. Provision one dedicated Linux COFFE host, run the preflight, and either
   produce a reproducible fixed-host instruction-count result on comparable
   correct outputs or explicitly omit runtime claims.
2. Regenerate all tables and figures from the checked-in canonical Qwen and
   Llama records. Keep the Llama result labeled exploratory.
3. Test any revised semantic judge only as a separately labeled, held-out
   calibration experiment; it may triage risk but cannot certify equivalence.
4. Freeze a release tag and evidence manifest that links every reported number
   to a source file and exact command.
5. Write the final paper around the evidence actually obtained: a reproducible
   correctness-preservation result, dataset-dependent token effects, the need
   for human semantic review, and the limits of automated judging.

## Evidence map

- `data/confirmatory/`: Qwen and Llama raw generations, canonical evaluation
  records, and paired-analysis JSON.
- `docs/reports/week-3.md`: Qwen confirmation, semantic audit, and judge
  calibration.
- `artifacts/reviews/`: Greg, Max, and separately attributed AI review records
  plus static comparison viewers.
- `artifacts/adjudication/promptops_label_adjudication.xlsx`: the 28-pair
  human-review adjudication ledger.
- `data/adjudicated_semantic_labels.jsonl`: the 73-pair human gold set with
  both initial labels and joint-adjudication provenance.
- `data/judge-v4-fresh-holdout-v1-labeled.csv`: the exact submitted frozen
  two-person-reviewed holdout labels; its source, manifest, predictions, and final
  report are under `runs/`.
- `docs/guides/coffe-linux-host.md`: Linux-host setup and measurement boundary.
- `docs/proposal/source/main.tex`: project questions, analysis plan, and
  decision-gated timeline.
