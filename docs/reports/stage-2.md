# Stage 2 — live rewrite dataset and inspection

> **Scope notice — October 25, 2026:** Historical stage report. Status and completion statements describe that stage, not the current project. Preserve its measured evidence and do not reopen completed work. Read [current scope](../project/current-scope.md) for current planning.


Completed 2026-10-15. Stopped before Stage 3. This stage collected actual rewrite
outputs, not generated-code correctness or generation-token savings.

## What actually ran

Same 20 MBPP+ pilot tasks and dataset hash as Greg. All eight operators applied
independently to each original. Model qwen2.5-coder:14b, digest
9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849, Q4_K_M,
temperature 0, seed 0, operators-v3. Requests and responses are saved verbatim.

160 outcomes: 86 changed, 71 unchanged, 3 rejected by additive-preservation
validation. All 157 returned variants passed structural preservation checks.
Identity is exactly unchanged on all 20 tasks. No protected example was edited.

- drop_filler: 0 changed, 20 unchanged, no model calls.
- to_imperative: 0 changed, 20 unchanged, no model calls.
- compress_doc: 20 changed, 20 live calls.
- io_spec: 20 changed, 20 live calls.
- edge_cases: 8 changed, 10 unchanged, 2 rejected; 20 live calls.
- scope_limit: 20 changed, no model calls.
- complexity_hint: 18 changed, 1 unchanged, 1 rejected; 19 live calls and one rule result.
- identity: 20 unchanged, no model calls.

The three rejected outputs are Mbpp/172 edge_cases and Mbpp/250 edge_cases and
complexity_hint. Their raw responses remain recorded; they failed to retain the
original description verbatim. No identity substitute was used.

## Fixes and findings

Filler removal now operates on request openings and preserves literals and
modal requirements. Complexity additions are optional suggestions, not required
bounds. LLM templates prohibit invented domains/conventions and use concrete
counterexamples; IO output is constrained to short Input/Output/Constraints
prose. Additive operators must retain the original description. A separate
versioned validator rejects newly introduced empty/sentinel/error conventions.
Exact calls and provider counts can be captured without changing apply's API.

The model still sometimes invents behavior or suggests inappropriate algorithms.
Prompt instructions alone do not establish safety. Codex inspection flagged 13
additional outputs; screening excludes these along with the 3 rejects, leaving
144 candidates (73 changed, 71 unchanged). Candidates are not certified
semantically equivalent and are not human-labeled data.

Notable findings: Mbpp/630's four-axis-neighbor edge case and complexity suggestion
conflict with its protected nine-coordinate example. Mbpp/299's IO rewrite loses
the tuple-shaped output, and its complexity suggestion describes a different
aggregation. Several edge rewrites invent empty-input behavior. Some complexity
claims ignore variable-length elements. Every exclusion reason is in the
screened file and screen_stage2.py. These are inspection findings, not tailored
rewrite rules.

## Unchanged-output reviews

51 separate Qwen applicability reviews completed: 45 justified, 6 uncertain,
0 response errors. The six uncertain cases are edge_cases for Mbpp/126, Mbpp/583,
Mbpp/614, Mbpp/633, Mbpp/67, and Mbpp/84. Verdicts remain unchanged. Codex separately
inspected all 51 cases and recorded why conservative no-change is acceptable.
Neither source is human gold; no judge accuracy is measured.

All 40 filler/imperative no-ops reflect already-direct requests in this sample.
This does not establish these operators are useless for conversational prompts.
The identity control is intentionally unchanged and is not counted in the 51.

## Actual measured usage

Final rewrite run: 79 calls, 26,510 input + 2,688 output = 29,198 tokens.
Applicability review: 51 calls, 8,744 input + 2,664 output = 11,408 tokens.
Total for these final run/review calls: 40,606 tokens. This includes completed
rewrite responses that were subsequently rejected or screened out.

Earlier v2 trial and v3 pilot calls are saved separately and excluded from these
numbers. One interrupted v2 request returned no usage, so total development
usage is not fully measured. No tokenizer estimates or one-token probes were
used for this stage. These counts are rewriting/review overhead, not code
completion usage, billing, or savings.

## Files to review

- data/week1_qwen_variants_v3.jsonl: all 160 raw outcomes and exact rewrite calls.
- data/week1_qwen_screened_v3.jsonl: all 160 outcomes with inspection/exclusion reasons.
- data/week1_qwen_candidates_v3.jsonl: 144 filtered candidates for later Stage 3.
- data/week1_stage2_comparison.html: static expandable original/variant/diff review.
- data/week1_stage2_comparison.diff: plain unified diffs.
- data/week1_stage2_comparison.json: machine-readable per-operator counts.
- data/week1_unchanged_reviews_v3.jsonl: exact model applicability-review calls/results.
- data/week1_unchanged_codex_inspection_v3.jsonl: separate nonhuman inspection notes.
- data/week1_qwen_variants_v2.jsonl and data/week1_v3_pilot_calls.jsonl: diagnostic history.

Reproduction/resume and screening commands are in [the operators guide](../guides/operators.md). The v3 collection
preceded operator-validation-v1; the screened export applies that validator to
all collected candidates. Template version and validator version are distinct.
The full raw output file must not be used as the filtered generation input.

## Verification and limits

56 automated tests passed. Verified exact 160 task/operator coverage, 20 exact
identity outputs, 157 structural passes, 144 filtered candidates, complete model
and Codex inspection coverage for 51 unchanged non-identity cases, and 160
sections in the generated HTML. git diff --check passed. Historical data and
three human uncertain labels are unchanged. Protected harness files were not
modified. Nothing was committed, pushed, merged or changed on the PR.

The comparison HTML is static; interactive GUI is Stage 4. The Qwen semantic
judge smoke test and actual original/rewrite code generations are Stage 3 and
have not run. No correctness, judge accuracy, program efficiency, or total
pipeline savings is claimed. The 16 exclusions remain explicit unresolved
model-output limitations, not 160 successful rewrites.
