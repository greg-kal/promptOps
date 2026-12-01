# Dec 4 release rehearsal

## Greg’s live commands

From the repository root, use Python 3.10 or newer. The rehearsal used Python 3.15.0 directly, with no package install.

```bash
python3 promptops.py preview --model qwen2.5-coder:14b --task MBPP/100
python3 promptops.py preview --model qwen2.5-coder:14b --task MBPP/100 --experimental-selection
python3 promptops.py preview --model llama3.1:8b --task MBPP/100 --experimental-selection
python3 promptops.py preview --model qwen2.5-coder:14b --experimental-selection --prompt-file docs/presentation/dec1/demo-explanation.txt
```

## Max’s final slide

**One saved task, 358 paired tasks, and a new prompt**

- **Saved MBPP/100.** Qwen default prefix **171 → 196** tokens, Qwen experimental suffix **171 → 136**, Llama experimental selection picks prefix **108 → 104**. All displayed runs passed both suites.
- **Aggregate MBPP+.** Across 358 paired tasks, the same rules changed generation tokens by **−2.36%**, **−10.83%**, and **−2.76%**, respectively. The selector uses a paired **±10 percentage-point** correctness margin.
- **New pasted prompt.** Preview shows the selected rule and the edit or fallback. Task-level token counts and verdicts require a matching saved record. The explanation request survives selection, but the code-only generation instruction can suppress separate prose.

Use the [Dec 3 90-second script](../dec3/README.md#maxs-90-second-rehearsal) with the transcript below. Open with Qwen’s prefix costing 25 extra tokens on this task despite its aggregate savings. The suffix is experimental. The prefix review covered 59 sampled edits, with Max alone adjudicating all 21 disagreements.

## Token costs and break-even

Average generation tokens saved per request = (original total − selected total) / 358. Positive values mean savings.

| Model and selection | Original total | Selected total | Tokens saved per request |
|---|---:|---:|---:|
| Qwen default prefix | 71,803 | 70,111 | +4.73 |
| Qwen experimental suffix | 71,803 | 64,030 | +21.71 |
| Llama prefix | 40,656 | 39,533 | +3.14 |

The CLI replay uses **zero new model tokens**. Historical generation was real spend. Summing the corresponding rows of the archived candidate generation logs gives 58,629 tokens for Qwen’s 307 prefix generations, 64,030 for its 358 suffix generations, and 32,881 for Llama’s 307 prefix generations. The 358-task prefix totals above also include 51 original rows reused for unchanged prompts.

The ledger separates generation, rewrite, search, and model review. The dev replay constructs generation ledger rows from the canonical data. Its zero search subtotal does not reconstruct the cost of choosing variants by hand after inspecting results. The attributable one-time search cost is unavailable. Break-even uses = **ceil(attributable one-time search tokens / unrounded average generation tokens saved per request)**. Human review time is recorded separately and excluded from that formula. [Ledger](../../../scripts/ledger.py) · [Dev replay notes](../../../scripts/report.py) · [Review summary](../../../data/review/compress-prefix-59/summary.json)

## Clean-copy verification

All eight Dec 3 commands passed from a temporary directory with only the tracked files below and the Dec 4 handoff. The test used working-tree bytes, without using the index for staging or changing it. All runtime inputs are already tracked in `15f005c`. The Dec 4 handoff is the only intended new file.

- CLI and Python environment metadata: `promptops.py`, `pyproject.toml`.
- Modules under `scripts/`: `__init__.py`, `preview_selection.py`, `deterministic_ops.py`, `operators.py`, `report.py`, `ledger.py`, `spec.py`.
- Config and original prompt text: `data/study_config.json`, `data/confirmatory_mbpp_variants.jsonl`.
- Baselines under `data/confirmatory/`: `confirmatory-mbpp-qwen-original-canonical.jsonl`, `confirmatory-mbpp-llama3.1-original-canonical.jsonl`.
- Candidate records under `data/deterministic/`: `qwen-mbpp-compress_prefix_v1-assembled.jsonl`, `qwen-mbpp-scope_limit_v1-assembled.jsonl`, `llama-mbpp-compress_prefix_v1-assembled.jsonl`, `llama-mbpp-scope_limit_v1-assembled.jsonl`.
- Example files under `docs/presentation/dec1/`: `demo-explanation.txt` for the rehearsal and `demo-prefix.txt` for the earlier explicit override example.

Ignored local files such as `.venv/`, `.cache/`, `runs/`, bytecode, and `promptops.egg-info/` were excluded. No Ollama, Docker, or downloaded dataset is required for replay. The CLI uses repository-relative evidence paths, so run it from the checkout root or the root of the staged copy.

## Terminal fallback

These are excerpts from actual clean-copy CLI output. Each replay lists the original row first and the selected row second.

**Qwen default**

```text
Model: qwen2.5-coder:14b
Selected rule: compress_prefix_v1
Saved replay: Mbpp/100 / qwen2.5-coder:14b
Saved tokens: input=61, output=110, total=171
Saved verdicts: base=pass, plus=pass, passed=True
Saved tokens: input=57, output=139, total=196
Saved verdicts: base=pass, plus=pass, passed=True
```

**Qwen experimental selection**

```text
Model: qwen2.5-coder:14b
Selected rule: scope_limit_v1
Saved replay: Mbpp/100 / qwen2.5-coder:14b
Saved tokens: input=61, output=110, total=171
Saved verdicts: base=pass, plus=pass, passed=True
Saved tokens: input=69, output=67, total=136
Saved verdicts: base=pass, plus=pass, passed=True
```

**Llama experimental selection**

```text
Model: llama3.1:8b
Selected rule: compress_prefix_v1
Saved replay: Mbpp/100 / llama3.1:8b
Saved tokens: input=60, output=48, total=108
Saved verdicts: base=pass, plus=pass, passed=True
Saved tokens: input=56, output=48, total=104
Saved verdicts: base=pass, plus=pass, passed=True
```

**Explanation prompt**

```text
Model: qwen2.5-coder:14b
Selected rule: original
Unchanged: description does not start with 'Write a (python) function to '.
Semantic eligibility: Original retained.
Suffix excluded by the wording heuristic for additional output.
Generation system instruction: "Return only complete Python code that satisfies the requested function and tests."
The preview preserves the task's output request in the prompt.
The code-only system instruction can suppress separate prose. If requested, generation of an explanation is unverified.

Result:
Write a function that returns the square of an integer. Return the function and a short explanation of how it works.
def square(n: int) -> int:
    pass
assert square(3) == 9
assert square(-2) == 4
```

Full suite: `python3 -m unittest discover -s tests`. The overwrite-refusal diagnostic is expected from the review-sheet test.
