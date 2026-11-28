"""Assess a finite set of recorded model attempts against an evidence contract.

This replay does not run a model. An accepted draft still requires human review.
"""
import hashlib,json
from response_contract import SourceRole,assess_response
from run_agent import canonical

def evaluate_attempts(payload):
    if not isinstance(payload,dict) or set(payload)!={'question','sources','attempts'}: raise ValueError('invalid workflow fields')
    if not isinstance(payload['question'],str) or not payload['question'].strip(): raise ValueError('question required')
    rows=payload['sources']; attempts=payload['attempts']
    if not isinstance(rows,list) or len(rows)>32 or not isinstance(attempts,list) or not 1<=len(attempts)<=2: raise ValueError('bounded sources and one or two attempts required')
    try: roles=[SourceRole(**r) for r in rows]
    except TypeError as e: raise ValueError('invalid source role') from e
    records=[]
    for index,a in enumerate(attempts):
        if not isinstance(a,dict) or set(a)!={'draft','finish_reason'} or not isinstance(a['draft'],str) or len(a['draft'])>16384 or not isinstance(a['finish_reason'],str): raise ValueError('invalid attempt')
        assessment=assess_response(a['draft'],a['finish_reason'],roles)
        records.append({'attempt':index+1,'draft_sha256':hashlib.sha256(a['draft'].encode()).hexdigest(),'finish_reason':a['finish_reason'],'assessment':assessment})
        if assessment['draft_accepted'] or assessment['source_conflict'] or assessment['reason'] not in {'INVALID_RESPONSE_CONTRACT','GENERATION_INCOMPLETE'}:
            break
    last=records[-1]['assessment']
    if last['draft_accepted']:
        status='REVIEW_CANDIDATE'
    elif last['source_conflict']:
        status='ESCALATE_SOURCE_CONFLICT'
    elif last['reason'] in {'INVALID_RESPONSE_CONTRACT','GENERATION_INCOMPLETE'} and len(records)<2:
        status='ONE_REPAIR_ATTEMPT_AVAILABLE'
    elif last['next_action']=='RETRIEVE_MORE':
        status='RETRIEVE_MORE'
    else:
        status='ESCALATE'
    result={'schema':'draft-assessment-replay/v1','input_sha256':hashlib.sha256(canonical(payload)).hexdigest(),'attempts':records,'status':status,'unused_attempts':len(attempts)-len(records),'answer_approved':False,'model_executed':False,'source_mapping_verified':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('input',type=Path);args=parser.parse_args()
    try:
        if args.input.stat().st_size>512000: raise ValueError('input too large')
        result=evaluate_attempts(json.loads(args.input.read_text(encoding='utf-8')))
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as e: raise SystemExit('invalid replay input: '+str(e)) from None
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
