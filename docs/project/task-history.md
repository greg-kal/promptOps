# Task history

Plain-language log of what was done and what it showed, oldest first. Dates are commit dates from GitHub; entries marked local are not committed yet. Updated after every task. Last updated 2026-11-28.

**Question:** can a code prompt be rewritten (shorter or tidier) without changing what it asks for or hurting the code a model writes, and does it save tokens?

## October 2026

**10-08** (`d88ff06`, `ae08935`) Built the harness: sample benchmark tasks, generate code with a local Ollama model, test it in locked-down Docker, compare paired results. Set up a 20-task MBPP+ pilot and loaded one HumanEval+ and one COFFE (runtime) prompt as smoke tests. Pilot numbers were not saved in the repo.

**10-09 to 10-10** (`76ce7ca`, `97bd78b`) Froze the main test before running it: 358 fresh MBPP+ tasks and 163 HumanEval+ tasks, rewrite `normalize_instruction_v1`, Qwen 2.5 Coder 14B, "same" means within ±10 points. MBPP+ result: 264 → 267 of 358 passed (+0.84 pts), total tokens +1.59%.

**10-12** (`7c57626`, `7dd5090`) Added eight prompt rewrite rules (some use a model) and a model-based "are these two prompts equivalent?" judge, plus a human review workflow. Only smoke-tested.

**10-15** (`f7fcb91`, PR #1) Ran all eight rewrites on the 20 pilot tasks with Qwen: 160 outcomes, 86 changed, 71 unchanged, 3 rejected. After inspection, 144 usable pairs. Generated code for all of them (93 runs). Changed pairs used 63 more tokens overall (+0.46%), so no overall saving. By rule: scope_limit −18.1%, io_spec −7.5%, compress_doc −6.1%, edge_cases +18.3%, complexity_hint +47.1%. Built a local review GUI. Opened a draft pull request.

**10-18** (`fc16a97`, `920c553`) Fixed validation guards and merged Max's branch into main. Redesigned the annotation GUI.

**10-19** (`cd799a9`, `07c62c9`, `2390901`) Greg labelled the 73 changed pilot pairs: 56 equivalent, 16 changed, 1 uncertain. Max labelled them independently: 50 / 6 / 17. They agreed on 45 of 73. The model judge falsely accepted 15 of Greg's 16 changed pairs (94%). Saved the confirmed Qwen results: HumanEval+ 128 → 131 of 163 (+1.84 pts), tokens −11.11%. Both datasets stayed inside ±10 points, but token savings differ by dataset.

**10-20** (`342223b`) Hardening: outputs can no longer be overwritten, bad inputs are rejected, an empty code block no longer counts as a success. The judge also falsely accepted all 6 of Max's changed pairs. 76 tests passed.

**10-21** (`bfa58af` to `cfbaad0`) Revised the proposal, organised the docs, added presentation figures. Llama 3.1 8B check on MBPP+: 220 → 214 of 358 (−1.68 pts, interval −3.74 to +0.26), tokens +0.10%. Still within ±10. Wrote the Linux setup for runtime (COFFE) measurement; no runtime result exists.

**10-22** (`774d2d7`, `5337b6d`, `6febe20`) Greg and Max resolved their 28 disagreements together: gold set 57 equivalent, 5 changed, 11 uncertain. The judge was 92% accurate on the 62 definite labels but still accepted all 5 changed prompts. A later targeted re-check of the judge's mistakes moved the gold set to 48 / 14 / 11 (this is analysis after seeing errors, not clean evidence). Built calibration tools and a revised judge (v4), tuned on development data.

**10-24** (`46f4170`) Tested judge v4 once on a frozen set of 60 pairs: accepted 20, none of the 30 human-changed. This is weak evidence: only 1 of the 30 natural rewrites was human-changed, and the other 30 were deliberately obvious. It cost about 1,529 tokens and 27 seconds per pair, versus about 5 tokens saved per pair by the pilot's compress-style rewrites.

**10-25** (`9b6322a` to `360c9dd`) Changed direction: use fixed, model-free rewrite rules and read every rewritten prompt, with no judge. On the 358 MBPP+ tasks:

| Rule | Qwen passes (264 base) | Qwen tokens | Llama passes (220 base) | Llama tokens |
| --- | ---: | ---: | ---: | ---: |
| compress_prefix | 262 | −2.36% | 220 | −2.76% |
| scope_limit | 265 | −10.83% | 215 | +4.39% |
| format_only (control) | 264 | +11.01% | 212 | +6.90% |

Controls showed Qwen's saving comes only from the exact sentence "Return only the function, no explanation." A harmless extra sentence cost Llama about 3 pts (209 of 358). Only compress_prefix cost nothing on both models. The judge was retired from routine use, runtime (COFFE) work was dropped, and the README was rewritten.

## November 2026

**11-18** (`fabfbd1`) Edited `.gitignore`.

**11-23** (committed 11-24, `a5da40f`) Planned the next phase of the study (specification preservation, pass rate, total cost). Decisions: HumanEval+ is the held-out set; the 5% limit counts changed prompts; add `qwen2.5-coder:7b`; Greg and Max settle review disagreements together. Wrote `docs/project/v2-code-proposal.md` and `docs/research/study-v2-analysis-plan.md`.

Built step 1, which needs no model runs: `spec.py` (splits a prompt into locked and editable parts), `ledger.py` (counts tokens by stage), `report.py` (review-sample bounds, comparison tables, Pareto frontier), `study_config.json`, and tests. Replaying the saved MBPP+ runs reproduces every README number.

What it found:
- `normalize_instruction_v1` breaks the structure lock everywhere: all 163 HumanEval+ prompts no longer parse as Python, and all 358 MBPP+ prompts have their examples rewritten. It is now an unlocked reference, not a candidate.
- `compress_prefix_v1` changes none of the 163 held-out prompts, so it is dev-only.
- 163 tasks gives about ±4 points of precision, so tight margins and per-category claims are out.
- Model output that fails to parse as Python is 0 to 2 per 358 per variant, so extraction is not distorting results.
- Fixed a parsing bug: prose lines starting "from" or "import" ended the editable text early. Only HumanEval/99 and /129 change; no MBPP+ prompt does. 5 of 163 held-out tasks still have requirement text locked after the examples; they are now flagged for reviewers.

118 tests pass.

**11-24** (no new runs) Drafted the note to Max about the review rubric and pulled an example for each review label from the 20 pilot tasks, none of which are in the 307-rewrite review set. The pilot data has no clean "material" or "uncertain" example, so those two were made up and marked as such. Draft 1 of the rubric was then written and reviewed. Main problem: its "uncertain" definition would count small harmless changes against the 5% limit. A revised wording was suggested; it is not yet agreed with Max.

**11-24** (no model runs) Max agreed to the revised rubric and it is now frozen (`docs/research/review-rubric.md`). Built the review tool (`review_sheet.py` and a new local page): hides which method made each rewrite, times each item, reports agreement, and has a joint step for disagreements. The old review GUI was left alone because it shows method names. Exported all 307 compress_prefix rewrites to `data/review/compress-prefix-census/`. Tested in headless Chrome; 124 tests pass. No labels yet. Caveat: all 307 are the same kind of edit, which the rubric rules "none", so agreement scores from this set will say little. Ollama was not running, so the 7B model is not pinned.

**11-24** (local) Everything above was committed and pushed (`a5da40f`). Chose to label a sample of 59 compress_prefix rewrites, not all 307. Exported it to `data/review/compress-prefix-59/`; its mix of prompt lengths and constraint tags is within 1 point of the full 307. No labels yet.

**11-24** (local) Greg finished labeling the 59-item sample; the saves were checked and are complete. Results are left out here until Max has labeled independently.

**11-24** Committed and pushed the 59-item sample and updated docs on branch `review-sample-59`. Greg's label file stays on Greg's machine.

**11-24** (local) Audited the repo for unnecessary code and files; nothing was removed. About 4,250 lines can go without reversing an earlier decision to keep them (unused review sheet, duplicate HTML viewers, old handoff notes, one unused script). About 1,600 more if the Week 1 scripts and the old review GUI are dropped. The Week 1 evidence checker now fails: 8 files differ from its saved hashes. All 124 tests pass.

**11-27** (`3f9bb16`) Greg's labels for the 59-item sample were pushed to `review-sample-59`.

**11-28** (`f01b51c`, `f4d6640`) Max labeled the 59-item sample independently. Greg: 59 minor. Max: 5 none, 38 minor, 7 uncertain, 8 material, 1 critical. Raw agreement 64% on the five labels and 73% on whether an item counts toward the 5% limit. Cohen's κ is 0 because Greg used a single label. 21 disagreements.

**11-28** (`703d7e1`) Max adjudicated the 21 disagreements alone, at Greg's request; the analysis plan says jointly, so the report must say this. All 21 were set to minor. Final labels: 59 minor (38 agreed, 21 adjudicated), 0 counting toward the limit, 0 critical. The one-sided 95% upper bound on the material-change rate is 4.95%, so `compress_prefix_v1` passes the semantic gate on this sample. Outputs are `final.jsonl` and `summary.json` in `data/review/compress-prefix-59/`. Greg has not yet confirmed the final labels.

**11-28** (no runs) `qwen2.5-coder:7b` is pulled on Max's machine: Q4_K_M, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`. It is not yet pinned in `study_config.json`.

**11-28** (local) Archived the COFFE large-input results and the HumanEval/95
reference replay, along with the frozen judge v4 inputs and predictions. The
offline checker reproduced all 16 paired analyses and the judge holdout
report. Updated the ignored LaTeX draft and mapped the presentation figures
to their saved results. [Evidence and commands](../research/final-artifacts.md) · [Presentation figures](../presentation/README.md)

## Next

1. Greg confirms the final labels; open a pull request and merge `review-sample-59` into main.
2. Build the LLM structured rewrite and the search baseline on MBPP+; pin `qwen2.5-coder:7b` in `study_config.json`.
3. Set the token budget, freeze everything, run HumanEval+ once.
4. Final presentation: slides due Tuesday 2026-12-01, 4:00 pm PT. Final report due 2026-12-06.
5. Rewrite the README next steps.
