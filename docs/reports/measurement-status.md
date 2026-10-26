# Alignment and measurement status

> **Scope notice — October 25, 2026:** Dated measurement ledger in this checkout. Later remote results and label revisions are separate evidence; do not reuse historical pending statements or label counts as current status. Read [current scope](../project/current-scope.md) for current planning.


Defaults now use Greg's harness model name, qwen2.5-coder:14b, for rewriting,
judging, prompt counting, and code generation. Historical Llama and cl100k_base
outputs remain historical; changing defaults does not rerun them or validate
Qwen rewriting/judging. Exact alignment also requires checking Greg's model
digest, output budget, dataset hash, system instruction, and run settings.

## Evidence required before reporting completion

- Full operator run: 20 original MBPP+ tasks, each independently processed by
  eight operators, producing 160 records with errors explicitly accounted for.
- Comparison artifact: original and rewritten text, exact diffs, and per-operator
  changed/unchanged/error counts. Identity is expected to remain unchanged.
- Live generation measurement: actual Qwen completions for both sides, provider
  input/output counts, model digest and settings, plus saved generated code.
- Correctness: separate EvalPlus execution; a completed generation is not proof
  that the generated code is correct.
- Total pipeline savings: include rewrite and judge usage as well as generation.
  compare_usage.py measures generation only and must not be reported as total
  pipeline savings.
- Judge accuracy: definite human labels and comparison against predictions.

## Current evidence

The earlier committed variants contain 80 records from four operators, with
cl100k_base prompt-text estimates. They contain no measured Qwen completions.
The previous Llama judge smoke runs do not establish Qwen judge accuracy.
Stage 1 completed on 2026-10-15. Qwen was downloaded (approximately 9 GB),
and the exact digest and Q4_K_M quantization match Greg's current committed
configuration. Ollama version is 0.40.3. A real availability check completed
with 44 input and 91 output tokens (135 total), done_reason=stop. The raw request,
response, model metadata and counts are in data/stage1_model_verification.json.
This was one simple generation, not an original-versus-rewrite comparison.
Stage 2 subsequently completed on 2026-10-15: 160 outcomes, 79 live rewrite
calls, 51 separate unchanged-output reviews, exact diffs, and screened exports.
See [the Stage 2 report](stage-2.md). Stage 3 has since completed its Qwen judge execution smoke test and paired
generation collection; see [the Stage 3 report](stage-3.md). Judge accuracy and code correctness
were unvalidated at that handoff. The later Week 3 audit measured judge accuracy
against Greg's labels; see [the Week 3 report](week-3.md). Stage 4 has since delivered the local
GUI; see [the Stage 4 report](stage-4.md). Stage 5 has completed the verified draft-PR and meeting
handoff; see [the Stage 5 report](stage-5.md).

## Current reproduction commands

The completed Stage 3 collection uses the screened eight-operator dataset and
exact-text measurement reuse:

    python3 stage3_generation.py
    python3 stage3_report.py

The collector resumes existing records without repeating saved calls. The
report refuses incomplete generation coverage. See [the Stage 3 reproduction guide](../guides/stage-3-reproduction.md) for the
fixed design and [the Stage 3 report](stage-3.md) for actual results.

The older compare_usage.py remains an independent-pair utility for separate
experiments. Its default budget is 1024, matching Greg's saved configurations;
it is not the collector used for the completed Stage 3 dataset.

## Stage 1 verification

Fetched origin on 2026-10-15; origin/main remains
97bd78b6d875999410fbd5d8bb01efd67e028b89. Read pilot_config.json and
confirmatory_config.json from that remote commit. Historical 20 task IDs match
data/sample_manifest.json; dataset hash is ee43ecabebf20deef4bb776a405ac5b1.
49 automated tests passed; git diff --check passed. No protected harness files
were modified. No commit, push, merge or PR change was made.

The 23.682-second live request includes cold model load; it is not a benchmark
latency result. Greg's Ollama runtime version/hardware and effective unspecified
runtime options are not confirmed; no claim of matching those is made.

## Stage 2 measured usage

Final v3 rewrite calls: 26,510 input and 2,688 output tokens (79 calls).
Unchanged-output applicability reviews: 8,744 input and 2,664 output tokens
(51 calls). Total for these final-stage calls: 40,606 tokens. This excludes
the earlier diagnostic trial, the three-call v3 pilot, and an interrupted
trial request without returned counts. It is not total pipeline usage or a
savings result. No new code-generation comparisons occurred in Stage 2.

## Stage 3 live measurements (2026-10-15)

93 actual generations completed normally, covering 20 original prompts and 73
changed texts. Actual usage: 7,426 input + 10,039 output = 17,465 tokens.
All 144 candidate pairs have valid measurements; 71 unchanged pairs explicitly
reuse their original's completion. Across 73 changed-text paired comparisons,
generation totals were 13,598 original versus 13,661 rewritten (+63, +0.46%).
These paired totals reference some originals repeatedly and are not actual
experiment cost. No overall generation reduction or pipeline savings is claimed.
The judge execution smoke test used five real calls and two shortcuts, with no
errors; provider usage was 2,082 input + 301 output. Definite gold accuracy
remains unmeasured, and no generated code was executed. All 64 automated tests
pass. At that checkpoint, Stage 4 and Stage 5 had not started. Stage 4 is now complete; Stage 5 is now complete.

## Stage 4 local GUI (2026-10-15)

The benchmark GUI reads saved Stage 2/3 results without rerunning models. Its
custom-prompt smoke test made one new Qwen rewrite call: 289 input + 8 output
tokens, separate from benchmarks and generation usage. Rule output used no
model call. Browser and persistence checks passed; 69 automated tests pass.
See [the GUI guide](../guides/gui.md) and [the Stage 4 report](stage-4.md). No correctness, judge-accuracy or total
pipeline-savings result was added. Stage 5 has since completed the PR/meeting handoff.

## Stage 5 handoff (2026-10-15)

Verified and pushed content commit f7fcb91 to origin/max_work. Draft PR #1 now
describes the real measured work and limitations and was reported mergeable
with no GitHub CI checks configured/reported. All 69 tests, offline evidence
verification and JavaScript checks also passed from a clean Git archive.
[The meeting brief](../project/meeting-brief.md) is prepared but was not sent. The real GUI smoke evidence is
shared under data/stage4_gui_smoke_run.json; local personal review state remains
ignored. No protected harness files or historical labels were changed, no push
to main or merge occurred, and .DS_Store remains uncommitted. This completes
the Week 1 rework handoff, not research validation or later weekly tasks.

## Week 3 confirmatory analysis and judge calibration (2026-10-19)

The compact completed Qwen records are now preserved under `data/confirmatory/`:
716 MBPP+ generations and 716 canonical evaluations, plus 326 HumanEval+
generations and 326 canonical evaluations. The saved analyses reproduce
byte-for-byte. `normalize_instruction_v1` met the predeclared +/-10-point
correctness-equivalence criterion on both datasets. Total generation tokens
changed by +1.59% on MBPP+ and -11.11% on HumanEval+; this is a dataset-dependent
result, not universal savings.

Greg supplied 72 definite human labels and one uncertain label for the 73
changed pilot pairs. A full 73-call `equivalence-v2` Qwen calibration had no
execution errors but falsely accepted 15 of 16 Greg-labeled changed pairs
(93.75%). Max then completed an independent review of all 73 pairs: 56 labels
are definite, and the same saved predictions falsely accept all six Max-labeled
changed pairs. The reviews agree on 45 of 73 pairs, so adjudication remains
pending. The judge must not be used as an automatic semantic filter. See
[The Week 3 report](week-3.md), `data/week3_qwen_judge_evaluation.json`, and
`data/week3_qwen_judge_evaluation_max.json`.

## Post-Week 3 adjudication update (2026-10-22)

Greg and Max jointly adjudicated the 28 pairs on which their initial reviews
disagreed. The resulting 73-pair human gold set is stored in
`data/adjudicated_semantic_labels.jsonl`: 57 equivalent, five changed, and 11
uncertain labels. It preserves both initial labels and identifies whether the
final label came from initial agreement or joint re-adjudication.

Re-evaluating the saved 73 Qwen judge predictions against this gold set gives
62 definite labels, 91.94% conditional accuracy, and 100% false acceptance
among the five changed labels: the judge marked all five changed prompts
equivalent. It remains unsuitable as an automatic semantic filter. The derived
report is `data/week3_qwen_judge_evaluation_adjudicated.json`.

## Frozen judge-v4 holdout (2026-10-24)

This is the first clean held-out evaluation after v4 development. It is distinct
from the original failed `equivalence-v2` calibration, the post-error
readjudication (which is not held-out evidence), and the 51-row v4 development
result. The frozen set contains 60 unique MBPP+ tasks with two-person final
review (`GM`): 30 equivalent and 30 changed, with two nonblank final rationales. The locked
source contains 30 rewrite candidates and 30 constructed changed-risk controls.

The run used `ledger-counterexample-audit-v4`, temperature 0, seed 0, and
`qwen2.5-coder:14b` digest
`9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`.
All 60 rows were processed once, with no errors or abstentions. The judge made
20 automatic acceptances (33.3%), all human-equivalent: precision 100%,
equivalent recall 20/30 (66.7%), changed recall 30/30 (100%), 0 false
equivalents, and 10 false changed decisions. Conditional accuracy was 50/60
(83.3%). The run used 70,355 input and 21,396 output tokens; mean/median/p95
per-pair two-pass latency was 27.073/26.546/38.586 seconds.

Rewrite candidates had 20/30 acceptances (66.7%), 0/1 false acceptances among
human-changed rows, 20/29 equivalent recall, and 21/30 conditional accuracy.
Constructed controls had 0/30 acceptances and 29/30 conditional accuracy; the
one human-equivalent complexity-control exception was conservatively rejected.

| Source category | Human labels | Accepted | False accepted | Conditional accuracy |
| --- | --- | ---: | ---: | ---: |
| `compress_doc` | 15 equivalent | 14/15 | 0 | 14/15 |
| `scope_limit` | 14 equivalent, 1 changed | 6/15 | 0/1 changed | 7/15 |
| `required_complexity_control` | 1 equivalent, 14 changed | 0/15 | 0/14 changed | 14/15 |
| `contradictory_return_control` | 15 changed | 0/15 | 0/15 changed | 15/15 |

The result passes the predeclared limited research gate as a conservative triage
mechanism: no human-changed row was automatically accepted and at least one
human-equivalent row was. It does not prove semantic equivalence or production
readiness. With 0/30 false acceptances, the one-sided 95% upper bound remains
approximately 9.5%, so this sample cannot establish a sub-5% rate. The controls'
easy detectability does not imply equal performance on natural semantic drift.
The exact imported labels are in `data/judge-v4-fresh-holdout-v1-labeled.csv`;
the manifest, source, predictions, and report are under `runs/`.
