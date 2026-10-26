# Audit and hardening — 2026-10-20

> **Scope notice — October 25, 2026:** Historical implementation/audit record. Keep its measurements and code history; do not treat its remaining notes as a new project mandate. Read [current scope](current-scope.md) for current planning.


## Merge

The initial local comparison was stale. After fetching GitHub, `max_work` had
Max's completed human-review commit. It was merged into `main`; Max's JSONL and
human comparison viewer were retained, alongside the separate Codex viewer.

## What was audited

This repository is a local, single-user research harness. It creates prompt
variants, obtains local Ollama code completions, evaluates those completions in
restricted Docker containers, and preserves experiment and review evidence. I
reviewed the README, package configuration, CLI and pipeline entry points,
review UI, report builders, tests, and saved-evidence verifier. The assumed
load is one researcher running a local experiment at a time; model calls and
Docker evaluation are deliberately serial.

## Fixed findings

1. **Report data could be overwritten.** `write_json`, the Stage 3 report
   builder, and the Stage 2 static-report builder could replace existing files.
   All now use exclusive creation and fail before changing any output. The
   Stage 2 screening exporter now uses the same exclusive JSONL writer.

2. **Malformed generation input could corrupt an evaluation.** Export and
   evaluation now reject duplicate task IDs, invalid task IDs, non-string code,
   and an explicit dataset mismatch. EvalPlus results left unmatched after
   canonicalization now fail instead of being silently ignored.

3. **An empty fenced model response looked successful.** Code generation now
   rejects an empty extracted code block before it can enter a run file.

The changes are deliberately shared and small: one record validator, stronger
exclusive writers, and no new dependencies or configuration.

## Verification

- `python3 -m unittest discover -s tests -v` — **76 passed**.
- `python3 -m compileall -q .` — passed.
- `git diff --check` — passed.
- The Week 1 verifier passed before hardening. It now correctly reports that
  `promptops.py` differs from its historical evidence manifest. I did not
  rewrite that manifest: the saved Week 1 records remain tied to their original
  source hash (`97bd78b`), rather than being falsely re-baselined to new code.

## Remaining boundary

The evaluator already disables networking, drops capabilities, uses a
read-only container filesystem, and imposes CPU, memory, process, and tmpfs
limits. Docker/container-runtime vulnerabilities are outside what application
code can make safe; run untrusted generated code only on a host you are willing
to expose to that residual runtime risk.
