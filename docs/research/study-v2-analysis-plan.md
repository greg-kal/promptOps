# Analysis plan: specification preservation and total system cost (v2)

Draft, written before any held-out result exists. Code design is in `docs/project/v2-code-proposal.md`; frozen parameters live in `data/study_config.json` and are hashed into every report. Anything marked **open** is fixed before the freeze commit, not after.

## Question

When can a system change how a programming task is expressed without changing what it asks for, and which changes improve code quality or total cost? Three outcomes are measured and reported separately: whether the requirements were preserved, whether the generated code passes the benchmark tests, and the total token cost of the whole pipeline.

## Data

- **Dev:** all of MBPP+ v0.2.0 (the 20 pilot tasks and the 358 confirmatory tasks). It has been inspected and used to choose operators, so it is development data only.
- **Held-out:** HumanEval+ v0.1.10, 163 tasks (`data/confirmatory_humaneval_manifest.json`). Used once, after the freeze. `normalize_instruction_v1` was already run on it with Qwen, untuned; that run is disclosed and reusable.
- Task IDs, dataset hash and per-task prompt hashes are recorded in the split manifests. No method, threshold or search budget is changed after a held-out run.

## Methods compared

All on the same tasks and settings (T=0, seed 0, 1,024 output tokens, pinned model digests):

1. **Deterministic rewrite:** `scope_limit_v1`. `compress_prefix_v1` is dev-only because its guard fires on 0 of 163 held-out prompts.
2. **Structure-constrained rewrite:** an LLM proposes edits to `requirements` and `response_format` only. A rewrite that touches any other field, or whose structure no longer parses, is rejected, and its tokens are still charged.
3. **Cost-aware search:** search over subsets and orderings of the deterministic operators on dev tasks, per model, under a token budget (**open**). Its frozen output config is the only thing carried to the held-out run.
4. **Reference, not a candidate:** `normalize_instruction_v1`. It fails the structural lock (below), so it is reported as an unlocked reference and excluded from the eligible set.

Models: Qwen 2.5 Coder 14B, Llama 3.1 8B, Qwen 2.5 Coder 7B (digest **open**, pinned when pulled). Primary runs are deterministic. A determinism check reruns 20 held-out originals and compares code hashes; repeats are added only if any differ.

## Specification structure

`scripts/spec.py` splits a prompt into imports, signature, requirements, examples, response format, and the byte-exact protected text around the prose. Mutable: `requirements`, `response_format`. Everything else is locked. Constraints and edge cases are not syntactically separable and stay inside `requirements`; keyword tags are used only to stratify.

## Objective and gate (predeclared)

Maximize pass rate subject to all of:

- zero critical changes (requirements, constraints or expected outputs) among reviewed rewrites;
- material-change rate with one-sided exact 95% upper bound ≤ 5%, computed over **changed prompts** (the all-prompts rate is reported alongside), with `uncertain` counted as material;
- total tokens, summed over rewrite, search, review and generation stages, within the budget (**open**, set before the final run).

With zero material changes this needs 59 distinct reviewed rewrites per method; one change needs 93, two need 124, three need 153. A method that misses the gate stays in the report with the failing condition and the n it would have needed.

## Semantic review

Two reviewers label independently, blinded to method name. Labels: critical, material, uncertain, minor, none. The rubric was frozen on 2026-11-24 ([review-rubric.md](review-rubric.md), hash in `data/study_config.json`), before any held-out sheet was exported. Critical, material and uncertain labels count in the material-change rate. Raw agreement and Cohen's κ are computed on the pre-adjudication labels. Disagreements are resolved jointly by the same two reviewers. Because they are also the method authors, blinding to method name does not blind them to recognizable edit patterns, and adjudication is not independent. The report says so. Passing tests is behavioral evidence and never downgrades a label.

## Cost

One ledger row per model call, stage-tagged, including rejected and unchanged proposals. Search and tuning cost is reported as a total plus the break-even task count, not amortized over an assumed N. Human review time is reported in its own column and never converted to tokens.

## Analysis

Paired pass-rate difference with the 90% profile-likelihood interval, per model and method; descriptive per-stratum point estimates only. At 163 tasks and about 10% discordance the interval half-width is about ±4 pp, so no equivalence margin tighter than ±5 pp is claimed and strata carry no inference. Results are shown as a Pareto frontier over pass rate, material-change upper bound and total tokens, per model. No single winner is declared.

## Known issues found while building the tooling

- `normalize_instruction_v1` breaks the structural lock on every task: on all 163 HumanEval+ prompts it strips indentation and the result no longer parses as Python, and on all 358 MBPP+ prompts it rewrites the protected examples and delimiters. Its saved pass-rate results are still valid; it is not spec-preserving by construction.
- `compress_prefix_v1` and `scope_limit_v1` change only mutable fields on every task they touch.
- The dev frontier compares point estimates; gaps of 1–3 tasks sit inside the paired intervals.

## Out of scope

Runtime efficiency (COFFE), a new semantic judge, languages other than Python, and decoding settings other than the declared ones.
