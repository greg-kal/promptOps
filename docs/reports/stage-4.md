# Stage 4 — local review GUI

> **Scope notice — October 25, 2026:** Historical stage report. Status and completion statements describe that stage, not the current project. Preserve its measured evidence and do not reopen completed work. Read [current scope](../project/current-scope.md) for current planning.


Completed 2026-10-15. Stopped before Stage 5 (PR verification and meeting handoff).

## Delivered

Run `python3 review_gui.py` from the repository and open http://127.0.0.1:8765.
The interface uses Python's standard library and local HTML/CSS/JavaScript.
No build, additional runtime packages or hosted service is required.

- Clean task/operator workspace covering all 160 saved outcomes, with search and
  operator/result/manual-label filters. Plain-language labels map to real operator
  names in evidence. A process strip explains the experiment stages.
- Exact word-level red/green prompt changes, original control, protected examples,
  and explicit rejected/excluded states.
- Actual Stage 3 input/output/total generation counts and generated code, with
  deltas labeled relative to the original. Unchanged pairs say shared original
  call; exclusions say not generated. There are no estimated replacement counts.
- Collapsible changed-text-only operator overview with cohort/coverage caveats.
- Separate structural checks, inspection opinions, unchanged-output explanations,
  judge-not-run status, and correctness-not-tested status. Raw evidence export.
- Manual semantic labels and notes with name, exact-pair hash and timestamp.
  Append-only local persistence and latest-per-pair JSONL export. Identical pairs
  share reviews. Notes can be saved without a semantic label. Existing human label
  files remain unchanged.
- Automated judgments hidden by default with an explicit partial-blinding notice.
- Custom request editor for plain MBPP-style descriptions or Python/docstring
  prompts, independently selected operators, progress, diffs, checks, visible
  errors, actual rewrite-call usage, saved run history and JSON export.
- Custom runs stay exploratory: no new code generation or execution, no inherited
  dataset-specific semantic certification, and no benchmark file mutations.
- In-app How to use guide plus [the GUI guide](../guides/gui.md) with launch, review, storage, export,
  model requirements, error interpretation and troubleshooting instructions.

New files: review_gui.py, gui/index.html, gui/style.css, gui/app.js,
tests/test_review_gui.py and [the GUI guide](../guides/gui.md). A screenshot is in
gui/review-workspace.jpg. The complexity operator's registry description was
clarified to describe optional guidance; no rewrite prompt template or saved
benchmark output was changed in Stage 4.

## What was verified

69 automated tests pass. Added tests cover the real 160/144 data join, exact
189-versus-184 pilot counts, missing measurement handling, review persistence and
revision history across App instances, rejected-pair/reviewer validation, custom
rule/model error separation, and exact diff reconstruction. JavaScript passed
`node --check gui/app.js`; Python compilation and git diff --check passed.

Live browser checks verified:

- Benchmark navigation, prompt differences, actual code/token table, unchanged
  shared-call explanation, excluded/not-generated behavior, inspection reveal,
  search plus excluded filtering, and guide navigation.
- Saving a synthetic uncertain review in a separate temporary test instance,
  refreshing it, and finding it through the labeled filter. That temporary server
  was stopped and cleaned up; no test reviews were added to the real state folder.
  Persistent storage across server/App restarts was also verified by automated tests.
- A real custom run through the UI using the small minimum-function example:
  drop_filler made no model call; compress_doc made one actual Qwen rewrite call
  with 289 input and 8 output tokens. Both protected assertions stayed unchanged.
  This is 297 additional exploratory rewrite tokens, not generation savings.
- Export of that run downloaded successfully. After restarting the real app,
  saved history reopened the same run and measured counts.
- Malformed Python input produced a visible error instead of starting a model run.
- Desktop visual layout and no uncaught script errors during the main workflows.
  Responsive CSS is included; a separate mobile-browser test was not performed.

The real custom run is saved in the ignored runs/gui folder as
experiment-f5e57b0c863f48788e0e3ac5bf7a9404.json. It is separate from benchmark
results. An export was downloaded via the browser during verification.

## Storage and limits

Manual reviews: runs/gui/reviews.jsonl. Exploratory runs: runs/gui/experiment-*.json.
Browser storage keeps unsaved drafts. The runs directory is ignored by Git;
export deliberately to share. No real human review file was created by QA.

The server binds to 127.0.0.1, restricts request hosts and uses same-origin/token
checks for writes. It serves only the named app assets and evidence endpoints,
not arbitrary repository files. No external assets, uploads or public hosting.
Generated code is displayed as text and never executed.

The GUI does not establish judge accuracy, semantic equivalence, code correctness,
program efficiency or total pipeline savings. It does not run a calibrated judge
on all pairs. Custom prompts run rewrites only, with explicit generation-not-
measured labels. Model failures and semantic risk remain visible.

Protected harness files, historical labels/variants and .DS_Store were left alone.
No commit, push, merge, PR modification or message to Greg was made. The app is
available locally while its terminal/server is running. See [the GUI guide](../guides/gui.md) to restart.
