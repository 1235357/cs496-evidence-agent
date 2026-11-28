"""One-command, offline, structured-input evidence workflow. Not an automatic answer service."""
import argparse,hashlib,json
from pathlib import Path
from evidence_intake import Excerpt,intake
from decision_policy import Context,MinimumObservation,decide
from release_policy import ReleaseContext,Introduction,decide_release

MAX_INPUT=512_000

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def run(payload):
    if not isinstance(payload,dict): raise ValueError('invalid structured input')
    release=payload.get('task_type')=='release_introduction'
    extra={'installed_build','release_observations'} if release else set()
    if set(payload)!={'question','product','version','operation','platform_major','excerpts','minimum_observations','task_type'}|extra:
        raise ValueError('invalid structured input fields')
    if payload['task_type'] not in ('general','minimum_platform','release_introduction'): raise ValueError('unsupported task type')
    for key in ('question','product','operation'):
        if not isinstance(payload[key],str) or not payload[key].strip(): raise ValueError('invalid '+key)
    if payload['version'] is not None and (not isinstance(payload['version'],str) or not payload['version'].strip()):
        raise ValueError('invalid version')
    if not isinstance(payload['excerpts'],list) or not isinstance(payload['minimum_observations'],list):
        raise ValueError('invalid evidence lists')
    try:
        excerpts=[Excerpt(**e) for e in payload['excerpts']]
        obs=[]
        for row in payload['minimum_observations']:
            if not isinstance(row,dict) or set(row)!={'excerpt_index','minimum_major','mapping_status'}: raise ValueError('invalid observation')
            idx=row['excerpt_index']
            if type(idx) is not int or not 0<=idx<len(excerpts): raise ValueError('unbound excerpt index')
            obs.append(MinimumObservation(excerpts[idx],row['minimum_major'],row['mapping_status']))
    except TypeError as e:
        raise ValueError('invalid evidence fields') from e
    c=Context(payload['product'],payload['version'],payload['operation'],payload['platform_major'])
    packet=intake(c.product,c.version,c.operation,excerpts,platform_major=c.platform_major)
    if payload['task_type']!='minimum_platform' and obs: raise ValueError('observations require minimum_platform task')
    decision=decide(c,obs) if payload['task_type']=='minimum_platform' else None
    if release:
        release_rows=payload['release_observations']
        if not isinstance(release_rows,list): raise ValueError('invalid release observations')
        introductions=[]
        for row in release_rows:
            if not isinstance(row,dict) or set(row)!={'excerpt_index','first_build','mapping_status','platform_major'}: raise ValueError('invalid release observation')
            idx=row['excerpt_index']
            if type(idx) is not int or not 0<=idx<len(excerpts): raise ValueError('unbound release excerpt index')
            introductions.append(Introduction(excerpts[idx],row['first_build'],row['mapping_status'],row['platform_major']))
        decision=decide_release(ReleaseContext(c.product,c.version,payload['installed_build'],c.operation,c.platform_major),introductions)
    if release:
        status=decision['reason']
    elif decision is None:
        status=packet['disposition']
    else:
        status=decision['status']
    result={'schema':'candidate-evidence-run/v1','input_sha256':hashlib.sha256(canonical(payload)).hexdigest(),
            'status':status,'intake':packet,'prerequisite_decision':decision,
            'answer_approved':False,'answer_generated':False,'mapping_independently_verified':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path); a=p.parse_args()
    if a.input.stat().st_size>MAX_INPUT: raise SystemExit('input exceeds size limit')
    try: result=run(json.loads(a.input.read_text(encoding='utf-8')))
    except (ValueError,TypeError,UnicodeError,RecursionError) as e: raise SystemExit('invalid structured input: '+str(e)) from None
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
