"""Run a model draft only after the exact reviewed local evidence workflow permits it."""
import argparse, hashlib, json, os, re
from pathlib import Path
from api_agent import Provider, run as request_draft, check_token, checked_strings, endpoint, digest as api_digest, provider_config
from structured_intake import run as bind
from case_workbench import json_bytes, MAX_OUTPUT
from retrieval_cli import load_manifest, read_json
from retrieval_review import digest
from reviewer_handoff import build, render
from html import escape
from return_consistency import analyze_handoff as return_lint, RULE as RETURN_LINT_RULE, MEANINGS, BASE, meaning, role_scope

from point_of_use import analyze_handoff as point_lint, linked_point, POINT_STOP, POINT_NEXT

from legacy_reference import analyze_handoff as legacy_lint, linked_legacy, LEGACY_STOP, LEGACY_NEXT

from target_uri_handoff import analyze_handoff as target_uri_lint, linked_target_uri, TARGET_STOP, TARGET_NEXT

from callback_review_handoff import analyze_handoff as callback_lint, SCOPES as CALLBACK_SCOPES

CALLBACK_STOP="CALLBACK_EDITORIAL_REVIEW_REQUIRED"
CALLBACK_NEXT="Review the callback result-source diagnostic and evidence; no model draft or automatic edit was generated."

CONSISTENCY_STOP="EDITORIAL_CONSISTENCY_REVIEW_REQUIRED"
CONSISTENCY_NEXT="Review the exact conflicting return description against the corroborating overview, documented result key, and textual example assignment. No model draft or automatic edit was generated."

def plan(session, search_input, judgment, role_judgment=None):
    if not isinstance(judgment,dict) or judgment.get('draft_review') is not None:
        raise ValueError('fresh explicit evidence judgment without existing draft required')
    if role_judgment is not None and not isinstance(role_judgment,dict):
        raise ValueError('role judgment must be an explicit object')
    h=build(session,search_input,judgment=judgment,role_judgment=role_judgment)
    if h['scope_mismatch'] or h['status']!='DRAFT_REVIEW_REQUIRED':
        return h,None
    scope=h.get('scope') or {}
    if scope.get('product')=='datawedge' and scope.get('intent')=='DOCUMENT_FACT' and scope.get('operation') in {k+' callback result source' for k in CALLBACK_SCOPES}:
        callback=callback_lint(h,search_input)
        if callback['handoff_trace_sha256']!=h['trace_sha256']:raise ValueError('callback review handoff mismatch')
        h=dict(h,original_handoff_status=h['status'],original_handoff_next_action=h['next_action'],
               original_handoff_trace_sha256=h['trace_sha256'],callback_review=callback,
               status=CALLBACK_STOP,next_action=CALLBACK_NEXT)
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        return h,None
    lint=return_lint(h,search_input)
    if lint['handoff_trace_sha256']!=h['trace_sha256']:raise ValueError('lint handoff mismatch')
    if lint['status']=='CANDIDATE_INTERNAL_RETURN_DESCRIPTION_CONTRADICTION':
        h=dict(h,original_handoff_status=h['status'],original_handoff_next_action=h['next_action'],
               original_handoff_trace_sha256=h['trace_sha256'],return_consistency=lint,
               status=CONSISTENCY_STOP,next_action=CONSISTENCY_NEXT)
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        if not linked_consistency(h):raise ValueError('consistency route mismatch')
        return h,None
    point=point_lint(h,search_input)
    if point['handoff_trace_sha256']!=h['trace_sha256']:raise ValueError('point-of-use handoff mismatch')
    if point['status']=='CANDIDATE_LOCAL_PREREQUISITE_REMINDER':
        h=dict(h,original_handoff_status=h['status'],original_handoff_next_action=h['next_action'],
               original_handoff_trace_sha256=h['trace_sha256'],point_of_use=point,
               status=POINT_STOP,next_action=POINT_NEXT)
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        if not linked_point(h):raise ValueError('point-of-use route mismatch')
        return h,None
    legacy=legacy_lint(h,search_input)
    if legacy['handoff_trace_sha256']!=h['trace_sha256']:raise ValueError('legacy reference handoff mismatch')
    if legacy['status']=='CANDIDATE_LEGACY_REFERENCE_REVIEW':
        h=dict(h,original_handoff_status=h['status'],original_handoff_next_action=h['next_action'],
               original_handoff_trace_sha256=h['trace_sha256'],legacy_reference=legacy,
               status=LEGACY_STOP,next_action=LEGACY_NEXT)
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        if not linked_legacy(h):raise ValueError('legacy reference route mismatch')
        return h,None
    uri=target_uri_lint(h,search_input)
    if uri['handoff_trace_sha256']!=h['trace_sha256']:raise ValueError('TargetURI handoff mismatch')
    if uri['status']==TARGET_STOP:
        h=dict(h,original_handoff_status=h['status'],original_handoff_next_action=h['next_action'],
               original_handoff_trace_sha256=h['trace_sha256'],target_uri_review=uri,
               status=TARGET_STOP,next_action=TARGET_NEXT)
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        if not linked_target_uri(h):raise ValueError('TargetURI route mismatch')
        return h,None
    return h,payload_from_handoff(h)

def linked_consistency(h):
    """Verify consistency receipt and reversible handoff identity; not source authenticity."""
    try:
        extra={'original_handoff_status','original_handoff_next_action','original_handoff_trace_sha256','return_consistency'}
        if h.get('status')!=CONSISTENCY_STOP:return not (extra&set(h))
        lint=h['return_consistency']
        if h['original_handoff_status']!='DRAFT_REVIEW_REQUIRED' or h['next_action']!=CONSISTENCY_NEXT or h['scope_mismatch'] or not isinstance(lint,dict):return False
        original={k:v for k,v in h.items() if k not in extra|{'trace_sha256'}}
        original['status']=h['original_handoff_status'];original['next_action']=h['original_handoff_next_action']
        if digest(original)!=h['original_handoff_trace_sha256']:return False
        if (lint.get('schema')!='return-consistency-lint/v1' or lint.get('rule')!=RETURN_LINT_RULE
            or lint.get('status')!='CANDIDATE_INTERNAL_RETURN_DESCRIPTION_CONTRADICTION'
            or lint.get('trace_sha256')!=digest({k:v for k,v in lint.items() if k!='trace_sha256'})
            or lint.get('handoff_trace_sha256')!=h['original_handoff_trace_sha256']
            or lint.get('case_id')!=h['case_id'] or lint.get('scope')!=h['scope']
            or lint.get('bindings')!=[p['binding'] for p in h['selected_passages']]):return False
        if any(lint.get(k) is not False for k in ('runtime_verified','answer_approved','publication_approved','automatic_patch')):return False
        scoped=role_scope(original)
        if not scoped:return False
        _,overview,example,chosen,_=scoped
        role_anchors={'overview':overview,'return_description':'returnvalues','result_key':'returnvalues','example':example}
        classes=lint['classes'];evidence=lint['evidence']
        if not isinstance(classes,dict) or not isinstance(evidence,dict) or set(classes)!=set(evidence) or set(classes)!={'overview','return_description','result_key','example'}:return False
        if any(x not in ('SCANNER_STATUS','ACTIVE_PROFILE_NAME') for x in classes.values()):return False
        for role,e in evidence.items():
            expected={'raw_sha256','text_sha256','text','source_anchor'}|({'textual_assignment_cue'} if role=='example' else set())
            if not isinstance(e,dict) or set(e)!=expected or e['source_anchor']!=role_anchors[role]:return False
            if any(not isinstance(e[k],str) or not re.fullmatch('[0-9a-f]{64}',e[k]) for k in ('raw_sha256','text_sha256')):return False
            if role=='example':
                if e['text'] is not None or not isinstance(e['textual_assignment_cue'],dict):return False
            elif not isinstance(e['text'],str) or not e['text'].strip():return False
        if meaning(evidence['overview']['text'])!=classes['overview'] or meaning(evidence['return_description']['text'])!=classes['return_description']:return False
        if evidence['result_key']['text']!=f'EXTRA NAME: "{BASE}{MEANINGS[classes["result_key"]]["key"]}"':return False
        expected_cue={'variable':MEANINGS[classes['example']]['variable'],'result_key':BASE+MEANINGS[classes['example']]['key']}
        if evidence['example']['textual_assignment_cue']!=expected_cue:return False
        return classes['overview']==classes['result_key']==classes['example'] and classes['return_description']!=classes['overview']
    except (KeyError,TypeError,ValueError,UnicodeError,RecursionError):
        return False

def payload_from_handoff(h):
    if h['scope_mismatch'] or h['status']!='DRAFT_REVIEW_REQUIRED' or not h['decision_trace_sha256'] or not h['selected_passages'] or h['caller_draft_result'] is not None:
        raise ValueError('reviewed evidence missing or existing draft present')
    source_map={}; passages=[]
    for i,p in enumerate(h['selected_passages'],1):
        binding=p['binding'];label='S'+str(i)
        if not binding['anchor'] or '#' in binding['url'] or '#' in binding['anchor']:
            raise ValueError('unambiguous selected section required')
        source=binding['url']+'#'+binding['anchor']
        if source in source_map.values():raise ValueError('duplicate selected section')
        source_map[label]=source
        passages.append(f'[{label}] '+p['excerpt'])
    scope=h['scope']
    context='Caller-reviewed document scope: '+json.dumps({k:scope.get(k) for k in ('product','document_edition','operation','intent','installed_release','target_release')},sort_keys=True,ensure_ascii=False)+'\nCaller-reviewed prerequisite route: '+str(h['caller_precondition_result']['status'])+'. This is document interpretation, not verified runtime/device behavior.'
    pre=h['caller_precondition_result']
    if pre.get('schema')=='typed-document-precondition/v1':
        context+='\nCaller-reviewed prerequisite comparisons (reported, not device verified): '+json.dumps(pre['typed_comparisons'],sort_keys=True,ensure_ascii=False)
    evidence=context+'\n\n'+'\n\n'.join(passages)
    return {'question':h['question'],'evidence':evidence,'bindings':source_map}

def review_page(h,r):
    status='BLOCKED_SCOPE_MISMATCH' if h['scope_mismatch'] else h['status']
    if r is not None: status=r['status']
    def esc(x):return escape(str(x),quote=True)
    body='<p><strong>Outcome:</strong> '+esc(status)+'</p><p>'+esc(h['question'])+'</p>'
    if r is not None:
        body+='<h2>Model draft</h2><p>Provider outcome: '+esc(r['provider_outcome'])+'</p>'
        review=r.get('review')
        if review and review.get('projection'):
            body+='<pre>'+esc(review['projection'])+'</pre>'
        else:body+='<p>No accepted structured draft.</p>'
    else:body+='<p>No model API request: '+esc(h['next_action'])+'</p>'
    if h.get('status')==CALLBACK_STOP:
        cb=h['callback_review']; diagnostic=cb.get('diagnostic') or {}
        body+='<h2>Callback source review</h2><p>'+esc(cb['status'])+' · '+esc(diagnostic.get('reason','Scope or complete bound source not established.'))+'</p><p>No compilation, device verification or approval.</p>'
    if h.get('status')==CONSISTENCY_STOP:
        lint=h['return_consistency']
        body+='<h2>Narrow editorial consistency candidate</h2><p>Structural cues from one reviewed document; not device verification, independent sources, or an approved correction.</p><dl>'
        for role,value in lint['classes'].items():
            e=lint['evidence'][role]
            body+='<dt>'+esc(role)+'</dt><dd>'+esc(value)+' · #'+esc(e['source_anchor'])+'<pre>'+esc(e['text'] if e['text'] is not None else e['textual_assignment_cue'])+'</pre></dd>'
        body+='</dl>'
    if h.get('status')==POINT_STOP:
        body+='<h2>Point-of-use prerequisite reminder candidate</h2><p>'+esc(h['point_of_use']['evidence']['scope_limit'])+'</p>'
    if h.get('status')==TARGET_STOP:
        u=h['target_uri_review']['candidate']['review']
        body+='<h2>TargetURI role wording conflict candidate</h2><p>Selected document fragment only; no device verification or automatic edit.</p><dl><dt>Remote URI role</dt><dd>'+esc(u['expected_remote_uri_role'])+'</dd><dt>Editorial action</dt><dd>'+esc(u['candidate_editorial_action'])+'</dd></dl>'
    if h.get('status')==LEGACY_STOP:
        e=h['legacy_reference']['evidence']
        body+='<h2>Legacy dependency reference candidate</h2><dl>'+''.join('<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>' for k,v in e.items())+'</dl>'
    body+='<h2>Caller-reviewed evidence</h2>'
    for p in h['selected_passages']:
        b=p['binding'];body+='<article><h3>'+esc(p['title'])+'</h3><p>'+esc(b['url']+'#'+b['anchor'])+'</p><pre>'+esc(p['excerpt'])+'</pre></article>'
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;; base-uri &apos;none&apos;; form-action &apos;none&apos;"><meta name="referrer" content="no-referrer"><title>Evidence review candidate</title><style>body{margin:0;font:1rem/1.55 system-ui,sans-serif;color:#172a36;background:#f5f8fa}main{max-width:70rem;margin:auto;padding:clamp(1rem,3vw,2rem)}article,pre{background:white;border:1px solid #c8d6dc;padding:1rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}p{overflow-wrap:anywhere}</style></head><body><main><h1>Evidence review candidate</h1><p><strong>Not approved for technical advice, device action or publication.</strong></p>'+body+'</main></body></html>\n'

def valid_draft_receipt(r,payload,config_hash):
    if not isinstance(r,dict) or r.get('schema')!='api-agent-draft/v1' or r.get('trace_sha256')!=api_digest(json.dumps({k:v for k,v in r.items() if k!='trace_sha256'},sort_keys=True,ensure_ascii=False)):
        return False
    if any(r.get(k) is not False for k in ('answer_approved','publication_approved','execution_approved','semantic_entailment_verified','automatic_replay')) or r.get('provider_config_sha256')!=config_hash or r.get('question_sha256')!=api_digest(payload['question']) or r.get('evidence_sha256')!=api_digest(payload['evidence']):
        return False
    review=r.get('review')
    if r.get('provider_outcome')!='COMPLETED':return review is None and r.get('status')=='ESCALATE_PROVIDER_FAILURE'
    return isinstance(review,dict) and review.get('status')==r.get('status') and review.get('binding_map')==payload['bindings'] and all(review.get(k) is False for k in ('answer_approved','publication_approved','semantic_entailment_verified'))

def record(session, search_input, judgment, role_judgment, provider, output, *, token=None):
    h,payload=plan(session,search_input,judgment,role_judgment)
    check_token(token)
    if checked_strings((h,payload),token):raise ValueError('credential present in workbench input')
    config_hash=None; payload_hash=None
    if payload is not None:
        endpoint(provider)
        if checked_strings((provider.base_url,provider.model),token):raise ValueError('credential present in configuration')
        if token and provider.base_url.startswith('http://') and endpoint(provider)[0].hostname not in ('127.0.0.1','localhost','::1'):raise ValueError('credential over plaintext')
        bind({'question_sha256':api_digest(payload['question']),'evidence_sha256':api_digest(payload['evidence']),'draft':'PRECHECK_ONLY','finish_reason':'OTHER','answer_approved':False},**payload)
        config_hash=api_digest(json.dumps(provider_config(provider),sort_keys=True))
        payload_hash=digest(payload)
    output.mkdir(exist_ok=False)
    started={'schema':'api-workbench-reservation/v1','case_id':h['case_id'],'handoff_trace_sha256':h['trace_sha256'],'scope_status':h['status'],'provider_request_planned':payload is not None,'payload_sha256':payload_hash,'provider_config_sha256':config_hash,'automatic_replay':False,'answer_approved':False}
    started_bytes=json_bytes(started)
    (output/'STARTED.json').write_bytes(started_bytes)
    files={'reviewed-handoff.json':json_bytes(h),'reviewed-handoff.html':render(h).encode('utf-8')}
    r=None
    if payload is None:
        status='BLOCKED_SCOPE_MISMATCH' if h['scope_mismatch'] else h['status']
        attempted=False
        provider_outcome='NOT_RUN'
    else:
        r=request_draft(provider,**payload,token=token)
        if not valid_draft_receipt(r,payload,config_hash):raise ValueError('draft receipt not bound to reserved input')
        status=r['status']; attempted=True; provider_outcome=r['provider_outcome']
        files['api-draft-receipt.json']=json_bytes(r)
        # A source label rebind is not claim adjudication. Preserve exact passage identity.
        alignment={'schema':'api-workbench-alignment/v1','handoff_trace_sha256':h['trace_sha256'],'draft_trace_sha256':r['trace_sha256'],'question_sha256':h['question_sha256'],'payload_sha256':digest(payload),'source_label_bindings':payload['bindings'],'selected_section_bindings':[p['binding'] for p in h['selected_passages']],'answer_approved':False,'publication_approved':False}
        files['alignment.json']=json_bytes(alignment)
    files['review.html']=review_page(h,r).encode('utf-8')
    if sum(map(len,files.values()))>MAX_OUTPUT:raise ValueError('bundle too large')
    complete={'schema':'api-workbench/v1','case_id':h['case_id'],'handoff_trace_sha256':h['trace_sha256'],'scope_status':h['status'],'status':status,'reservation_sha256':hashlib.sha256(started_bytes).hexdigest(),'payload_sha256':payload_hash,'provider_config_sha256':config_hash,'provider_request_attempted':attempted,'provider_outcome':provider_outcome,'automatic_replay':False,'answer_approved':False,'publication_approved':False,'device_verified':False,'semantic_entailment_verified':False,'files':{k:{'sha256':hashlib.sha256(v).hexdigest(),'bytes':len(v)} for k,v in sorted(files.items())}}
    complete['trace_sha256']=digest(complete)
    for k,v in files.items():
        with (output/k).open('xb') as file:file.write(v)
    with (output/'COMPLETE.json').open('xb') as file:file.write(json_bytes(complete))
    if h['status']==CALLBACK_STOP and verify(output,source_inputs=(session,search_input,judgment,role_judgment))!=complete:raise ValueError('callback route verification mismatch')
    return complete

def verify(directory,*,source_inputs=None):
    def read(name,limit=MAX_OUTPUT):
        p=directory/name
        if not p.is_file() or p.is_symlink() or p.stat().st_size>limit:raise ValueError('missing or invalid bundle member')
        return p.read_bytes()
    c=json.loads(read('COMPLETE.json'))
    if c.get('schema')!='api-workbench/v1' or c.get('trace_sha256')!=digest({k:v for k,v in c.items() if k!='trace_sha256'}) or c.get('answer_approved') is not False or any(c.get(k) is not False for k in ('publication_approved','device_verified','semantic_entailment_verified')):
        raise ValueError('completion mismatch')
    start_bytes=read('STARTED.json'); start=json.loads(start_bytes)
    if hashlib.sha256(start_bytes).hexdigest()!=c['reservation_sha256'] or start.get('schema')!='api-workbench-reservation/v1' or type(c.get('provider_request_attempted')) is not bool or start.get('provider_request_planned') is not c['provider_request_attempted'] or any(start.get(k)!=c.get(k) for k in ('case_id','handoff_trace_sha256','scope_status','payload_sha256','provider_config_sha256')) or start.get('automatic_replay') is not False or c.get('automatic_replay') is not False or start.get('answer_approved') is not False:
        raise ValueError('reservation mismatch')
    names={'reviewed-handoff.json','reviewed-handoff.html','review.html'}
    if c['provider_request_attempted']:names|={'api-draft-receipt.json','alignment.json'}
    if set(c['files'])!=names or {p.name for p in directory.iterdir()}!=names|{'STARTED.json','COMPLETE.json'}:raise ValueError('bundle members mismatch')
    for name in names:
        b=read(name);m=c['files'][name]
        if m!={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}:raise ValueError('bundle content mismatch')
    h=json.loads(read('reviewed-handoff.json'))
    if h.get('trace_sha256')!=c['handoff_trace_sha256'] or h.get('trace_sha256')!=digest({k:v for k,v in h.items() if k!='trace_sha256'}) or h.get('case_id')!=c['case_id'] or h.get('status')!=c['scope_status'] or h.get('answer_approved') is not False:
        raise ValueError('handoff mismatch')
    if h['status']==CALLBACK_STOP:
        if source_inputs is None:raise ValueError('original callback review inputs required')
        expected,payload=plan(*source_inputs)
        if payload is not None or expected!=h or c['provider_request_attempted']:raise ValueError('callback route mismatch')
    elif 'callback_review' in h:raise ValueError('unexpected callback review')
    elif h['status']==TARGET_STOP:
        if not linked_target_uri(h) or any(k in h for k in ('return_consistency','point_of_use','legacy_reference')):raise ValueError('TargetURI route mismatch')
    elif 'target_uri_review' in h:raise ValueError('unexpected TargetURI review')
    elif h['status']==LEGACY_STOP:
        if not linked_legacy(h) or any(k in h for k in ('return_consistency','point_of_use')):raise ValueError('legacy reference route mismatch')
    elif 'legacy_reference' in h:raise ValueError('unexpected legacy reference')
    elif h['status']==POINT_STOP:
        if not linked_point(h) or 'return_consistency' in h:raise ValueError('point-of-use route mismatch')
    elif not linked_consistency(h) or 'point_of_use' in h:raise ValueError('consistency route mismatch')
    r=None
    if c['provider_request_attempted']:
        r=json.loads(read('api-draft-receipt.json'));a=json.loads(read('alignment.json'))
        payload=payload_from_handoff(h);expected=payload['bindings']
        if not valid_draft_receipt(r,payload,c['provider_config_sha256']) or r.get('status')!=c['status'] or r.get('provider_outcome')!=c['provider_outcome']:
            raise ValueError('draft mismatch')
        if digest(payload)!=c['payload_sha256'] or r.get('question_sha256')!=api_digest(payload['question']) or r.get('evidence_sha256')!=api_digest(payload['evidence']):raise ValueError('reserved payload mismatch')
        if a.get('schema')!='api-workbench-alignment/v1' or a.get('question_sha256')!=h['question_sha256'] or a.get('draft_trace_sha256')!=r['trace_sha256'] or a.get('handoff_trace_sha256')!=h['trace_sha256'] or a.get('payload_sha256')!=c['payload_sha256'] or a.get('source_label_bindings')!=expected or a.get('selected_section_bindings')!=[p['binding'] for p in h['selected_passages']] or a.get('answer_approved') is not False or a.get('publication_approved') is not False:
            raise ValueError('alignment mismatch')
    elif c['provider_outcome']!='NOT_RUN' or c['payload_sha256'] is not None or c['provider_config_sha256'] is not None or c['status']!=('BLOCKED_SCOPE_MISMATCH' if h['scope_mismatch'] else h['status']):
        raise ValueError('unexpected provider outcome')
    if read('reviewed-handoff.html')!=render(h).encode('utf-8') or read('review.html')!=review_page(h,r).encode('utf-8'):
        raise ValueError('rendered review mismatch')
    return c

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('manifest',type=Path);a.add_argument('--judgment',required=True,type=Path);a.add_argument('--version-role-judgment',type=Path);a.add_argument('--output',required=True,type=Path);a.add_argument('--base-url',required=True);a.add_argument('--model',required=True);a.add_argument('--structured-json-schema',action='store_true');a.add_argument('--disable-thinking',action='store_true');a.add_argument('--allow-plain-http',action='store_true');a.add_argument('--timeout',type=int,default=90);a.add_argument('--max-tokens',type=int,default=512);a.add_argument('--verify',action='store_true')
    t=a.parse_args()
    try:
        s,i=load_manifest(t.manifest);j=read_json(t.judgment);v=read_json(t.version_role_judgment) if t.version_role_judgment else None
        r=verify(t.output,source_inputs=(s,i,j,v)) if t.verify else record(s,i,j,v,Provider(t.base_url,t.model,t.allow_plain_http,t.timeout,t.max_tokens,t.disable_thinking,t.structured_json_schema),t.output,token=os.getenv('EVIDENCE_AGENT_API_KEY'))
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (ValueError,TypeError,KeyError,OSError,UnicodeError,RecursionError) as e:raise SystemExit('workbench incomplete: '+type(e).__name__) from None
if __name__=='__main__':main()
