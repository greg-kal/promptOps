#!/usr/bin/env python3
"""Local human-annotation UI. Python standard library only."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).with_name("gui")
REVIEW_FILES = {'Greg': 'reviews-greg.jsonl', 'Max': 'reviews-max.jsonl'}


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def pair_key(row):
    return hashlib.sha256(json.dumps([row['dataset'], row['original'], row.get('rewritten')], ensure_ascii=False).encode()).hexdigest()


def diff_parts(original, rewritten):
    a = re.findall(r'\s+|\w+|[^\w\s]', original)
    b = re.findall(r'\s+|\w+|[^\w\s]', rewritten)
    left, right = [], []
    for tag, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if i != j:
            left.append({'text': ''.join(a[i:j]), 'kind': 'equal' if tag == 'equal' else 'removed'})
        if k != l:
            right.append({'text': ''.join(b[k:l]), 'kind': 'equal' if tag == 'equal' else 'added'})
    return {'original': left, 'rewritten': right}


class App:
    def __init__(self, state_dir):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.token = secrets.token_urlsafe(32)
        self.rows = read_rows(ROOT / 'data/week1_qwen_screened_v3.jsonl')
        self.lookup = {(row['task_id'], row['operator']): row for row in self.rows}
        self.comparisons = {(row['task_id'], row['operator']): row for row in read_rows(ROOT / 'data/stage3_qwen_comparisons_v1.jsonl')}
        self.generations = {row['measurement_id']: row for row in read_rows(ROOT / 'data/stage3_qwen_generations_v1.jsonl')}

    def review_path(self, reviewer):
        try:
            return self.state_dir / REVIEW_FILES[reviewer]
        except KeyError as exc:
            raise ValueError('Choose Greg or Max as the reviewer.') from exc

    def reviews(self, reviewer):
        latest = {}
        with self.lock:
            for row in read_rows(self.review_path(reviewer)):
                latest[row['pair_id']] = row
        return latest

    def save_review(self, body):
        reviewer = body.get('reviewer')
        path = self.review_path(reviewer)
        row = self.lookup.get((body.get('task_id'), body.get('operator')))
        if not row or row.get('changed') is not True or not row.get('usable_for_generation'):
            raise ValueError('Choose a changed, screened prompt pair to review.')
        notes = body.get('notes', '')
        label = body.get('label')
        if not isinstance(notes, str) or len(notes) > 4000:
            raise ValueError('Notes must be text under 4,000 characters.')
        if label not in ('equivalent', 'changed', 'uncertain'):
            raise ValueError('Choose Same meaning, Changed meaning, or Uncertain.')
        record = {
            'task_id': row['task_id'], 'operator': row['operator'], 'pair_id': pair_key(row),
            'original': row['original'], 'rewritten': row['rewritten'], 'dataset': row['dataset'],
            'label': label, 'label_source': 'human', 'reviewer': reviewer,
            'notes': notes.strip(), 'reviewed_at': datetime.now(timezone.utc).isoformat(),
        }
        with self.lock:
            with path.open('a', encoding='utf-8') as file:
                file.write(json.dumps(record, ensure_ascii=False) + '\n')
        return record

    def data(self):
        saved = {reviewer: self.reviews(reviewer) for reviewer in REVIEW_FILES}
        rows = []
        for source in self.rows:
            if source.get('changed') is not True or not source.get('usable_for_generation'):
                continue
            key = (source['task_id'], source['operator'])
            comparison = self.comparisons[key]
            identifier = pair_key(source)
            rows.append({
                'task_id': source['task_id'], 'operator': source['operator'],
                'dataset': source['dataset'], 'original': source['original'],
                'rewritten': source['rewritten'], 'signature_ok': source['signature_ok'],
                'pair_id': identifier, 'diff': diff_parts(source['original'], source['rewritten']),
                'comparison': comparison,
                'original_code': self.generations[comparison['original_measurement_id']]['generated_code'],
                'rewritten_code': self.generations[comparison['rewritten_measurement_id']]['generated_code'],
                'reviews': {reviewer: reviews.get(identifier) for reviewer, reviews in saved.items()},
            })
        return {'rows': rows, 'reviewers': list(REVIEW_FILES)}


class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, content_type='application/json', filename=None):
        payload = json.dumps(data).encode() if content_type == 'application/json' else data
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

    def do_GET(self):
        if not self.valid_host():
            return self.send({'error': 'Use the local address printed by the server.'}, 403)
        path = urlparse(self.path)
        query = parse_qs(path.query)
        app = self.server.app
        try:
            if path.path == '/api/bootstrap':
                return self.send({**app.data(), 'token': app.token})
            if path.path == '/api/reviews/export':
                reviewer = query.get('reviewer', [''])[0]
                review_path = app.review_path(reviewer)
                payload = review_path.read_bytes() if review_path.exists() else b''
                return self.send(payload, content_type='application/x-ndjson', filename=f'promptops-reviews-{reviewer.lower()}.jsonl')
            assets = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'), '/style.css': ('style.css', 'text/css; charset=utf-8')}
            if path.path in assets:
                name, mime = assets[path.path]
                return self.send((ASSETS / name).read_bytes(), content_type=mime)
            return self.send({'error': 'Not found'}, 404)
        except ValueError as exc:
            return self.send({'error': str(exc)}, 400)

    def do_POST(self):
        if not self.valid_host() or self.headers.get('X-Review-Token') != self.server.app.token:
            return self.send({'error': 'Reload this local interface before saving.'}, 403)
        origin = self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}', f'http://localhost:{self.server.server_port}'):
            return self.send({'error': 'Local origin required'}, 403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 20000:
                raise ValueError('Request is empty or too large.')
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError('Expected a request object.')
            if self.path == '/api/review':
                return self.send(self.server.app.save_review(body))
            return self.send({'error': 'Not found'}, 404)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self.send({'error': str(exc)}, 400)

    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--state-dir', type=Path, default=ROOT / 'runs/gui')
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.app = App(args.state_dir.resolve())
    print(f'Prompt review: http://127.0.0.1:{server.server_port}\nGreg and Max reviews: {server.app.state_dir}\nPress Ctrl+C to stop.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
