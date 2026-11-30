"""Record caller-reviewed coverage of explicit question parts; never approves an answer."""
import hashlib,json
from response_contract import _unique
from run_agent import canonical

def sha(x): return hashlib.sha256(x.encode('utf-8')).hexdigest()

def review_question(*, question, draft, parts, coverage_asserted=False):
    if not isinstance(question,str) or not 0<len(question)<=16000 or not isinstance(draft,str) or not 0<len(draft)<=16384:
        raise ValueError('bounded question and draft required')
    if type(coverage_asserted) is not bool or not isinstance(parts,list) or not 1<=len(parts)<=32:
        raise ValueError('bounded explicit part review required')
    parsed=json.loads(draft,object_pairs_hook=_unique)
    if not isinstance(parsed,dict) or not isinstance(parsed.get('answer'),str) or not isinstance(parsed.get('unknown'),str) or parsed.get('action') not in ('ANSWER','CLARIFY','RETRIEVE_MORE','ESCALATE'):
        raise ValueError('structured draft required')
    seen=set(); rows=[]
    for part in parts:
        if not isinstance(part,dict) or set(part)!={'question_excerpt','status','draft_excerpt','reason'} or any(not isinstance(v,str) for v in part.values()):
            raise ValueError('invalid part review')
        q=part['question_excerpt']; e=part['draft_excerpt']; status=part['status']
        if not q.strip() or q not in question or q in seen or not part['reason'].strip() or status not in ('ADDRESSED','CLARIFICATION','OMITTED'):
            raise ValueError('invalid or duplicate question part')
        if status=='OMITTED':
            if e:raise ValueError('omitted part cannot have a response')
        elif not e.strip() or e not in (parsed['answer'] if status=='ADDRESSED' else parsed['unknown']):
            raise ValueError('draft excerpt must match the correct field')
        seen.add(q);rows.append(dict(part))
    if any(p['status']=='OMITTED' for p in rows): status='INCOMPLETE_QUESTION_COVERAGE'
    elif any(p['status']=='CLARIFICATION' for p in rows) and parsed['action']=='ANSWER':status='ACTION_REVIEW_REQUIRED'
    elif not coverage_asserted:status='QUESTION_DECOMPOSITION_REVIEW_REQUIRED'
    else:status='CALLER_COVERAGE_ASSERTED_REVIEW_REQUIRED'
    result={'schema':'question-coverage/v1','question_sha256':sha(question),'draft_sha256':sha(draft),'parts':rows,'model_action':parsed['action'],'status':status,'coverage_asserted':coverage_asserted,'coverage_verified':False,'answer_approved':False,'semantic_entailment_verified':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result

def review_api_result(*, request, result, parts, coverage_asserted=False):
    """Review a saved unapproved API receipt; hashes do not authenticate its producer."""
    if not isinstance(request,dict) or set(request)!={'question','evidence','bindings'} or not isinstance(result,dict) or result.get('schema')!='api-agent-draft/v1':
        raise ValueError('expected API request and result')
    if result.get('status')!='URL_BOUND_REVIEW_REQUIRED' or result.get('provider_outcome')!='COMPLETED' or any(result.get(k) is not False for k in ('answer_approved','publication_approved','execution_approved','semantic_entailment_verified')):
        raise ValueError('unapproved candidate required')
    if result.get('trace_sha256')!=sha(json.dumps({k:v for k,v in result.items() if k!='trace_sha256'},sort_keys=True,ensure_ascii=False)):
        raise ValueError('API receipt digest mismatch')
    r=result.get('review')
    if not isinstance(r,dict) or r.get('schema')!='structured-intake/v1' or r.get('status')!='URL_BOUND_REVIEW_REQUIRED' or r.get('answer_approved') is not False:
        raise ValueError('unapproved projection required')
    if result.get('question_sha256')!=sha(request['question']) or result.get('evidence_sha256')!=sha(request['evidence']) or r.get('binding_map')!=request['bindings'] or r.get('projection_sha256')!=sha(r['projection']):
        raise ValueError('request or projection mismatch')
    out=review_question(question=request['question'],draft=r['projection'],parts=parts,coverage_asserted=coverage_asserted)
    out['api_trace_sha256']=result['trace_sha256']
    out['trace_sha256']=hashlib.sha256(canonical({k:v for k,v in out.items() if k!='trace_sha256'})).hexdigest()
    return out

def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path);p.add_argument('result',type=Path);p.add_argument('judgment',type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    def read(path):
        with path.open('rb') as f: raw=f.read(512001)
        if len(raw)>512000:raise ValueError('file too large')
        return json.loads(raw.decode('utf-8'),object_pairs_hook=_unique)
    try:
        j=read(a.judgment)
        if not isinstance(j,dict) or set(j)!={'parts','coverage_asserted'}:raise ValueError('invalid judgment')
        out=review_api_result(request=read(a.request),result=read(a.result),**j)
        with a.output.open('x',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,indent=2)
        print(out['status'],out['trace_sha256'])
    except (ValueError,TypeError,KeyError,OSError,UnicodeError,RecursionError) as e:raise SystemExit('coverage review incomplete: '+type(e).__name__) from None
if __name__=='__main__':main()
