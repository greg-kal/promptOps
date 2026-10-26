# Dataset and model decisions — current scope

Updated October 25, 2026. Read [current scope](../project/current-scope.md) before planning. The earlier October 8 choices are preserved in the workspace OUTDATED/context_history/ directory; their COFFE commitments and model-shopping suggestions are no longer active.

## Existing evidence
- MBPP+ supplies the historical pilot and 358-task follow-up after inspected pilot tasks are excluded. It is not an official “training split.”
- HumanEval+ supplies the historical 163-task Qwen normalization comparison. It was held out from that operator-selection process; those observed results do not remain untouched data for future tuning.
- Deterministic prefix/scope/format and suffix/verb controls have been evaluated on MBPP+ with Qwen and Llama. This is not a complete operator × dataset × model factorial.

## Recorded models
- qwen2.5-coder:14b through Ollama, recorded digest 9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849.
- llama3.1:8b through Ollama, recorded digest 46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e.

These describe saved runs, not a check of the currently installed models. Authorized new calls must pin the actual model digest, versioned prompts, temperature 0 and the experiment's remaining settings. Use the exact saved configuration for reproduction; do not overwrite a frozen config to implement the pivot.

## Current decisions
The study reports paired correctness and provider-reported input/output/total generation tokens separately per model and benchmark. Generation latency is descriptive. The routine deterministic transformation path has no rewrite-model or judge call. Historical model-based rewriting and judge experiments are retained for the verification study and overhead discussion.

COFFE, EvalPerf substitutions, generated-program-runtime measurements and compute provisioning for them are outside current scope. No additional model search is required. A deterministic HumanEval extension is a targeted option to discuss with Greg/staff, not a mandatory run or an implied adaptation of the MBPP-specific implementation.

## Sources
At fetched main 800bab64d7e0eb950e6ee5c1d09b71f6f82c7348, consult data/confirmatory/, data/deterministic/, docs/reports/deterministic-operators.md, the predeclared deterministic/control plans and the frozen v4 judge records. These paths are now present after max_work2 was synchronized to main on October 25. Identify the revision explicitly when citing evidence.
