# Stage 5 — verified PR and meeting handoff

> **Scope notice — October 25, 2026:** Historical stage report. Status and completion statements describe that stage, not the current project. Preserve its measured evidence and do not reopen completed work. Read [current scope](../project/current-scope.md) for current planning.


Completed October 15, 2026. This completes the staged Week 1 rework handoff;
research validation remains explicitly pending.

## Delivered to the review branch

Content commit `f7fcb91` — Complete Week 1 Qwen experiments and local review workspace —
was pushed to `origin/max_work`. GitHub PR #1's head matched that exact commit.
The final status-document update records these confirmed checks separately.

PR: https://github.com/greg-kal/promptOps/pull/1
Title: Week 1: Qwen rewrite experiments, measured usage, and review GUI
Head: max_work. Base: main. State: open draft.

The stale description was replaced with the actual included tools, dataset,
measured counts, GUI/reproduction commands, and limitations. GitHub reported
MERGEABLE / CLEAN after the content push. No GitHub CI checks are configured or
reported; local test results are not described as CI. Greg retains the merge
decision. No merge, rebase, push to main, reviewer request, or message was sent.

## Verification performed

- Refreshed origin. Main remains `97bd78b`; no upstream merge/rebase was needed.
- 69 automated tests, JavaScript syntax and diff-formatting checks passed.
- `python3 verify_week1.py` checks all 160 outcomes, exact originals/protected
  content, 16 exclusions, 144 candidates, 51 unchanged reviews, 93 generations,
  exact model/decoding settings, provider counts, 144 pair references/arithmetic,
  historical uncertain labels, and 63 source/evidence integrity hashes.
- Rebuilt paired comparison JSONL and the usage-summary JSON into a temporary
  folder; both match saved outputs byte-for-byte, without model calls.
- Exported a clean Git archive of the content commit and reran all 69 tests,
  the offline verifier, and JavaScript syntax checks there. This passed without
  local caches, model access, ignored runs state, or unstaged files.
- Confirmed protected promptops.py, tests/test_promptops.py and README, historical
  variants and human labels remain unchanged. .DS_Store was never staged.
- Verified remote PR file inventory and exact head commit after push. The new
  data, raw outputs, GUI, reports, verification command and brief are available
  in the branch, rather than only in local ignored files.

Literal model-produced trailing spaces remain in generated HTML/diff evidence;
.gitattributes limits the formatting exception to those two generated files.
Raw model outputs were not edited to satisfy a whitespace check.

## Review packet for Greg

Start with [the meeting brief](../project/meeting-brief.md): a plain-language status explanation, measured
findings, five-minute demonstration, artifact locations and concrete questions.
The brief was prepared but not sent.

To review on another machine after checking out max_work:

```sh
python3 -m unittest discover -s tests
python3 verify_week1.py
python3 review_gui.py
```

Then open http://127.0.0.1:8765 and choose How to use. Viewing saved results needs
no model or extra packages. New custom rewrites require the pinned Qwen model
and Ollama. [The GUI guide](../guides/gui.md) contains full launch/storage/export instructions.

The real GUI smoke run was copied byte-for-byte from ignored local history into
`data/stage4_gui_smoke_run.json`. Personal `runs/gui/` reviews/history, model files,
caches, .DS_Store and historical ignored 20-pair Llama predictions are not part
of the new shared evidence. The new Qwen run evidence is included under data/.

## What can be stated accurately

- 160 recorded operator outcomes; 144 screened candidates, not 160 successful rewrites.
- 93 actual full generations; no failures/truncations; 144 comparisons, with
  71 unchanged pairs explicitly sharing an original measurement.
- Across 73 changed-text comparisons, generation tokens increased by 63 (+0.46%).
  Some operator subsets used fewer generation tokens, but cohorts differ.
- Judge execution smoke tests and actual rewrite/generation token measurements
  are available. Definite human calibration, code correctness, program efficiency
  and total pipeline savings are not established.

The brief and PR make those distinctions explicit. No later weekly tasks were
started as part of this handoff.
