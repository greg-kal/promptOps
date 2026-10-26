# Stage 3 — real Qwen generation comparisons

> **Scope notice — October 25, 2026:** Historical stage report. Status and completion statements describe that stage, not the current project. Preserve its measured evidence and do not reopen completed work. Read [current scope](../project/current-scope.md) for current planning.


Completed 2026-10-15. Stopped before Stage 4. No GUI, PR update, merge or push
was performed in this stage. Generated code was saved but never executed.

## What actually ran

- Seven Qwen equivalence-judge smoke cases: five real calls, identity shortcut,
  and structural rejection. No response errors. Exact requests and responses
  are saved. This is an execution check, not judge accuracy. Max's three human
  uncertain labels remain unchanged.
- An original/compress_doc live pilot pair, followed by the rest of the fixed
  generation plan: 93 distinct prompt texts, all completed normally, no failures,
  no truncation, no missing provider counts.
- 144 valid candidate comparisons across the same 20 MBPP+ tasks. The 16 Stage 2
  exclusions were not generated. 73 comparisons change text; 71 unchanged pairs
  share the original's measured completion and have zero difference by reuse.

Model: qwen2.5-coder:14b, full digest
9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849,
Q4_K_M, temperature 0, seed 0, 1024 output tokens, exactly Greg's harness system
instruction. These match his saved configuration. Active local context was
observed as 4096 tokens on the GPU; Greg's active context/runtime/hardware have
not been verified. This new operator experiment is not a replication of Greg's
normalize_instruction_v1 experiment.

## Measured original-versus-rewrite results

Across the 73 changed-text comparisons, matched originals total 13,598 generation
tokens and rewrites total 13,661: **63 more tokens (+0.46%)**. Inputs increased
by 1,007 tokens; outputs decreased by 944. This overall comparison does not show
a generation-token reduction. It excludes the 71 unchanged shared measurements.

Some originals are referenced by several changed variants. These paired totals
are comparison totals, not the actual number of tokens consumed by the study.
The actual 93 calls consumed 17,465 tokens (7,426 input + 10,039 output):
20 original calls used 3,804; 73 changed-rewrite calls used 13,661. Comparing those
two unequal call groups directly would be misleading.

Per-operator results below compare only changed variants with their matching
original measurements; negative differences mean fewer generation tokens.

- complexity_hint: 13 pairs; 2,268 → 3,336 total tokens (+1,068, +47.09%). Input change +781; output change +287.

- compress_doc: 20 pairs; 3,804 → 3,574 total tokens (-230, -6.05%). Input change -102; output change -128.

- edge_cases: 4 pairs; 750 → 887 total tokens (+137, +18.27%). Input change +84; output change +53.

- io_spec: 16 pairs; 2,972 → 2,748 total tokens (-224, -7.54%). Input change +84; output change -308.

- scope_limit: 20 pairs; 3,804 → 3,116 total tokens (-688, -18.09%). Input change +160; output change -848.

The compression and scope groups cover all 20 tasks. Other operators have smaller
screened subsets, so their percentages are not directly comparable rankings.
Filler removal, imperative conversion and identity made no changes in this
sample; they reference saved originals, not independent repeat generations.

Pilot example, Mbpp/126: original 58 input + 131 output = 189 tokens; compressed
53 input + 131 output = 184 tokens. That is an actual five-token difference.
All input counts include the system/model-template overhead used by the harness;
output counts cover the full raw response before code extraction.

## Separate measured overhead

- Stage 2 final rewrite run: 26,510 input + 2,688 output = 29,198 tokens.
- Stage 2 unchanged-applicability review: 8,744 input + 2,664 output = 11,408.
- Stage 3 judge smoke: 2,082 input + 301 output = 2,383.
- Stage 3 generation collection: 7,426 input + 10,039 output = 17,465.

These final runs account for 60,454 measured tokens across their distinct calls.
Earlier diagnostic trials, v3 pilot and Stage 1 availability check are separate;
one interrupted trial had no returned usage. This is not a total-development
cost or a deployed-pipeline comparison. Total pipeline savings are not established.
Local Ollama tokens are usage counts, not monetary charges.

## Files and reproduction

- data/stage3_qwen_generations_v1.jsonl: 93 full raw model responses, exact requests,
  extracted code, counts, completion status and provenance.
- data/stage3_qwen_comparisons_v1.jsonl: all 144 original/rewrite comparisons with
  exact measurement references, explicit reuse and per-pair deltas.
- data/stage3_qwen_usage_summary_v1.json: coverage, actual call usage, paired
  comparison totals and per-operator results.
- data/stage3_qwen_judge_smoke_v2.jsonl: seven smoke cases, five raw judge calls.
- data/stage3_qwen_judge_smoke_summary_v2.json: smoke counts and unmeasured accuracy.
- data/stage3_ollama_residency_observation.json: point-in-time local runtime observation.
- [Stage 3 reproduction guide](../guides/stage-3-reproduction.md): commands, fixed design, reuse rules and interpretation.

The canonical collector is stage3_generation.py. It pins the digest and dataset,
verifies exact originals, saves resumable prompt-level results and rejects
incompatible resume files. The older compare_usage.py remains an independent-pair
utility; it now rejects explicitly excluded inputs. stage3_report.py produces
comparisons only after the complete generation plan is present.

## Verification and limits

64 automated tests passed, including simulated malformed judge output, network
failure, missing token counts, truncation, explicit screening and measurement
reuse. Verified all 93 exact request settings and raw provider counts, all 20
original baselines, 73 changed texts, 71 shared unchanged comparisons, and all
144 pair references and deltas. git diff --check passed. Protected harness files,
historical variants and human labels are unchanged. No commit/push/merge/PR
mutation was made; these results are local until the handoff stage.

A normal stop establishes response completion, not correct Python behavior.
No generated program was executed or benchmark-tested. Semantic equivalence,
judge accuracy, generated-code correctness, program efficiency and total pipeline
savings remain unestablished. Generation timings include loading/cache/runtime
effects and are not a controlled speed comparison. The same 20 development
prompts were used; no held-out generalization or statistical significance is
claimed. The interactive GUI remains Stage 4 and has not started.
