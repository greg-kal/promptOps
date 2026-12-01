"""Structured view of a benchmark prompt: which fields exist and which a method may change.

Built on operators._split (one editable prose span; everything else byte-fixed).
Fields: imports, signature, requirements, examples, response_format, protected
(the exact bytes around the prose). Constraints and edge cases are not
syntactically separable, so they stay inside `requirements`; strata() tags them
heuristically for stratified sampling only, never for a pass/fail decision.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
import re
import tokenize

from scripts import operators

FIELDS = ("imports", "signature", "requirements", "examples", "response_format", "protected")
# Trailing response-format sentences only (e.g. the scope_limit and paraphrase directives).
RESPONSE_FORMAT = re.compile(r"(?i)^(?:return only the function\b.*|output code only\b.*)$")
CONSTRAINT = re.compile(r"(?i)\b(?:must|should|at least|at most|exactly|non-negative|positive|between|greater than|less than|no more than)\b")
EDGE = re.compile(r"(?i)\b(?:empty|zero|negative|none|invalid|otherwise)\b")
QUOTES = ('"""', "'''")
SENTENCE_SYMBOLS = re.compile(r"==|=>|>>>|[\[\](){}=]")


@dataclass(frozen=True)
class Spec:
    dataset: str
    imports: tuple
    signature: tuple
    requirements: str
    examples: tuple
    response_format: tuple
    protected: tuple  # (prefix, suffix) around the prose, byte-exact
    prose: operators._Prose = field(compare=False, repr=False)
    original: str = field(compare=False, repr=False)
    key: str = field(compare=False, repr=False)


def _signature(node) -> str:
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{node.name}({ast.unparse(node.args)}){returns}"


def _called_names(suffix: str) -> tuple:
    """MBPP has no def line; the implied signature is the function names its asserts call."""
    names = set()
    for line in suffix.splitlines():
        text = re.sub(r"^\s*Example:\s*", "", line).strip()
        if text.startswith("assert"):
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            names |= {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    return tuple(sorted(names))


def parse(prompt: str, dataset: str) -> Spec:
    kind = operators._dataset(dataset)
    prose = operators._split(prompt, kind)
    lines = prose.text.split("\n")
    tail = []
    while len(lines) > 1 and RESPONSE_FORMAT.match(lines[-1].strip()):
        tail.insert(0, lines.pop().strip())
    requirements = "\n".join(lines)
    if kind == "humaneval":
        body = ast.parse(prompt).body
        imports = tuple(ast.unparse(n) for n in body if isinstance(n, (ast.Import, ast.ImportFrom)))
        signature = tuple(_signature(n) for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
    else:
        imports, signature = (), _called_names(prose.suffix)
    examples = tuple(l.strip() for l in prose.suffix.splitlines() if l.strip() and l.strip() not in QUOTES)
    return Spec(kind, imports, signature, requirements, examples, tuple(tail), (prose.prefix, prose.suffix),
                prose, prompt, "\n".join([requirements, *tail]))


def render(spec: Spec) -> str:
    text = "\n".join([spec.requirements, *spec.response_format])
    return spec.original if text == spec.key else spec.prose.render(text)


def changed_fields(a: Spec, b: Spec) -> set[str]:
    if a.dataset != b.dataset:
        raise ValueError("specs come from different datasets")
    return {name for name in FIELDS if getattr(a, name) != getattr(b, name)}


def violations(original: str, rewritten: str, dataset: str, mutable) -> list[str]:
    """Fields a rewrite changed outside `mutable`; ['unparseable'] if its structure broke."""
    try:
        before, after = parse(original, dataset), parse(rewritten, dataset)
    except (ValueError, SyntaxError, tokenize.TokenError, StopIteration, UnicodeError):
        return ["unparseable"]
    return sorted(changed_fields(before, after) - set(mutable))


def locked_prose(spec: Spec) -> list[str]:
    """Example-field lines that read as requirement sentences (text after the first example stays locked)."""
    return [l for l in spec.examples
            if not SENTENCE_SYMBOLS.search(l) and len(re.findall(r"\b[a-z]{2,}\b", l)) >= 5]


def strata(spec: Spec) -> dict:
    words = len(spec.requirements.split())
    return {
        "has_imports": bool(spec.imports),
        "has_examples": bool(spec.examples),
        "has_constraints": bool(CONSTRAINT.search(spec.requirements)),
        "has_edge_cases": bool(EDGE.search(spec.requirements)),
        "has_locked_prose": bool(locked_prose(spec)),
        "length": "short" if words < 15 else "medium" if words < 40 else "long",
    }
