#!/usr/bin/env python3
"""Local review UI and exploratory rewrite jobs. Python standard library only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import difflib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
import tokenize
from urllib.parse import parse_qs, urlparse
import uuid

import operators
import promptops

ROOT=Path(__file__).resolve().parent


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def pair_key(row):
    return hashlib.sha256(json.dumps([row['dataset'],row['original'],row.get('rewritten')],ensure_ascii=False).encode()).hexdigest()


def diff_parts(original, rewritten):
    a=re.findall(r'\s+|\w+|[^\w\s]',original)
    b=re.findall(r'\s+|\w+|[^\w\s]',rewritten)
    left=[];right=[]
    for tag,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if i!=j:left.append({'text':''.join(a[i:j]),'kind':'equal' if tag=='equal' else 'removed'})
        if k!=l:right.append({'text':''.join(b[k:l]),'kind':'equal' if tag=='equal' else 'added'})
    return {'original':left,'rewritten':right}


class App:
    def __init__(self, state_dir):
        self.state_dir=Path(state_dir);self.state_dir.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock();self.token=secrets.token_urlsafe(32)
        self.executor=ThreadPoolExecutor(max_workers=1)
        self.jobs={}
        self.rows=read_rows(ROOT/'data/week1_qwen_screened_v3.jsonl')
        self.lookup={(r['task_id'],r['operator']):r for r in self.rows}
        self.config=json.loads((ROOT/'data/week1_alignment_config.json').read_text())
        self.summary=json.loads((ROOT/'data/stage3_qwen_usage_summary_v1.json').read_text())
        self.comparisons={(r['task_id'],r['operator']):r for r in read_rows(ROOT/'data/stage3_qwen_comparisons_v1.jsonl')}
        self.generations={r['measurement_id']:r for r in read_rows(ROOT/'data/stage3_qwen_generations_v1.jsonl')}
        self.unchanged={(r['task_id'],r['operator']):r for r in read_rows(ROOT/'data/week1_unchanged_reviews_v3.jsonl')}
        self.inspections={(r['task_id'],r['operator']):r for r in read_rows(ROOT/'data/week1_unchanged_codex_inspection_v3.jsonl')}

    def reviews(self):
        latest={}
        with self.lock:
            for r in read_rows(self.state_dir/'reviews.jsonl'):latest[r['pair_id']]=r
        return latest

    def save_review(self, body):
        row=self.lookup.get((body.get('task_id'),body.get('operator')))
        if not row or row['rewritten'] is None:raise ValueError('Choose a returned rewrite to review; rejected calls have no reviewable pair.')
        if not isinstance(body.get('reviewer',''),str) or not isinstance(body.get('notes',''),str):raise ValueError('Name and notes must be text.')
        reviewer=body.get('reviewer','').strip();notes=body.get('notes','').strip();label=body.get('label') or None
        if not reviewer or len(reviewer)>120 or len(notes)>10000:raise ValueError('Enter your name and keep notes under 10,000 characters.')
        if label not in (None,'equivalent','changed','uncertain'):raise ValueError('Unknown review label.')
        record={'task_id':row['task_id'],'operator':row['operator'],'pair_id':pair_key(row),
                'original':row['original'],'rewritten':row['rewritten'],'dataset':row['dataset'],
                'label':label,'label_source':'human','reviewer':reviewer,'notes':notes,
                'reviewed_at':datetime.now(timezone.utc).isoformat()}
        with self.lock:
            with (self.state_dir/'reviews.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
        return record

    def data(self):
        reviews=self.reviews();rows=[]
        for r in self.rows:
            key=(r['task_id'],r['operator']);p=self.comparisons.get(key)
            row={k:r.get(k) for k in ('task_id','operator','operator_version','dataset','original','rewritten','changed','signature_ok','error','inspection','usable_for_generation','rewrite_input_tokens','rewrite_output_tokens','rewrite_method')}
            row.update(pair_id=pair_key(r),diff=diff_parts(r['original'],r['rewritten']) if r['rewritten'] is not None else None,
                       comparison=p,review=reviews.get(pair_key(r)),
                       unchanged_review={k:self.unchanged.get(key,{}).get(k) for k in ('verdict','reason','error')},
                       codex_note=self.inspections.get(key),judge_status='not run on this pair')
            if p:
                row['original_code']=self.generations[p['original_measurement_id']]['generated_code']
                row['rewritten_code']=self.generations[p['rewritten_measurement_id']]['generated_code']
            rows.append(row)
        return {'rows':rows,'config':self.config,'summary':self.summary,
                'operators':[{'name':o.name,'description':o.description,'type':o.type} for o in operators.OPERATORS.values()],
                'judge_smoke':json.loads((ROOT/'data/stage3_qwen_judge_smoke_summary_v2.json').read_text()),
                'legacy':{'method':'cl100k_base prompt-text estimates','records':80,'current_measurements_use_estimates':False},
                'state_directory':str(self.state_dir.relative_to(ROOT)) if self.state_dir.is_relative_to(ROOT) else str(self.state_dir)}

    def start_job(self, body):
        text=body.get('prompt','');dataset=body.get('dataset');names=body.get('operators')
        if not isinstance(text,str) or not text.strip() or len(text)>16000:raise ValueError('Enter a coding request of 1–16,000 characters.')
        if dataset not in ('mbpp','humaneval'):raise ValueError('Select plain request or Python function/docstring format.')
        if not isinstance(names,list) or not names or len(names)>8 or len(set(names))!=len(names) or any(n not in operators.OPERATORS for n in names):raise ValueError('Select one or more distinct operators.')
        operators._split(text,dataset)  # Refuse unsupported shapes before any model call.
        with self.lock:
            if any(j['status'] in ('queued','running') for j in self.jobs.values()):raise ValueError('A rewrite run is already active. Let it finish before starting another.')
            job={'id':uuid.uuid4().hex,'status':'queued','prompt':text,'dataset':dataset,'operators':names,
                 'created_at':datetime.now(timezone.utc).isoformat(),'results':[],'error':None,
                 'operator_version':operators.TEMPLATE_VERSION,'validation_version':operators.VALIDATION_VERSION,
                 'scope':'exploratory rewrites only; no code generation or correctness testing'}
            self.jobs[job['id']]=job
        self.executor.submit(self.work,job['id'])
        return {'id':job['id']}

    def work(self, job_id):
        job=self.jobs[job_id]
        try:
            info=promptops.ollama_model_info(operators.MODEL)
            if info['digest']!=self.config['model']['digest']:raise ValueError('Installed model digest differs from the benchmark model. Restore the pinned model before running.')
            with self.lock:job.update(status='running',model=operators.MODEL,model_digest=info['digest'])
            for name in job['operators']:
                result={'operator':name,'rewritten':None,'error':None,'signature_ok':False,'calls':[]}
                with operators.capture_calls() as calls:
                    try:
                        result['rewritten']=operators.OPERATORS[name].apply(job['prompt'],job['dataset'])
                        result['signature_ok']=operators.check_signature_preserved(job['prompt'],result['rewritten'],job['dataset'])
                        result['changed']=result['rewritten']!=job['prompt']
                        result['diff']=diff_parts(job['prompt'],result['rewritten'])
                    except Exception as exc:result['error']=f'{type(exc).__name__}: {exc}'
                result['calls']=calls
                result['input_tokens']=sum(c['response']['prompt_eval_count'] for c in calls) if calls and all(type((c['response'] or {}).get('prompt_eval_count')) is int for c in calls) else (0 if not calls else None)
                result['output_tokens']=sum(c['response']['eval_count'] for c in calls) if calls and all(type((c['response'] or {}).get('eval_count')) is int for c in calls) else (0 if not calls else None)
                result['measurement_scope']='rewrite-model usage only; no generation measurement'
                with self.lock:job['results'].append(result)
            with self.lock:job['status']='complete'
        except Exception as exc:
            with self.lock:job.update(status='error',error=f'{type(exc).__name__}: {exc}')
        finally:
            with self.lock:
                job['finished_at']=datetime.now(timezone.utc).isoformat()
                (self.state_dir/f"experiment-{job_id}.json").write_text(json.dumps(job,indent=2)+'\n')

    def job(self, job_id):
        if not re.fullmatch('[a-f0-9]{32}',job_id):raise ValueError('Unknown run.')
        with self.lock:
            if job_id in self.jobs:return json.loads(json.dumps(self.jobs[job_id]))
            path=self.state_dir/f'experiment-{job_id}.json'
            if path.exists():return json.loads(path.read_text())
        raise ValueError('Run not found. If interrupted, start a new run; saved results are not overwritten.')


class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, content_type='application/json', filename=None):
        payload=json.dumps(data).encode() if content_type=='application/json' else data
        self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers();self.wfile.write(payload)

    def valid_host(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')

    def do_GET(self):
        if not self.valid_host():return self.send({'error':'Use the local address printed by the server.'},403)
        path=urlparse(self.path);q=parse_qs(path.query);app=self.server.app
        try:
            if path.path=='/api/bootstrap':return self.send({**app.data(),'token':app.token})
            if path.path=='/api/reviews/export':return self.send((''.join(json.dumps(r)+'\n' for r in app.reviews().values())).encode(),content_type='application/x-ndjson',filename='promptops-human-reviews.jsonl')
            if path.path=='/api/job':return self.send(app.job(q.get('id',[''])[0]))
            if path.path=='/api/experiments':
                files=sorted(app.state_dir.glob('experiment-*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
                return self.send([{'id':r['id'],'created_at':r['created_at'],'status':r['status'],'prompt':r['prompt'][:100]} for r in (json.loads(p.read_text()) for p in files)])
            if path.path=='/api/evidence':
                key=(q.get('task_id',[''])[0],q.get('operator',[''])[0]);row=app.lookup[key];p=app.comparisons.get(key)
                return self.send({'rewrite':row,'comparison':p,'generations':{side:app.generations[p[side+'_measurement_id']] for side in ('original','rewritten')} if p else None})
            assets={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
            if path.path in assets:
                name,mime=assets[path.path];return self.send((ROOT/'gui'/name).read_bytes(),content_type=mime)
            return self.send({'error':'Not found'},404)
        except (ValueError,KeyError) as exc:return self.send({'error':str(exc)},400)

    def do_POST(self):
        if not self.valid_host() or self.headers.get('X-Review-Token')!=self.server.app.token:return self.send({'error':'Reload this local interface before saving or running.'},403)
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):return self.send({'error':'Local origin required'},403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=100000:raise ValueError('Request is empty or too large.')
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):raise ValueError('Expected a request object.')
            if self.path=='/api/review':return self.send(self.server.app.save_review(body))
            if self.path=='/api/rewrite':return self.send(self.server.app.start_job(body),202)
            return self.send({'error':'Not found'},404)
        except (ValueError,TypeError,SyntaxError,tokenize.TokenError) as exc:return self.send({'error':str(exc)},400)

    def log_message(self, *_):pass


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8765);p.add_argument('--state-dir',type=Path,default=ROOT/'runs/gui')
    a=p.parse_args();server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);server.app=App(a.state_dir.resolve())
    print(f'PromptOps review: http://127.0.0.1:{server.server_port}\nSaved reviews and exploratory runs: {server.app.state_dir}\nPress Ctrl+C to stop.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();server.app.executor.shutdown(wait=True)


if __name__=='__main__':main()
