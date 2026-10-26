> **Scope notice — October 25, 2026:** Historical Week 1 PR description. Its draft status, pending validation and GUI features describe that handoff, not current project status. Read [current scope](current-scope.md) for current planning.

Completes the Week 1 rewrite handoff with live Qwen outputs, full original-versus-rewrite code generations, and a local review GUI. The earlier sample only estimated prompt length; this change saves actual model requests/responses and provider-reported input/output usage while preserving historical results.

## What is included

- Eight independently applied operators with tighter preservation rules, versioned `operators-v3` templates, raw-call capture, and explicit rejection/screening.
- Full 20-task MBPP+ collection: **160 outcomes**, comprising 86 changed, 71 unchanged and three rejected. Thirteen more inspection exclusions leave **144 candidates**; exclusions are not silently replaced with identity.
- Exact diffs and 51 unchanged-output applicability reviews: 45 justified, six uncertain. These are model/assistant judgments, not human gold labels.
- Model alignment with Greg's saved Qwen digest and Q4_K_M quantization, generation temperature/seed 0 and 1,024-token budget.
- **93 actual code-generation calls** covering 20 originals and 73 changed texts, supporting 144 comparison records. The 71 unchanged pairs explicitly reuse original measurements.
- Qwen equivalence-judge execution smoke test, human-label preparation/evaluation tools, and retained historical Llama results. Existing human uncertain labels are unchanged.
- Local GUI with highlighted comparisons, measured counts, generated code, checks, partial blinding, persistent human reviews, exports and exploratory custom rewrites.
- Reports, [the meeting brief](meeting-brief.md), [the GUI guide](../guides/gui.md), offline `verify_week1.py`, and artifact integrity hashes.

## Measured findings and limits

Across 73 changed-text comparisons, generation totals were **13,598 original → 13,661 rewritten (+63, +0.46%)**. Inputs increased by 1,007 tokens; outputs decreased by 944. Some original measurements are referenced multiple times in these paired totals; actual usage across the 93 distinct generation calls was 17,465 tokens.

Changed-text operator subsets: compression −6.05% (20 pairs), IO formatting −7.54% (16), response scope −18.09% (20), edge cases +18.27% (4), complexity guidance +47.09% (13). Subsets differ, and these are generation-token findings only. Rewrite, applicability-review and judge usage is recorded separately.

Generated-code correctness, judge accuracy, program efficiency, and total pipeline savings remain **unvalidated**. Generated programs were saved, not executed. The judge had seven smoke cases (five model calls, two shortcuts), not a calibrated pass over the candidate dataset. This is a 20-task development sample, not held-out evidence or an established optimization win.

## Review locally

From the repository root, Python 3.10+; no extra packages needed for these checks or reading saved GUI results:

```sh
python3 -m unittest discover -s tests
python3 verify_week1.py
python3 review_gui.py
```

Open http://127.0.0.1:8765 and select **How to use**. New custom rewrites require local Ollama and the pinned `qwen2.5-coder:14b` model. They generate rewrites only and keep their state separate from benchmarks. Models, caches and personal `runs/gui/` review state are not committed; a shareable real GUI smoke run is included under `data/`.

## Verification

- 71 automated tests pass, plus JavaScript syntax and diff-whitespace checks.
- Offline verification confirms task/operator coverage, exact originals, protected content, exclusions, actual requests/counts, paired arithmetic, identity reuse, model settings and artifact hashes.
- Browser checks cover real saved results, exclusions, filters, partial blinding, persistent reviews in an isolated temporary instance, a real custom Qwen rewrite, export and reopened history.
- Protected `promptops.py`, `tests/test_promptops.py`, README and historical input/label files are unchanged. `.DS_Store` remains uncommitted.
- No GitHub CI checks are configured/reported. Local verification is not CI.

Keep this PR in draft for Greg's review. No merge or message to Greg is part of this handoff.
