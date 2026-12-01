#!/usr/bin/env python3
"""Build static review artifacts from saved Stage 2 data; no model calls."""
import collections
import html
import json
from pathlib import Path

from scripts import operators
import promptops
from scripts.stage2_rewrites import read


def build(source, reviews, prefix):
    outputs=[Path(str(prefix)+suffix) for suffix in ('.json','.html','.diff')]
    if any(path.exists() for path in outputs):
        raise FileExistsError('refusing to overwrite report outputs')
    rows=read(source)
    manifest=json.loads(Path('data/sample_manifest.json').read_text())
    expected={(task,name) for task in manifest['task_ids'] for name in operators.OPERATORS}
    actual=[(r['task_id'],r['operator']) for r in rows]
    if len(actual)!=len(set(actual)) or set(actual)!=expected:
        raise ValueError('dataset is not exactly 20 tasks by eight operators')
    by_operator={}
    for name in operators.OPERATORS:
        group=[r for r in rows if r['operator']==name]
        by_operator[name]={'records':len(group),'changed':sum(r['changed'] is True for r in group),
             'unchanged':sum(r['changed'] is False for r in group),'errors':sum(bool(r['error']) for r in group),
             'structural_failures':sum(r['rewritten'] is not None and not r['signature_ok'] for r in group),
             'rejected_without_candidate':sum(r['rewritten'] is None for r in group),
             'live_calls':sum(len(r['rewrite_calls']) for r in group),
             'rewrite_input_tokens':sum(r['rewrite_input_tokens'] or 0 for r in group),
             'rewrite_output_tokens':sum(r['rewrite_output_tokens'] or 0 for r in group)}
    summary={'source':str(source),'records':len(rows),'unique_tasks':len(manifest['task_ids']),
             'model_digest':rows[0]['model_digest'],'template_version':rows[0]['operator_version'],
             'by_operator':by_operator,'unchanged_review_verdicts':dict(collections.Counter(r['verdict'] for r in read(reviews))),
             'screened_candidates':sum(r.get('usable_for_generation',False) for r in rows),
             'screened_exclusions':sum(not r.get('usable_for_generation',True) for r in rows),
             'generation_usage':'not measured; Stage 3','semantic_equivalence':'not established; inspect review flags'}
    promptops.write_json(outputs[0], summary)
    lookup={(r['task_id'],r['operator']):r for r in read(reviews)}
    inspections={(r['task_id'],r['operator']):r for r in read(Path('data/week1_unchanged_codex_inspection_v3.jsonl'))}
    parts=['<!doctype html><html><head><meta charset="utf-8"><title>Week 1 live Qwen rewrite comparisons</title><style>body{font:16px system-ui;max-width:1200px;margin:32px auto;padding:16px;color:#202020}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f4f4;padding:16px}details{border-top:1px solid #ccc;padding:12px 0}summary{cursor:pointer} .columns{display:grid;grid-template-columns:1fr 1fr;gap:16px}h1{font-size:24px}</style></head><body><h1>Week 1 live Qwen rewrite comparisons</h1><p>20 MBPP+ tasks × eight independent operators. Exact outputs, original text and unified diffs. Structural preservation does not prove semantic equivalence. Generation tokens have not been measured in this stage. This is a static review artifact; the interactive GUI is Stage 4.</p>']
    for task in manifest['task_ids']:
        group=[r for r in rows if r['task_id']==task]
        parts.append('<h2>'+html.escape(task)+'</h2>')
        for r in group:
            status='error' if r['error'] else 'changed' if r['changed'] else 'unchanged'
            parts.append('<details><summary>'+html.escape(r['operator']+' — '+status)+'</summary>')
            parts.append('<div class="columns"><section><h3>Original</h3><pre>'+html.escape(r['original'])+'</pre></section><section><h3>Variant</h3><pre>'+html.escape(r['rewritten'] or r['error'])+'</pre></section></div>')
            inspection=r.get('inspection')
            if inspection:
                parts.append('<p>Codex inspection (not human gold): '+html.escape(inspection['status']+': '+(inspection.get('reason') or 'No specific issue identified; semantic audit pending.'))+'</p>')
            parts.append('<h3>Exact diff</h3><pre>'+html.escape(r['diff'] or 'No text difference.')+'</pre>')
            review=lookup.get((task,r['operator']))
            if review: parts.append('<p>LLM unchanged-output review (not human gold): '+html.escape(review['verdict']+': '+review.get('reason',review.get('error') or ''))+'</p>')
            note=inspections.get((task,r['operator']))
            if note: parts.append('<p>Codex applicability inspection (not human gold): '+html.escape(note['reason'])+'</p>')
            parts.append('</details>')
    parts.append('</body></html>')
    outputs[1].parent.mkdir(parents=True, exist_ok=True)
    with outputs[1].open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(parts))
    with outputs[2].open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(f"# {r['task_id']} {r['operator']}\n"+(r['diff'] or ('ERROR: '+r['error'] if r['error'] else 'UNCHANGED\n')) for r in rows))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--reviews',type=Path,required=True)
    p.add_argument('--prefix',type=Path,required=True)
    a=p.parse_args();build(a.source,a.reviews,a.prefix)
