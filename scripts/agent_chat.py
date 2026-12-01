"""Terminal conversations with a user-selected Ollama model."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

from promptops import DEFAULT_MODEL, OLLAMA_BASE_URL
from scripts import deterministic_ops


TASKS = {
    "general": "Answer the user's request and follow their requested output format.",
    "python": "Help write the requested Python function. Preserve the user's requirements, including any requested tests or explanation.",
    "explain": "Explain the supplied question or code. Use the level of detail the user requests.",
    "review": "Review the supplied code. Identify concrete correctness issues, give reasons, and distinguish assumptions from findings.",
}
STUDIED_MODELS = {DEFAULT_MODEL, "llama3.1:8b"}


def add_command(commands):
    chat = commands.add_parser("chat", help="talk to an Ollama model or preview the outgoing message")
    source = chat.add_mutually_exclusive_group()
    source.add_argument("message", nargs="?", help="one message; omit to chat interactively or read stdin")
    source.add_argument("--file", type=Path, help="read one complete UTF-8 message from a file")
    chat.add_argument("--task", choices=TASKS, default="general", help="type of assistance (default: general)")
    chat.add_argument("--model", default=DEFAULT_MODEL, help=f"installed Ollama model (default: {DEFAULT_MODEL})")
    chat.add_argument("--dry-run", action="store_true", help="show the outgoing message without contacting Ollama")
    chat.add_argument("--stats", action="store_true", help="print provider input and output token counts to stderr")
    chat.add_argument("--compare", action="store_true", help="compare one original and prepared message using fixed decoding")
    chat.add_argument("--deliver", choices=("function", "function+tests", "function+explanation"),
                      help="explicit Python deliverables for this request")
    chat.set_defaults(run=run)


def prepare(message, task, model, first):
    if not message.strip():
        raise ValueError("enter a message or pipe nonempty text into promptops chat")
    # Only rewrite a leading user instruction. Never search a pasted code block
    # or a later conversation turn for editable benchmark-shaped prose.
    if first and task == "python" and model in STUDIED_MODELS and deterministic_ops.PREFIX.match(message):
        try:
            candidate = deterministic_ops.apply_compress_prefix(message)
        except ValueError:
            candidate = message
        # The benchmark parser also accepts quoted descriptions. On free-form
        # input require the entire edit to be exactly the leading prefix strip.
        if candidate != message and candidate == deterministic_ops.compress_prefix(message):
            return candidate, "guarded prefix edit (MBPP+ evidence only)"
    return message, "original wording"


DELIVERABLES = {
    "function": "Return only the requested Python function and any imports or helpers it needs.",
    "function+tests": "Return the Python function and executable tests for the requested behavior.",
    "function+explanation": "Return the Python function and a short explanation of how it works.",
}
PAIRED_OPTIONS = {"temperature": 0, "seed": 0, "num_predict": 1024}


def system_message(task, deliver=None):
    if deliver and task != "python":
        raise ValueError("--deliver requires --task python")
    instruction = TASKS[task]
    if deliver:
        instruction += " " + DELIVERABLES[deliver]
    return {"role": "system", "content": instruction}


@dataclass(frozen=True)
class Reply:
    content: str
    input_tokens: int | None
    output_tokens: int | None
    done_reason: str | None

    @property
    def total(self):
        if self.input_tokens is not None and self.output_tokens is not None:
            return self.input_tokens + self.output_tokens
        return None

    def stats(self):
        def display(value):
            return "unavailable" if value is None else str(value)
        return (f"input={display(self.input_tokens)} output={display(self.output_tokens)} "
                f"total={display(self.total)} finish={self.done_reason or 'unknown'}")


def reply(model, messages, options=None, *, retain_empty=False):
    base = os.environ.get("PROMPTOPS_OLLAMA_BASE_URL", OLLAMA_BASE_URL).rstrip("/")
    payload = {"model": model, "messages": messages, "stream": False}
    if options:
        payload["options"] = options
    request = urllib.request.Request(
        f"{base}/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError(f"chat endpoint or model {model!r} unavailable at {base}. Check 'ollama list' and the server URL.") from exc
        raise RuntimeError(f"Ollama returned HTTP {exc.code}: {exc.read(1024).decode(errors='replace')}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"could not reach Ollama at {base}. Check 'ollama serve' and PROMPTOPS_OLLAMA_BASE_URL. {exc}") from exc
    if not isinstance(result, dict):
        raise ValueError("expected a JSON object from Ollama")
    message = result.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("Ollama returned no assistant message")
    content = message.get("content")
    if not isinstance(content, str) or (not content.strip() and not retain_empty):
        raise ValueError("Ollama returned an empty assistant reply")
    if result.get("done_reason") == "length":
        print("Ollama reached its output limit; this reply is partial.", file=sys.stderr)
    return Reply(content, result.get("prompt_eval_count"), result.get("eval_count"), result.get("done_reason"))


def run(args):
    interactive = args.message is None and args.file is None and sys.stdin.isatty()
    messages = [system_message(args.task, args.deliver)]
    if args.compare and (interactive or args.dry_run):
        raise ValueError("--compare takes one nonempty message, file, or pipe and requires live replies")
    if interactive:
        if args.dry_run:
            print("Enter one message to preview.", file=sys.stderr)
        else:
            print("Chat started. /reset clears history, /exit ends the session.", file=sys.stderr)
    try:
        while True:
            if interactive:
                print("you> ", end="", flush=True, file=sys.stderr)
                try:
                    text = input()
                except EOFError:
                    return
                if text.strip() == "/exit":
                    return
                if text.strip() == "/reset":
                    del messages[1:]
                    continue
                if not text.strip():
                    continue
            elif args.file is not None:
                text = args.file.read_text(encoding="utf-8")
            elif args.message is not None:
                text = args.message
            else:
                text = sys.stdin.read()

            outgoing, policy = prepare(text, args.task, args.model, len(messages) == 1)
            print(f"{args.model} | {args.task} | {policy}", file=sys.stderr)
            if args.dry_run:
                print(f"System instruction: {messages[0]['content']}", file=sys.stderr)
                sys.stdout.write(outgoing)
                if sys.stdout.isatty() and not outgoing.endswith("\n"):
                    print()
                return
            turn = {"role": "user", "content": outgoing}
            if args.compare:
                original = reply(args.model, [*messages, {"role": "user", "content": text}], PAIRED_OPTIONS)
                print("Original reply\n" + original.content, flush=True)
                print("Original " + original.stats(), file=sys.stderr)
                if outgoing == text:
                    print("Identical requests; reused original. Token difference: 0.", file=sys.stderr)
                    return
                edited = reply(args.model, [*messages, turn], PAIRED_OPTIONS)
                print("\nPrepared reply\n" + edited.content)
                print("Prepared " + edited.stats(), file=sys.stderr)
                if original.total is not None and edited.total is not None:
                    print(f"Prepared minus original: {edited.total - original.total:+d} total tokens.", file=sys.stderr)
                return
            try:
                answer = reply(args.model, [*messages, turn])
            except (OSError, ValueError, RuntimeError) as exc:
                if not interactive:
                    raise
                print(f"error: {exc}", file=sys.stderr)
                continue
            print(answer.content, flush=True)
            if args.stats:
                print(answer.stats(), file=sys.stderr)
            if not interactive:
                return
            messages.extend([turn, {"role": "assistant", "content": answer.content}])
    except KeyboardInterrupt:
        print(file=sys.stderr)
        raise SystemExit(130) from None
