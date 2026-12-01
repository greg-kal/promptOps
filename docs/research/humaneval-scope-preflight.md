# HumanEval+ scope-limit preflight

This exploratory run compares `scope_limit_v1` with the saved Qwen HumanEval+
baseline. The dataset was previously used for the normalization experiment;
it is not untouched evidence. The paired sample contains the 161 of 163 tasks
whose scope-limit output passed the existing protected-content and Python parsing
checks. HumanEval/99 and HumanEval/129 were rejected by the rewrite validator;
they are excluded from both sides and recorded in the frozen preflight files.
No human semantic review is claimed. Structural checks cannot establish that
the added output instruction preserves meaning or that tests cover every requirement.

The frozen inputs and outputs are under `data/confirmatory/humaneval-scope-qwen-v1/`:
a filtered manifest, changed variants, matched baseline, rejection records,
generation and evaluation outputs, analyses, and a SHA-256 artifact manifest.
Generation uses Qwen 2.5 Coder 14B digest
`9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`,
the saved baseline's system instruction, temperature 0, seed 0, and 1,024-token
cap. Variant order uses seed 42. The original and rewritten generations were
collected at different times. A valid paired analysis requires all 161 calls
to complete with provider token counts and `done_reason` equal to `stop`.

After generation completes, inspect the JSONL for errors, missing token counts,
and incomplete outputs. With Docker running and the pinned EvalPlus image
installed, evaluate the changed variants with `promptops evaluate` using
`--dataset humaneval_plus`, `--variant-id scope_limit_v1`, `--memory 4g`,
`--pids-limit 512`, and `--batch-size 50`. Compare the resulting canonical
rows with `baseline.jsonl` using `promptops analyze` and `scripts/sensitivity.py`.
Keep failures visible and do not substitute baseline rows for rejected tasks.
Report the exclusions, paired correctness interval, token changes, and the
limits of automated checks alongside any result.

The other operators were checked but are not in this run: prefix compression
changed none of the 163 prompts, and the existing format-only control failed
the structural check for all 163. Neutral and paraphrase suffix controls each
produced 163 structurally valid changes; verb swap changed 13. These checks are
not semantic judgments or benchmark results.

## Completed exploratory result

All 161 generations completed with provider token counts and no reported errors;
EvalPlus returned a result for every task with no execution errors. On the
matched tasks, the saved baseline passed 127/161 and the scope-limit outputs
passed 132/161: 12 improvements and 7 regressions, a +3.11 percentage-point
paired difference with a 90% interval of [-1.35, +7.73] percentage points.
The interval is within ±10 points but not ±5. Total generation tokens fell from
61,809 to 46,831 (-24.23%); this excludes rewrite and review costs. These are
one model and one generation per prompt, with the two excluded tasks and the
semantic and prior-use limitations above. The frozen artifacts and hashes are
stored with the comparison.

## Generated-output features

The model-free feature analysis in `data/deterministic/humaneval-qwen-scope-output-features.json`
describes the same matched outputs. It does not establish the cause of the token
change. Line and character statistics use all 161 pairs. AST-based statistics
use 160 pairs where both outputs parse: one original output did not parse, while
all 161 scope-limit outputs did. Comment lines are a text heuristic (a line whose
trimmed text begins with `#`), not a Python token count; top-level extra statements
include any statements other than definitions, classes, and imports, not only tests.

The feature analysis is a separate derived artifact; the frozen experiment
manifest is unchanged. SHA-256: output
`93a539eeac387f675abb7c0f1a5b00c0f6ef2033b5d116c68f803f731a38609b`,
analysis script `b65a9d319de2dcd1e8226008288c32248fed2bdfbf6f6d5ac7aa7e26041e05e1`.

| Measure | Original | Scope-limit |
| --- | ---: | ---: |
| Mean lines (161 pairs) | 21.79 | 13.25 |
| Mean characters (161 pairs) | 687.52 | 387.79 |
| Outputs with comment lines (161 pairs) | 158 | 76 |
| Outputs with docstrings (160 parseable pairs) | 89 | 34 |
| Outputs with top-level extra statements (160 parseable pairs) | 157 | 70 |

Reproduce the analysis to a new file, since existing outputs are never overwritten:

```bash
python3 -m scripts.inspect_outputs \
  --original data/confirmatory/humaneval-scope-qwen-v1/baseline.jsonl \
  --variant data/confirmatory/humaneval-scope-qwen-v1/canonical-evaluated.jsonl \
  --output runs/humaneval-scope-output-features-reproduced.json
```

## COFFE large-input check

We sampled 20 of the 120 HumanEval+ pairs where both saved Qwen outputs passed
EvalPlus and the original prompt matched the pinned COFFE task. The two arms
had identical verdicts on all 100 cases. Under the shipped reference, both
arms passed 99 of 100 cases and passed all cases on 19 of 20 tasks. There were
no timeouts, execution errors, or unscored reference cases. On this 20-task
subset, saved generation tokens fell from 7,720 to 5,516 (28.55%).

The sole reference disagreement was HumanEval/95 (`check_dict_case`), case 2.
The input has 5,000 lowercase keys followed by 5,000 uppercase keys. The
specification requires `False` for mixed case. The COFFE reference broke out of
its loop after the second lowercase key and returned `True`. We reproduced
the case in restricted Docker and confirmed that both saved solutions returned
`False`. Correcting that one expected value after inspection would give
both arms 100 of 100 cases. The other expectations are those supplied by the
reference. We retain the raw result and report the correction separately.
The sample tests large-input behavior among pairs that already passed
EvalPlus. It provides no instruction-count measurement.

The [archived sample and raw results](../../data/confirmatory/humaneval-coffe-stress-v1/)
have SHA-256 hashes in the [artifact manifest](../../data/final_artifact_manifest.json).
The [COFFE guide](../guides/coffe-linux-host.md#large-input-check-on-macos)
gives the full run command. The [reference check](final-artifacts.md#replay-the-coffe-reference-check)
replays only the disputed case from the archived input and implementations.

## Paired outcome breakdown

The outcome breakdown is prepared but has not been run on this experiment.
When ready, run the command below to report task counts and mean per-task total
token changes for pass/pass, fail/pass, pass/fail, and fail/fail pairs. These
groups are defined by observed outcomes and are descriptive, not causal.

```bash
python3 -m scripts.outcome_breakdown \
  --original data/confirmatory/humaneval-scope-qwen-v1/baseline.jsonl \
  --rewritten data/confirmatory/humaneval-scope-qwen-v1/canonical-evaluated.jsonl \
  --output runs/humaneval-scope-outcome-breakdown.json
```

## Offline artifact check

Run `python3 -m scripts.verify_humaneval_artifacts` to check the frozen files against
their recorded hashes, task coverage, completed generations, evaluation errors,
and the pass and token totals in the saved analysis. The check verifies internal
consistency; it does not establish semantic equivalence or authenticate the manifest.
