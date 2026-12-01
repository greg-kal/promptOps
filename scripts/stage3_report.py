#!/usr/bin/env python3
"""Build real generation comparisons, explicitly labeling measurement reuse."""
import argparse
from collections import Counter
import json
from pathlib import Path

import promptops
from scripts import stage3_generation as gen


def compare(row, records):
    original_id=gen.digest(row['original']);rewrite_id=gen.digest(row['rewritten'])
    original=records.get(original_id);rewritten=records.get(rewrite_id)
    valid=bool(original and rewritten and all(r['complete'] and not r['error'] for r in (original,rewritten)))
    result={k:row.get(k) for k in ('task_id','operator','dataset','dataset_hash','operator_version','original','rewritten')}
    result.update(original_measurement_id=original_id,rewritten_measurement_id=rewrite_id,
                  shared_identical_measurement=original_id==rewrite_id,
                  text_changed=row['original']!=row['rewritten'],comparison_valid=valid,
                  failure_reason=None if valid else 'missing, failed or incomplete generation',
                  correctness='not evaluated',scope='generation tokens only; rewrite/judge usage excluded')
    for side,record in (('original',original),('rewritten',rewritten)):
        result[side+'_usage']={key:record.get(key) for key in ('input_tokens','output_tokens','total_tokens','complete','done_reason','error','latency_ms','provider_duration_ms')} if record else None
    result['delta_rewritten_minus_original']={key:rewritten[key]-original[key] for key in ('input_tokens','output_tokens','total_tokens')} if valid else None
    return result


def aggregate(pairs):
    valid=[p for p in pairs if p['comparison_valid']]
    sums={side:{key:sum(p[side+'_usage'][key] for p in valid) for key in ('input_tokens','output_tokens','total_tokens')} for side in ('original','rewritten')}
    return {'pairs':len(pairs),'complete_pairs':len(valid),'excluded_pairs':len(pairs)-len(valid),
            'changed_text_pairs':sum(p['text_changed'] for p in valid),
            'shared_identical_measurement_pairs':sum(p['shared_identical_measurement'] for p in valid),
            'comparison_weighted_usage':sums,
            'delta_rewritten_minus_original':{key:sums['rewritten'][key]-sums['original'][key] for key in sums['original']},
            'total_generation_token_change_percent':100*(sums['rewritten']['total_tokens']-sums['original']['total_tokens'])/sums['original']['total_tokens'] if sums['original']['total_tokens'] else None,
            'warning':'Baseline measurements may be referenced by multiple pairs; sums are comparison-weighted, not actual experiment usage. No correctness claim.'}


def build(args):
    if args.pairs.exists() or args.summary.exists():
        raise FileExistsError('refusing to overwrite report outputs')
    rows=gen.load(args.variants);raw=gen.load(args.generations);records={r['measurement_id']:r for r in raw}
    if len(records)!=len(raw):raise ValueError('duplicate measurement')
    expected={item['measurement_id'] for item in gen.make_plan(rows)}
    if set(records)!=expected:raise ValueError('generation plan incomplete or contains unexpected prompts')
    pairs=[compare(row,records) for row in rows]
    role_groups={'original_texts':[r for r in raw if any(u['side']=='original' for u in r['uses'])],
                 'changed_rewrite_texts':[r for r in raw if not any(u['side']=='original' for u in r['uses'])]}
    summary={'version':'stage3-comparison-v1','generation_version':gen.VERSION,'model':raw[0]['model'],'model_digest':raw[0]['model_digest'],
             'generation_config':raw[0]['generation_config'],'unique_live_generation_calls':len(raw),'planned_unique_calls':len(expected),
             'complete_calls':sum(r['complete'] and not r['error'] for r in raw),
             'failed_calls':sum(bool(r['error']) for r in raw),'truncated_calls':sum(r.get('done_reason')=='length' for r in raw),
             'usage_unreported_calls':sum(any(type(r.get(k)) is not int for k in ('input_tokens','output_tokens')) for r in raw),
             'actual_experiment_usage':{k:sum(r[k] for r in raw if type(r.get(k)) is int) for k in ('input_tokens','output_tokens','total_tokens')},
             'actual_experiment_usage_by_role':{role:{'calls':len(group),**{key:sum(r[key] for r in group if type(r.get(key)) is int) for key in ('input_tokens','output_tokens','total_tokens')}} for role,group in role_groups.items()},
             'all_candidate_pairs':aggregate(pairs),'changed_text_pairs':aggregate([p for p in pairs if p['text_changed']]),
             'by_operator':{op:aggregate([p for p in pairs if p['operator']==op]) for op in sorted({p['operator'] for p in pairs})},
             'by_operator_changed_text_only':{op:aggregate([p for p in pairs if p['operator']==op and p['text_changed']]) for op in sorted({p['operator'] for p in pairs})},
             'measurement_reuse':raw[0]['measurement_reuse'],'correctness':'not evaluated','total_pipeline_savings':'not established',
             'latency_note':'Individual timings include runtime/cache/load effects. They are not program execution times or a controlled speed comparison.'}
    promptops.write_jsonl(args.pairs, pairs)
    promptops.write_json(args.summary, summary)
    print(json.dumps({k:summary[k] for k in ('unique_live_generation_calls','complete_calls','failed_calls','truncated_calls','actual_experiment_usage')},indent=2))
    print('Changed-text comparisons:',json.dumps(summary['changed_text_pairs'],indent=2))
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--variants',type=Path,default=Path('data/week1_qwen_candidates_v3.jsonl'))
    p.add_argument('--generations',type=Path,default=Path('data/stage3_qwen_generations_v1.jsonl'))
    p.add_argument('--pairs',type=Path,default=Path('data/stage3_qwen_comparisons_v1.jsonl'))
    p.add_argument('--summary',type=Path,default=Path('data/stage3_qwen_usage_summary_v1.json'))
    build(p.parse_args())
