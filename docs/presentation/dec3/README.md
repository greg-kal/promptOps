# Dec 3 demo freeze

## Max’s 90-second rehearsal

**0–30 seconds — Qwen default.** “For MBPP/100, the preview strips ‘Write a function to’ and keeps the integer return requirement and the example. In this saved Qwen run, the prefix edit increased total tokens from 171 to 196. Both versions passed the base and plus suites. Across the 358 paired MBPP+ tasks, the same rule saved 2.36%. The prefix review covered 59 sampled edits. Max adjudicated the 21 disagreements alone.”

**30–65 seconds — experimental selection.** “The selector ranks saved aggregate token totals after checking paired correctness within a ±10 percentage-point margin. With the experimental suffix eligible, Qwen ranks it first at 64,030 tokens across 358 tasks, 10.83% below its original. Llama ranks the prefix first at 39,533, 2.76% below its original. In the separate MBPP/100 replay, Qwen’s suffix used 136 versus 171 tokens and Llama’s prefix used 104 versus 108. All displayed runs passed both suites.”

**65–90 seconds — explanation request.** “This prompt asks for a function and a short explanation. The preview retains the complete prompt, including its signature and examples, for both models in both modes. The historical generation system instruction says to return only complete Python code, which can suppress separate prose. The preview verified that the request survives selection. Generation of an explanation is unverified. The wording guard for extra output is a heuristic.”

## Greg’s commands and expected outputs

Run from the repo root.

```bash
python3 promptops.py preview --model qwen2.5-coder:14b --task MBPP/100
python3 promptops.py preview --model qwen2.5-coder:14b --task MBPP/100 --experimental-selection
python3 promptops.py preview --model llama3.1:8b --task MBPP/100
python3 promptops.py preview --model llama3.1:8b --task MBPP/100 --experimental-selection

for model in qwen2.5-coder:14b llama3.1:8b; do
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-explanation.txt
  python3 promptops.py preview --model "$model" --prompt-file docs/presentation/dec1/demo-explanation.txt --experimental-selection
done
```

| Saved MBPP/100 replay | Selected rule | Input + output = total | Base / plus, both rows |
|---|---|---|---|
| Qwen default | Guarded prefix | 61 + 110 = 171 → 57 + 139 = 196 | pass / pass |
| Qwen experimental selection | Experimental function-only suffix | 61 + 110 = 171 → 69 + 67 = 136 | pass / pass |
| Llama both modes | Guarded prefix | 60 + 48 = 108 → 56 + 48 = 104 | pass / pass |

The explanation commands show `Selected rule: original`, an unchanged result, the effective code-only system instruction, and the unverified-generation notice. This pasted prompt has no saved metrics or verdicts.

For a quick selector check, paste prompts with “Write a function to double an integer,” “Write a function that doubles an integer,” and “Write a function to double an integer. Include two unit tests.” Use `--prompt` and try both modes. Expect prefix by default and either Qwen suffix or Llama prefix with experimental selection for the first. Expect original for the second and prefix for the third in both modes. The Dec 1 `--experimental-function-only` flag explicitly appends the suffix after prefix handling. The Dec 2 `--experimental-selection` flag ranks eligible standalone variants.

Verified the matched prompts, code, token counts, and suite verdicts against the canonical records, including the saved system instruction. The full suite runs with `python3 -m unittest discover -s tests`. Review provenance is recorded in [the task history](../../project/task-history.md) and [the sample summary](../../../data/review/compress-prefix-59/summary.json).
