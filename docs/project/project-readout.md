# Project readout: current scope

Updated October 25, 2026. For the maintained research scope and reporting rules, read [current scope](current-scope.md). For the status of other context sources, read [context index](context-index.md). This supersedes the October 21 readout as planning guidance; the earlier text is preserved in the workspace OUTDATED/context_history/ directory.

PromptOps is a controlled study of fixed transformations of natural-language programming specifications. It measures correctness and generation cost and compares ways of checking preservation: structural constraints, human semantic review, benchmark test outcomes and LLM judgments.

Greg's pivot removes universal token savings as an objective to demonstrate, removes the LLM judge from the routine pipeline, and drops COFFE/generated-program runtime. Earlier LLM operators and judge results remain useful evidence for verification failures and limitations. No broad sweep or external-compressor baseline campaign is part of the current checkpoint work.

## Completed evidence
- Historical frozen normalization results on Qwen MBPP+/HumanEval+ and Llama MBPP+.
- Deterministic prefix/scope/format experiments on Qwen and Llama MBPP+.
- Neutral/paraphrased suffix and verb-swap controls.
- Independent pilot review, joint adjudication, later targeted re-review, and a separate frozen v4 holdout.

The latter results are now present in this checkout after max_work2 was fast-forwarded to main revision 800bab64d7e0eb950e6ee5c1d09b71f6f82c7348 on October 25. Do not describe every model/benchmark/operator combination as evaluated.

## Work now
Explain the revised contribution; synthesize the completed cost/correctness results; distinguish the verification routes and label stages; write Max's checkpoint sections; and prepare a written presentation argument for joint review. Path A and the initial human audit are complete, not new tasks. A HumanEval extension is optional and requires coordination with Greg. Any outstanding validation gap should be described precisely rather than assigned as a new workload without agreement.

Max is now starting presentation work in a new chat: first receive his newest meeting notes and presentation setup, without assuming a format, slide count or design. Read the parent PRESENTATION_HANDOFF.md and Greg's 360c9dd README for the detailed handoff. Existing AI drafts or artifacts do not imply review, validation or agreement. Staff feedback should determine any additional final-project requirements.

## Claims to keep separate
Structural preservation is not semantic equivalence; passing tests is not a proof about all interpretations; generation tokens are not measured end-to-end savings; generation latency is not program runtime. Cost effects are model/operator dependent, and aggregate correctness equivalence can include per-task regressions. Keep historical first-adjudication labels, targeted relabeling and the clean v4 holdout distinct.

## Latest update
max_work2 is now at 360c9dd, Greg's pivot-aligned README rewrite; numerical results remain unchanged from 800bab6. The README's pending follow-ups should be coordinated using Max's new meeting notes, not automatically assigned to today. Some ignored holdout raw files described in Greg's checkout are absent here; report/labels are present.
