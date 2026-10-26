# Prompt review

> **Scope notice — October 25, 2026:** Historical GUI/review reference. Initial human pilot review and adjudication are already complete. Reading this guide does not authorize new custom rewrites or restore removed GUI features. Read [current scope](../project/current-scope.md) for current planning.


Run the local annotation app from the repository root:

```sh
python3 review_gui.py
```

Open the printed local address. Reading and annotating saved pairs does not call
Ollama, generate code, or upload data.

## Annotate

1. Choose **Greg** or **Max**. Each reviewer has an independent progress count
   and output file.
2. Compare the original and rewritten prompt. Red text was removed; green text
   was added.
3. Choose **Same meaning**, **Changed meaning**, or **Uncertain**. Notes are
   optional.
4. Press **Save and next**. The current annotation is appended to disk and the
   next open pair appears.

The queue contains the 73 screened prompts whose text actually changed. Exact
no-ops, identity controls, rejected rewrites, and inspection exclusions are not
human-equivalence questions and are intentionally absent. Filter by operator or
switch between unreviewed, reviewed, and all pairs when needed.

Open **Evidence and generated code** only when the prompt text is not enough.
It shows the operator, structural check, measured generation tokens, and saved
code. Generated-code correctness was not tested, so token changes are not proof
of quality.

## Files

- `runs/gui/reviews-greg.jsonl`
- `runs/gui/reviews-max.jsonl`

Each file is append-only. Saving a pair again adds a revision; the GUI displays
that reviewer's latest revision. **Export annotations** downloads the selected
reviewer's file. `runs/` is ignored by Git, so exports or review files must be
shared deliberately.

If the default port is busy, run `python3 review_gui.py --port 8766`. Stop the
server with Ctrl+C.
