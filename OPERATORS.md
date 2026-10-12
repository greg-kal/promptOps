# Prompt operators

`operators.py` supplies `OPERATORS[name].apply(prompt, dataset)` without changing Greg's harness. Dataset names accepted: `mbpp`, `mbpp_plus`, `humaneval`, and `humaneval_plus`. Outputs can be placed in the existing variant JSONL `prompt` field with a versioned `variant_id`, such as `io_spec_v1`. There is no CLI or automatic harness integration in this module.

Every operator preserves function names, exact signatures/def lines, imports, helper code and stubs, assertions, and doctest examples. The table uses **P** as shorthand for those protected elements; specified behavior must also remain unchanged.

The examples below use the real original Mbpp/126 and Mbpp/172 prompts in `data/paired_variants.jsonl`. Only the editable prose is shown; the original triple quotes and assertions remain intact. LLM after examples illustrate intended output, not results of a live model run. The original descriptions have no politeness or questions, so the filler and imperative examples correctly show no change.

| Operator | Type | Description | Must not change | Real MBPP before → after (prose only) |
| --- | --- | --- | --- | --- |
| `drop_filler` | rule | Remove please, conversational request prefixes, and perhaps/maybe/if possible. | P; task requirements | **126:** Write a python function to find the sum of common divisors of two given numbers. → Write a python function to find the sum of common divisors of two given numbers. |
| `to_imperative` | rule | Convert can/could/would-you questions to commands; use LLM fallback for other questions. | P; question meaning | **126:** Write a python function to find the sum of common divisors of two given numbers. → unchanged (already a command). |
| `compress_doc` | llm | Remove redundant or low-information prose while retaining distinct requirements. | P; all constraints | **126:** Write a python function to find the sum of common divisors of two given numbers. → Find the sum of common divisors of two numbers. |
| `io_spec` | llm | Organize into Input / Output / Constraints; mark unknown details unspecified. | P; input/output behavior | **126:** Write a python function to find the sum of common divisors of two given numbers. → Input: Two numbers.<br>Output: The sum of their common divisors.<br>Constraints: Further input constraints are unspecified. |
| `edge_cases` | llm | Explicitly state only edge cases unambiguously implied by the task. | P; no invented behavior | **126:** Write a python function to find the sum of common divisors of two given numbers. → Find the sum of common divisors of two numbers. If 1 is their only common divisor, return 1. |
| `scope_limit` | rule | Append the response-scope instruction once, inside the editable prose. | P; original description | **126:** Write a python function to find the sum of common divisors of two given numbers. → same description, followed by “Return only the function, no explanation.” |
| `complexity_hint` | llm | Use a fixed O(n) rule for the known fixed-string counting task; otherwise ask the LLM for a justified target. | P; semantics; existing complexity targets | **172:** Write a function to count the number of occurence of the string 'std' in a given string. → same description, followed by “Target time complexity: O(n), where n is the input string length.” |
| `identity` | rule | Baseline control; return the exact input string. | Entire prompt | **126:** Write a python function to find the sum of common divisors of two given numbers. → unchanged. |

For a conversational variant of real task 126, `Please, could you write a python function to find the sum of common divisors of two given numbers.` becomes `Write a python function to find the sum of common divisors of two given numbers.` A question ending in `numbers?` becomes a command ending in `numbers.`

## Preservation boundary

HumanEval is parsed with Python AST and tokenization. Only the **last top-level function's triple-quoted docstring description** is editable; helper-function docstrings and code stay unchanged. The prose ends before the first doctest, assertion, or Examples label. Imports, signatures, docstring delimiters, indentation outside the description, examples, and everything after the description are retained byte for byte. Unsupported/malformed shapes raise an error rather than broadening the rewrite boundary.

MBPP uses its triple-quoted description (or a plain description followed by assertions). Assertions and subsequent content are kept exactly, preserving the called function name and arguments. Recognized code lines also end the editable span. Function-call identifiers in the original description must remain present after rewriting.

`check_signature_preserved(original, rewritten, dataset)` checks these structural boundaries. It returns a boolean; `apply` raises `ValueError` when a rewrite violates them. It does **not** prove semantic equivalence: deletion of a behavioral constraint can still pass this structural check. Filler removal can also change nuance where hedges encode requirements; review variants and use the benchmark tests/equivalence judge before drawing research conclusions.

## Ollama and reproducibility

All LLM paths use model `llama3.1`, temperature **0**, seed **0**, nonstreaming `/api/generate`, and a 2048-token output limit. `TEMPLATE_VERSION = "operators-v1"`, `SYSTEM_TEMPLATE`, and `INSTRUCTION_TEMPLATES` are fixed module constants. `PROMPTOPS_OLLAMA_BASE_URL` overrides the default `http://127.0.0.1:11434`, as in Greg's harness.

The module reuses the harness's standard-library HTTP request pattern rather than its `call_ollama` function: that function forces a complete-code system instruction and extracts code fences, which is inappropriate for prose rewrites. No third-party Python packages are needed. Pull `llama3.1` and ensure Ollama is running before using an LLM path. Network/model errors propagate; empty, truncated, code-bearing, or structurally unsafe responses are rejected. There is no silent identity fallback on failure.

Temperature zero and a fixed seed improve repeatability but do not guarantee identical output across Ollama/model versions or hardware. Record the installed model digest externally when collecting experiments. This module returns strings and does not collect token metadata or run a semantic judge. `to_imperative` is classified as rule because it tries its rule first; `complexity_hint` is classified as llm because general tasks require inference. Neither type label guarantees that a hybrid operator is offline.

## Tests

Run `python -m unittest discover -s tests -p 'test_operators.py' -v` from the repo root. Tests use five real checked-in prompts (Mbpp/126, Mbpp/172, HumanEval/0, HumanEval/1, HumanEval/10), including a HumanEval helper function. They cover rule behavior, idempotence, protected code/examples, mocked LLM fallback, unsafe response rejection, and the Ollama request contract. They do not require Ollama or Docker.
