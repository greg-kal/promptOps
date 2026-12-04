# HumanEval+ scope-limit model expansion

The expansion used the same 161 structurally valid HumanEval+ prompts as the
Qwen 14B preflight. Each model used its pinned MBPP+
build, the same system instruction, temperature 0, seed 0 and 1,024 output tokens.
The run interleaved the original and rewritten jobs using order seed 42. Scores
come from the pinned EvalPlus image. [Qwen 14B preflight](humaneval-scope-preflight.md)

| Model | Paired tasks | Passes, original → scope | Change in pass rate, 90% CI | Total generation tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 7B | 161 | 131 → 130 | −0.62 pp [−4.73, +3.45] | 46,934 → 38,416 (−18.15%) |
| Gemma 2 2B | 161 | 60 → 60 | 0.00 pp [−3.69, +3.69] | 66,685 → 46,252 (−30.64%) |
| Mistral 7B | 160 | 57 → 50 | −4.38 pp [−10.36, +1.53] | 78,724 → 62,181 (−21.01%) |

Qwen and Gemma met the study's ±10 percentage-point equivalence margin.
Mistral's interval extended below −10 points. Its original reply on
`HumanEval/111` lacked a terminal response and token counts across retries.
Both arms of that task were excluded from Mistral's scores and token totals.
[Archived plans, summaries and canonical scores](../../data/confirmatory/humaneval-scope-expansion-v1/)

## Mistral paraphrase control

This exploratory comparison followed the scope-limit run. It uses the same 160
complete Mistral pairs, adding `Output code only.` through
`paraphrase_suffix_v1`. The saved original and scope arms are reused. The model
digest, system message, decoder settings, dataset release and evaluator image
match the scope run. The code-only instruction permits code beyond the single
function, so the control varies both wording and how narrowly the requested
output is specified.

Both the initial requests and the exact retries for `HumanEval/19` and
`HumanEval/137` lacked terminal token counts. All three arms below use the
remaining 158 tasks. [Control plans, scores and retries](../../data/confirmatory/humaneval-scope-expansion-v1/mistral-7b/paraphrase/)

| Mistral comparison | Passes | Change in pass rate, 90% CI | Total generation tokens |
| --- | ---: | ---: | ---: |
| Original → scope limit | 57 → 50 | −4.43 pp [−10.49, +1.55] | 77,507 → 61,272 (−20.95%) |
| Original → paraphrase | 57 → 52 | −3.16 pp [−8.87, +2.46] | 77,507 → 75,188 (−2.99%) |
| Scope limit → paraphrase | 50 → 52 | +1.27 pp [−2.98, +5.60] | 61,272 → 75,188 (+22.71%) |

The paraphrase met the ±10 percentage-point margin against the original. The
direct correctness interval covered zero. The smaller token saving with the
paraphrase shows that the saving was sensitive to the choice of instruction
on these tasks.

```bash
python3 -m scripts.mistral_humaneval_control --plan
python3 -m scripts.mistral_humaneval_control
```

## Mistral scope-limit outcome audit

The scope arm saved an average of 63.1 generation
tokens on the 37 tasks that passed in both arms, 88.2 on the 13 improvements,
103.2 on the 20 regressions and 122.2 on the 90 tasks that failed in both arms.
The groups describe observed outcomes and token use. [Paired outcome breakdown](../../data/confirmatory/humaneval-scope-expansion-v1/mistral-7b/scope-outcomes.json)

Each row below records an issue visible in the failing output or a relevant
change visible in the passing output. All 20 regressions failed the base suite.
In the improvements, three original
outputs passed the base suite and failed plus, nine failed both suites and one
timed out in both. No reviewed regression visibly dropped a helper that it still
called. One left an unimported type annotation, and several replaced correct
algorithms with shorter, incorrect ones. [Original scores](../../data/confirmatory/humaneval-scope-expansion-v1/mistral-7b/original-canonical.jsonl) · [Scope scores](../../data/confirmatory/humaneval-scope-expansion-v1/mistral-7b/scope_limit_v1-canonical.jsonl)

### Regressions

| Task | Defect in the scope-limit output |
| --- | --- |
| HumanEval/5 | Adds neighboring values and the delimiter instead of inserting the delimiter as a separate element. |
| HumanEval/20 | Compares each value with a running candidate, including itself, instead of comparing distinct pairs. |
| HumanEval/25 | References `List` without importing it and deduplicates prime factors with a set. |
| HumanEval/37 | Sorts even-valued elements instead of elements at even positions and truncates the result with `zip`. |
| HumanEval/40 | Checks set differences without summing triples. |
| HumanEval/43 | Checks adjacent and mirrored pairs only, missing valid partners at other positions. |
| HumanEval/44 | Never updates the loop's `digits` condition during base conversion. |
| HumanEval/59 | Returns 2 for any even input greater than 2 and otherwise returns the first odd divisor it finds. |
| HumanEval/78 | Compares hexadecimal characters to decimal strings, omitting the prime digits B and D. |
| HumanEval/85 | Swaps the position and value roles in `enumerate` and sums indices. |
| HumanEval/87 | Keeps only the first match per row, reverses its column number and sorts pairs using a nonexistent fourth field. |
| HumanEval/88 | Indexes the empty list, calls `sum` with an integer where an iterable is required and sorts in place. |
| HumanEval/98 | Uppercases the input before checking case, so originally lowercase vowels can count. |
| HumanEval/103 | Drops the required `0b` prefix from the binary result. |
| HumanEval/106 | Starts the computation at zero instead of one. |
| HumanEval/119 | Checks only one of the two concatenation orders. |
| HumanEval/121 | Selects even values at odd positions, the reverse of the requested conditions. |
| HumanEval/136 | Returns a bare negative number when there are no positive values, instead of a tuple with `None`. |
| HumanEval/149 | Adds the odd-length strings back and the final alphabetical sort overrides length as the primary key. |
| HumanEval/154 | Produces invalid Python and rotates the first string instead of the second. |

### Improvements

| Task | Change in the scope-limit output |
| --- | --- |
| HumanEval/13 | Uses remainder-based Euclid instead of repeated subtraction. The original failed plus on two large, nearly equal inputs. |
| HumanEval/18 | Advances one position at a time and counts overlapping matches. |
| HumanEval/24 | Removes the obsolete `fractions.gcd` import and searches for a proper divisor directly. |
| HumanEval/49 | Uses modular `pow`, which handles the plus case with zero exponent and modulus 1. |
| HumanEval/54 | Compares sets of characters without imposing multiplicity constraints. |
| HumanEval/55 | Returns zero for the zeroth Fibonacci number. |
| HumanEval/71 | Rejects degenerate triangles with strict triangle inequalities. |
| HumanEval/84 | Sums the decimal digits before converting to binary and removes failing top-level assertions. |
| HumanEval/89 | Rotates by four positions instead of two and removes failing top-level assertions. |
| HumanEval/94 | Uses the required entry-point name and sums integer digits instead of strings. |
| HumanEval/148 | Excludes the endpoints and preserves orbital order for either input order. |
| HumanEval/153 | Tracks the maximum strength and keeps the earliest extension at that score. |
| HumanEval/155 | Counts digits from the absolute-value string. The original loop timed out and could fail to advance for negative inputs or zero digits. |
