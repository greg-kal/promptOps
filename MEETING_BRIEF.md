# Week 1 review with Greg

Prepared for Max on October 15, 2026. This brief has not been sent to Greg.

## A short explanation you can use

“Last time, I had implemented the tools and run a limited rule-only sample. I
have now run all eight operators independently on the same 20 MBPP+ tasks and
matched your saved Qwen model digest and generation settings. There are 160
recorded outcomes, readable diffs and a working local review GUI.

“I also generated real code completions from the originals and screened rewrites.
Those are actual Ollama token counts, not tokenizer estimates. Across the 73
changed prompts, generation usage was nearly unchanged overall: 63 more tokens,
or +0.46%. Some operator subsets used fewer tokens, but I have not established
that their code is correct or that the whole pipeline saves usage.”

## What is ready to show

- **Model alignment:** qwen2.5-coder:14b, Q4_K_M, digest
  `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`.
  Generation matches your saved system instruction, temperature 0, seed 0 and
  1,024-token output limit. Your active runtime/context/hardware remain unconfirmed.
- **Complete collection:** 20 original tasks × eight independent operators = 160
  outcomes. 86 changed, 71 unchanged, three rejected. Codex inspection excluded
  13 more questionable outputs, leaving 144 candidates. All failures and reasons
  remain inspectable; 160 outcomes does not mean 160 successful rewrites.
- **Unchanged cases:** all 51 non-identity no-ops have separate Qwen applicability
  reviews (45 justified, six uncertain) and Codex inspection notes. Neither is
  human gold. The requests already start with direct commands, explaining the
  filler/imperative no-ops in this sample.
- **Real generation:** 93 distinct texts received full model calls: 20 originals
  and 73 changed rewrites. All completed, with no errors/truncations or missing
  counts. They support 144 paired records; the 71 unchanged pairs share their
  original measurement and are not independent repeat generations.
- **Judge:** seven Qwen execution-smoke cases, five real calls and two shortcuts,
  no response errors. The judge was not run on every candidate; accuracy remains
  unmeasured. Max's three historical uncertain labels are preserved.
- **GUI:** task/operator selection, highlighted text differences, exact generated
  code and token counts, explanations, saved manual reviews, exports, custom
  exploratory rewrites, and built-in instructions.

## Actual generation findings

Across 73 changed-text comparisons: original 13,598 tokens → rewritten 13,661.
Inputs increased by 1,007; outputs decreased by 944; net +63 (+0.46%). These
comparison totals reuse some original measurements. Actual experiment usage
across the 93 distinct calls was 17,465 tokens, counted once per call.

- Compress description: 20 pairs, 230 fewer total generation tokens (−6.05%).
- Input/output format: 16 screened pairs, 224 fewer (−7.54%).
- Function-only response: 20 pairs, 688 fewer (−18.09%).
- Edge-case additions: four changed screened pairs, 137 more (+18.27%).
- Complexity suggestions: 13 changed screened pairs, 1,068 more (+47.09%).

Subsets differ and correctness is untested, so these are not established rankings
or optimization wins. Rewrite/review/judge overhead is separate. Total pipeline
savings, judge accuracy, generated-code correctness and program runtime gains
have not been demonstrated. This is the same 20-task development sample, not a
held-out or statistically established general result.

## A five-minute demonstration

1. From the repository run `python3 review_gui.py`, then open
   http://127.0.0.1:8765. Greg can do this after checking out `max_work`; reading
   saved results needs no model download or extra Python packages.
2. Select **Mbpp/126 → Compress description → Prompt changes** to show the exact
   rewrite and unchanged assertion.
3. Open **Code & tokens**: original 58 input + 131 output; rewrite 53 + 131.
   This is five actual generation tokens fewer on this pair.
4. Select **Original control → Code & tokens** to explain shared measurement reuse.
5. Search **630**, select excluded edge-case/complexity results, reveal inspection
   under **Checks & evidence**. The added four-axis-neighbor interpretation
   conflicts with the protected nine-coordinate example. A structural pass is
   not a semantic-equivalence proof.
6. Open **Try a prompt**, use the small example and select filler/compression.
   Explain that this makes new rewrites only; the displayed usage is rewrite-model
   usage, not new code-generation usage. Saved demo evidence is also available in
   `data/stage4_gui_smoke_run.json` without rerunning a model.
7. Show **Your review** and **How to use**. Enter only actual human judgments;
   automated opinions are kept separate and hidden by default for review.

## Questions to settle together

- Do your current model digest, 1,024-token budget, system instruction and active
  context still match the saved configuration? Local active context was observed
  at 4,096 tokens; your runtime version/hardware are not confirmed.
- Are the 16 explicit exclusions and 144 remaining candidates an acceptable
  handoff, or should particular operators be revised before further experiments?
- Should complexity suggestions stay in the operator set given their observed
  usage increase and semantic risks?
- Does this exact-text baseline reuse design fit the comparisons you want, or
  should later runs use independent repeated generations?
- Who will perform the definite human equivalence labels and generated-code
  correctness checks before making optimization claims?

These are discussion points, not additional work started in this handoff.

## Where Greg can find the work

Draft PR: https://github.com/greg-kal/promptOps/pull/1, head `max_work`, base `main`.
Keep it a draft and let Greg decide when to merge.

- `GUI_GUIDE.md`: setup, usage, storage and sharing instructions.
- `verify_week1.py`: one offline command to verify saved evidence without Ollama.
- `STAGE2_REPORT.md`, `STAGE3_REPORT.md`, `STAGE4_REPORT.md`: detailed measured work.
- `data/week1_qwen_screened_v3.jsonl`: all 160 outcomes with exclusion reasons.
- `data/week1_qwen_candidates_v3.jsonl`: 144 screened candidates.
- `data/week1_stage2_comparison.html`: static original/rewrite/diff comparison.
- `data/stage3_qwen_generations_v1.jsonl`: raw responses, extracted code and actual counts.
- `data/stage3_qwen_comparisons_v1.jsonl`: all 144 paired comparisons.
- `data/stage3_qwen_usage_summary_v1.json`: coverage and measured usage summaries.
- `data/week1_artifact_manifest.json`: artifact integrity hashes.

Personal GUI review state in `runs/gui/` is local and ignored by Git. Export
manual reviews deliberately. The GUI smoke run has a separate shareable copy in
`data/`; historical full 20-pair Llama predictions under `runs/` remain local and
are not part of the new Qwen evidence. Models themselves are not stored in Git.
