# PromptOps

PromptOps is the Kalman–Kemper CS 329M project on a machine-programming question: can a code-generation prompt be treated as a specification, rewritten by a simple fixed “pass,” and still produce code with equivalent correctness while using fewer tokens? The repository contains the prompt transforms, local generation and EvalPlus harness, human-review evidence, semantic-judge experiments, and paired analyses used to answer that question.

## Talk to an agent from the terminal

Install from this checkout with Python 3.10+ in a virtual environment. The installed `chat` command works from any directory. For live replies, start Ollama (`ollama serve` if it is not already running) and use an installed model. Run `ollama list` to see your models or `ollama pull qwen2.5-coder:14b` to download the default.

```bash
python -m pip install -e .
promptops chat "Help me plan a small CLI project."
promptops chat --task python "Write a function to count unique words."
promptops chat --task explain "Why does list.sort() return None?"
promptops chat --task review --file my_function.py
cat my_function.py | promptops chat --task explain
promptops chat --model llama3.1:8b
```

The last command opens an interactive conversation. Type follow-ups, `/reset` to clear the conversation, or `/exit` to leave. History lives in memory for that session. For multiline input, pipe text or use `--file`. Answers go to stdout and status goes to stderr, so `promptops chat --task review --file my_function.py > review.md` saves just the answer. The CLI sends messages to the configured Ollama server and displays its text replies. Files are included only when supplied as input. Set `PROMPTOPS_OLLAMA_BASE_URL` to use another Ollama server.

To see exactly what a model would receive offline:

```bash
promptops chat --dry-run --task python "Write a function to count unique words."
```

This prints `Count unique words.` to stdout and shows the system instruction, model, and applied rule on stderr.

### Measure a live request

```bash
promptops chat --task python --deliver function+tests --stats "Write a function to count words."
promptops chat --task python --deliver function --compare "Write a function to count words."
```

`--stats` reports Ollama's input, output, and total tokens to stderr. `--compare` runs the original and prepared text separately with the same system instruction, model, seed 0, temperature 0, and 1,024-token output cap. It prints both replies and the signed token difference. If the messages match, it sends one request. A truncated reply is flagged. The optional Python deliverables are `function`, `function+tests`, and `function+explanation`. Live comparisons measure cost and display the answers. The batch evaluator below tests generated functions.

### Replicate on three more models and evaluate chat

From the repo root, with Ollama, Docker, and the project's pinned EvalPlus image available:

```bash
python3 -m scripts.model_expansion --pull
python3 -m scripts.model_expansion --protocol chat
```

The first command runs Qwen2.5-Coder 7B, Gemma 2 2B, and Mistral 7B sequentially. It fetches missing weights, records the installed digest, and uses the archived prompts for all 358 MBPP+ tasks: original, guarded prefix, function-only suffix, and the four historical controls. It makes 2,449 generation calls per model, reusing baseline verdicts on unchanged prompts. Models can be run separately with `--model TAG`. To install the evaluator image if missing:

```bash
docker pull --platform linux/amd64 "$(python3 -c 'import promptops; print(promptops.DEFAULT_EVALPLUS_IMAGE)')"
```

The second command evaluates the chat comparison on Qwen 14B and Llama 8B, the two models currently eligible for the live prefix policy. It uses 24 seeded tasks from the existing MBPP+ development pool, removes only the outer benchmark wrapper and surrounding whitespace, and sends the function-only deliverable using the same preparation, message builder, chat transport, and decoding settings as the interactive tool's one-shot comparison. It tests the extracted programs with EvalPlus and retains the full chat replies. This is a transfer check from the benchmark endpoint to chat on familiar tasks. Quality of user-requested explanations or tests needs a separate evaluation.

Add `--plan` to either command to verify the archived inputs and print call counts offline. Run the same command again to resume. Per-model checkpoints and outputs live under `runs/model-expansion/{generate,chat}/`. Each `summary.json` reports baseline and variant passes, improvements, regressions, the paired 90% correctness interval, and token changes with paired bootstrap intervals. The original ±10 percentage-point correctness margin is unchanged. Comparisons are within model. Experimental results do not automatically change the chat policy.

To run just Gemma and Mistral overnight on macOS with the laptop plugged in and open:

```bash
mkdir -p runs/model-expansion
caffeinate -i python3 -u -m scripts.model_expansion --pull \
  --model gemma2:2b --model mistral:7b 2>&1 | tee -a runs/model-expansion/overnight.log
```

The patched evaluator stops a container when EvalPlus reports a broken worker pool and retries in smaller batches. Each generation is committed to `calls.sqlite` and each completed 50-sample scoring batch is saved under `<arm>-batches/`. A restart with the same command reuses those files and any complete `*-canonical.jsonl` arms. The model is done when its `summary.json` path appears. Keep the per-model directories under `runs/model-expansion/generate/` to resume or reproduce the results. Git ignores `runs/`; publishing results requires copying them to a tracked location.

### Which tasks have evidence?

| Task | Live CLI behavior | Evidence |
| --- | --- | --- |
| Single-turn Python function writing | For the two studied model names, the Python mode can shorten an initial “Write a [Python] function to …” instruction. It preserves the rest of the request. | Over 358 paired MBPP+ tasks, prefix compression reduced total generation tokens by 2.36% on Qwen 2.5 Coder 14B and 2.76% on Llama 3.1 8B. Pass counts moved from 264 to 262 and from 220 to 220. The prefix applied to 307 tasks. |
| Code explanation and code review | Sends the user's wording with an explanation or review instruction. Replies may include prose, examples, and code. | These tasks need their own quality and token evaluations. |
| General questions, later chat turns, or other model names | Sends the user's wording as supplied. | The study measured single-turn Python function generation. Multi-turn quality, context retention, and transfer to other models remain open. |

The benchmark used pinned model builds, fixed decoding settings, and a code-only generation instruction. Live conversations use chat messages and task-specific instructions that allow the requested output. Token savings on an individual chat are unmeasured. The function-only suffix stays in the experimental benchmark preview. From the repository root, run `promptops preview --model qwen2.5-coder:14b --task MBPP/100 --experimental-selection` to replay its saved code, usage, and test verdicts. The separate HumanEval+ suffix result was exploratory, Qwen-only, with 161 matched tasks and no human semantic review.

### What would make live chat robust?

1. **Evaluate the actual chat path.** Pin the model digests and generation settings, freeze fresh tasks, and compare original and edited requests through the chat endpoint. Measure input and output tokens, truncation, and paired test results. Include prompts asking for helpers, tests, or an explanation. The existing human review covers 59 prefix edits, with one reviewer resolving all 21 disagreements.
2. **Define success for each task.** Use executable tests for Python functions, known defects and false-positive counts for reviews, and a factual-accuracy and coverage rubric for explanations. Enable new edits only after they clear task-specific quality and meaning-preservation checks.
3. **Exercise real conversations.** Test multiple installed model versions, unavailable servers, slow replies, and long histories against live Ollama. Add a context-budget policy with visible truncation or rejection before promising reliable long sessions.

## Where we are and why we pivoted

### Confirmatory result

The strongest result uses `normalize_instruction_v1`, a deterministic rule in `promptops.py`. It met the predeclared ±10 percentage-point correctness-equivalence criterion in all three completed runs. Each paired 90% confidence interval also fits inside ±5 points.

| Model and benchmark | Passes, original → rewritten | Difference (90% CI) | Total tokens |
| --- | ---: | ---: | ---: |
| Qwen 2.5 Coder 14B, MBPP+ | 264/358 → 267/358 | +0.84 pp [−1.58, +3.29] | +1.59% |
| Qwen 2.5 Coder 14B, HumanEval+ | 128/163 → 131/163 | +1.84 pp [−0.84, +4.85] | −11.11% |
| Llama 3.1 8B, MBPP+ | 220/358 → 214/358 | −1.68 pp [−3.74, +0.26] | +0.10% |

Correctness preservation replicated across these runs. Token savings did not: one run saved substantially, while the other two were flat or slightly worse.

### Why the semantic judge is no longer in the routine path

The first LLM judge, `equivalence-v2`, falsely accepted most prompts labeled changed: 15 of 16 under the initial reviewer labels and all 5 changed prompts under the first joint adjudication. A targeted re-adjudication later changed the 73-pair gold set to 48 equivalent, 14 changed, and 11 uncertain. Because those rows were selected after inspecting judge errors, that result is post-error analysis rather than clean held-out evidence.

Judge v4 was tuned on development data. Its separate frozen holdout contains 60 rows labeled by two reviewers, recorded as `GM`. The judge accepted 20/60 rows and falsely accepted 0/30 human-changed rows; the one-sided 95% upper bound after zero errors in 30 trials is about 9.5%. This is limited evidence:

- only 1 of the 30 natural rewrite candidates was human-changed;
- the other 30 rows were constructed controls with conspicuous changes;
- rejecting those controls does not show that the judge catches natural semantic drift;
- the judge used about 1,529 tokens and 27 seconds per pair, versus about 5 prompt tokens saved per pair by the pilot’s compress-style rewrites.

### The pivot

1. Routine operators are deterministic and model-free. Their full output population is reviewed instead of sending every pair through a model judge.
2. The live judge is retired from routine use. `scripts/calibrate_judge.py` and `scripts/evaluate_frozen_holdout.py` remain as offline audit tools and as a record of the methodology.
3. The paper narrows to correctness preservation and semantic-review methodology. It makes no general efficiency claim.

The COFFE follow-up tests large-input correctness on 20 jointly passing HumanEval+ pairs. Both arms passed 99/100 raw cases. An archived replay confirms an incorrect reference value on the one shared failure. The official COFFE instruction-count experiment remains out of scope. [COFFE results and replay](docs/research/humaneval-scope-preflight.md#coffe-large-input-check)

### Deterministic operators

The current operator study applies fixed rules to the same 358 MBPP+ tasks. Pass differences are rewritten minus original; token changes are total provider-reported generation tokens.

Qwen baseline: 264/358.

| Variant | Passes | Difference | Total tokens |
| --- | ---: | ---: | ---: |
| `compress_prefix_v1` | 262/358 | −0.56 pp | −2.36% |
| `scope_limit_v1` | 265/358 | +0.28 pp | −10.83% |
| `format_only_v1` control | 264/358 | 0.00 pp | +11.01% |
| `neutral_suffix_v1` control | 262/358 | −0.56 pp | +5.07% |
| `paraphrase_suffix_v1` control | 262/358 | −0.56 pp | +1.16% |
| `verb_swap_v1` control | 262/358 | −0.56 pp | +0.78% |

Llama baseline: 220/358.

| Variant | Passes | Difference | Total tokens |
| --- | ---: | ---: | ---: |
| `compress_prefix_v1` | 220/358 | 0.00 pp | −2.76% |
| `scope_limit_v1` | 215/358 | −1.40 pp | +4.39% |
| `format_only_v1` control | 212/358 | −2.23 pp | +6.90% |
| `neutral_suffix_v1` control | 209/358 | −3.07 pp | +7.40% |
| `paraphrase_suffix_v1` control | 214/358 | −1.68 pp | +0.97% |
| `verb_swap_v1` control | 215/358 | −1.40 pp | −0.64% |

`compress_prefix_v1` is the only variant with no measurable correctness cost and a small, consistent saving on both models: about 2.4% on Qwen and 2.8% on Llama. `scope_limit_v1` saves 10.8% on Qwen but costs 4.4% on Llama; the controls show that Qwen’s saving depends on the exact sentence “Return only the function, no explanation.” A harmless neutral appended sentence costs Llama about 3 correctness points. The verb swap by itself stays near zero total-token change, so it does not explain the format-only increase.

These are single runs at temperature 0 on one benchmark, not universal operator effects.

## Repository map

```text
promptOps/
├── promptops.py                   installed benchmark CLI
├── judge.py                       semantic judge used by the frozen calibration
├── report_extras.py                secondary analyses and trade-off plot
├── verify_final_artifacts.py       offline report evidence checker
├── scripts/                       experiment, analysis, review, and audit tools
│   └── gui/                       assets for the local review servers
├── data/
│   ├── confirmatory/              frozen generations, canonical results, and COFFE
│   ├── deterministic/             operator, control, and output analyses
│   ├── judge-v4-fresh-holdout-v1/  frozen labels, predictions, manifest, and report
│   └── study_config.json          study settings and rubric fingerprint
├── docs/                          guides, study designs, reports, and presentation figures
├── artifacts/                     adjudication exports and saved review viewers
├── tests/                         unit tests and evaluator fixtures
└── runs/                          Git-ignored scratch and generated outputs
```

Run tools in `scripts/` as modules from the repository root, for example
`python3 -m scripts.review_gui`. The report commands work from the root as
shown in the [evidence guide](docs/research/final-artifacts.md).

## What not to delete

- The 73-pair gold set in `data/adjudicated_semantic_labels.jsonl` and `artifacts/adjudication/` preserve the human labels, disagreements, and targeted re-adjudication history.
- The failed `equivalence-v2` predictions and reports in `data/week3_qwen_judge_*` are the evidence for retiring automatic acceptance, not disposable failed runs.
- The frozen holdout labels, report, manifest, source pairs, and predictions preserve the only untouched v4 evaluation. [Paths and hashes](docs/research/judge-v4-holdout-hashes.md)
- The Stage 2/3 records in top-level `data/` preserve the LLM-rewrite pilot, screening decisions, exact-text generation reuse, and token accounting.
- The confirmatory generations, canonical files, analyses, and sensitivity files in `data/confirmatory/` are the primary correctness result and its provenance.
- `data/coffe_smoke_manifest.json` records the load-only smoke check. The separate `data/confirmatory/humaneval-coffe-stress-v1/` archive preserves the large-input check and reference replay.

## Next steps

- [x] Run the exploratory `scope_limit_v1` HumanEval+ comparison on 161 structurally valid pairs; record the two rejected tasks and limitations in the [preflight note](docs/research/humaneval-scope-preflight.md).
- [x] Analyze generated-output features for those pairs; the [results and reproduction command](docs/research/humaneval-scope-preflight.md#generated-output-features) describe code size, comments, docstrings, and top-level statements.
- [x] Add an offline HumanEval+ artifact checker; `python3 -m scripts.verify_humaneval_artifacts` checks hashes, task coverage, completion, and reported totals.
- [x] Run the [COFFE large-input check](docs/research/humaneval-scope-preflight.md#coffe-large-input-check) on 20 saved HumanEval+ pairs. Both arms had identical outcomes on all 100 cases. The only mismatch was an error in the COFFE reference.
- [ ] Run the paired outcome breakdown when ready; the [command](docs/research/humaneval-scope-preflight.md#paired-outcome-breakdown) is prepared but has not been run on the experiment.
- [x] Include the HumanEval+ result, output features, and COFFE follow-up in the local LaTeX report. Distinguish the raw COFFE verdicts from the reference correction.
- [x] Archive the frozen judge holdout manifest, source, and predictions. [Paths and hashes](docs/research/judge-v4-holdout-hashes.md)
- [x] Map the paper and presentation numbers to saved artifacts, versions, hashes, and offline reproduction commands. [Artifact guide](docs/research/final-artifacts.md) · [Presentation figures](docs/presentation/README.md)
- [ ] Check remaining historical docs for stale label counts: the current gold set is 48 equivalent, 14 changed, and 11 uncertain.
- [ ] Prepare the final slides from the verified figures and package the report and evidence for submission.

No further manual diff review or scope-limit relabeling is planned. The 307
`compress_prefix_v1` population diffs remain without full human review; preserve
the existing labels and disclose that limitation in the paper.

Do not tune a judge v5. A new judge would require a new holdout, and that work is not planned.

## Claims we do not make

- Token savings are not universal across benchmarks, models, or operators.
- The semantic judge is not a safety guarantee and has not been shown to catch natural semantic drift.
- There is no runtime or general efficiency result; COFFE instruction measurement was never run.
- The evidence covers two local Q4_K_M models: Qwen 2.5 Coder 14B digest `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849` and Llama 3.1 8B digest `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`.
- Results use temperature 0 and single-function Python benchmarks; they do not establish behavior for other languages, task shapes, model sizes, or decoding settings.
- Equivalent aggregate pass rates do not mean identical task outcomes. Depending on the variant, roughly 5–10% of individual tasks flip between pass and fail.

## Reproduction pointers

Start with:

- [Deterministic operator report](docs/reports/deterministic-operators.md)
- [Deterministic operator analysis plan](docs/research/deterministic-operators-analysis-plan.md)
- [Suffix-control analysis plan](docs/research/suffix-controls-analysis-plan.md)
- [Final report evidence and offline verification](docs/research/final-artifacts.md)
- [Judge guide](docs/guides/judge.md)
- [Operator guide](docs/guides/operators.md)
- [Next-direction memo](docs/project/next-direction-memo.tex)
- [Proposal source](docs/proposal/source/main.tex)

Run commands from the repository root. The harness has no runtime Python dependencies; installing it creates the `promptops` command.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .

ollama pull qwen2.5-coder:14b
docker pull ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740
```

Generate the checked-in MBPP+ pilot:

```bash
promptops generate \
  --manifest data/sample_manifest.json \
  --variants data/paired_variants.jsonl \
  --model qwen2.5-coder:14b \
  --expected-model-digest 9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849 \
  --max-output-tokens 1024 \
  --order-seed 42 \
  --output runs/pilot-qwen14b.jsonl
```

Evaluate the two variants into separate work directories:

```bash
promptops evaluate --dataset mbpp_plus --runs runs/pilot-qwen14b.jsonl \
  --variant-id original --work-dir runs/pilot-original-eval \
  --output runs/pilot-original-canonical.jsonl

promptops evaluate --dataset mbpp_plus --runs runs/pilot-qwen14b.jsonl \
  --variant-id normalize_instruction_v1 --work-dir runs/pilot-normalized-eval \
  --output runs/pilot-normalized-canonical.jsonl
```

Analyze paired correctness with the predeclared margin:

```bash
promptops analyze \
  --original runs/pilot-original-canonical.jsonl \
  --normalized runs/pilot-normalized-canonical.jsonl \
  --margin 0.10 \
  --output runs/pilot-analysis.json
```

The following three commands replay the model-free `compress_prefix_v1` transformation, assemble pass-through tasks with the checked-in Qwen canonical rows, and run the tighter sensitivity analysis. They do not call Ollama or Docker.

```bash
python3 -m scripts.deterministic_ops build \
  --source data/confirmatory_mbpp_variants.jsonl \
  --variants runs/compress-prefix-variants.jsonl \
  --review runs/compress-prefix-review.csv \
  --summary runs/compress-prefix-summary.json \
  --operators compress_prefix_v1

python3 -m scripts.deterministic_ops assemble \
  --original data/confirmatory/confirmatory-mbpp-qwen-original-canonical.jsonl \
  --generated data/deterministic/qwen-mbpp-compress_prefix_v1-canonical.jsonl \
  --variants runs/compress-prefix-variants.jsonl \
  --variant-id compress_prefix_v1 \
  --output runs/compress-prefix-assembled.jsonl

python3 -m scripts.sensitivity \
  --original data/confirmatory/confirmatory-mbpp-qwen-original-canonical.jsonl \
  --rewritten runs/compress-prefix-assembled.jsonl \
  --output runs/compress-prefix-sensitivity.json
```

The CLI refuses to overwrite outputs. Use fresh paths when repeating a run. Generated code is untrusted and is evaluated only through the restricted EvalPlus Docker path described in `promptops.py` and the guides.
