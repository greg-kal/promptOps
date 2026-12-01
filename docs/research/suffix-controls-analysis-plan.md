# Analysis plan: suffix controls and verb-swap decomposition

Written before any result for these variants exists. All three are controls that
explain two earlier observations, not new candidate operators:

1. On Qwen, `scope_limit_v1` cut total tokens 10.8% but on Llama it raised them 4.4%.
   Is the effect caused by the directive's content, or by appending any sentence?
2. The format-only control raised output tokens (Qwen +18%, Llama +22%) while the saved
   `normalize_instruction_v1` showed +1.6% total (Qwen MBPP+). Which component of
   `normalize_instruction_v1` accounts for the difference?

## Variants (`scripts/deterministic_ops.py`, prompts in `data/deterministic/variants-controls.jsonl`)

| Variant | Change | Question it answers |
| --- | --- | --- |
| `neutral_suffix_v1` | appends "Read the task description carefully, then solve it." | Does any extra sentence move tokens? |
| `paraphrase_suffix_v1` | appends "Output code only." | Is the directive effect wording-independent? |
| `verb_swap_v1` | "Write a (python) function" → "Implement a function" only (352/358 changed) | Is the verb the offsetting component? |

Same 358 MBPP+ tasks, models, decoding, order seeds and baselines as the earlier
runs (Qwen order seed 20261024 and baseline 264/358; Llama seed 161803 and baseline
220/358), pinned EvalPlus image, 4g/512 pids/batch 50.

## Outcomes

Correctness: paired risk difference, 90% profile-likelihood interval, equivalence at
±10 pp with ±5 pp secondary (same as before). Tokens: percentage change in output and
total tokens with a seeded paired bootstrap 95% interval, per model. Up/down
discordant counts are reported for every variant.

## Interpretation rules (fixed in advance)

Let S be `scope_limit_v1`'s output-token change on the model and N, P the neutral and
paraphrase changes.

- **Directive effect:** P is within 25% of S (relative) **and** N's interval includes
  zero or its magnitude is under half of S. Conclusion: the saving comes from the
  content of the instruction, not from appended text.
- **Extra-sentence effect:** N's magnitude is at least half of S with the same sign.
  Conclusion: any appended sentence moves output length; the `scope_limit` saving is
  not specific to its content.
- **Wording-specific effect:** P is under half of S and N is near zero. Conclusion:
  the effect depends on the exact `scope_limit` string and is not general.
- Anything else is reported as inconclusive; no threshold is changed afterwards.
- `verb_swap_v1` is read against `format_only_v1` and the saved
  `normalize_instruction_v1`: if verb_swap's total-token change opposes format_only's,
  the verb accounts for the offset; if its change is near zero, the offset arises
  from interaction between components and is reported as such.

No variant is added, tuned or dropped after results are seen. Out of scope:
HumanEval+, runtime, the judge.
