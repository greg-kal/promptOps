# Week 1 rework — stage checkpoints

> **Scope notice — October 25, 2026:** Historical completed Week 1 checklist. Its stage-stop instructions and old weekly restrictions do not govern current work; do not restart these stages. Read [current scope](current-scope.md) for current planning.


Execute one stage at a time. Stop after each stage for Max's review. Do not start
later weekly work. Implemented, mocked/automatically tested, live measured, and
validated are distinct statuses. Preserve historical evidence and unrelated
changes. Follow ../AGENTS.md.

## Stage 1 — inspect and align (complete, 2026-10-15)
- [x] Inspect branch, changes, existing code/data, and repository rules.
- [x] Fetch origin without merging; inspect Greg's current committed settings.
- [x] Confirm historical 20-task sample matches Greg's pilot manifest.
- [x] Align role defaults with qwen2.5-coder:14b and generation budget with Greg's saved 1024-token setting.
- [x] Save model digest/settings in data/week1_alignment_config.json.
- [x] Run automated checks (49 passing; these do not validate model behavior).
- [x] Finish model download and verify digest and quantization.
- [x] Make a real generation call and save provider counts and completion: data/stage1_model_verification.json (44 input / 91 output tokens).
- [x] Update status and stop for review.

## Stage 2 — operators, 160 variants, and differences (complete with explicit exclusions, 2026-10-15)
- [x] Inspect/fix eight operators while preserving protected code/examples.
- [x] Verify actual Qwen responses and version any changed templates.
- [x] Independently run eight operators on each of the same 20 MBPP+ originals.
- [x] Save 160 accounted-for records, exact model/settings/templates, actual rewrite usage/latency, and errors; preserve earlier dataset.
- [x] Verify missing/duplicate combinations and structural failures; resolve or flag failures, never silently substitute identity.
- [x] Produce exact diffs and changed/unchanged/error counts by operator.
- [x] Review unchanged non-identity outputs using separate LLM calls and manual inspection; record justified/missed opportunity/uncertain explanations.
- [x] Inspect changed outputs for omitted/invented requirements and fix/rerun affected cases.
- [x] Test, save evidence, report and stop for review.

Evidence: data/week1_qwen_variants_v3.jsonl (160 outcomes),
data/week1_qwen_screened_v3.jsonl (160 with inspection),
data/week1_qwen_candidates_v3.jsonl (144 candidates),
data/week1_stage2_comparison.html/.diff/.json, and
[The Stage 2 report](../reports/stage-2.md). Three model outputs were rejected; thirteen more are excluded
by inspection. They remain recorded and are not silently replaced. Human
semantic validation remains pending. At that checkpoint, Stage 3 had not run.

## Stage 3 — judge smoke test and real generation comparisons (complete, 2026-10-15)
- [x] Live-smoke-test Qwen judge and separately test uncertain/invalid-response/error handling with simulated responses; record actual calls, counts, latency and digest. Preserve three human uncertain labels. Do not claim accuracy.
- [x] Review comparison runner and define paired baseline reuse and call order.
- [x] Pilot then measure originals and all usable variants with actual Qwen completions, matching saved generation settings and pinned digest.
- [x] Save exact prompts, code, provider input/output/total counts, duration, settings and completion status; errors are not estimates, truncations are flagged/excluded from complete comparisons.
- [x] Summarize paired generation-token changes and coverage by operator. Save rewrite/judge usage separately; do not claim total pipeline savings or code correctness.
- [x] Test, save evidence, report and stop for review.

Evidence: [the Stage 3 report](../reports/stage-3.md) and data/stage3_qwen_* files. Seven judge smoke
cases (five model calls), 93 full generations, 144 paired records, no failed or
truncated calls. Overall changed-text generation usage +63 tokens (+0.46%);
correctness and total pipeline savings are not established. Stopped before GUI.

## Stage 4 — comparison GUI and custom prompts (complete, 2026-10-15)
- [x] Build repository-local task/operator selection, original and eight variants, highlighted diffs, status/errors, unchanged explanations, judge results, actual usage and clearly labeled historical estimates.
- [x] Add filters, review notes/labels/export/persistence, separating human/model judgments and allowing model predictions to be hidden.
- [x] Add custom-prompt input and independent selected operators, diffs, errors, save/export; keep exploratory data separate.
- [x] Verify with actual saved results; document setup/launch in an allowed file.
- [x] Report and stop for review.

Evidence: [the Stage 4 report](../reports/stage-4.md), [the GUI guide](../guides/gui.md), review_gui.py and gui/. Verified
browser navigation, saved reviews in an isolated test instance, real custom
Qwen rewrite + rule result, export and saved history after restart. All 69 tests
pass. New exploratory usage was 289 input + 8 output tokens. No generated code
was executed, and no automated test labels were saved to real review data.

## Stage 5 — verification, PR and meeting brief (complete, 2026-10-15)
- [x] Verify deliverables, tests, live evidence, settings, coverage, exclusions and reproducibility.
- [x] Update allowed documentation and stale draft PR #1 description.
- [x] Ensure Greg can access artifacts; ignored files are not on GitHub.
- [x] Show status/branch before push; use max_work and PR, never main. Do not merge or message Greg without authorization.
- [x] Prepare meeting brief with actual work/runs/findings, model alignment, locations, unresolved issues/questions, and limits. Do not send automatically.
- [x] Report completion only for stages supported by saved evidence.

Evidence: [the Stage 5 report](../reports/stage-5.md), [the meeting brief](meeting-brief.md), verify_week1.py and updated draft
PR #1. Content commit f7fcb91 was pushed to max_work and verified on GitHub.
Clean-archive checks passed; protected files and historical labels remain
unchanged. No merge or message to Greg. Research validation remains pending.
