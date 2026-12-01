# Dec 2 handoff

## Max’s slide

**MBPP/100 replay and the 358-task rule ranking**

| Scope | Qwen 2.5 Coder 14B | Llama 3.1 8B |
|---|---|---|
| Saved MBPP/100 with experimental selection | Function-only suffix, **171 → 136 tokens** (61 + 110 → 69 + 67) | Guarded prefix, **108 → 104 tokens** (60 + 48 → 56 + 48) |
| Aggregate MBPP+, 358 paired tasks | Suffix ranks first, **−10.83%** total tokens vs. original | Prefix ranks first, **−2.76%** total tokens vs. original |

Speaker note. Every displayed MBPP/100 run passed the base and plus suites. In default mode, Qwen selects the prefix and goes from 171 to 196 tokens on this task, even though that rule saved 2.36% across the benchmark. The selector uses aggregate results. The task replay shows what happened in this particular saved run.

## Greg’s demo

Run from the repository root.

```bash
for model in qwen2.5-coder:14b llama3.1:8b; do
  python3 promptops.py preview --model "$model" --task MBPP/100
  python3 promptops.py preview --model "$model" --task MBPP/100 --experimental-selection
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-explanation.txt
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-explanation.txt --experimental-selection
  python3 promptops.py preview --model "$model" --prompt 'Write a function to double an integer. Include two unit tests.' --experimental-selection
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-prefix.txt --experimental-function-only
done
```

The last command explicitly appends the suffix after prefix handling, as on Dec 1. Experimental selection instead compares standalone variants, so the selected prompt matches the saved variant. Replay requires an exact match to the archived source prompt and checks the original and selected prompt hashes. The archive records suite verdicts and failing cases. It has no individual verdicts for passing cases.

Both modes preserve the explanation prompt. The existing generation system instruction says “Return only complete Python code that satisfies the requested function and tests.” This can conflict with the request for a separate explanation. The preview verifies preservation of the user prompt. Explanation support in actual generation remains unverified.

## Evidence and validation

The selector reads the canonical paths in `data/study_config.json` and uses `scripts.report.compare`. The paired 90% confidence interval for the pass-rate difference must fit within ±10 percentage points, the Dec 1 analysis margin. All four rewrites meet this benchmark criterion. The original is always eligible. Prefix eligibility depends on the guard, and its population review remains incomplete. The suffix requires experimental selection and a conservative wording screen for requests for additional output. That screen is a heuristic for natural-language phrasing.

| Model | Ranked by aggregate tokens, low to high |
|---|---|
| Qwen | Suffix 64,030, prefix 70,111, original 71,803 |
| Llama | Prefix 39,533, original 40,656, suffix 42,439 |

Verified all 12 CLI calls above and checked the replay output against the canonical records. These 70 tests passed.

```bash
python3 -m unittest discover -s tests -p 'test_promptops.py'
python3 -m unittest discover -s tests -p 'test_deterministic_ops.py'
python3 -m unittest discover -s tests -p 'test_operators.py'
python3 -m unittest discover -s tests -p 'test_report.py'
```
