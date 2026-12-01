#!/usr/bin/env python3
"""Pinned, resumable full generations, with explicit exact-text measurement reuse."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import time
import urllib.request

from scripts import operators
import promptops

VERSION='stage3-generation-v1'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def make_plan(rows):
    prompts={}
    originals={}
    seen=set()
    for row in rows:
        if row.get('error') or not row.get('usable_for_generation'):
            raise ValueError('source must contain screened candidates only')
        if not operators.check_signature_preserved(row['original'],row['rewritten'],row['dataset']):
            raise ValueError('structural check failed')
        task=row['task_id']
        pair_key=(task,row['operator'])
        if pair_key in seen:raise ValueError('duplicate task/operator')
        seen.add(pair_key)
        if task in originals and originals[task]!=row['original']:
            raise ValueError('conflicting original for task')
        originals[task]=row['original']
        for side in ('original','rewritten'):
            text=row[side]; key=digest(text)
            prompts.setdefault(key,{'measurement_id':key,'prompt':text,'uses':[]})['uses'].append({'task_id':task,'operator':row['operator'],'side':side})
    # Pilot a genuine original/changed pair before completing the remaining plan.
    pair=next(row for row in rows if row['operator']=='compress_doc' and row['original']!=row['rewritten'])
    first=[digest(pair['original']),digest(pair['rewritten'])]
    rest=sorted(set(prompts)-set(first));random.Random(42).shuffle(rest)
    return [prompts[key] for key in first+rest]


def generate(item, model, budget):
    raw={}
    started=time.monotonic()
    record={**item,'input_tokens':None,'output_tokens':None,'total_tokens':None,'generated_code':None,'raw_response':None,'error':None,'complete':False}
    def capture(request,timeout):
        record['request']=json.loads(request.data)
        with urllib.request.urlopen(request,timeout=timeout) as stream: data=stream.read()
        raw.update(json.loads(data))
        record['raw_response']=raw
        return io.BytesIO(data)
    try:
        response=promptops.call_ollama(item['prompt'],model,budget,opener=capture)
        record.update(response)
        for key in ('input_tokens','output_tokens'):
            if type(record.get(key)) is not int or record[key]<0:
                raise ValueError(f'missing provider-reported {key}; no estimates allowed')
        if response['model']!=model:
            raise ValueError('provider model name differs from pinned request')
        record['total_tokens']=record['input_tokens']+record['output_tokens']
        record['complete']=raw.get('done') is True and response.get('done_reason')=='stop'
        record['truncated']=response.get('done_reason')=='length'
    except Exception as exc:
        record['error']=f'{type(exc).__name__}: {exc}'
        # Keep provider counts even if output validation failed; never invent missing usage.
        for field,raw_field in (('input_tokens','prompt_eval_count'),('output_tokens','eval_count')):
            if type(raw.get(raw_field)) is int:record[field]=raw[raw_field]
        if all(type(record[k]) is int for k in ('input_tokens','output_tokens')):
            record['total_tokens']=record['input_tokens']+record['output_tokens']
    record['latency_ms']=round((time.monotonic()-started)*1000)
    return record


def run(args):
    config=json.loads(Path('data/week1_alignment_config.json').read_text())
    rows=load(args.variants)
    if not rows:raise ValueError('empty variants')
    model=config['model']['name'];budget=config['generation']['max_output_tokens']
    if promptops.INSTRUCTIONS != config['generation']['system']:
        raise ValueError('system instruction differs from pinned configuration')
    info=promptops.ollama_model_info(model)
    if info['digest']!=config['model']['digest']:raise ValueError('pinned model digest mismatch')
    tasks,dataset_hash=promptops.load_dataset(config['dataset']['name'])
    if dataset_hash!=config['dataset']['hash']:raise ValueError('dataset hash mismatch')
    for row in rows:
        if row['dataset_hash']!=dataset_hash or row['original']!=tasks[row['task_id']]['prompt']:
            raise ValueError('variant source does not match pinned dataset')
    plan=make_plan(rows)
    metadata={'version':VERSION,'source_sha256':hashlib.sha256(args.variants.read_bytes()).hexdigest(),
              'model':model,'model_digest':info['digest'],'model_details':info.get('details'),
              'dataset_hash':dataset_hash,'generation_config':config['generation'],
              'order':'first original/compress_doc pair is pilot; remaining prompt hashes sorted then shuffled with seed 42',
              'measurement_reuse':'one live completion per exact prompt text; reused across matching task/operator pairs',
              'scope':'code generation only; rewrite/judge costs separate','correctness':'not evaluated'}
    existing=load(args.out);expected={r['measurement_id'] for r in plan};done=set()
    for record in existing:
        if any(record.get(key)!=value for key,value in metadata.items()) or record['measurement_id'] not in expected or record['measurement_id'] in done or digest(record['prompt'])!=record['measurement_id']:
            raise ValueError('incompatible/duplicate resume record')
        done.add(record['measurement_id'])
    args.out.parent.mkdir(parents=True,exist_ok=True)
    count=0
    with args.out.open('a') as stream:
        for item in plan:
            if item['measurement_id'] in done:continue
            if args.max_calls is not None and count>=args.max_calls:break
            record={**metadata,**generate(item,model,budget)}
            stream.write(json.dumps(record)+'\n');stream.flush()
            done.add(item['measurement_id']);count+=1
            print(f"{len(done)}/{len(plan)} full generations; {item['uses'][0]['task_id']}; tokens={record['input_tokens']}+{record['output_tokens']}; complete={record['complete']}; error={record['error']}",flush=True)
    return plan


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--variants',type=Path,default=Path('data/week1_qwen_candidates_v3.jsonl'))
    p.add_argument('--out',type=Path,default=Path('data/stage3_qwen_generations_v1.jsonl'))
    p.add_argument('--max-calls',type=int)
    a=p.parse_args()
    if a.max_calls is not None and a.max_calls<1:p.error('max-calls must be positive')
    run(a)
