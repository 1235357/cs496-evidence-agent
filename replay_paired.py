"""Reparse exact saved development output without generating new samples."""
import json,hashlib,argparse
from pathlib import Path
from paired_eval import CONDITIONS,prompt,parse,gate
def replay(path):
    conditions={n:(v,e) for n,v,e in CONDITIONS}
    seen=set()
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        row=json.loads(line)
        condition=row['condition']
        if row['case_id']!='dev-stagenow-mx' or condition not in conditions or condition in seen:
            raise ValueError("unexpected/duplicate development condition")
        seen.add(condition)
        version,evidence=conditions[condition]
        if row['prompt_sha256']!=hashlib.sha256(prompt(version,evidence).encode()).hexdigest():
            raise ValueError("prompt digest differs")
        if row.get('status')!='COMPLETE' or row.get('finish_reason')!='EOS':
            yield dict(condition=condition,status='INCOMPLETE',answer_approved=False)
            continue
        draft=parse(row['model_draft'])
        yield dict(condition=condition,old_model_action=row['model_action'],new_model_action=draft['action'],
                   old_gate=row['gated_action'],new_gate=gate('5.21',version,draft),
                   draft_sha256=hashlib.sha256(row['model_draft'].encode()).hexdigest(),answer_approved=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('record',type=Path)
    for row in replay(p.parse_args().record): print(json.dumps(row))
