# Week 1 equivalence judge

> **Scope notice — October 25, 2026:** Legacy judge implementation/reproduction reference. No per-pair judge is required by the current routine pipeline; further tuning is not current work. Distinguish each dated evaluation from the later frozen v4 holdout. Read [current scope](../project/current-scope.md) for current planning.


The Week 1 implementation now includes operator definitions, a rewrite generator, and an equivalence judge. This is infrastructure: running tests proves those mechanisms work, not that prompt optimization improves code generation.

## How the three new scripts work

`judge.py` reads original/rewrite pairs and preserves all source fields. It adds a `judge` object containing the verdict, acceptance flag, structural check, reason, differences, template version, exact-pair SHA-256, model digest, input/output tokens, and measured latency.

1. Invalid inputs are uncertain and rejected.
2. Changed protected code, imports, signatures, stubs, or examples are rejected without calling the model.
3. Byte-identical prompts are accepted without a model call by default.
4. Other structurally safe pairs now go through local Ollama `qwen2.5-coder:14b`, temperature 0, seed 0, with versioned constants and a JSON output schema.
5. Only `equivalent` plus a successful structural check is accepted. Uncertain, malformed/truncated responses, and connection errors are rejected for manual review. Errors are saved instead of becoming successful results.

`--force-llm` sends identical pairs through Ollama as well, so calibration speed/accuracy cannot be artificially improved by the identity shortcut. Signature violations still stop at the structural gate. No generated code is executed. Response-scope instructions are treated as separate from required function behavior; new mandatory runtime constraints can change the specification.

`make_label_set.py` makes a reproducible seed-0 sample and deduplicates identical pairs. Operator names and model decisions are excluded from the review rows to reduce reviewer bias. The `sample_kind` field still reveals whether a pair is synthetic, so this is partial blinding. Optional synthetic controls add a contradictory requirement to the description while leaving protected code intact. They remain **unlabeled** and are not evidence about performance on natural rewrites.

`eval_judge.py` joins saved predictions to the exact reviewed pairs and reports coverage, conditional accuracy, confusion counts, precision/recall/F1, false acceptance of changed pairs, and measured mean/median/p95 latency. It rejects duplicate/mismatched pairs and gold labels without a human reviewer. Unlabeled or human-uncertain examples do not enter binary accuracy. Missing predictions, abstentions, and errors are reported. Shortcut and Ollama latencies are separated. The first model call can include model loading; report it rather than calling it steady-state speed.

## Setup and run

Run from the repository root with Python 3.10+. The three judge scripts use the standard library plus the existing local modules, with no additional Python runtime dependencies.

```bash
ollama pull qwen2.5-coder:14b
# Start ollama serve if the local server is not already running.
python make_label_set.py --variants data/variants.jsonl \
  --limit 20 --controls 5 --seed 0 --out runs/judge-review.jsonl
python judge.py --variants runs/judge-review.jsonl --force-llm \
  --out runs/judge-predictions.jsonl
```

Copy the review file into another new file, then manually fill each row's fields:

- `label`: `equivalent`, `changed`, or `uncertain`.
- `label_source`: `human`.
- `reviewer`: the actual reviewer's name.
- `notes`: evidence for the decision, especially contradictions or omitted requirements.

Use `uncertain` when you cannot defend either binary label. Do not copy the model's answer into the gold-label field. To reduce bias, label before inspecting predictions, preferably with two independent reviewers and adjudication of disagreement.

```bash
python eval_judge.py --labels runs/judge-review-labeled.jsonl \
  --predictions runs/judge-predictions.jsonl --out runs/judge-report.json
python -m unittest discover -s tests -v
```

For an already-frozen CSV holdout, use `evaluate_frozen_holdout.py` instead of
the calibration splitter. It verifies the locked source and judge hashes,
checks immutable fields by pair ID, requires matching `label` and `final_label`,
preflights the pinned model digest, and refuses to overwrite any output. It
sends only the original, rewritten, dataset, and frozen judge-version metadata
to the model. During execution it writes a `.partial` prediction ledger; final
prediction and report paths appear only after every row is processed.

The completed `judge-v4-fresh-holdout-v1` run used
`ledger-counterexample-audit-v4` and `qwen2.5-coder:14b` digest
`9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`.
The exact submitted CSV is preserved as
`data/judge-v4-fresh-holdout-v1-labeled.csv`; duplicate review-column names in
that export are resolved by taking the final occurrence. The duplicated reviewer
columns preserve `G` and `M`, and the final label is attributed to their combined
two-person review (`GM`). The evaluator accepted 20/60 rows and 0/30 human-changed rows, with no
errors or abstentions. See the measurement-status report for group and category
metrics and statistical limitations.

All outputs refuse overwriting. Choose a new filename for repeated runs. The `judge` object is extra metadata: `promptops` does not automatically filter its input based on `judge.accepted`. Before code generation, deliberately export only accepted, error-free rows with valid string prompts into a new variants file. A structural check or judge acceptance alone is not a substitute for benchmark correctness tests.

## Checked-in review inputs

- `data/judge_label_set.jsonl`: 20 unlabeled review pairs, including five marked synthetic controls. Labels remain null until a person reviews them.
- `data/judge_smoke_labels.jsonl`: three MBPP-derived pairs reviewed by Max in chat on October 12, 2026. All three were labeled `uncertain`, retained exactly as given. They cannot establish binary judge accuracy.

The first smoke pair changes sum to product while preserving an assertion expecting a sum, deliberately exposing a contradictory specification. The second adds a response-scope instruction. The third changes a verbose request into an imperative command. These are smoke cases, not a representative held-out calibration set.

## Research limitations and completion criteria

Semantic equivalence is a model judgment, not a proof. A judge can miss a dropped requirement or accept an invented one. Structural preservation only checks code and example boundaries. Evaluate false acceptance explicitly before using the judge as a filter.

A reliable accuracy number requires enough human-labeled **equivalent and changed** examples, including meaningful natural rewrites. All-null/all-uncertain labels yield null accuracy intentionally. Speed can be measured without binary labels. Report sample size, model digest, machine, cold/warm conditions, and abstention coverage alongside metrics. Do not claim the unit-test fixture's synthetic confusion counts as measured model accuracy.

The earlier rule-only rewrite sample has 80 variants over 20 MBPP+ tasks: drop_filler, to_imperative, and identity each change input token estimates by 0; scope_limit adds 8 cl100k_base tokens on average. This does not demonstrate token reduction, lower output-token cost, or preserved generated-code correctness. Live LLM operator validation and the Week 2 human equivalence audit remain separate work.

The structured-output request follows Ollama's official schema-in-format guidance: https://docs.ollama.com/capabilities/structured-outputs . This module uses the same standard-library HTTP transport pattern as `promptops`; its complete-code system instruction is unsuitable for a semantic judge, so the judge has its own versioned system template.

## Live verification on October 12, 2026

Ollama `llama3.1` was installed locally, digest `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`.

The initial `equivalence-v1` template produced one inconsistent response on the three-pair smoke set (equivalent verdict with listed differences). That response was rejected and is preserved in `data/judge_smoke_results.jsonl` and `data/judge_smoke_report.json`. The final `equivalence-v2` template explicitly restricts the differences array to behavioral discrepancies and requires it to be empty for equivalent decisions.

The v2 warm-model smoke run returned three valid decisions and no errors: changed for sum versus product, equivalent for the response-scope addition, and equivalent for the imperative paraphrase. Measured mean latency was 2.615 seconds; median 1.684 seconds; interpolated p95 4.447 seconds, over only three pairs. These are timings, not accuracy estimates. All three human labels are uncertain, so binary accuracy, precision, recall, and F1 are null. Exact predictions and timing metadata are in `data/judge_smoke_v2_results.jsonl`; the report is `data/judge_smoke_v2_report.json`.

The template was adjusted using this smoke set, so even definite labels on these same examples would be development-set evidence rather than held-out accuracy. The 20-pair review set should be labeled independently before using it for calibration.

The 20-pair v2 review run also completed with no response errors. It returned 14 equivalent and six changed verdicts. Warm-model mean latency was 2.459 seconds; median 2.188 seconds; interpolated p95 3.772 seconds. All five synthetic controls were rejected. One observed scope-limit pair (Mbpp/630) was also labeled changed despite the template's response-scope policy; this is a concrete reason to calibrate against human judgments before trusting acceptance decisions. These verdict counts are not accuracy. All 20 review labels remain null. The saved report is `data/judge_review_v2_report.json`, and full predictions are in the ignored `runs/judge-review-v2-results.jsonl`.

Verification: all 45 repository tests pass, including nine new judge/label-set/evaluation tests. An offline file-pipeline smoke check also verified identity acceptance, structural rejection, and invalid-row recording. Existing source files have not been modified.

## Qwen execution smoke test on October 15, 2026

The default now matches Greg's Qwen 14B model. Stage 3 verified the full pinned
digest in `data/week1_alignment_config.json` before five actual judge calls.
Seven smoke cases completed: the prior three human-uncertain pairs, an identity
shortcut, a forced model judgment on identity, a structural rejection, and an
added empty-input convention. Actual model verdicts were changed for sum/product
and the new empty convention; equivalent for scope, imperative paraphrase and
forced identity. There were no response errors. These observations are not
accuracy measurements and do not alter any human labels.

The five calls used 2,082 input and 301 output provider-reported tokens. Exact
requests, raw responses and timings are in
`data/stage3_qwen_judge_smoke_v2.jsonl`. `capture_calls()` retains raw responses
even when semantic JSON parsing fails, so usage evidence is not lost by schema
rejection. Automated tests separately simulate malformed JSON and connection
errors and verify uncertain/rejected outcomes with retained diagnostic evidence.
Historical Llama measurements above remain Llama measurements.

See [the Stage 3 reproduction guide](stage-3-reproduction.md) for the fixed generation-measurement design. The judge
was smoke-tested, not run as a calibrated filter over the candidate dataset.
