# Analysis plan: Llama replication of the deterministic operators

Written before any Llama result for these variants exists. The Qwen result
(`docs/reports/deterministic-operators.md`) was exploratory: the three variants were
chosen after seeing the pilot. This replication is the confirmatory test.

## Design

- Model `llama3.1:8b`, digest `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`,
  temperature 0, seed 0, 1,024-token cap, order seed 161803 (as in the saved Llama run).
- The same 358 MBPP+ tasks and the same variant prompts as Qwen
  (`data/deterministic/variants.jsonl`): `compress_prefix_v1` (307 changed),
  `scope_limit_v1` (358), `format_only_v1` (358, null control).
- Baseline is the saved Llama original run (220/358). Unchanged prompts reuse the
  original row, as in the Qwen analysis.
- Evaluation with the pinned EvalPlus image, 4g memory, 512 pids, batch size 50.

## Pre-declared outcomes and rules

1. **Correctness (primary).** Paired risk difference with a 90% profile-likelihood
   interval, per variant. Equivalence at ±10 pp is the declared criterion; ±5 pp is
   reported as a secondary, stricter criterion. No other margin is introduced.
2. **Tokens (secondary).** Percentage change in total, input and output tokens with
   a seeded paired bootstrap 95% interval. Reported per variant, not pooled.
3. **Discordance.** Up/down counts are reported for every variant. The null control
   gives the baseline flip rate.

## Decisions

- `scope_limit_v1` replicates **correctness** if its interval lies inside ±10 pp, and
  replicates **token savings** only if its total-token interval excludes zero on the
  negative side. If only one holds, only that part is reported as replicated.
- A variant whose interval leaves ±10 pp is reported as not preserving correctness
  on this model; it is not retuned.
- The format-only control is interpreted only as a baseline for perturbation size.
- No variant is added, edited or dropped after results are seen. Any further
  variant is a new, separately labeled experiment.

## Out of scope

Runtime efficiency, the semantic judge, and any claim beyond one prompt family on
local quantized models.
