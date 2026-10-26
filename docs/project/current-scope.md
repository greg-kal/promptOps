# Current project scope

Updated October 25, 2026 from Greg's pivot message, his pivot-aligned README at 360c9dd, and Max's clarifications. This is the maintained scope reference for planning. It does not alter historical experimental designs or raw measurements. Later direct user instructions override it.

## Research question and contribution
PromptOps studies transformations of natural-language programming specifications: whether required behavior and generated-code correctness are preserved, how generation cost changes, and how preservation can be assessed when there is no formal specification.

The original ambition included broadly reusable token optimization and generated-program runtime improvements. The amended project retains the specification/preservation/correctness/cost question and narrows its claims and operating method. It does not need a universal savings result to be useful.

The intended contributions are:
1. A pass-style framework whose operators declare what they change and must preserve, with structural checks on protected material.
2. Controlled findings on correctness versus generation cost: operator, exact wording, model and benchmark can change the effect, including negative results.
3. A methodology comparing human semantic review, executable test outcomes and LLM judgments, including disagreement, label noise and limitations.
4. A calibrated negative result for the original judge and a limited conservative-triage result for v4, with cost and generalization limits.

The compiler-pass analogy explains the research question. An LLM is not thereby a formally verified compiler, and passing unchanged tests does not establish full specification equivalence.

## Current research questions
These express the amended framing, not a retroactive replacement of frozen analysis plans.
- What happens to generated-code correctness and input/output/total generation tokens under fixed prompt transformations, per model and benchmark?
- How do structural checks, human semantic review, benchmark test outcomes and LLM judgments assess preservation, and what failure modes, disagreement and costs do they expose?
- What limits do the results place on treating specification transformations as optimizations, especially when cost savings fail to transfer?

## Current method
Original prompt → fixed deterministic transformation → structural checks → code generation → unchanged benchmark tests → paired correctness and generation-cost analysis. Human review validates policies and examines prompt meaning separately; it is not replaced by benchmark tests.

The narrowed routine path requires no LLM rewrite or per-pair LLM judge. Historical operator/judge code and evidence stay available for reproduction and the verification study. Do not delete or redesign that code solely because the operating scope narrowed.

New operators must preserve function names, signatures, def lines, imports, code stubs and protected examples. The historical normalize_instruction_v1 changes wording and formatting together; report known layout concerns separately rather than asserting it satisfied every guarded-prose invariant.

## Operator roles and completed work
- Original/identity: paired baseline.
- normalize_instruction_v1: frozen historical normalization experiment, not a newly tunable candidate. Qwen confirmation includes MBPP+ and HumanEval+; Llama normalization evidence exists for MBPP+.
- compress_prefix_v1: implemented deterministic deletion of the guarded “Write a (python) function to …” prefix; unmatched cases pass through. Do not generalize its coverage or confuse it with LLM compress_doc.
- scope_limit_v1: fixed response-scope instruction, with model-dependent effects; not a universally beneficial transformation or a semantic guarantee.
- format_only_v1, neutral_suffix_v1, paraphrase_suffix_v1 and verb_swap_v1: implemented diagnostic controls. The paraphrased suffix is not a general paraphrasing baseline.
- The broader historical operator family, including LLM compression/I/O/complexity/edge-case variants, remains evidence for semantic risk and the rationale for narrowing.

Path A is already selected. Greg completed deterministic prefix/scope/format evaluations on Qwen and Llama MBPP+, and suffix/verb controls. The initial human pilot reviews and joint adjudication are also complete. Do not schedule these as new work.

## Latest inspected evidence, with provenance
Current fetched main and local max_work2 HEAD: `360c9dd5434abfe12a662726c96ebc0e00a6b6c3` (October 25). This adds Greg's README rewrite to the numerical result state at `800bab6`. max_work2 was fast-forwarded; the checked-out source includes these results. Future fetches do not by themselves merge updates. Inspect current remote state when freshness matters; do not assume these paths exist at HEAD.

Relevant evidence paths (unchanged between 800bab6 and 360c9dd):
- docs/reports/deterministic-operators.md and data/deterministic/*-analysis.json: deterministic MBPP+ results, both models, and controls.
- docs/research/deterministic-operators-analysis-plan.md: predeclared Llama replication; the preceding Qwen deterministic selection was exploratory.
- docs/research/suffix-controls-analysis-plan.md: predeclared controls, not new optimizer selection.
- data/confirmatory/: historical normalization data and analyses.
- runs/judge-v4-fresh-holdout-v1-report.json and its source/labels: separate frozen judge holdout.
- data/adjudicated_semantic_labels.jsonl: current post-error label state, not interchangeable with the first adjudication.

At the inspected revision, total generation tokens on MBPP+ changed by −2.36%/−2.76% for prefix deletion (Qwen/Llama), −10.83%/+4.39% for scope limitation, and +11.01%/+6.90% for format-only. Prefix/scope correctness intervals were inside ±5 percentage points on both models; that is aggregate evidence, not per-task preservation. Deterministic operator replication is not complete across every model × benchmark × operator combination.

The historical first adjudication was 57 equivalent / 5 changed / 11 uncertain. The current label file is 48/14/11 after targeted re-review. The original judge's 5/5 false-acceptance statement belongs to the first snapshot. The separate v4 holdout had 30 equivalent and 30 changed rows, accepted 20/60 and 0/30 changed, at about 27 seconds per pair. Limited natural changed examples and the sample-size bound prevent a safety claim. Report exact label/run provenance; do not retroactively recalculate a historical result against different labels.

## Current priorities
1. State the revised questions, contribution and reason for narrowing.
2. Synthesize completed cost/correctness evidence and controls accurately.
3. Explain human review and judge findings as a verification comparison.
4. Draft the checkpoint narrative, methods, audit, interpretation and limitations.
5. Prepare a written presentation argument and questions for Greg/Goju/Anni.

Existing AI drafts require review; they are not agreed research decisions. Max is now starting presentation work in a new chat. Read the parent PRESENTATION_HANDOFF.md, receive his latest meeting notes and presentation setup, then follow that brief. Do not assume a deck format, template, slide count, timing, speaking allocation or approval of the previous unsolicited artifact. Do not infer deadlines, speaking assignments, or a large new review workload from this scope document.

## Removed from the current work plan
COFFE and generated-code runtime experiments; Linux/GPU provisioning for COFFE; more judge tuning or a v5 judge; the judge as a routine filter; a broad eight-operator sweep; a universal token-savings claim; and an external LLMLingua/ShortenDoc/general-paraphrase baseline campaign. Their presence in old plans does not make them current requirements. These are scope decisions, not missing mandatory deliverables.

Greg mentioned HumanEval evaluation of deterministic operators as a possible way to extend coverage. It is a targeted option to discuss after checking ongoing runs and staff priorities, not a required run today. Existing HumanEval normalization outcomes have been inspected; a new analysis cannot be represented as untouched data after tuning on them. The current deterministic implementation is MBPP-specific, so do not run it unchanged as a HumanEval adapter.

## Reporting boundaries
Separate structural preservation, human-assessed semantics and generated-code correctness. Report per-model input/output/total generation tokens; do not pool unlike tokenizers into a universal cost claim. Generation latency is not program runtime. Distinguish the earlier rewrite/judge overhead from generation-only effects; do not construct an end-to-end savings number from unmatched cohorts. Keep exploratory/development/holdout distinctions, declared margins, task discordance, error coverage and human uncertainty visible.

Historical proposals, minutes, Week 1 guides, frozen configs, reports and source snapshots retain their original content as evidence. Use this file for current scope and their exact versioned records for historical facts.

## Latest README follow-ups and handoff
Greg's 360c9dd README explicitly lists deterministic HumanEval evaluation, population review of 307 prefix diffs with a second reviewer sample, a consistent scope_limit rubric/relabeling, correction of stale labels, publication of holdout provenance, paper drafting and a final artifact manifest. These are pending project follow-ups. Coordinate their ownership/priority using Max's just-completed meeting notes; do not assign them all to today or present them as new results. Earlier comments treating them solely as assistant proposals are superseded by Greg's written README.

This checkout has the frozen v4 report and labels but not the ignored manifest/source/predictions mentioned in Greg's README. Do not claim that the raw holdout bundle is locally complete. The latest meeting notes are not yet supplied in this chat and may change the current plan.
