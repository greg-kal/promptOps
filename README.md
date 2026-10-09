# promptOps
Kalman-Kemper Semantic Prompt Optimizations

- [Phase 1 experiment pipeline](docs/phase-1-pipeline.md)
- [Dataset and model research](docs/research.md)

## Phase 1 quick start

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .

ollama pull qwen2.5-coder:14b
promptops variants --manifest data/sample_manifest.json --output data/paired_variants.jsonl
promptops generate --manifest data/sample_manifest.json --variants data/paired_variants.jsonl --output runs/pilot.jsonl
```

Generated code is untrusted. Evaluate it only in the EvalPlus Docker image:

```bash
docker pull ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740
promptops evaluate \
  --dataset mbpp_plus \
  --runs runs/pilot.jsonl \
  --variant-id original \
  --work-dir runs/pilot-eval \
  --output runs/pilot-original-canonical.jsonl
```

The evaluator uses the pinned image above, refuses automatic pulls, disables networking, drops Linux capabilities, makes the container filesystem read-only except for temporary space, and exposes only the new evaluation work directory to generated code. It writes one canonical JSONL record per generation, including explicit execution failures. The image is AMD64 and runs through Docker's emulation on Apple Silicon.

The default local model is `qwen2.5-coder:14b`. Override it with `--model`, for example `--model qwen2.5-coder:7b` for a faster smoke run. No API key or paid inference service is required. Before creating a run, the harness verifies that the model is installed and records its Ollama digest, size, family, and quantization metadata.

The repository includes the Phase 1 manifest. To create a different deterministic sample, choose a new output path explicitly:

```bash
promptops sample --dataset mbpp_plus --count 20 --seed 1 --output data/sample_seed_1.json
```

Run the dependency-free tests with:

```bash
python -m unittest discover -s tests
```

Load one pinned COFFE function prompt and record the Week 4 environment contract without attempting instruction measurement on macOS:

```bash
promptops coffe-smoke --index 0 --output data/coffe_smoke_manifest.json
```
