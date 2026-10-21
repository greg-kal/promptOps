# Preliminary-results presentation assets

## Evidence freeze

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

## Reproduced results

| Dataset | Original pass@1 | Normalized pass@1 | Paired difference, 90% CI | Total-token change |
| --- | ---: | ---: | ---: | ---: |
| MBPP+ | 264/358 | 267/358 | +0.84 pp [-1.58, +3.29] | +1.59% |
| HumanEval+ | 128/163 | 131/163 | +1.84 pp [-0.84, +4.85] | -11.11% |

## Sources

- [Week 3 analysis](../reports/week-3.md)
- [MBPP+ paired analysis](../../data/confirmatory/confirmatory-mbpp-qwen-analysis.json)
- [HumanEval+ paired analysis](../../data/confirmatory/confirmatory-humaneval-qwen-analysis.json)
- [Human-review and judge-calibration status](../reports/measurement-status.md)

The token chart is generation-only. It must not be presented as total pipeline
savings because it excludes rewrite and human-review cost.
