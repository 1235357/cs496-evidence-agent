"""Local two-stage reviewed retrieval CLI.

Search exposes bounded candidate excerpts; review requires a caller-selected
receipt binding and explicit evidence judgments. No network or model calls.
"""
import argparse,json,math
from pathlib import Path
from response_contract import _unique
from support_session import run_session
from section_search import search
from operation_search import search as operation_search
from archive_sections import candidate_section
from retrieval_review import run as review_run,digest

def bounded_bytes(path,cap):
    if not path.is_file():raise ValueError('invalid input file')
    with path.open('rb') as f:data=f.read(cap+1)
    if len(data)>cap:raise ValueError('input file exceeds bound')
    return data

def invalid_constant(value):raise ValueError('non-finite JSON constant')

def finite_float(value):
    v=float(value)
    if not math.isfinite(v):raise ValueError('non-finite JSON number')
    return v

def read_json(path,cap=512000):
    return json.loads(bounded_bytes(path,cap).decode('utf-8'),object_pairs_hook=_unique,parse_constant=invalid_constant,parse_float=finite_float)

def confined(base,name,cap):
    if not isinstance(name,str) or not name or len(name)>1024 or chr(92) in name or ':' in name:raise ValueError('invalid file path')
    rel=Path(name)
    if rel.is_absolute() or '..' in rel.parts:raise ValueError('capture path must be relative')
    p=(base/rel).resolve()
    if not p.is_relative_to(base) or not p.is_file() or p.stat().st_size>cap:raise ValueError('file not within bounded manifest directory')
    return p

def load_manifest(path, *, include_manifest_sha256=False):
    import hashlib
    path=path.resolve();base=path.parent;raw_manifest=bounded_bytes(path,512000)
    m=json.loads(raw_manifest.decode('utf-8'),object_pairs_hook=_unique,parse_constant=invalid_constant,parse_float=finite_float)
    if not isinstance(m,dict) or set(m)!={'session','search'}:raise ValueError('invalid manifest fields')
    s=m['session'];spec=m['search']
    if not isinstance(s,dict) or set(s)!={'case_id','question','prediction','review','conflict'}:raise ValueError('invalid session fields')
    if not isinstance(spec,dict) or set(spec) not in ({'revision','registry_path','captures','limit','operation_description'},{'revision','registry_path','captures','limit','operation_description','release_context'}):raise ValueError('invalid search manifest')
    if 'release_context' in spec and type(spec['release_context']) is not bool:raise ValueError('invalid release context mode')
    if not isinstance(spec['captures'],list) or len(spec['captures'])>32:raise ValueError('bounded capture list required')
    registry=read_json(confined(base,spec['registry_path'],8_000_000),8_000_000)
    captures=[];total=0
    for r in spec['captures']:
        if not isinstance(r,dict) or set(r)!={'url','path'}:raise ValueError('invalid capture spec')
        p=confined(base,r['path'],8_000_000);raw=bounded_bytes(p,min(8_000_000,32_000_000-total));total+=len(raw)
        captures.append({'url':r['url'],'raw':raw})
    result=s,dict(revision=spec['revision'],registry=registry,captures=captures,limit=spec['limit'],operation_description=spec['operation_description'])
    if 'release_context' in spec:result[1]['release_context']=spec['release_context']
    return (*result,hashlib.sha256(raw_manifest).hexdigest()) if include_manifest_sha256 else result

def candidates(session,search_input):
    initial=run_session(dict(session,evidence=[]))
    if initial['status'] in ('ESCALATE','SCOPE_REVIEW_REQUIRED','SCOPE_CLARIFICATION_REQUIRED') or not isinstance(session.get('review'),dict):
        return {'schema':'retrieval-cli-candidates/v1','status':initial['status'],'case_id':initial['case_id'],'question_sha256':initial['question_sha256'],'receipt':None,'candidate_excerpts':[],'selection_template':None,'answer_approved':False}
    task=session['review']['task']
    kwargs=dict(question=session['question'],product=task['product'],version=task['document_edition'],revision=search_input['revision'],registry=search_input['registry'],captures=search_input['captures'],limit=search_input['limit'])
    if 'release_context' in search_input:kwargs['release_context']=search_input['release_context']
    desc=search_input['operation_description']
    if desc is None:r=search(**kwargs);lanes={'original':r}
    else:
        if not isinstance(desc,dict) or set(desc)!={'operation','operation_review'}:raise ValueError('invalid operation description')
        r=operation_search(**kwargs,**desc);lanes={k:r[k] for k in ('original','expanded')}
    rows=[]
    for lane,v in lanes.items():
        for i,c in enumerate(v['ranked']):
            raw=next(x['raw'] for x in search_input['captures'] if x['url']==c['url'])
            sec=candidate_section(raw,url=c['url'],anchor=c['anchor'],registry=search_input['registry'],revision=search_input['revision'])
            if sec['status']!='CANDIDATE_SECTION' or sec['text_sha256']!=c['text_sha256']:raise ValueError('candidate identity drift')
            item=dict({k:c[k] for k in ('url','anchor','text_sha256','capture_blob')},lane=lane,review=None)
            registry_row=next((x for x in search_input['registry']['rows'] if x.get('url')==c['url']),{})
            kind=registry_row.get('source_kind')
            rows.append({'rank':i+1,'title':c['title'],'excerpt':sec['text'],'selection_item':item,'source_kind_caller_metadata':kind if isinstance(kind,str) else None,'source_authenticity_verified':False,'candidate_only':True})
            if 'release_context_lane' in c:rows[-1].update(release_context_lane=c['release_context_lane'],heading_ancestry=c['heading_ancestry'],section_applicability_verified=False)
    template={'case_id':session['case_id'],'question_sha256':initial['question_sha256'],'scope_review_sha256':digest(session['review']),'trace_sha256':r['trace_sha256'],'items':[]}
    status='EVIDENCE_REVIEW_REQUIRED' if rows else 'CLARIFY_DOCUMENT_EDITION' if task['document_edition'] is None else 'NO_MATCHING_LOCAL_SECTIONS'
    return {'schema':'retrieval-cli-candidates/v1','status':status,'case_id':session['case_id'],'question_sha256':initial['question_sha256'],'receipt':r,'candidate_excerpts':rows,'selection_template':template if rows else None,'answer_approved':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['search','review']);p.add_argument('manifest',type=Path);p.add_argument('--judgment',type=Path)
    a=p.parse_args()
    try:
        session,si=load_manifest(a.manifest)
        if a.mode=='search':
            if a.judgment is not None:raise ValueError('search does not accept judgments')
            result=candidates(session,si)
        else:
            if a.judgment is None:raise ValueError('explicit review judgment required')
            j=read_json(a.judgment)
            if not isinstance(j,dict) or set(j)!={'selection','preconditions','draft_review'}:raise ValueError('invalid judgment')
            result=review_run(session=session,search_input=si,**j)
        print(json.dumps(result,indent=2,ensure_ascii=False))
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:raise SystemExit('invalid retrieval CLI input: '+str(e)) from None
if __name__=='__main__': main()
