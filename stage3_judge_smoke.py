#!/usr/bin/env python3
"""Small execution check, not human-calibrated judge accuracy."""
import json
from pathlib import Path
import judge
import promptops


def run():
    out=Path('data/stage3_qwen_judge_smoke_v2.jsonl')
    if out.exists():raise FileExistsError(out)
    config=json.loads(Path('data/week1_alignment_config.json').read_text())
    info=promptops.ollama_model_info(judge.MODEL)
    if info['digest'] != config['model']['digest']:
        raise ValueError('pinned model digest mismatch')
    labels=promptops.read_jsonl(Path('data/judge_smoke_labels.jsonl'))
    cases=[{**row,'case':f'prior_human_uncertain_{i+1}','force_llm':False} for i,row in enumerate(labels)]
    original=labels[0]['original']
    cases += [
        {'case':'identity_shortcut','original':original,'rewritten':original,'dataset':'mbpp_plus','force_llm':False},
        {'case':'forced_identity_model_call','original':original,'rewritten':original,'dataset':'mbpp_plus','force_llm':True},
        {'case':'structural_rejection','original':original,'rewritten':original.replace('== 6','== 7'),'dataset':'mbpp_plus','force_llm':False},
        {'case':'underspecified_added_empty_convention','original':original,'rewritten':original.replace('Find the sum','For empty inputs return None. Find the sum'),'dataset':'mbpp_plus','force_llm':False},
    ]
    with out.open('x') as f:
        for case in cases:
            with judge.capture_calls() as calls:
                decision=judge.judge_pair(case['original'],case['rewritten'],case['dataset'],model=judge.MODEL,force_llm=case['force_llm'])
            row={**case,'judge':decision,'calls':calls,'model_digest':info['digest'],'purpose':'execution smoke test; no definite human gold labels; accuracy unmeasured'}
            f.write(json.dumps(row)+'\n');f.flush()
            print(case['case'],decision['method'],decision['verdict'],decision['error'],flush=True)


if __name__=='__main__':run()
