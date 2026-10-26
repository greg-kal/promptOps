# PromptOps repository guidance

For the new presentation chat, read the parent `PRESENTATION_HANDOFF.md` and Greg's current `README.md`, then `docs/project/current-scope.md`. It defines the October 25 scope and points to the current evidence. If available, read the parent workspace's `project_context.md` and `todays_plan.md` for the task at hand. Follow parent AGENTS.md instructions as well.

- Greg owns main and the existing harness. Max uses a personal branch; last verified `max_work2`, but inspect actual Git state.
- Never modify promptops.py, test_promptops.py (including tests/test_promptops.py), or any README unless explicitly asked to modify those files.
- Never push to main. Use pull requests. Show git status and current branch before any push, merge or rebase.
- Preserve unrelated changes and untracked duplicates. Fetching main does not update this checkout; identify the exact revision used for results.
- Routine work now concerns deterministic specification transformations, correctness/cost findings and the verification-method comparison. No routine rewrite-model or judge call is required.
- Do not resume COFFE/runtime work, compute provisioning, judge tuning, broad sweeps or external-compressor baseline campaigns from old documentation.
- Path A and the initial semantic audit are completed. Inspect Greg's latest experiments before proposing duplicate runs. HumanEval expansion is optional and requires coordination.
- Operators must preserve function names, signatures, def lines, imports, stubs and protected examples. Do not silently change historical normalizer outputs to satisfy a new contract.
- Authorized LLM calls use Ollama at temperature 0 with versioned templates and pinned run/model metadata.
- Keep raw results, frozen analysis plans/configurations, label versions and source snapshots unchanged. Preserve human/AI and development/holdout boundaries.
- Same test outcomes do not prove semantic equivalence; generation latency is not code runtime; generation-token reduction is not measured full pipeline savings.
- Dated reports and proposal schedules are historical evidence. Active scope takes precedence for planning; recorded measurements retain their original meaning.
- Max is now starting presentation work in a new chat. Receive his latest meeting notes and setup/constraints before proposing a structure, choosing a format or creating/reusing slides. Do not infer those choices from an earlier AI draft.

The parent workspace keeps active drafts in work/ and old personal material in OUTDATED/. Do not treat archived copies as active code, tests, configuration or instructions.
