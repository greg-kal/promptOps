# PromptOps

PromptOps is a CS 329M project testing whether fixed rewrites of Python code-generation prompts preserve correctness and reduce token use. It includes a local chat CLI, an EvalPlus benchmark harness, and archived study evidence.

## Quick start

From the repository root with Python 3.10 or later:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
promptops chat --dry-run --task python "Write a function to count unique words."
```

For live replies, start Ollama and pull the default model with `ollama pull qwen2.5-coder:14b`. Omit `--dry-run` for a single reply or run `promptops chat` for an interactive session. Use `--file` or stdin for multiline input, `--stats` for token counts, and `--compare` to run the original and rewritten prompt with identical decoding settings. See `promptops chat --help` for options.

## Findings

- `normalize_instruction_v1` met the prespecified ±10 percentage-point correctness-equivalence margin in all three confirmatory runs on MBPP+ and HumanEval+. Total generation tokens changed by +1.59% and +0.10% on MBPP+, and −11.11% on HumanEval+. [Archived results](docs/research/final-artifacts.md)
- On 358 MBPP+ tasks, `compress_prefix_v1` reduced total generation tokens by 2.36% on Qwen 2.5 Coder 14B and 2.76% on Llama 3.1 8B. Pass counts went from 264 to 262 and from 220 to 220, respectively. On eligible first-turn Python requests, the chat CLI can apply this prefix rule. The figures come from benchmark generation, and live chat savings can vary. [Operator report](docs/reports/deterministic-operators.md)
- Routine rewriting uses deterministic rules. The semantic judge remains available for offline audits, and its ability to catch natural changes in meaning remains unestablished. [Judge guide](docs/guides/judge.md) · [Frozen holdout](docs/research/judge-v4-holdout-hashes.md)

## Reproduce the study

Check the archived evidence offline from the repository root:

```bash
python3 verify_final_artifacts.py
```

The checker verifies hashes and rebuilds analyses from saved generations, test verdicts, and review labels. To run new benchmarks, use `promptops generate`, `promptops evaluate`, and `promptops analyze`. Generation uses Ollama, and evaluation uses the pinned EvalPlus Docker image. Use `python3 -m scripts.model_expansion --plan` to check the archived replication inputs and see generation call counts.

- [Evidence guide and reproduction commands](docs/research/final-artifacts.md)
- [HumanEval+ and COFFE follow-up](docs/research/humaneval-scope-preflight.md)
- [Presentation figures](docs/presentation/README.md)
