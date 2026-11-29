"""Single local candidate workflow: reviewed scope, prerequisites, then draft review.

Caller supplies captured evidence and human assertions. No autonomous source
retrieval, model call, device operation or publication is performed here.
"""
import hashlib,json
from run_agent import canonical
from support_session import run_session
from precondition_policy import run as check_preconditions
from typed_precondition import run as check_typed_preconditions
from review_outcome import run as check_draft

def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def run(payload):
    if not isinstance(payload,dict) or set(payload)!={'session','preconditions','draft_review'}:
        raise ValueError('invalid support entry fields')
    session=payload['session']
    scope=run_session(session)
    result={'schema':'guarded-support-entry/v1','input_sha256':digest(payload),'case_id':scope['case_id'],'question_sha256':scope['question_sha256'],'session_trace_sha256':scope['trace_sha256'],'scope_status':scope['status'],'status':scope['status'],'precondition_result':None,'draft_result':None,'answer_approved':False,'execution_approved':False,'publication_approved':False,'device_observation_verified':False,'model_executed':False,'independent_review_verified':False}
    p=payload['preconditions']; d=payload['draft_review']
    if scope['status']!='REVIEW_CANDIDATE':
        if p is not None or d is not None:raise ValueError('downstream data requires candidate reviewed scope')
    elif p is None:
        if d is not None:raise ValueError('precondition review required before draft')
        result['status']='PRECONDITION_REVIEW_REQUIRED'
    else:
        if not isinstance(p,dict) or set(p)!={'mode','review','requirements','state'} or p['review']!='CALLER_ASSERTED':raise ValueError('explicit prerequisite applicability review required')
        task=session['review']['task']
        scoped={'product':task['product'],'version':task['document_edition'],'operation':task['operation']}
        if p['mode']=='DOCUMENT_FACT_NOT_APPLICABLE':
            if task['intent']!='DOCUMENT_FACT' or p['requirements']!=[] or p['state']!={}:raise ValueError('only reviewed document facts may have no runtime prerequisite')
            precondition={'schema':'document-fact-prerequisite-applicability/v1','status':'REVIEW_CANDIDATE_DOCUMENT_ONLY','reason':'CALLER_ASSERTED_NO_RUNTIME_PREREQUISITE','bindings':[],'answer_approved':False,'execution_approved':False,'device_observation_verified':False}
            precondition['trace_sha256']=digest(precondition)
        elif p['mode']=='CHECK_RULES':
            precondition=check_preconditions({**scoped,'evidence':session['evidence'],'requirements':p['requirements'],'state':p['state']})
        elif p['mode']=='CHECK_TYPED_RULES':
            if not isinstance(p['requirements'],list) or not isinstance(p['state'],dict):raise ValueError('typed prerequisite inputs required')
            # Reserved scope versions cannot be supplied independently of caller-reviewed task scope.
            for key in ('installed_release','target_release'):
                matching=[r for r in p['requirements'] if isinstance(r,dict) and r.get('state_key')==key]
                if matching:
                    if any(r.get('kind')!='VERSION_AT_LEAST' for r in matching):raise ValueError('reserved release key requires numeric version rule')
                    if p['state'].get(key)!=task.get(key):raise ValueError('reported version disagrees with reviewed scope')
                elif key in p['state']:raise ValueError('unrecognized release observation')
            precondition=check_typed_preconditions({**scoped,'evidence':session['evidence'],'requirements':p['requirements'],'state':p['state']})
        else:raise ValueError('unknown prerequisite mode')
        result['precondition_result']=precondition;result['status']=precondition['status']
        if precondition['status'] not in ('REVIEW_CANDIDATE_PRECONDITIONS_MET','REVIEW_CANDIDATE_DOCUMENT_ONLY'):
            if d is not None:raise ValueError('draft review requires met preconditions')
        elif d is None:
            result['status']='DRAFT_REVIEW_REQUIRED'
        else:
            if not isinstance(d,dict) or set(d)!={'archive','mappings','attempts','annotations','coverage_asserted'}:
                raise ValueError('invalid draft input')
            archive=d['archive']
            if not isinstance(archive,dict) or archive.get('question')!=session['question'] or any(archive.get(k)!=v for k,v in scoped.items()):
                raise ValueError('archive not bound to same question and scope')
            evidence={(v['url'],v['excerpt_sha256']) for v in scope['scope_decision']['bindings']}
            mappings=d['mappings']
            if not isinstance(mappings,list) or len(mappings)>32 or any(not isinstance(m,dict) or not isinstance(m.get('url'),str) or not isinstance(m.get('text_sha256'),str) or (m['url'],m['text_sha256']) not in evidence for m in mappings):
                raise ValueError('draft mappings require same reviewed evidence')
            mapped={(m['url'],m['text_sha256']) for m in mappings}
            if any((b['url'],b['excerpt_sha256']) not in mapped for b in precondition['bindings']):raise ValueError('draft must preserve all prerequisite source bindings')
            checked=check_draft(**d)
            result['draft_result']=checked;result['status']=checked['status']
    result['trace_sha256']=digest(result)
    return result

if __name__=='__main__':
    import argparse
    from pathlib import Path
    from response_contract import _unique
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);args=p.parse_args()
    try:
        if args.input.stat().st_size>512000:raise ValueError('input exceeds limit')
        print(json.dumps(run(json.loads(args.input.read_text(encoding='utf-8'),object_pairs_hook=_unique)),indent=2,ensure_ascii=False))
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as e:raise SystemExit('invalid support entry: '+str(e)) from None
