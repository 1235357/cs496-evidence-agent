"""Bind learned intent candidates to scoped evidence and explicit reviewer decisions.

Predictions are advisory. Missing or conflicting reviewed scope is never converted
into implicit approval. This is a local, read-only candidate workflow.
"""
import hashlib,json
from run_agent import canonical
from scoped_disposition import run as scope_run
CLASSES={'DOCUMENT_FACT','RUNTIME','PLANNING','UNCERTAIN'}

def run_session(payload):
    if not isinstance(payload,dict) or set(payload)!={'case_id','question','prediction','review','evidence','conflict'}:raise ValueError('invalid session fields')
    cid=payload['case_id'];q=payload['question']
    if not isinstance(cid,str) or not cid.strip() or not isinstance(q,str) or not q.strip() or len(q)>16000:raise ValueError('invalid case/question')
    qhash=hashlib.sha256(q.encode()).hexdigest()
    p=payload['prediction']
    if p is not None and (not isinstance(p,dict) or p.get('schema')!='intent-candidate/v1' or p.get('question_sha256')!=qhash or p.get('status')!='SCOPE_REVIEW_REQUIRED' or p.get('answer_approved') is not False or p.get('scope_review') is not None or p.get('predicted_intent') not in CLASSES):raise ValueError('unbound or invalid prediction')
    if p is not None and (not isinstance(p.get('model_revision'),str) or not p['model_revision'].strip()):raise ValueError('model revision required')
    if not isinstance(payload['evidence'],list) or len(payload['evidence'])>32 or type(payload['conflict']) is not bool:raise ValueError('invalid evidence input')
    result={'schema':'support-session/v1','case_id':cid,'question_sha256':qhash,'input_sha256':hashlib.sha256(canonical(payload)).hexdigest(),'prediction_sha256':hashlib.sha256(canonical(p)).hexdigest() if p is not None else None,'model_revision':p['model_revision'] if p is not None else None,'predicted_intent':p['predicted_intent'] if p is not None else None,'answer_approved':False,'publication_approved':False,'semantic_entailment_verified':False,'reviewed_intent':None,'model_agrees_with_review':None,'scope_decision':None}
    if p is None:result.update(schema='support-session/v2',model_inference_status='NOT_RUN')
    review=payload['review']
    if review is None:
        result['status']='ESCALATE' if payload['conflict'] else 'SCOPE_REVIEW_REQUIRED'
    else:
        if not isinstance(review,dict) or set(review)!={'question_sha256','case_id','task'} or review['question_sha256']!=qhash or review['case_id']!=cid or not isinstance(review['task'],dict):raise ValueError('scope review not bound to question')
        t=review['task']
        if t.get('intent')=='UNCERTAIN':
            if t.get('scope_review')!='CALLER_ASSERTED':raise ValueError('explicit reviewed scope required')
            result.update(status='ESCALATE' if payload['conflict'] else 'SCOPE_CLARIFICATION_REQUIRED',reviewed_intent='UNCERTAIN',model_agrees_with_review=p['predicted_intent']=='UNCERTAIN' if p is not None else None,review_sha256=hashlib.sha256(canonical(review)).hexdigest())
            result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
            return result
        r=scope_run({'task':t,'evidence':payload['evidence'],'conflict':payload['conflict']})
        result.update(status=r['status'],reviewed_intent=t['intent'],model_agrees_with_review=t['intent']==p['predicted_intent'] if p is not None else None,scope_decision=r,review_sha256=hashlib.sha256(canonical(review)).hexdigest())
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
def main():
    import argparse
    from pathlib import Path
    from response_contract import _unique
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);a=p.parse_args()
    try:
        if a.input.stat().st_size>512000:raise ValueError('input too large')
        print(json.dumps(run_session(json.loads(a.input.read_text(encoding='utf-8'),object_pairs_hook=_unique)),indent=2,ensure_ascii=False))
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as e:raise SystemExit('invalid session input: '+str(e)) from None
if __name__=='__main__': main()
