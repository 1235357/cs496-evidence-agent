"""Bind the bounded callback editorial check to a freshly reviewed evidence capture."""
import hashlib,re
from archive_sections import candidate_section
from retrieval_review import digest
from reviewer_handoff import build
from return_consistency import DirectNodes
from callback_consistency import analyze

SCOPES={
 'GET_ACTIVE_PROFILE':('getactiveprofile','examplecode','com.symbol.datawedge.api.RESULT_GET_ACTIVE_PROFILE'),
 'GET_SCANNER_STATUS':('getscannerstatus','receivequeryresults','com.symbol.datawedge.api.RESULT_SCANNER_STATUS'),
}

def sha(data):return hashlib.sha256(data).hexdigest()

def analyze_handoff(h,search):
    # Internal helper; authoritative run rebuilds the source handoff.
    result={'schema':'callback-review-handoff/v1','case_id':h['case_id'],'handoff_trace_sha256':h['trace_sha256'],
            'status':'REVIEW_REQUIRED','binding':None,'diagnostic':None,'code':None,'code_raw_sha256':None,'source_authenticity_verified':False,
            'compiler_run':False,'device_verified':False,'publication_approved':False,'automatic_patch':False}
    def finish():
        result['trace_sha256']=digest(result)
        return result
    if h['trace_sha256']!=digest({k:v for k,v in h.items() if k!='trace_sha256'}):
        raise ValueError('handoff identity mismatch')
    scope=h.get('scope') or {}
    if h['status']!='DRAFT_REVIEW_REQUIRED' or not h.get('decision_trace_sha256') or h['scope_mismatch'] or scope.get('product')!='datawedge' or scope.get('intent')!='DOCUMENT_FACT':return finish()
    edition=scope.get('document_edition');op=scope.get('operation')
    if not isinstance(edition,str) or not re.fullmatch(r'[0-9]+\.[0-9]+',edition) or not isinstance(op,str):return finish()
    matches=[(k,v) for k,v in SCOPES.items() if re.fullmatch(re.escape(k)+r' callback result source',op)]
    if len(matches)!=1 or len(h['selected_passages'])!=1:return finish()
    _,(slug,anchor,expected_key)=matches[0]
    url=f'https://techdocs.zebra.com/datawedge/{edition.replace(".","-")}/guide/api/{slug}/'
    p=h['selected_passages'][0];b=p['binding']
    if (b.get('url'),b.get('anchor'),b.get('lane'),b.get('review'))!=(url,anchor,'original','CALLER_REVIEW_ASSERTED'):return finish()
    captures=[x['raw'] for x in search['captures'] if x['url']==url and sha(x['raw'])==b['raw_sha256']]
    if len(captures)!=1:return finish()
    raw=captures[0]
    section=candidate_section(raw,url=url,anchor=anchor,registry=search['registry'],revision=search['revision'])
    if section['status']!='CANDIDATE_SECTION' or any(section[k]!=b[k] for k in ('text_sha256','capture_blob')) or section['text']!=p['excerpt']:return finish()
    parser=DirectNodes(raw.decode('utf-8'),(anchor,));parser.feed(parser.raw);parser.close()
    if parser.invalid or parser.container_count!=1 or parser.closed_container!=1 or parser.counts[anchor]!=1 or parser.pending is not None:return finish()
    pre=[x for x in parser.nodes[anchor] if x['tag']=='pre']
    if len(pre)!=1:return finish()
    code=pre[0]['text'];diagnostic=analyze(code)
    if diagnostic['result_key']!=expected_key:return finish()
    result.update(status=diagnostic['status'],binding=dict(b),diagnostic=diagnostic,code=code,code_raw_sha256=pre[0]['raw_sha256'])
    return finish()

def run(session,search,judgment,role_judgment=None):
    return analyze_handoff(build(session,search,judgment=judgment,role_judgment=role_judgment),search)

def main():
    import argparse
    from pathlib import Path
    from retrieval_cli import load_manifest,read_json,bounded_bytes
    from case_workbench import json_bytes
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--judgment',required=True,type=Path)
    p.add_argument('--version-role-judgment',type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    s,i=load_manifest(a.manifest)
    j=read_json(a.judgment)
    r=read_json(a.version_role_judgment) if a.version_role_judgment else None
    row=run(s,i,j,r)
    data=json_bytes(row)
    if not a.verify:
        with a.output.open('xb') as f:f.write(data)
    if bounded_bytes(a.output,len(data))!=data:raise ValueError('callback review receipt differs from recomputed input')
    print(row['status'])

if __name__=='__main__':main()
