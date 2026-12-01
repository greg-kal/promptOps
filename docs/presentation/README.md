# Presentation evidence and assets

## Checkpoint evidence freeze

- Git baseline: bfa58af65bb7b5ea85866531208b41d959cce352 (recorded 2026-10-21).
- Reproduction: the MBPP+ and HumanEval+ paired analyses were regenerated from
  their canonical JSONL records and matched the checked-in analysis JSON
  byte-for-byte.
- Model: qwen2.5-coder:14b; evaluator: paired profile-likelihood
  risk-difference interval with a 90% confidence level and a +/-10 percentage
  point margin.

## Slide-ready assets

- [Study method flow](method_flow.svg)
- [Paired correctness and generation-token results](paired_outcomes.svg)
- [MBPP+ pass-rate and token trade-off](tradeoff.svg)

## Normalization figure

| Dataset | Original pass@1 | Normalized pass@1 | Paired difference, 90% CI | Total-token change |
| --- | ---: | ---: | ---: | ---: |
| MBPP+ | 264/358 | 267/358 | +0.84 pp [-1.58, +3.29] | +1.59% |
| HumanEval+ | 128/163 | 131/163 | +1.84 pp [-0.84, +4.85] | -11.11% |

## Sources

- [Week 3 analysis](../reports/week-3.md)
- [MBPP+ paired analysis](../../data/confirmatory/confirmatory-mbpp-qwen-analysis.json)
- [HumanEval+ paired analysis](../../data/confirmatory/confirmatory-humaneval-qwen-analysis.json)
- [Human-review and judge-calibration status](../reports/measurement-status.md)

The token chart covers provider-reported generation tokens and excludes rewrite,
review, and evaluation costs.

## Final presentation figures

| Topic | Headline value and scope | Evidence |
| --- | --- | --- |
| Frozen normalization | All three paired 90% intervals lie inside ±10 pp. Llama MBPP+ passed 220/358 → 214/358, with a difference of −1.68 pp [−3.74, +0.26] and total tokens +0.10%. The Qwen results are in the figure table above. | [Plan](../../data/confirmatory_config.json), [Llama MBPP+ analysis](../../data/confirmatory/confirmatory-mbpp-llama3.1-analysis.json) |
| MBPP+ guarded prefix compression | Qwen 264/358 → 262/358 and −2.36% generation tokens. Llama 220/358 → 220/358 and −2.76%. The rule changed 307 prompts. | [Qwen analysis](../../data/deterministic/qwen-mbpp-compress_prefix_v1-analysis.json), [Llama analysis](../../data/deterministic/llama-mbpp-compress_prefix_v1-analysis.json), [operator summary](../../data/deterministic/summary.json) |
| MBPP+ function-only suffix | Qwen 264/358 → 265/358 and −10.83% generation tokens. Llama 220/358 → 215/358 and +4.39%. These are the rounded −10.8% and +4.4% figures on checkpoint slide 12. | [Qwen analysis](../../data/deterministic/qwen-mbpp-scope_limit_v1-analysis.json), [Llama analysis](../../data/deterministic/llama-mbpp-scope_limit_v1-analysis.json) |
| Exploratory HumanEval+ function-only suffix | Qwen 127/161 → 132/161, +3.11 pp [−1.35, +7.73], with 12 improvements and 7 regressions. Generation tokens 61,809 → 46,831 (−24.23%). The benchmark had prior use, and two structurally rejected tasks were excluded from both arms. | [Frozen paired analysis](../../data/confirmatory/humaneval-scope-qwen-v1/analysis.json), [design and exclusions](../research/humaneval-scope-preflight.md) |
| HumanEval+ output features | Mean extracted-code length fell from 21.79 to 13.25 lines. Outputs with comments went from 158 to 76 of 161, and with docstrings from 89 to 34 of 160 parseable pairs. | [Output feature analysis](../../data/deterministic/humaneval-qwen-scope-output-features.json) |
| COFFE large-input check | Both arms passed 99/100 raw cases and 19/20 tasks, with identical case verdicts. A confirmed reference error on HumanEval/95 accounts for the shared failure. Applying that single correction yields 100/100 in both arms. Generation tokens on these 20 jointly passing HumanEval+ pairs went from 7,720 to 5,516 (−28.55%). | [Raw results](../../data/confirmatory/humaneval-coffe-stress-v1/results.json), [case replay](../research/final-artifacts.md#replay-the-coffe-reference-check) |
| Prefix-compression human review | Five-label agreement was 38/59. One reviewer adjudicated all 21 disagreements alone. All final labels were minor, giving 0/59 counted events and a 4.95% one-sided upper bound conditional on those labels. | [Agreement](../../data/review/compress-prefix-59/agreement.json), [final summary](../../data/review/compress-prefix-59/summary.json) |
| Judge v4 holdout | Accepted 20/60 pairs and 0/30 human-changed pairs. Of the changed pairs, 29 were constructed controls and one was a natural rewrite. | [Saved report](../../data/judge-v4-fresh-holdout-v1/report.json), [frozen inputs and predictions](../research/judge-v4-holdout-hashes.md) |

The historical checkpoint deck describes eight operator slots from the earlier
pilot and refers to roughly 400 MBPP+ tasks. The final deterministic MBPP+
table reports six conditions on exactly 358 tasks per model, with frozen
normalization reported separately. The COFFE check measured large-input
correctness. [Pilot design](../reports/stage-2.md) · [Final evidence and reproduction commands](../research/final-artifacts.md)

```bash
python3 verify_final_artifacts.py
```
