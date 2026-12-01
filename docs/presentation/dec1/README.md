# Dec 1 handoff

Greg owns code, commands, and experiment runs. Max can use the slide and prompts below without running anything. The preview makes no model call. Both supported model names use the same automatic prefix rule; model-specific policy selection is Dec 2 work.

## Replay and evidence

[Results](results.md) were replayed with `promptops.py analyze` from the canonical paths in `data/study_config.json` → `dev_replay.models`. Original rows come from `data/confirmatory/`; rewritten rows are the assembled 358-task files in `data/deterministic/`, including original rows for unchanged tasks. No new generations were made. Input and output are provider-reported generation tokens; total is their sum.

All pass counts and rounded percentages match `docs/presentation/README.md` rows “MBPP+ guarded prefix compression” and “MBPP+ function-only suffix”, including slide 12's −10.8% and +4.4%. No discrepancy found. These are aggregate single-run MBPP+ results, not per-prompt guarantees.

The existing `data/deterministic/population-review.csv` records 307 prefix edits; its reviewer fields remain blank. This prototype does not add annotations or claim that population has been fully reviewed. Demo 1 is the exact original MBPP/100 record from that file, and the observed rewrite matches its saved rewritten field.

## Max's slide

**Title: One guarded edit today; model-specific choices next**

- Today: preview a guarded prefix removal, with the model, rule, and exact diff.
- Aggregate MBPP+ function-only suffix: Qwen **−10.83%** total tokens; Llama **+4.39%**.
- Keep the suffix experimental; build model-specific selection on Dec 2.

**Speaker note:** Both models share the same automatic prefix behavior today. Across 358 MBPP+ tasks, prefix compression changed Qwen from 264 to 262 passes and Llama stayed at 220, with total tokens down 2.36% and 2.76%. The experimental function-only suffix produced 265 Qwen passes and 215 Llama passes. Its opposite token effects motivate model-specific selection, but these aggregate results do not tell us which edit wins on a new individual prompt. We preserve examples and signatures structurally; we do not claim a semantic guarantee.

## Max's prompts and lines

### Demo 1 — MBPP/100

Copy exactly:

```text
"""
Write a function to find the next smallest palindrome of a specified integer, returned as an integer.
assert next_smallest_palindrome(99)==101
"""
```

Observed diff on both model settings:

```diff
-Write a function to find the next smallest palindrome of a specified integer, returned as an integer.
+Find the next smallest palindrome of a specified integer, returned as an integer.
```

Say: “The guard removes the introductory phrase and keeps the integer output requirement and example exactly as written.” No individual token-saving claim is made. This task has no explicit signature to preserve.

### Demo 2 — explicit explanation request

```text
Write a function that returns the square of an integer. Return the function and a short explanation of how it works.
def square(n: int) -> int:
    pass
assert square(3) == 9
assert square(-2) == 4
```

Observed result on both model settings: unchanged, with reason “description does not start with 'Write a (python) function to '.” The signature, examples, and explanation requirement remain exact.

Say: “This prompt asks for an explanation, and the automatic path leaves the whole prompt intact; the experimental function-only suffix is not applied.”

## Greg's walkthrough

From the repo root, run these exact commands (Python only; no Ollama or Docker):

```bash
for model in qwen2.5-coder:14b llama3.1:8b; do
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-prefix.txt
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-explanation.txt
done
```

Multiline stdin is also supported:

```bash
python3 promptops.py preview --model qwen2.5-coder:14b --prompt-file - <<'PROMPT'
Write a function that returns the square of an integer. Return the function and a short explanation of how it works.
def square(n: int) -> int:
    pass
assert square(3) == 9
assert square(-2) == 4
PROMPT
```

Optional experimental comparison (can conflict with explanation requests):

```bash
python3 promptops.py preview --model qwen2.5-coder:14b --prompt-file docs/presentation/dec1/demo-prefix.txt --experimental-function-only
```

Use `--prompt 'text'` for a single argument. For Python docstring tasks use `--dataset humaneval_plus`. Prompts without a safely locatable description pass through unchanged.

Replay the six table rows into fresh output paths:

```bash
replay_dir=$(mktemp -d /tmp/promptops-dec1.XXXXXX)
for model in qwen llama3.1; do
  original="data/confirmatory/confirmatory-mbpp-$model-original-canonical.jsonl"
  prefix=qwen
  if [ "$model" = llama3.1 ]; then prefix=llama; fi
  python3 promptops.py analyze --original "$original" --normalized "$original" --output "$replay_dir/$prefix-original.json"
  for rule in compress_prefix_v1 scope_limit_v1; do
    python3 promptops.py analyze --original "$original" --normalized "data/deterministic/$prefix-mbpp-$rule-assembled.jsonl" --output "$replay_dir/$prefix-$rule.json"
  done
done
```

Read `normalized_passed` and each token field's `normalized_total`. Total change is `100 * difference_total / original_total` under `total_tokens`.

Validation completed: four file-based walkthrough calls, multiline stdin and experimental behavior in unit tests, and 70 tests across the following commands:

```bash
python3 -m unittest discover -s tests -p 'test_promptops.py'
python3 -m unittest discover -s tests -p 'test_deterministic_ops.py'
python3 -m unittest discover -s tests -p 'test_operators.py'
python3 -m unittest discover -s tests -p 'test_report.py'
```

No new annotations, datasets, generations, or third-model setup. No installed-wheel check was run; packaging now includes the existing `scripts` package needed by the preview command.
