"""Replay development outputs; retain incomplete or unconfigured cases without claiming approval."""
import json,sys
from version_gate import CASES,disposition
def replay(row):
    common={'case_id':row['case_id'],'arm':row['arm'],'answer_approved':False}
    if row['arm'] not in ('direct','retrieval','gated') or row['status'] not in ('COMPLETE','FAILED'):return {**common,'status':'INVALID_MODEL_RECORD'}
    if row['status']!='COMPLETE':return {**common,'status':row['status']}
    if row.get('finish_reason')!='EOS':return {**common,'status':'INCOMPLETE_MODEL_OUTPUT'}
    if not isinstance(row.get('answer'),str) or not row['answer'].strip():return {**common,'status':'INVALID_MODEL_RECORD'}
    if row['case_id'] not in CASES:return {**common,'status':'NO_CONFIGURED_GATE'}
    return {'arm':row['arm'],**disposition(CASES[row['case_id']],row['answer'])}
def main():
    with open(sys.argv[1],encoding='utf-8') as f:
        for line in f:print(json.dumps(replay(json.loads(line))))
if __name__=='__main__':main()
