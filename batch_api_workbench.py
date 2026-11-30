"""Bounded sequential model draft requests from a previously verified offline queue."""
import argparse,hashlib,json,os
from pathlib import Path
from api_agent import Provider,endpoint,check_token,checked_strings,digest as api_digest,provider_config
from api_workbench import plan,record,verify as verify_case
from batch_review import verify as verify_batch,MAX_CASES
from case_workbench import json_bytes
from retrieval_cli import load_manifest,read_json,confined,bounded_bytes,invalid_constant,finite_float
from retrieval_review import digest
from response_contract import _unique
from structured_intake import run as bind

def sha(data):return hashlib.sha256(data).hexdigest()
def config(provider):
    return provider_config(provider)

def prepare(batch,offline,provider,selected,max_calls,*,token=None,assert_provider=False):
    if assert_provider is not True:raise ValueError('explicit approved provider assertion required')
    if type(max_calls) is not int or not 1<=max_calls<=MAX_CASES:raise ValueError('bounded max calls required')
    if not isinstance(selected,list) or len(selected)>max_calls or any(type(n) is not int or not 1<=n<=MAX_CASES for n in selected) or len(set(selected))!=len(selected):
        raise ValueError('explicit unique selected ordinals within call budget required')
    summary=verify_batch(offline,batch)
    raw=bounded_bytes(batch,512000)
    if sha(raw)!=summary['batch_manifest_sha256']:raise ValueError('batch input drift')
    spec=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique,parse_constant=invalid_constant,parse_float=finite_float)
    rows=summary['cases']
    if not selected and any(x['model_request_planned'] for x in rows):raise ValueError('select eligible ordinals explicitly')
    eligible={r['ordinal']:r for r in rows if r['model_request_planned']}
    if set(selected)-set(eligible):raise ValueError('only eligible reviewed ordinals may be selected')
    check_token(token)
    if checked_strings((summary,config(provider)),token):raise ValueError('credential in reviewed metadata or provider configuration')
    u,_=endpoint(provider)
    if token and u.scheme=='http' and u.hostname not in ('localhost','127.0.0.1','::1'):raise ValueError('credential over plaintext')
    provider_hash=api_digest(json.dumps(config(provider),sort_keys=True))
    base=batch.resolve().parent;frozen=[];capture_total=0
    for n in sorted(selected):
        row=eligible[n];entry=spec['cases'][n-1]
        s,i,msha=load_manifest(confined(base,entry['manifest'],512000),include_manifest_sha256=True)
        capture_total+=sum(len(c['raw']) for c in i['captures'])
        if capture_total>64_000_000:raise ValueError('selected capture bytes exceed batch limit')
        j=read_json(confined(base,entry['judgment'],512000))
        v=read_json(confined(base,entry['role_judgment'],512000)) if entry['role_judgment'] is not None else None
        identity={'manifest_sha256':msha,'judgment_sha256':digest(j),
                  'role_judgment_sha256':digest(v) if v is not None else None,
                  'captures':[{'url':c['url'],'sha256':sha(c['raw'])} for c in i['captures']]}
        h,p=plan(s,i,j,v)
        if identity!=row['input'] or h['case_id']!=row['case_id'] or h['trace_sha256']!=row['handoff_trace_sha256'] or p is None or digest(p)!=row['payload_sha256']:
            raise ValueError('reviewed input drift')
        if checked_strings((h,p),token):raise ValueError('credential present in planned input')
        bind({'question_sha256':api_digest(p['question']),'evidence_sha256':api_digest(p['evidence']),'draft':'PRECHECK_ONLY','finish_reason':'OTHER','answer_approved':False},**p)
        # Freeze parsed inputs and capture bytes before reserving the first request.
        frozen.append((row,s,i,j,v))
    started={'schema':'batch-api-reservation/v1','offline_complete_sha256':sha(bounded_bytes(offline/'COMPLETE.json',512000)),
       'batch_manifest_sha256':summary['batch_manifest_sha256'],'selected':[eligible[n] for n in sorted(selected)],
       'provider_config_sha256':provider_hash,'max_calls':max_calls,'automatic_replay':False,'answer_approved':False,'publication_approved':False}
    if checked_strings(started,token):raise ValueError('credential in batch reservation')
    return started,summary,frozen

def result_rows(summary,started,results):
    picked={x['ordinal'] for x in started['selected']}
    out=[]
    for row in summary['cases']:
        n=row['ordinal']
        if n in results:out.append(results[n])
        else:out.append({'ordinal':n,'case_id':row['case_id'],'scope_status':row['status'],
          'status':'NOT_ATTEMPTED_AFTER_STOP' if n in picked else 'NOT_SELECTED' if row['model_request_planned'] else row['status'],
          'provider_attempted':False,'provider_outcome':'NOT_RUN'})
    return out

def completed(started,summary,results,stop):
    rows=result_rows(summary,started,results)
    return {'schema':'batch-api-completion/v1','reservation_sha256':sha(json_bytes(started)),
       'status':'STOPPED_PROVIDER_FAILURE' if stop else 'COMPLETED_ATTEMPTS_NOT_APPROVAL',
       'cases':rows,'attempt_count':len(results),'selected_count':len(started['selected']),
       'automatic_replay':False,'answer_approved':False,'publication_approved':False,'device_verified':False}

def case_result(row,c,folder,provider_hash):
    if c['case_id']!=row['case_id'] or c['payload_sha256']!=row['payload_sha256'] or c['scope_status']!=row['status'] or c['handoff_trace_sha256']!=row['handoff_trace_sha256'] or c['provider_config_sha256']!=provider_hash or c['provider_request_attempted'] is not True:
        raise ValueError('case completion does not bind reservation')
    return {'ordinal':row['ordinal'],'case_id':row['case_id'],'scope_status':row['status'],
       'status':c['status'],'provider_attempted':True,'provider_outcome':c['provider_outcome'],
       'receipt_sha256':sha(bounded_bytes(folder/'COMPLETE.json',512000))}

def run(batch,offline,provider,selected,max_calls,output,*,token=None,assert_provider=False):
    started,summary,frozen=prepare(batch,offline,provider,selected,max_calls,token=token,assert_provider=assert_provider)
    output.mkdir(exist_ok=False)
    with (output/'STARTED.json').open('xb') as f:f.write(json_bytes(started))
    results={};stop=False
    for row,s,i,j,v in frozen:
        folder=output/f"case-{row['ordinal']:02d}"
        c=record(s,i,j,v,provider,folder,token=token)
        if verify_case(folder)!=c:raise ValueError('case verification mismatch')
        results[row['ordinal']]=case_result(row,c,folder,started['provider_config_sha256'])
        if c['provider_outcome']!='COMPLETED':
            stop=True;break
    result=completed(started,summary,results,stop)
    if checked_strings(result,token):raise ValueError('credential in batch completion')
    with (output/'COMPLETE.json').open('xb') as f:f.write(json_bytes(result))
    return result

def verify(output,batch,offline,provider,selected,max_calls,*,token=None,assert_provider=False):
    started,summary,_=prepare(batch,offline,provider,selected,max_calls,token=token,assert_provider=assert_provider)
    if not output.is_dir() or output.is_symlink():raise ValueError('invalid output')
    for name in ('STARTED.json','COMPLETE.json'):
        if (output/name).is_symlink():raise ValueError('invalid reservation member')
    if bounded_bytes(output/'STARTED.json',512000)!=json_bytes(started):raise ValueError('reservation mismatch')
    results={};stop=False;expected={'STARTED.json','COMPLETE.json'}
    for row in started['selected']:
        name=f"case-{row['ordinal']:02d}";folder=output/name
        if stop:
            if folder.exists() or folder.is_symlink():raise ValueError('unexpected case after stop')
            continue
        if not folder.is_dir() or folder.is_symlink():raise ValueError('missing completed case')
        c=verify_case(folder)
        results[row['ordinal']]=case_result(row,c,folder,started['provider_config_sha256'])
        expected.add(name)
        if c['provider_outcome']!='COMPLETED':stop=True
    if {p.name for p in output.iterdir()}!=expected:raise ValueError('unexpected members')
    result=completed(started,summary,results,stop)
    if checked_strings(result,token):raise ValueError('credential in batch completion')
    if bounded_bytes(output/'COMPLETE.json',512000)!=json_bytes(result):raise ValueError('batch completion mismatch')
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch',type=Path);p.add_argument('--offline',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--base-url',required=True);p.add_argument('--model',required=True)
    p.add_argument('--select',action='append',type=int,default=[]);p.add_argument('--max-calls',type=int,required=True)
    p.add_argument('--timeout',type=int,default=90);p.add_argument('--max-tokens',type=int,default=512)
    p.add_argument('--structured-json-schema',action='store_true');p.add_argument('--disable-thinking',action='store_true');p.add_argument('--allow-plain-http',action='store_true');p.add_argument('--assert-approved-provider',action='store_true');p.add_argument('--verify',action='store_true')
    a=p.parse_args();provider=Provider(a.base_url,a.model,a.allow_plain_http,a.timeout,a.max_tokens,a.disable_thinking,a.structured_json_schema)
    kw=dict(token=os.getenv('EVIDENCE_AGENT_API_KEY'),assert_provider=a.assert_approved_provider)
    try:
        r=(verify(a.output,a.batch,a.offline,provider,a.select,a.max_calls,**kw) if a.verify else run(a.batch,a.offline,provider,a.select,a.max_calls,a.output,**kw))
        print(r['status'],'attempts:',r['attempt_count'],'selected:',r['selected_count'])
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,RecursionError) as e:raise SystemExit('batch API workbench incomplete: '+type(e).__name__) from None
if __name__=='__main__':main()
