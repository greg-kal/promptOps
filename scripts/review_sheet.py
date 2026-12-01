#!/usr/bin/env python3
"""Blinded semantic review: export a sheet, label it in a local page, compare, adjudicate.

All commands work in one review folder. Reviewers see prompt pairs only; the
method behind each item lives in key.json, which they should not open until
adjudication is done. The rubric is frozen: its hash is stored in the study
config and stamped on every item and label.

  export  write sheet.jsonl and key.json from original and rewritten prompts
  serve   local labeling page for one reviewer (or "joint" for disagreements)
  agree   agreement, Cohen's kappa and disagreements.jsonl from independent labels
  merge   final.jsonl and summary.json (per-method counts, bound, review time)
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import random
import secrets
from statistics import median
import threading
from urllib.parse import urlparse

import promptops
from scripts import report
from scripts import review_gui
from scripts import spec

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("requirements", "response_format", "examples", "signature", "imports")
JOINT = "joint"


def load_rubric(config: dict) -> tuple[str, str]:
    data = (ROOT / config["review"]["rubric"]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != config["review"]["rubric_sha256"]:
        raise ValueError("the rubric is frozen and the file no longer matches its recorded hash")
    return data.decode(), digest


def export(originals: dict, variants: list[dict], methods: list[str], dataset: str, rubric_sha256: str,
           n_per_method: int | None = None, seed: int = 0) -> tuple[list[dict], dict]:
    """One item per distinct changed (original, rewritten) pair, shuffled, with no method or task name."""
    rng = random.Random(seed)
    items, key, population = {}, {}, {}
    for method in methods:
        changed = [(r["task_id"], originals[r["task_id"]], r["prompt"]) for r in variants
                   if r["variant_id"] == method and r["prompt"] != originals[r["task_id"]]]
        if not changed:
            raise ValueError(f"no changed prompts for {method}")
        chosen = changed
        if n_per_method is not None and n_per_method < len(changed):
            # Systematic sample over a stratum-sorted, randomly tie-broken list: proportional, equal probability.
            rng.shuffle(chosen)
            chosen.sort(key=lambda c: tuple(str(v) for v in spec.strata(spec.parse(c[1], dataset)).values()))
            step, start = len(chosen) / n_per_method, rng.random()
            chosen = [chosen[int((start + i) * step)] for i in range(n_per_method)]
        population[method] = {"changed": len(changed), "sampled": len(chosen)}
        for task_id, original, rewritten in chosen:
            item_id = hashlib.sha256(json.dumps([dataset, original, rewritten]).encode()).hexdigest()[:12]
            items[item_id] = {"item_id": item_id, "dataset": dataset, "original": original,
                              "rewritten": rewritten, "rubric_sha256": rubric_sha256}
            key.setdefault(item_id, []).append({"method": method, "task_id": task_id})
    sheet = [items[i] for i in sorted(items)]
    rng.shuffle(sheet)
    return sheet, {"dataset": dataset, "seed": seed, "rubric_sha256": rubric_sha256,
                   "population": population, "items": key}


def label_path(folder: Path, reviewer: str) -> Path:
    return folder / ("adjudicated.jsonl" if reviewer == JOINT else f"labels-{reviewer.lower()}.jsonl")


def latest(rows: list[dict]) -> dict:
    return {row["item_id"]: row for row in rows}


class App:
    """State for review_gui.Handler's POST path: a token and save_review()."""

    def __init__(self, folder: Path, reviewer: str, config: dict):
        self.labels = config["review"]["labels"]
        if reviewer not in [*config["review"]["reviewers"], JOINT]:
            raise ValueError(f"reviewer must be one of {config['review']['reviewers']} or {JOINT}")
        self.rubric, digest = load_rubric(config)
        sheet = folder / ("disagreements.jsonl" if reviewer == JOINT else "sheet.jsonl")
        self.items = promptops.read_jsonl(sheet)
        if any(item["rubric_sha256"] != digest for item in self.items):
            raise ValueError("this sheet was exported under a different rubric")
        self.ids = {item["item_id"] for item in self.items}
        self.reviewer, self.digest = reviewer, digest
        self.path = label_path(folder, reviewer)
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()

    def saved(self) -> dict:
        return latest(promptops.read_jsonl(self.path)) if self.path.exists() else {}

    def state(self) -> dict:
        return {"reviewer": self.reviewer, "rubric": self.rubric, "labels": self.labels, "fields": FIELDS,
                "token": self.token, "saved": self.saved(),
                "items": [{"item_id": i["item_id"], "diff": review_gui.diff_parts(i["original"], i["rewritten"]),
                           "prior": i.get("prior")} for i in self.items]}

    def save_review(self, body: dict) -> dict:
        label, fields, note = body.get("label"), body.get("fields_affected", []), body.get("note", "")
        elapsed = body.get("elapsed_ms")
        if body.get("item_id") not in self.ids:
            raise ValueError("Unknown item.")
        if label not in self.labels:
            raise ValueError("Choose one of the rubric labels.")
        if not isinstance(fields, list) or any(f not in FIELDS for f in fields):
            raise ValueError("Unknown affected field.")
        if not isinstance(note, str) or len(note) > 4000:
            raise ValueError("Notes must be text under 4,000 characters.")
        if type(elapsed) is not int or elapsed < 0:
            raise ValueError("elapsed_ms must be a non-negative integer.")
        record = {"item_id": body["item_id"], "reviewer": self.reviewer, "label": label, "fields_affected": fields,
                  "note": note.strip(), "elapsed_ms": elapsed, "rubric_sha256": self.digest,
                  "reviewed_at": datetime.now(timezone.utc).isoformat()}
        with self.lock, self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")
        return record


class Handler(review_gui.Handler):
    def do_GET(self):
        if not self.valid_host():
            return self.send({"error": "Use the local address printed by the server."}, 403)
        path = urlparse(self.path).path
        if path == "/api/state":
            return self.send(self.server.app.state())
        assets = {"/": ("sheet.html", "text/html"), "/sheet.js": ("sheet.js", "text/javascript"),
                  "/sheet.css": ("sheet.css", "text/css")}
        if path in assets:
            name, mime = assets[path]
            return self.send((review_gui.ASSETS / name).read_bytes(), content_type=f"{mime}; charset=utf-8")
        return self.send({"error": "Not found"}, 404)


def cohen_kappa(first: list, second: list) -> float | None:
    """None when both reviewers used one identical label throughout (chance agreement is 1)."""
    n = len(first)
    observed = sum(a == b for a, b in zip(first, second)) / n
    a, b = Counter(first), Counter(second)
    expected = sum(a[label] * b[label] for label in a) / n**2
    return None if expected == 1 else (observed - expected) / (1 - expected)


def independent_labels(folder: Path, config: dict) -> tuple[list[dict], dict]:
    sheet = promptops.read_jsonl(folder / "sheet.jsonl")
    labels = {}
    for reviewer in config["review"]["reviewers"]:
        path = label_path(folder, reviewer)
        rows = latest(promptops.read_jsonl(path)) if path.exists() else {}
        if missing := sum(item["item_id"] not in rows for item in sheet):
            raise ValueError(f"{reviewer} has {missing} of {len(sheet)} items left to label")
        if any(rows[i["item_id"]]["rubric_sha256"] != i["rubric_sha256"] for i in sheet):
            raise ValueError(f"{reviewer}'s labels use a different rubric")
        labels[reviewer] = rows
    return sheet, labels


def agree(folder: Path, config: dict) -> tuple[dict, list[dict]]:
    sheet, labels = independent_labels(folder, config)
    first, second = config["review"]["reviewers"]
    a = [labels[first][i["item_id"]]["label"] for i in sheet]
    b = [labels[second][i["item_id"]]["label"] for i in sheet]
    counted = lambda values: [v in ("critical", "material", "uncertain") for v in values]
    result = {"items": len(sheet), "stage": "independent, before adjudication"}
    for name, x, y in (("five_labels", a, b), ("counts_toward_limit", counted(a), counted(b))):
        result[name] = {"raw_agreement": sum(p == q for p, q in zip(x, y)) / len(x), "kappa": cohen_kappa(x, y)}
    result["label_counts"] = {first: dict(Counter(a)), second: dict(Counter(b))}
    disagreements = [
        {**item, "prior": {r: {k: labels[r][item["item_id"]][k] for k in ("label", "fields_affected", "note")}
                           for r in (first, second)}}
        for item, x, y in zip(sheet, a, b) if x != y
    ]
    result["disagreements"] = len(disagreements)
    return result, disagreements


def merge(folder: Path, config: dict) -> tuple[list[dict], dict]:
    sheet, labels = independent_labels(folder, config)
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    path = label_path(folder, JOINT)
    joint = latest(promptops.read_jsonl(path)) if path.exists() else {}
    final, open_items = [], 0
    for item in sheet:
        item_id = item["item_id"]
        given = {r: rows[item_id]["label"] for r, rows in labels.items()}
        if len(set(given.values())) == 1:
            label, source = next(iter(given.values())), "agreed"
        elif item_id in joint:
            label, source = joint[item_id]["label"], "adjudicated"
        else:
            open_items += 1
            continue
        final.append({"item_id": item_id, "label": label, "source": source, "independent": given,
                      "methods": key["items"][item_id]})
    if open_items:
        raise ValueError(f"{open_items} disagreements are not adjudicated yet")
    objective = config["objective"]
    methods = {}
    for method, population in key["population"].items():
        counts = Counter(row["label"] for row in final for use in row["methods"] if use["method"] == method)
        reviewed = sum(counts.values())
        # A critical change is also a material change, so it counts in the rate as well as failing outright.
        material = counts["critical"] + counts["material"] + counts["uncertain"]
        upper = report.cp_upper(material, reviewed, objective["one_sided_alpha"])
        passes = counts["critical"] <= objective["max_critical_changes"] and upper <= objective["material_change_ceiling"]
        methods[method] = {
            **population, "reviewed": reviewed, "counts": dict(counts), "material_for_gate": material,
            "critical": counts["critical"], "material_upper": upper, "passes_semantic_gate": passes,
            "n_required": report.n_required(material, objective["material_change_ceiling"], objective["one_sided_alpha"]),
        }
    time = {}
    for reviewer in [*labels, JOINT]:
        file = label_path(folder, reviewer)
        if file.exists():
            rows = promptops.read_jsonl(file)
            time[reviewer] = {"total_minutes": sum(r["elapsed_ms"] for r in rows) / 60000,
                              "median_seconds_per_save": median(r["elapsed_ms"] for r in rows) / 1000 if rows else None}
    return final, {"methods": methods, "review_time": time, "adjudication_independent": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", type=Path, default=Path("data/study_config.json"))
    commands = parser.add_subparsers(dest="command", required=True)
    e = commands.add_parser("export")
    e.add_argument("--originals", type=Path, required=True, help="JSONL containing variant_id=original rows")
    e.add_argument("--variants", type=Path, required=True)
    e.add_argument("--methods", nargs="+", required=True)
    e.add_argument("--dataset", choices=("mbpp_plus", "humaneval_plus"), required=True)
    e.add_argument("--n-per-method", type=int, help="stratified sample size; omit to review every changed prompt")
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--dir", type=Path, required=True)
    s = commands.add_parser("serve")
    s.add_argument("--dir", type=Path, required=True)
    s.add_argument("--reviewer", required=True)
    s.add_argument("--port", type=int, default=8766)
    for name in ("agree", "merge"):
        commands.add_parser(name).add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        if args.command != "serve":
            outputs = {"export": ("sheet.jsonl", "key.json"),
                       "agree": ("agreement.json", "disagreements.jsonl"),
                       "merge": ("final.jsonl", "summary.json")}[args.command]
            for name in outputs:
                path = args.dir / name
                if path.exists():
                    raise FileExistsError(f"refusing to overwrite {path}")
        if args.command == "export":
            _, digest = load_rubric(config)
            originals = {r["task_id"]: r["prompt"] for r in promptops.read_jsonl(args.originals) if r["variant_id"] == "original"}
            sheet, key = export(originals, promptops.read_jsonl(args.variants), args.methods, args.dataset,
                                digest, args.n_per_method, args.seed)
            promptops.write_jsonl(args.dir / "sheet.jsonl", sheet)
            promptops.write_json(args.dir / "key.json", key)
            print(f"Wrote {len(sheet)} items to {args.dir}: {key['population']}")
        elif args.command == "serve":
            server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
            server.app = App(args.dir, args.reviewer, config)
            print(f"Review as {args.reviewer}: http://127.0.0.1:{server.server_port}\nSaving to {server.app.path}\nPress Ctrl+C to stop.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
        elif args.command == "agree":
            result, disagreements = agree(args.dir, config)
            promptops.write_json(args.dir / "agreement.json", result)
            promptops.write_jsonl(args.dir / "disagreements.jsonl", disagreements)
            print(json.dumps(result, indent=2))
        else:
            final, summary = merge(args.dir, config)
            promptops.write_jsonl(args.dir / "final.jsonl", final)
            promptops.write_json(args.dir / "summary.json", summary)
            print(json.dumps(summary, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
