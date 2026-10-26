# Week 3 confirmatory analysis and semantic audit

> **Scope notice — October 25, 2026:** Historical Week 3 report. Path A is now decided and its deterministic follow-ups have been run. Its COFFE next gate is removed; label versions and later v4 results must be kept distinct. Read [current scope](../project/current-scope.md) for current planning.


Completed October 19, 2026. This report separates the predeclared
`normalize_instruction_v1` confirmation from the exploratory eight-operator
pilot. Program-runtime measurement and second-model transfer remain pending.

## Preserved confirmatory evidence

`data/confirmatory/` contains the compact source records needed to reproduce
the completed Qwen analyses:

- 716 MBPP+ generations, plus 358 original and 358 normalized canonical rows;
- 326 HumanEval+ generations, plus 163 original and 163 normalized canonical rows;
- the two saved paired-analysis JSON files.

All 1,042 generation calls used `qwen2.5-coder:14b` at digest
`9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`,
completed with `done_reason=stop`, retained provider token counts, and reported
no provider errors. Disposable EvalPlus work directories remain ignored.

The checked-in analyses reproduce byte-for-byte with:

```sh
python -m promptops analyze \
  --original data/confirmatory/confirmatory-mbpp-qwen-original-canonical.jsonl \
  --normalized data/confirmatory/confirmatory-mbpp-qwen-normalized-canonical.jsonl \
  --margin 0.10 --output /tmp/confirmatory-mbpp-qwen-analysis.json

python -m promptops analyze \
  --original data/confirmatory/confirmatory-humaneval-qwen-original-canonical.jsonl \
  --normalized data/confirmatory/confirmatory-humaneval-qwen-normalized-canonical.jsonl \
  --margin 0.10 --output /tmp/confirmatory-humaneval-qwen-analysis.json
```

## Confirmatory Qwen results

The estimand is normalized minus original pass@1. The predeclared equivalence
range is -10 to +10 percentage points.

| Dataset | Original | Normalized | Difference and paired 90% CI | Total-token change | Generation-latency change |
| --- | ---: | ---: | ---: | ---: | ---: |
| MBPP+ | 264/358 | 267/358 | +0.84 pp [-1.58, +3.29] | +1.59% | +1.62% |
| HumanEval+ | 128/163 | 131/163 | +1.84 pp [-0.84, +4.85] | -11.11% | -12.96% |

Both datasets meet the predeclared correctness-equivalence criterion. The token
effect is dataset-dependent: MBPP+ used 319 fewer input tokens but 1,460 more
output tokens, while HumanEval+ used 2,011 fewer input and 4,993 fewer output
tokens. This establishes neither universal token savings nor program-runtime
improvement. Generation latency is descriptive and is not code runtime.

## Human semantic audit

Greg labeled all 73 changed, screened pilot pairs: 56 equivalent, 16 changed,
and one uncertain.

| Operator | Equivalent | Changed | Uncertain | Pilot generation-token change |
| --- | ---: | ---: | ---: | ---: |
| `compress_doc` | 20 | 0 | 0 | -6.05% |
| `scope_limit` | 20 | 0 | 0 | -18.09% |
| `io_spec` | 15 | 1 | 0 | -7.54% |
| `complexity_hint` | 1 | 12 | 0 | +47.09% |
| `edge_cases` | 0 | 3 | 1 | +18.27% |

Max independently labeled the same 73 pairs: 50 equivalent, six changed, and
17 uncertain. The two reviewers agree on 45 pairs and disagree on 28: five
changed/changed, 40 equivalent/equivalent, nine Greg-changed/Max-equivalent,
two Greg-changed/Max-uncertain, one Greg-uncertain/Max-equivalent, one
Greg-equivalent/Max-changed, and 15 Greg-equivalent/Max-uncertain. The saved
comparison is [the saved review comparison](../../artifacts/reviews/promptops-reviews-comparison.html); both raw human-review files
are retained. These disagreements require adjudication rather than selecting
one reviewer as ground truth.

The separately saved Codex annotations are AI opinions, not human labels. They
contain 70 equivalent and three uncertain decisions and exactly agree with Greg
on 55 of 73 pairs. The files use `codex` names to preserve that boundary.

## Qwen judge calibration

The `equivalence-v2` judge was run on all 73 exact pairs against Greg's labels.
It made 73 live calls with zero response errors, using 33,687 input and 4,528
output tokens. Prediction records retain their source fields for joining, but
the model requests contained only dataset, original prompt, and rewritten
prompt—not the human labels. The saved evaluation reports:

- 100% decision coverage and 79.17% conditional accuracy on 72 definite labels;
- 56 true-equivalent, one true-changed, 15 false-equivalent, and zero false-changed decisions;
- 93.75% false acceptance among the 16 human-changed pairs;
- 3.73-second mean, 3.56-second median, and 4.39-second p95 saved latency.

The judge is therefore unsuitable as an automatic semantic filter. In
particular, it accepted all 12 human-changed `complexity_hint` pairs and the one
human-changed `io_spec` pair. Human review remains required.

Max's independent-label evaluation is saved separately in
`data/week3_qwen_judge_evaluation_max.json`. It has 56 definite labels, 100%
coverage, 87.5% conditional accuracy, six false-equivalent decisions, one
false-changed decision, and 100% false acceptance among Max's six changed
labels. The judge is unsafe as an automatic filter under either reviewer. The
two human reviews still require adjudication; AI annotations cannot substitute
for that work.

## Week 3 path decision

Use Path A: freeze and distill rather than run another full eight-operator
sweep.

- Treat `normalize_instruction_v1` as the confirmatory operator because its
  design and complete Qwen samples were frozen before analysis.
- Retain `compress_doc` and `scope_limit` as exploratory candidates. Keep
  `io_spec` only pending adjudication of its changed case.
- Exclude `complexity_hint` and `edge_cases` from the primary path; retain them
  only as negative or ablation evidence.
- Do not use Qwen judge acceptance to select rewrites.

The next experimental gates are human-human adjudication, COFFE measurements on
one Linux host, and the frozen Llama MBPP+ transfer block. Existing HumanEval+
results may confirm normalization but must not be used to tune new operators and
then be presented again as untouched held-out evidence.
