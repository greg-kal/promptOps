# Dataset and model choices

Checked October 8, 2026.

## Datasets

- **MBPP+ for the Phase 1 pilot.** EvalPlus adds substantially more tests to MBPP. The harness downloads the pinned official release and parses its JSONL with Python's standard library, avoiding a large local dependency. The pilot samples this benchmark deterministically; it is not called a training split because MBPP+ does not publish one.
- **HumanEval+ for held-out evaluation.** It uses the same lightweight dataset adapter, but stays out of operator selection until Week 5.
- **Original MBPP only if a true training split is required.** Google's published split assigns task IDs 601-974 to training, 511-600 to validation, and 11-510 to testing. Those training tasks do not automatically gain MBPP+ tests.
- **COFFE for Week 4 efficiency measurements.** It adds stressful tests and instruction-count evaluation, but requires Linux, Docker, Python 3.10+, and Linux performance-counter permissions. The load-only adapter pins revision `7979acb4f2b11cba6c81f3149f64f14a7931955f`; faithful instruction measurement is intentionally deferred because the current macOS host cannot provide Linux perf events.
- **EvalPerf as a fallback efficiency benchmark.** It ships with EvalPlus and is simpler to integrate, but changing from COFFE would change the approved proposal and should be an explicit project decision.

COFFE execution decision: run Week 4 measurements on one consistent Linux host with Docker and Linux perf-event access. Do not compare instruction counts collected on different machine types. EvalPerf remains a fallback only if that Linux environment cannot be provisioned and the project explicitly approves the benchmark change.

## Models

- **Primary: `qwen2.5-coder:14b` through Ollama.** Its 9 GB quantized package fits comfortably on the project's 24 GB M4 Pro host, it is instruction-tuned for code, has a 32K context window, and uses the Apache 2.0 license.
- **Fast smoke model: `qwen2.5-coder:7b`.** Its 4.7 GB package is useful for harness debugging. Do not mix its results with the 14B primary-model results.
- **Higher-quality follow-up: `qwen3-coder:30b`.** It has 30B total parameters with 3.3B active and a 19 GB Ollama package. It may fit in 24 GB unified memory, but leaves little headroom and should be tested only after the 14B pipeline works.
- **Hugging Face alternative: `Qwen/Qwen3-Coder-30B-A3B-Instruct`.** The upstream Apache-2.0 model card supports Transformers and vLLM, but direct Hugging Face inference adds a larger runtime and quantization burden on this Mac. Ollama is the smaller implementation.
- **Not selected: StarCoder2-15B.** Its official card says it is not instruction-tuned, so natural-language MBPP+/HumanEval+ requests are a worse fit despite its transparent training data.

Ollama's local generate endpoint reports input-token count, output-token count, stop reason, and timing. The harness logs those values directly and fixes temperature and seed for repeatability. It also resolves the installed model through Ollama's tags endpoint and records the immutable digest and quantization metadata before a run begins.

## Primary sources

- [EvalPlus repository](https://github.com/evalplus/evalplus)
- [Original MBPP split](https://github.com/google-research/google-research/blob/master/mbpp/README.md)
- [COFFE repository](https://github.com/JohnnyPeng18/Coffe)
- [Ollama Qwen2.5 Coder packages](https://ollama.com/library/qwen2.5-coder)
- [Ollama Qwen3 Coder packages](https://ollama.com/library/qwen3-coder)
- [Ollama generate API](https://docs.ollama.com/api/generate)
- [Ollama installed-model API](https://docs.ollama.com/api/tags)
- [Qwen3-Coder-30B-A3B-Instruct model card](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct)
- [StarCoder2-15B model card](https://huggingface.co/bigcode/starcoder2-15b)
