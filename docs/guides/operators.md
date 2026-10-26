# Prompt operators

> **Scope notice — October 25, 2026:** Historical broad operator implementation reference. The current routine path is deterministic; historical LLM operators remain evidence, not an instruction to resume a sweep. Read [current scope](../project/current-scope.md) for current planning.


`operators.py` supplies `OPERATORS[name].apply(prompt, dataset)` without changing Greg's harness. Dataset names accepted: `mbpp`, `mbpp_plus`, `humaneval`, and `humaneval_plus`. Outputs can be placed in the existing variant JSONL `prompt` field with a versioned `variant_id`, such as `io_spec_v1`. There is no CLI or automatic harness integration in this module.

Every operator preserves function names, exact signatures/def lines, imports, helper code and stubs, assertions, and doctest examples. The table uses **P** as shorthand for those protected elements; specified behavior must also remain unchanged.

The examples below use the real original Mbpp/126 and Mbpp/172 prompts in `data/paired_variants.jsonl`. Only the editable prose is shown; the original triple quotes and assertions remain intact. LLM after examples illustrate intended output, not results of a live model run. The original descriptions have no politeness or questions, so the filler and imperative examples correctly show no change.

| Operator | Type | Description | Must not change | Real MBPP before → after (prose only) |
| --- | --- | --- | --- | --- |
| `drop_filler` | rule | Remove a leading please and conversational request prefixes; preserve literals and modal requirements. | P; task requirements | **126:** Write a python function to find the sum of common divisors of two given numbers. → Write a python function to find the sum of common divisors of two given numbers. |
| `to_imperative` | rule | Convert can/could/would-you questions to commands; use LLM fallback for other questions. | P; question meaning | **126:** Write a python function to find the sum of common divisors of two given numbers. → unchanged (already a command). |
| `compress_doc` | llm | Remove redundant or low-information prose while retaining distinct requirements. | P; all constraints | **126:** Write a python function to find the sum of common divisors of two given numbers. → Find the sum of common divisors of two numbers. |
| `io_spec` | llm | Organize into Input / Output / Constraints; mark unknown details unspecified. | P; input/output behavior | **126:** Write a python function to find the sum of common divisors of two given numbers. → Input: Two numbers.<br>Output: The sum of their common divisors.<br>Constraints: Further input constraints are unspecified. |
| `edge_cases` | llm | Explicitly state only edge cases unambiguously implied by the task. | P; no invented behavior | **126:** Write a python function to find the sum of common divisors of two given numbers. → Find the sum of common divisors of two numbers. If 1 is their only common divisor, return 1. |
| `scope_limit` | rule | Append the response-scope instruction once, inside the editable prose. | P; original description | **126:** Write a python function to find the sum of common divisors of two given numbers. → same description, followed by “Return only the function, no explanation.” |
| `complexity_hint` | llm | Use a fixed O(n) rule for the known fixed-string counting task; otherwise ask the LLM for a justified target. | P; semantics; existing complexity targets | **172:** Write a function to count the number of occurence of the string 'std' in a given string. → same description, followed by “Optional algorithmic suggestion (not a required bound): O(n) time, where n is the input string length.” |
| `identity` | rule | Baseline control; return the exact input string. | Entire prompt | **126:** Write a python function to find the sum of common divisors of two given numbers. → unchanged. |

For a conversational variant of real task 126, `Please, could you write a python function to find the sum of common divisors of two given numbers.` becomes `Write a python function to find the sum of common divisors of two given numbers.` A question ending in `numbers?` becomes a command ending in `numbers.`

## Preservation boundary

HumanEval is parsed with Python AST and tokenization. Only the **last top-level function's triple-quoted docstring description** is editable; helper-function docstrings and code stay unchanged. The prose ends before the first doctest, assertion, or Examples label. Imports, signatures, docstring delimiters, indentation outside the description, examples, and everything after the description are retained byte for byte. Unsupported/malformed shapes raise an error rather than broadening the rewrite boundary.

MBPP uses its triple-quoted description (or a plain description followed by assertions). Assertions and subsequent content are kept exactly, preserving the called function name and arguments. Recognized code lines also end the editable span. Function-call identifiers in the original description must remain present after rewriting.

`check_signature_preserved(original, rewritten, dataset)` checks these structural boundaries. It returns a boolean; `apply` raises `ValueError` when a rewrite violates them. It does **not** prove semantic equivalence: deletion of a behavioral constraint can still pass this structural check. Filler removal is now restricted to request openings. Structural checks still do not establish preserved meaning; review variants before drawing research conclusions.

## Ollama and reproducibility

New LLM paths use Greg's model `qwen2.5-coder:14b`, temperature **0**, seed **0**, nonstreaming `/api/generate`, and a 1024-token output limit. `TEMPLATE_VERSION = "operators-v3"`, `SYSTEM_TEMPLATE`, and `INSTRUCTION_TEMPLATES` are fixed module constants. `PROMPTOPS_OLLAMA_BASE_URL` overrides the default `http://127.0.0.1:11434`, as in Greg's harness.

The module reuses the harness's standard-library HTTP request pattern rather than its `call_ollama` function: that function forces a complete-code system instruction and extracts code fences, which is inappropriate for prose rewrites. No third-party Python packages are needed. Pull `qwen2.5-coder:14b` and ensure Ollama is running before using an LLM path. Network/model errors propagate; empty, truncated, code-bearing, or structurally unsafe responses are rejected. There is no silent identity fallback on failure.

Temperature zero and a fixed seed improve repeatability but do not guarantee identical output across Ollama/model versions or hardware. Record the installed model digest externally when collecting experiments. The public apply API returns strings. `capture_calls()` optionally retains exact requests, responses, provider token counts and latency for experiment collection. This is rewrite usage, not code-generation usage. No semantic judge runs inside apply. `to_imperative` is classified as rule because it tries its rule first; `complexity_hint` is classified as llm because general tasks require inference. Neither type label guarantees that a hybrid operator is offline.

## Tests

Run `python -m unittest discover -s tests -p 'test_operators.py' -v` from the repo root. Tests use five real checked-in prompts (Mbpp/126, Mbpp/172, HumanEval/0, HumanEval/1, HumanEval/10), including a HumanEval helper function. They cover rule behavior, idempotence, protected code/examples, mocked LLM fallback, unsafe response rejection, and the Ollama request contract. They do not require Ollama or Docker.

## Week 1 rework (2026-10-15)

Stage 2 uses `stage2_rewrites.py` and pins the full Qwen digest from
`data/week1_alignment_config.json`. It verifies the dataset hash and uses exactly
the task IDs in `data/sample_manifest.json`. All eight operators start from the
original prompt. It saves rewrite calls and their actual provider-reported
usage without running prompt-count probes or claiming generated-code savings.

The live v2 trial exposed invented zero-input behavior and a function name.
Its partial outputs remain in `data/week1_qwen_variants_v2.jsonl`; an interrupted
request did not yield provider counts, so trial totals are incomplete.
The v3 templates add concrete counterexamples, constrain IO descriptions, and
require additive operators to preserve the original prose verbatim. New
complexity suggestions are optional, never mandatory runtime requirements.
These safeguards do not prove semantic equivalence. Rejections are explicit.
The v3 pilot calls are retained separately in `data/week1_v3_pilot_calls.jsonl`.

Reproduce/resume collection (existing records must match the model, template and
original prompt; existing records are not overwritten):

```sh
python3 stage2_rewrites.py --out data/week1_qwen_variants_v3.jsonl
python3 stage2_rewrites.py --review-source data/week1_qwen_variants_v3.jsonl --out data/week1_unchanged_reviews_v3.jsonl
python3 build_stage2_report.py --source data/week1_qwen_variants_v3.jsonl --reviews data/week1_unchanged_reviews_v3.jsonl --prefix data/week1_stage2_comparison
```

Unchanged-output reviews ask a distinct applicability question, not semantic
equivalence or code correctness. They are Qwen judgments and are not human gold
labels. Human review is still required for research validation. The comparison
HTML is a static artifact; the interactive GUI remains Stage 4.

### Conservative screening

`operator-validation-v1` additionally rejects newly invented empty/sentinel/error
conventions in edge-case rewrites. It is a narrow safeguard, not a semantic
equivalence test. `screen_stage2.py` preserves all 160 raw outcomes and attaches
Codex inspection findings (not human labels), exporting a separate candidate
file. The inspection flags are dataset-specific findings, not benchmark-specific
rewrite rules. Read the candidate status as pending semantic audit.

```sh
python3 screen_stage2.py --source data/week1_qwen_variants_v3.jsonl --out data/week1_qwen_screened_v3.jsonl --usable data/week1_qwen_candidates_v3.jsonl
python3 build_stage2_report.py --source data/week1_qwen_screened_v3.jsonl --reviews data/week1_unchanged_reviews_v3.jsonl --prefix data/week1_stage2_comparison
```

The three v3 additive rejections are retained rather than silently repaired or
replaced with identity. Their model responses remain inspectable in rewrite_calls.
All preserved examples remain byte-for-byte fixed in successful variants, but
the model may contradict them in its prose. This is why the full raw collection
should not be passed unfiltered to code generation.
