# PromptOps review workspace

## Open it

The app runs locally. From the repository folder:

```sh
python3 review_gui.py
```

Open **http://127.0.0.1:8765** in a browser. Keep the terminal running. No extra
Python packages, Node setup, Docker, or hosting account are required. Reading
saved benchmark results does not call Ollama. New custom rewrites require Ollama
and the pinned `qwen2.5-coder:14b` installation from Stage 1.

If you need the full folder command:

```sh
cd "/Users/homefolder2/Desktop/Black Hole/PRESENT/STANFORD/Year 1/Fall Quarter 2026/CS329M - Machine Programming/Final Project/promptOps"
python3 review_gui.py
```

To stop, finish any active rewrite run, then press Ctrl+C in that terminal. If
the port is already used, run `python3 review_gui.py --port 8766` and open the
address printed by the server. Do not publish or bind the app to a public host.

## 1. Review the saved benchmark

1. Choose **Benchmark review**. The top figures show the actual saved experiment:
   20 tasks, 160 operator outcomes, 93 generation calls, and +0.46% generation
   tokens across the 73 changed-text comparisons.
2. Select a task on the left. Search by task ID or words in the original request.
   Filters narrow by operator, changed/unchanged/excluded result, or your labels.
3. Select one of the task's eight operator versions. Each starts from the
   original, never another operator's output. The original control stays exact.
4. **Prompt changes** shows the original and rewrite with red removals and green
   additions. Assertions and code remain visible. Rejected outputs have no usable
   rewritten prompt; excluded outputs remain visible for inspection.
5. **Code & tokens** shows actual input, output and total generation tokens, their
   differences, and the saved code on both sides. Negative means fewer tokens.
   Missing results say not measured, not zero. Identical prompts explicitly share
   one saved measurement rather than pretending to be two independent calls.
6. **Checks & evidence** separates protected-content preservation, Codex inspection,
   equivalence judging, and generated-code correctness. Reveal automated judgments
   to read the reasons or export exact underlying requests and responses.
7. **See results by operator** gives changed-text-only totals over each available
   screened subset. Subsets differ, so percentages are not a fair ranking alone.

Generation counts are real Ollama provider counts, including the system/model
prompt and the complete generated response before code extraction. They are not
`cl100k_base` estimates, monetary costs, or program runtime. The current benchmark
screen does not prove semantic equivalence, correctness, or total pipeline savings.
The equivalence judge only had a separate smoke test; it did not judge all pairs.

## 2. Save your own review

Open **Your review**, enter your name, and choose:

- **Same meaning:** both requests permit the same required behavior.
- **Changed meaning:** a requirement, restriction or behavior was added or removed.
- **Uncertain:** you cannot defend either conclusion.
- **Not labeled · note only:** keep a note without giving a semantic label.

Explain your reasoning, then press **Save review**. Drafts are kept in this browser,
but the explicit save writes to disk. Saved reviews survive browser refresh and
server restart. Saving again appends a revision; exports contain the latest review
for each exact original/rewrite pair. Identical pairs share the same review even
when they came from different operators. Only returned rewrite pairs can be labeled.

Automated judgments are hidden by default. Operator names and exclusion status
remain visible, so this is partial blinding. Model opinions are never inserted
into human label fields. Historical label files, including Max's three uncertain
judgments, are untouched. The **Export your reviews** link downloads JSONL with
exact prompts, pair hashes, dataset, reviewer, human label, notes and timestamp.
A note-only record has a null label and cannot establish binary accuracy.

## 3. Try a custom prompt

1. Open **Try a prompt** and use the example or paste a coding request.
2. Choose the format: plain request (optionally followed by assertions), or valid
   Python containing a target function and triple-quoted docstring.
3. Select independent operators. Start with one or two. Rule operators are quick;
   model-backed paths may take longer. The interface shows progress and each result
   as it finishes. One custom run is active at a time.
4. Press **Rewrite selected operators**. The app verifies the installed model digest,
   applies each operator to the original, and checks protected content.
5. Inspect the highlighted differences and errors. Actual rewrite-call counts appear
   with each result. A Python rule has zero model calls. Generation usage explicitly
   stays not measured: this workspace does not generate or execute new programs.
6. Export the run, or reopen it from **Saved exploratory runs**. Exports retain the
   original, outputs, errors, model information and exact model calls.

Custom runs are exploratory. They do not inherit the benchmark's dataset-specific
screening decisions and have not been semantically audited. Do not assume that a
structural pass means the new request is equivalent. A failure is never silently
replaced by the original prompt.

## What is saved, and where

- `runs/gui/reviews.jsonl`: append-only manual review history.
- `runs/gui/experiment-<id>.json`: saved exploratory runs.
- Browser storage: unsaved review drafts, your last entered name, prompt drafts,
  and the active custom-run reference. This storage is specific to browser/address.
- `data/`: benchmark files from Stages 1–3, read by the app and not edited by it.

The `runs/` directory is Git-ignored. Export deliberately to share with Greg;
local saves do not put files on GitHub. Exported files contain whatever prompts
and notes you entered. The app binds only to your machine and makes no hosted
uploads. Raw generated code is displayed as text and is never executed.

## Troubleshooting

- **Page unavailable:** start the server and use its printed address.
- **No matches:** reset the operator/result/review filters or clear search.
- **Custom rewrite failed:** read the error, verify Ollama is running and the pinned
  Qwen model is installed. A model mismatch is reported rather than silently using
  another model. Saved past runs remain available.
- **Python request could not be parsed:** use a valid function/docstring prompt or
  switch to plain-request format.
- **Counts missing:** excluded benchmark variants have no generation measurements.
  Custom rewrites report only rewrite-model usage. Neither is an estimated zero.
- **A browser refresh cleared a result:** reopen it from saved exploratory history.
- **Need fully blind research labeling:** this interface only partially blinds the
  process. Use a separately prepared review set and do not copy model predictions.

The **How to use** tab repeats the main instructions inside the app.

## Verify the shared evidence without running models

After checking out max_work, run `python3 verify_week1.py`. It checks saved
coverage, originals, protected content, provider counts, pair references,
arithmetic and artifact hashes without Ollama, network access or code execution.
The shareable GUI smoke run is `data/stage4_gui_smoke_run.json`; personal
reviews and exploratory history under runs/gui are still local only.
