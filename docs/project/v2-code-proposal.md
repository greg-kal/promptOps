# Proposal: code changes for the specification-preservation study (v2)

Maps the revised study plan (ten steps) onto this repository. Draft for discussion; nothing here is implemented yet.

## 1. What the repo already gives us, and what it cannot support

Checked against the code and cached datasets, not assumed:

| Finding | Consequence for the plan |
| --- | --- |
| All of MBPP+ is development data. The 20 pilot tasks were inspected, and the six deterministic variants and four controls were chosen or designed after seeing MBPP+ results (`docs/research/*-analysis-plan.md`). | Step 2's held-out set cannot come from MBPP+. |
| HumanEval+ (163 tasks, `data/confirmatory_humaneval_manifest.json`) is the only pool never used for tuning. `normalize_instruction_v1` was already run on it with Qwen only, one-shot and untuned, but its result is known. | Use it as held-out and disclose that. The saved Qwen original and normalized rows can be reused as an arm. |
| `compress_prefix_v1` fires on **0 of 163** HumanEval+ prompts. Its guard needs "Write a function to …" and `deterministic_ops.DATASET` is hard-coded to `mbpp_plus`. | It is dev-only evidence. It cannot supply the 59 distinct held-out rewrites step 5 needs. |
| Exact one-sided 95% bound: zero material changes need n=59. One needs 93, two need 124, three need 153. | The held-out pool has at most 163 changed prompts per method, so the plan tolerates about 3 material changes at most. |
| Paired-pass-rate precision at 163 tasks and ~10% discordance is about ±4.1 pp (90% CI), matching the saved HumanEval+ interval [−0.84, +4.85]. | ±5 pp margins are marginal, ±3 pp is out of reach, and per-stratum cells are descriptive only. |
| Token accounting is generation-only (`total_tokens` in canonical rows). Rewrite calls are logged in `scripts/stage2_rewrites.py` rows, judge calls in `judge.py` output. | There is no single cost total. Step 9 needs a shared ledger. |
| `deterministic_ops.build` writes `population-review.csv` with `variant_id` visible and blank reviewer columns. `scripts/review_gui.py` is hard-coded to reviewers Greg and Max and to the Week-1 files. | Reviewers are not blinded to method, and the GUI cannot load a new sheet. |

## 2. Step-to-code map

| Plan step | Change | Files |
| --- | --- | --- |
| 1 Scope, three outcomes | Three outcome families (preservation, pass rate, total cost) computed separately and never collapsed | `scripts/report.py` (new) |
| 2 Freeze split | `freeze-split` subcommand writes dev/held-out manifests with per-task prompt hashes. The held-out role refuses tuning code and requires a matching config hash | `promptops.py`, `data/study_config.json` (new) |
| 3 Structured spec | `Spec` parsed from a prompt, with locked and mutable fields | `scripts/spec.py` (new) |
| 4 Three methods | Method registry: deterministic, structure-constrained LLM, cost-aware search | `methods.py` (new), `scripts/deterministic_ops.py` |
| 5 Objective and thresholds | Config file plus an exact-bound gate | `data/study_config.json`, `scripts/report.py`, `docs/research/study-v2-analysis-plan.md` (new) |
| 6 Model sensitivity | Model list in config, temperature/repeat flags, determinism check | `promptops.py` |
| 7 Semantic review | Blinded, stratified sheets, severity rubric, agreement and adjudication | `scripts/review_sheet.py` and `scripts/gui/sheet.*` (new; the old `scripts/review_gui.py` is left as is because it shows operator names) |
| 8 Code behavior | Existing generate/evaluate/analyze path plus per-model, per-method, per-stratum tables | `scripts/report.py`, `scripts/sensitivity.py` |
| 9 Full cost | Append-only ledger across rewrite, search, review and generation; human time kept separate | `scripts/ledger.py` (new), `scripts/operators.py`, `promptops.py` |
| 10 Report | Pareto frontier plus gate failures and limits; no winner field | `scripts/report.py` |

New files: `scripts/spec.py`, `methods.py`, `scripts/ledger.py`, `scripts/review_sheet.py`, `scripts/report.py`, `data/study_config.json`, the plan doc, and three test files. Nothing existing is deleted. `judge.py`, `scripts/calibrate_judge.py`, `scripts/evaluate_frozen_holdout.py`, `stage2/3_*`, `scripts/compare_usage.py` and the COFFE material stay as archival or audit tools (see README "What not to delete").

## 3. Per-step detail

**2. Freeze the split.**
- `promptops freeze-split --dataset … --role dev|heldout --exclude-manifest …` extends `command_sample`. The manifest adds `role`, `task_prompt_sha256{}`, and its own file hash.
- `generate` writes `split_role` and `config_sha256` into every record. It refuses a `heldout` manifest unless the `data/study_config.json` hash matches the one recorded in the manifest.
- `methods.py` search and tuning entry points refuse any manifest with `role: heldout`. This is how "never tune on held-out" is enforced.
- Dev is all MBPP+ (378 tasks, already burned). Held-out is HumanEval+ (163).

**3. Structured spec (`scripts/spec.py`).**
- `parse(prompt, dataset) -> Spec` with `imports, signature, requirements, examples, response_format`. It is built on `operators._split` and its protected-line regex. HumanEval signatures come from `ast`. MBPP signatures come from the assert call name.
- `render(spec)` must round-trip byte-for-byte on every task (tested on both cached datasets).
- `changed_fields(a, b)` replaces `check_signature_preserved` as the structural gate. The old function stays for archival tests.
- Constraints and edge cases are not syntactically separable, so `requirements` stays one prose field. Regex tags (`has_examples`, `has_imports`, `has_docstring`, constraint and edge-case keyword flags, length bucket) feed stratification only. Reviewers record `fields_affected` by hand. I am deliberately not using an LLM to extract fields: the repo's judge history says unvalidated model labels are the weak point.
- Mutable fields per method are declared in config. `scope_limit` now reads as an edit to `response_format`, which settles the "5 of 35 identical sentence labeled changed" inconsistency by schema plus rubric.

**4. Methods (`methods.py`).** Each method is `(prompt, ctx) -> Rewrite(prompt, calls, fields_touched)`.
- *Deterministic:* `scope_limit_v1`. `compress_prefix_v1` is reported on dev only. `normalize_instruction_v1` is kept as an unlocked reference, not a candidate: `spec.violations` shows it breaks the lock on every task (HumanEval+ output no longer parses; MBPP+ rewrites the examples and delimiters).
- *Structure-constrained:* an LLM proposes edits to mutable fields only, via the existing `operators._llm` templates (`compress_doc`, etc.). Output is rejected if `changed_fields` touches a locked field. This is the only arm with nonzero rewrite cost, so the cost accounting is non-vacuous.
- *Cost-aware search (`search`):* exhaustive or successive-halving search over subsets and orderings of the deterministic operators, on dev tasks, per model. It stops at a token budget and writes a frozen config. An LLM-driven search is not proposed. It would cost more tokens than the 2–10% savings the repo has measured, and that is exactly the overhead the study tests.
- Saved dev sweeps (6 variants × 2 models) are reusable as cached evaluations, charged to the ledger at their recorded tokens so replays do not look free.

**5. Objective and gate (`data/study_config.json`, `scripts/report.py`).**
- Config freezes: `ceiling_material=0.05`, `max_critical=0`, one-sided α=0.05, total-token budget (set before the final run), models and digests, temperature, seeds, strata.
- `cp_upper(k, n)` is the exact binomial upper bound (stdlib, bisection). `n_required(k)` is reported when a method falls short.
- A method is eligible iff `critical == 0` and `cp_upper(material, n_reviewed_changed) <= 0.05` and total tokens ≤ budget. Among eligible methods the objective is pass rate. Ineligible methods stay in the report, labeled with the failing condition.
- Test pins: `n_required(0..3) == 59, 93, 124, 153`.

**6. Model sensitivity.**
- `call_ollama` takes `temperature` and `seed` instead of hard-coding 0. Defaults are unchanged, so existing records and prompt hashes stay valid. `generate` gains `--repeat`.
- Models: keep Qwen 2.5 Coder 14B and Llama 3.1 8B (digests already pinned) and add `qwen2.5-coder:7b`. The current two differ in both family and size, so only a same-family size step separates the two effects.
- Primary runs stay at T=0. A determinism check reruns 20 held-out originals and compares code hashes. Repeats are added only if any differ. A T>0 arm is optional.

**7. Semantic review (`scripts/review_sheet.py`, `scripts/review_gui.py`).**
- `export` builds sheets with opaque `item_id`, no method name, shuffled order, stratified sampling to reach n≥59 distinct changed prompts per method (or a census where fewer exist). The item→variant key is stored separately.
- Identical rewrite texts are reviewed once, since deterministic rewrites are model-independent.
- Label set: `none | minor | material | critical | uncertain`. `uncertain` counts as material (conservative, as with the old judge). `critical` means requirements, constraints or expected outputs changed.
- `agree` computes raw agreement and Cohen's κ on the independent, pre-adjudication labels. `merge` emits disagreements to an adjudication sheet that the two reviewers resolve jointly, and writes final labels.
- `scripts/review_gui.py` takes `--sheet` and `--reviewers` instead of the fixed Greg/Max and Week-1 inputs, and logs `elapsed_ms` per label (step 9's review time). `tests/test_review_gui.py` is updated accordingly.
- Limit: blinding to method name is not blinding to edit pattern. An appended "Return only the function" is recognizable, and the authors wrote the methods. Disclose this.
- Tests stay behavioral evidence: `scripts/report.py` cross-tabs severity labels against pass-flip tasks and never uses a passing test to downgrade a label.

**8–9. Behavior and cost (`scripts/ledger.py`, `scripts/report.py`).**
- `ledger.append(stage, method, model, task_id, input_tokens, output_tokens, outcome)` writes `ledger.jsonl` with stages `rewrite | search | review | generation`.
- `operators._llm` already records requests and responses through `capture_calls`; it gets one ledger write per call, including rejected and unchanged proposals. Note that `scripts/stage2_rewrites.py` sums to `None` when any call lacks usage, so the ledger sums the raw calls instead.
- Final-system cost per task is rewrite + (amortized) search + review + generation of the prompt actually sent (the original if the rewrite passed through). The baseline is original generation only. Report total tokens, net saving versus baseline, and break-even task count. Human review time is a separate column and is never converted to tokens.
- Paired pass-rate difference uses the existing `paired_profile_likelihood_ci`, per (model, method) and per stratum, with stratum cells marked descriptive.

**10. Report.** `scripts/report.py` emits JSON and a Markdown table per model: pass rate (↑), material-change upper bound (↓) and total tokens (↓). The non-dominated set is computed with a plain dominance check. There is no `winner` key. The report lists gate failures, κ, CIs, review hours and the limits from section 1.

## 4. Order of work

1. **No model calls.** Plan doc, `data/study_config.json`, `scripts/spec.py`, `scripts/ledger.py`, `scripts/report.py`, tests. Replay the saved MBPP+ sweeps (6 variants × 2 models) through `scripts/report.py` to get a first dev table and frontier. This validates the gate and Pareto code before any new spend.
2. **Review pilot.** Write the one-paragraph rubric, then have two reviewers label a stratified sample of 59 of the 307 `compress_prefix_v1` rewrites through the blinded sheet. This yields κ and minutes per item, which sizes the held-out review.
3. **Dev methods.** Structure-constrained rewrite and search on MBPP+. Add `qwen2.5-coder:7b` on dev (pull it and pin its digest in `data/study_config.json`).
4. **Freeze.** Commit config, split manifests, tuned search configs and hashes. Tag the commit.
5. **Held-out, once.** 3 models × (original + methods) × 163 tasks. The saved Qwen run suggests about 7 s per generation, so roughly 2 h per model for four arms (Llama is about 1 s). Then review, report.
6. **Paper.**

## 5. Decisions

Settled:

1. **Held-out set: HumanEval+ (163 tasks), accepted.** `compress_prefix_v1` is dev-only. The prior `normalize_instruction_v1` Qwen run on these tasks is disclosed. No second held-out benchmark.
2. **Denominator for the 5% ceiling: changed prompts.** The per-task rate over all prompts is reported alongside.
3. **Third model: `qwen2.5-coder:7b` added.**
4. **Adjudication: the two project reviewers resolve disagreements jointly.** Both label independently and blinded first. κ and raw agreement are computed on those pre-adjudication labels only. `scripts/review_sheet.py merge` then writes the disagreement sheet and records the joint decision. Because the adjudicators are also the reviewers and the method authors, the report states that adjudication is not independent.

Still open:

7. **`normalize_instruction_v1` as the headline deterministic arm.** Step 1 found it fails the structural lock on all 163 held-out and all 358 dev prompts. The draft config demotes it to an unlocked reference. Say so if you want it kept as a candidate, which means relaxing the lock for it.

5. **Search and tuning cost.** Report the total and the break-even task count rather than a chosen amortization (default if not changed).
6. **README.** The "no general efficiency claim" and "no judge v5" stance still holds. The next-steps list needs a rewrite once this plan is final.
