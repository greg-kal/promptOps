#!/usr/bin/env python3
"""Apply explicit Codex inspection flags; these are not human gold labels."""
import argparse
import json
import operators
from pathlib import Path
from stage2_rewrites import read

# Findings from reading exact original/output/protected-example pairs.
ISSUES = {
 ('Mbpp/126','complexity_hint'): 'Divisor enumeration assumes an integer domain and nonzero minimum; the prose specifies numbers without these restrictions. Optional advice is not established for the stated domain.',
 ('Mbpp/299','io_spec'): 'Output is narrowed to an aggregate value, but the protected example returns a (name, total) tuple.',
 ('Mbpp/299','complexity_hint'): 'Suggestion aggregates within each tuple; the protected example aggregates scores across tuples by repeated name.',
 ('Mbpp/395','edge_cases'): 'Introduces empty-string return None, which is not specified by the source or its nonempty example.',
 ('Mbpp/421','io_spec'): 'Presents delimiter as an input although the protected example calls a one-argument function. Interface interpretation requires review.',
 ('Mbpp/421','edge_cases'): 'Introduces an empty-tuple return convention not specified in the original.',
 ('Mbpp/421','complexity_hint'): 'O(number of elements) ignores string lengths and output size and may imply repeated concatenation.',
 ('Mbpp/474','io_spec'): 'Invents a particular replacement interface from vague prose and omits the replacement character shown in the protected example.',
 ('Mbpp/614','complexity_hint'): 'O(number of tuples) ignores the varying number of values per tuple; the example includes tuples of different lengths.',
 ('Mbpp/630','edge_cases'): 'Four orthogonal neighbors conflict with the protected nine-coordinate example including diagonals and center.',
 ('Mbpp/630','complexity_hint'): '2n axis neighbors conflict with the protected Cartesian neighborhood; proposed O(n) is not appropriate for that output.',
 ('Mbpp/67','io_spec'): 'Treats input as a set of Bell numbers despite the protected example passing an integer. Original wording is ambiguous and should not be resolved this way.',
 ('Mbpp/741','edge_cases'): 'Chooses empty-string True behavior that is not specified by the original or example.',
}


def screen(source, out, usable):
    if out.exists() or usable.exists(): raise FileExistsError('refusing to overwrite screened outputs')
    rows=read(source)
    for row in rows:
        reason=ISSUES.get((row['task_id'],row['operator']))
        row['validation_version']=operators.VALIDATION_VERSION
        if row['rewritten'] is not None:
            try:
                operators.validate_additions(row['operator'], operators._split(row['original'],row['dataset']).text, operators._split(row['rewritten'],row['dataset']).text)
            except ValueError as exc:
                reason=reason or str(exc)
        row['inspection']={'source':'codex inspection, not human gold','version':'stage2-screen-v1',
                           'status':'excluded' if row['error'] or reason else 'candidate_pending_semantic_audit',
                           'reason':reason or row['error'], 'human_label':None}
        row['usable_for_generation']=not row['error'] and row['signature_ok'] and not reason
    out.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    candidates=[r for r in rows if r['usable_for_generation']]
    usable.write_text(''.join(json.dumps(r)+'\n' for r in candidates))
    print(f'{len(rows)} screened records; {len(candidates)} candidate variants; {len(rows)-len(candidates)} excluded. Not a semantic-equivalence certification.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--usable',type=Path,required=True)
    a=p.parse_args();screen(a.source,a.out,a.usable)
