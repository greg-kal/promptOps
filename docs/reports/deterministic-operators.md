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
- Llama replication below; not yet run on HumanEval+. Not a runtime or efficiency result.
- An earlier launch of the generation stopped after 7 rows and its partial file was
  discarded; the evidence here is the complete second run. One `scope_limit_v1`
  evaluation batch hung for hours and was recovered by killing its container so the
  harness could split the batch; all 358 rows have results with no execution errors.

## Llama 3.1 8B replication (confirmatory, per the pre-declared plan)

Same prompts and tasks, `llama3.1:8b` (digest `46e0c10c…666e`), order seed 161803,
original baseline 220/358. Plan: `docs/research/deterministic-operators-analysis-plan.md`
(committed before any Llama result). Files: `data/deterministic/llama-mbpp-*`.

| Variant | Pass@1 | Diff, paired 90% CI | Up/down | Within ±5 pp | Total tokens (input / output) |
| --- | ---: | ---: | ---: | :---: | ---: |
| `compress_prefix_v1` | 220 | 0.00 pp [−1.90, +1.90] | 8/8 | yes | −2.76% (−4.82% / +1.41%) |
| `scope_limit_v1` | 215 | −1.40 pp [−3.40, +0.50] | 6/11 | yes | **+4.39%** (+10.52% / −8.05%) |
| `format_only_v1` (control) | 212 | −2.23 pp [−4.59, −0.01] | 8/16 | yes | +6.90% (−0.78% / +22.46%) |

- **Correctness replicates** for both operators within ±10 and ±5 pp.
- **`scope_limit_v1` token savings do not replicate.** Llama already writes terse
  code (about 125 characters, almost no echoed tests), so there is little to remove,
  and the 8 added input tokens outweigh the 8% output reduction. The Qwen saving is
  model-specific.
- **`compress_prefix_v1` saving replicates** in direction and size (−2.8%), driven
  by input tokens.
- **The format-only control costs Llama about 2 pp** (interval just excludes zero)
  and adds output tokens, consistent with the earlier `normalize_instruction_v1`
  Llama result (−1.68 pp). Format changes are not free on this model.
