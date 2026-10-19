#!/usr/bin/env python3
"""Verify saved Week 1 evidence offline; no model calls or generated-code execution."""
import hashlib
import json
from pathlib import Path

import operators
import promptops
import stage3_generation as generation
import stage3_report

ROOT=Path(__file__).resolve().parent


def rows(name):
    return [json.loads(line) for line in (ROOT/'data'/name).read_text().splitlines() if line.strip()]


def require(condition, reason):
    if not condition:raise ValueError(reason)


def verify():
    config=json.loads((ROOT/'data/week1_alignment_config.json').read_text())
    manifest=json.loads((ROOT/'data/sample_manifest.json').read_text())
    original_rows=rows('variants.jsonl')
    originals={r['task_id']:r['original'] for r in original_rows}
    raw=rows('week1_qwen_variants_v3.jsonl');screened=rows('week1_qwen_screened_v3.jsonl');candidates=rows('week1_qwen_candidates_v3.jsonl')
    expected={(t,o) for t in manifest['task_ids'] for o in operators.OPERATORS}
    require(len(raw)==160 and {(r['task_id'],r['operator']) for r in raw}==expected,'Incomplete or duplicate task/operator outcomes')
    require(set(originals)==set(manifest['task_ids']),'Historical and pinned task sets differ')
    require(all(r['dataset_hash']==manifest['dataset_hash']==config['dataset']['hash'] and r['original']==originals[r['task_id']] for r in raw),'Dataset identity mismatch')
    require(all(r['model_digest']==config['model']['digest'] and r['operator_version']=='operators-v3' for r in raw),'Rewrite provenance mismatch')
    successful=[r for r in raw if not r['error']]
    require(len(successful)==157 and sum(r['changed'] is True for r in raw)==86 and sum(r['changed'] is False for r in raw)==71,'Outcome totals differ')
    require(all(r['signature_ok'] and operators.check_signature_preserved(r['original'],r['rewritten'],r['dataset']) for r in successful),'Protected content mismatch')
    require(all(r['original']==r['rewritten'] for r in raw if r['operator']=='identity'),'Identity changed')
    require(len(screened)==160 and {(r['task_id'],r['operator']) for r in screened}==expected,'Screened coverage mismatch')
    raw_lookup={(r['task_id'],r['operator']):r for r in raw}
    require(all(all(r.get(k)==raw_lookup[(r['task_id'],r['operator'])].get(k) for k in raw_lookup[(r['task_id'],r['operator'])]) for r in screened),'Screening changed raw evidence')
    require(candidates==[r for r in screened if r['usable_for_generation']] and len(candidates)==144,'Candidate export mismatch')
    calls=[c for r in raw for c in r['rewrite_calls']]
    require(all(c['request']['model']==config['model']['name'] and c['request']['options']=={'temperature':0,'seed':0,'num_predict':1024} for c in calls),'Rewrite request settings mismatch')
    require(len(calls)==79 and all(c['response']['done_reason']=='stop' for c in calls),'Rewrite-call coverage/completion mismatch')
    require(sum(c['response']['prompt_eval_count'] for c in calls)==26510 and sum(c['response']['eval_count'] for c in calls)==2688,'Rewrite counts mismatch')
    reviews=rows('week1_unchanged_reviews_v3.jsonl')
    expected_reviews={(r['task_id'],r['operator']) for r in raw if r['changed'] is False and r['operator']!='identity'}
    require(len(reviews)==51 and {(r['task_id'],r['operator']) for r in reviews}==expected_reviews,'Unchanged-review coverage mismatch')
    require(all(not r['error'] and r['human_label'] is None for r in reviews),'Review errors or invented human labels')
    require(sum(r['verdict']=='justified' for r in reviews)==45 and sum(r['verdict']=='uncertain' for r in reviews)==6,'Unchanged-review verdict totals mismatch')
    require(len(rows('week1_unchanged_codex_inspection_v3.jsonl'))==51,'Missing Codex inspection notes')
    gen=rows('stage3_qwen_generations_v1.jsonl');lookup={r['measurement_id']:r for r in gen}
    require(len(gen)==len(lookup)==93 and set(lookup)=={r['measurement_id'] for r in generation.make_plan(candidates)},'Generation plan mismatch')
    source_hash=hashlib.sha256((ROOT/'data/week1_qwen_candidates_v3.jsonl').read_bytes()).hexdigest()
    for r in gen:
        require(r['source_sha256']==source_hash and r['model_digest']==config['model']['digest'],'Generation provenance mismatch')
        require(r['request']['model']==config['model']['name'] and r['request']['system']==promptops.INSTRUCTIONS,'Model/system mismatch')
        require(r['request']['options']=={'temperature':0,'seed':0,'num_predict':1024},'Generation settings mismatch')
        require(r['complete'] and not r['error'] and r['raw_response']['done_reason']=='stop','Incomplete generation')
        require(r['input_tokens']==r['raw_response']['prompt_eval_count'] and r['output_tokens']==r['raw_response']['eval_count'],'Provider count mismatch')
        require(r['total_tokens']==r['input_tokens']+r['output_tokens'],'Token arithmetic mismatch')
        require(r['generated_code']==promptops.extract_code(r['raw_response']['response']),'Extracted code mismatch')
    pairs=rows('stage3_qwen_comparisons_v1.jsonl')
    require(pairs==[stage3_report.compare(r,lookup) for r in candidates],'Paired comparison mismatch')
    summary=json.loads((ROOT/'data/stage3_qwen_usage_summary_v1.json').read_text())
    require(summary['changed_text_pairs']==stage3_report.aggregate([r for r in pairs if r['text_changed']]),'Changed comparison summary mismatch')
    require(summary['all_candidate_pairs']==stage3_report.aggregate(pairs),'All-pair summary mismatch')
    require(all(summary['by_operator'][op]==stage3_report.aggregate([r for r in pairs if r['operator']==op]) for op in operators.OPERATORS),'Operator summary mismatch')
    require(summary['actual_experiment_usage']=={key:sum(r[key] for r in gen) for key in ('input_tokens','output_tokens','total_tokens')},'Actual usage summary mismatch')
    require(all(summary['by_operator_changed_text_only'][op]==stage3_report.aggregate([r for r in pairs if r['operator']==op and r['text_changed']]) for op in operators.OPERATORS),'Changed operator summary mismatch')
    require(sum(r['total_tokens'] for r in gen)==17465,'Actual generation usage mismatch')
    smoke=rows('stage3_qwen_judge_smoke_v2.jsonl')
    require(len(smoke)==7 and sum(len(r['calls']) for r in smoke)==5 and all(not r['judge']['error'] for r in smoke),'Judge smoke mismatch')
    require([r['label'] for r in rows('judge_smoke_labels.jsonl')]==['uncertain']*3,'Historical human labels changed')
    gui=json.loads((ROOT/'data/stage4_gui_smoke_run.json').read_text())
    require(gui['status']=='complete' and len(gui['results'])==2,'GUI smoke incomplete')
    require([(r['input_tokens'],r['output_tokens']) for r in gui['results']]==[(0,0),(289,8)],'GUI rewrite counts mismatch')
    integrity=ROOT/'data/week1_artifact_manifest.json'
    if integrity.exists():
        for item in json.loads(integrity.read_text())['files']:
            require(hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256'],'Artifact changed: '+item['path'])
    return {'verified':True,'tasks':20,'operator_outcomes':160,'screened_candidates':144,'excluded_or_rejected':16,
            'unchanged_applicability_reviews':51,'live_generations':93,'paired_records':len(pairs),
            'changed_text_pairs':73,'shared_unchanged_pairs':71,'generation_tokens':17465,'paired_generation_delta':63,
            'judge_accuracy':'unmeasured','generated_code_correctness':'not tested','model_calls_made_by_verifier':0}


if __name__=='__main__':print(json.dumps(verify(),indent=2))
