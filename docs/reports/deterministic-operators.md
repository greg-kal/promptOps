# Deterministic operators (Qwen, MBPP+)

Model-free operators from `deterministic_ops.py`, applied to the 358 fresh MBPP+
tasks of the confirmatory set and run with `qwen2.5-coder:14b` (digest
`9ec8897f…6849`), temperature 0, seed 0, 1,024-token cap, order seed 20261024.
Originals are the saved confirmatory run (264/358 pass). Tasks whose prompt an
operator leaves unchanged reuse the original's row. No judge call is involved.
All files are under `data/deterministic/`.

| Variant | Changed prompts | Pass@1 (orig 264) | Diff, paired 90% CI | Within ±5 pp | Within ±3 pp | Total tokens |
| --- | ---: | ---: | ---: | :---: | :---: | ---: |
| `compress_prefix_v1` | 307 / 358 | 262 | −0.56 pp [−2.88, +1.73] | yes | yes | −2.36% |
| `scope_limit_v1` | 358 / 358 | 265 | +0.28 pp [−2.47, +3.04] | yes | no | −10.83% |
| `format_only_v1` (null control) | 358 / 358 | 264 | 0.00 pp [−2.39, +2.39] | yes | yes | +11.01% |

Paired bootstrap 95% intervals on per-task total tokens exclude zero for all
three variants. Discordant pairs (up/down): 11/13, 18/17, 13/13.

## Reading the results

- `compress_prefix_v1` and `scope_limit_v1` preserved correctness within the
  predeclared ±10 pp margin and also ±5 pp. This is one model on one dataset.
- `scope_limit_v1` is the first deterministic token saving, driven by shorter
  outputs (about −24% output tokens) and not by the prompt (+8 input tokens). The
  generation system prompt already asks for code only, so the mechanism is likely
  fewer comments or docstrings; this was not examined.
- The format-only control raised output tokens by about 18%, so format changes
  alone move token use substantially. The saved `normalize_instruction_v1` result
  (+1.59% total on MBPP+) cannot be read as a wording effect without this control.
- Generated code differed from the original run on 303/358 (`scope_limit_v1`),
  242/358 (`format_only_v1`) and 162/307 (`compress_prefix_v1`) changed prompts, while
  pass rates stayed level. About 5–10% of tasks flip outcome in either direction.

## Limits

- Rewrite, review and (not used here) judge costs are excluded from token totals.
- The 307 `compress_prefix_v1` rewrites were machine-audited as exact prefix
  strips; `data/deterministic/population-review.csv` is ready for a person to read
  and its reviewer columns are still blank.
- Not replicated on Llama or HumanEval+. Not a runtime or efficiency result.
- An earlier launch of the generation stopped after 7 rows and its partial file was
  discarded; the evidence here is the complete second run. One `scope_limit_v1`
  evaluation batch hung for hours and was recovered by killing its container so the
  harness could split the batch; all 358 rows have results with no execution errors.
