"""Offline batch triage of explicitly reviewed manifests; no provider requests."""
import argparse,hashlib,json,re
from html import escape
from pathlib import Path
from api_workbench import plan
from case_workbench import json_bytes,MAX_OUTPUT
from retrieval_cli import load_manifest,read_json,confined,bounded_bytes,invalid_constant,finite_float
from response_contract import _unique
from retrieval_review import digest
from reviewer_handoff import render

MAX_CASES=16
MAX_TOTAL=32_000_000

def prepare(batch_path):
    base=batch_path.resolve().parent
    raw=bounded_bytes(batch_path,512000)
    spec=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique,parse_constant=invalid_constant,parse_float=finite_float)
    if not isinstance(spec,dict) or set(spec)!={'cases'} or not isinstance(spec['cases'],list) or not 1<=len(spec['cases'])<=MAX_CASES:
        raise ValueError('bounded cases list required')
    files={};rows=[];seen=set();total=0
    for n,item in enumerate(spec['cases'],1):
        folder=f'case-{n:02d}'
        if not isinstance(item,dict) or set(item)!={'manifest','judgment','role_judgment'}:
            raise ValueError('invalid batch entry')
        try:
            s,i,msha=load_manifest(confined(base,item['manifest'],512000),include_manifest_sha256=True)
            j=read_json(confined(base,item['judgment'],512000))
            r=read_json(confined(base,item['role_judgment'],512000)) if item['role_judgment'] is not None else None
            if not isinstance(j,dict) or (item['role_judgment'] is not None and not isinstance(r,dict)):
                raise ValueError('review judgments must be objects')
            h,payload=plan(s,i,j,r)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError):
            rows.append({'ordinal':n,'status':'INVALID_INPUT','case_id':None,'model_request_planned':False})
            continue
        cid=h['case_id']
        if cid in seen:raise ValueError('duplicate case identity in batch')
        seen.add(cid)
        identity={'manifest_sha256':msha,'judgment_sha256':digest(j),
                  'role_judgment_sha256':digest(r) if r is not None else None,
                  'captures':[{'url':c['url'],'sha256':hashlib.sha256(c['raw']).hexdigest()} for c in i['captures']]}
        row={'ordinal':n,'case_id':cid,'status':'BLOCKED_SCOPE_MISMATCH' if h['scope_mismatch'] else h['status'],
             'model_request_planned':payload is not None,'payload_sha256':digest(payload) if payload is not None else None,
             'handoff_trace_sha256':h['trace_sha256'],'input':identity,'review_path':folder+'/handoff.html'}
        case_files={folder+'/handoff.json':json_bytes(h),folder+'/handoff.html':render(h).encode('utf-8')}
        size=sum(map(len,case_files.values()))
        if size>MAX_OUTPUT or total+size>MAX_TOTAL:raise ValueError('batch output exceeds limit')
        total+=size;files.update(case_files);rows.append(row)
    def e(x):return escape(str(x),quote=True)
    body=''.join('<tr><th scope="row">'+e(x['ordinal'])+'</th><td>'+e(x['case_id'] or 'Unknown')+'</td><td>'+e(x['status'])+'</td><td>'+('Candidate' if x['model_request_planned'] else 'Stopped')+'</td><td>'+('<a href="'+e(x['review_path'])+'">Review case '+e(x['ordinal'])+'</a>' if 'review_path' in x else 'Input invalid')+'</td></tr>' for x in rows)
    summary={'schema':'private-batch-review/v1','batch_manifest_sha256':hashlib.sha256(raw).hexdigest(),'cases':rows,
             'count':len(rows),'invalid':sum(x['status']=='INVALID_INPUT' for x in rows),
             'eligible_for_draft_plan':sum(x['model_request_planned'] for x in rows),'provider_requests_attempted':0,
             'answer_approved':False,'publication_approved':False,'device_verified':False}
    files['summary.json']=json_bytes(summary)
    files['index.html']=('''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Private case review queue</title><style>body{margin:0;background:#f5f8fa;color:#172a36;font:1rem/1.5 system-ui,sans-serif}main{max-width:80rem;margin:auto;padding:clamp(1rem,3vw,2rem)}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;background:white}caption{text-align:left;font-weight:bold;padding:.5rem}th,td{text-align:left;vertical-align:top;padding:.75rem;border-bottom:1px solid #b9ccd5;overflow-wrap:anywhere}thead{background:#e1eef3}a:focus-visible,.scroll:focus-visible{outline:3px solid #a34b19;outline-offset:2px}</style></head><body><main><h1>Private case review queue</h1><p>Offline planning only. Zero provider requests; not approved advice or published revisions.</p><div class="scroll" role="region" aria-label="Case review table" tabindex="0"><table><caption>Review status by case</caption><thead><tr><th scope="col">No.</th><th scope="col">Case ID</th><th scope="col">Status</th><th scope="col">Draft planning</th><th scope="col">Details</th></tr></thead><tbody>'''+body+'</tbody></table></div></main></body></html>\n').encode('utf-8')
    receipt={'schema':'private-batch-review-complete/v1','summary_sha256':hashlib.sha256(files['summary.json']).hexdigest(),
             'files':{k:{'sha256':hashlib.sha256(v).hexdigest(),'bytes':len(v)} for k,v in sorted(files.items())},
             'provider_requests_attempted':0,'answer_approved':False,'publication_approved':False}
    files['COMPLETE.json']=json_bytes(receipt)
    if sum(map(len,files.values()))>MAX_TOTAL:raise ValueError('batch output exceeds limit')
    return files,summary

def write(directory,files):
    if not isinstance(files,dict) or 'COMPLETE.json' not in files or any(
        not isinstance(name,str) or not re.fullmatch(r'(?:summary\.json|index\.html|COMPLETE\.json|case-(?:0[1-9]|1[0-6])/handoff\.(?:json|html))',name)
        or not isinstance(data,bytes) for name,data in files.items()):
        raise ValueError('invalid batch output members')
    if sum(map(len,files.values()))>MAX_TOTAL:raise ValueError('batch output exceeds limit')
    directory.mkdir(exist_ok=False)
    for name,data in files.items():
        if name=='COMPLETE.json':continue
        p=directory/name
        if p.parent!=directory:p.parent.mkdir(exist_ok=True)
        with p.open('xb') as f:f.write(data)
    with (directory/'COMPLETE.json').open('xb') as f:f.write(files['COMPLETE.json'])

def verify(directory,batch_path):
    expected,summary=prepare(batch_path)
    if not directory.is_dir() or directory.is_symlink():raise ValueError('invalid batch output directory')
    seen=set()
    expected_dirs={str(Path(n).parent) for n in expected if '/' in n}
    for p in directory.iterdir():
        if p.is_symlink():raise ValueError('unexpected symlink')
        if p.is_dir():
            if p.name not in expected_dirs:raise ValueError('unexpected batch directory')
            for member in p.iterdir():
                if member.is_symlink() or not member.is_file():raise ValueError('unexpected batch member')
                seen.add(p.name+'/'+member.name)
        elif p.is_file():seen.add(p.name)
        else:raise ValueError('unexpected batch member')
    if seen!=set(expected):raise ValueError('batch member set mismatch')
    for name,data in expected.items():
        if bounded_bytes(directory/name,len(data))!=data:raise ValueError('batch output mismatch')
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    try:
        if a.verify:summary=verify(a.output,a.batch)
        else:
            files,summary=prepare(a.batch)
            write(a.output,files)
        print('Reviewed:',summary['count'],'invalid:',summary['invalid'],'draft plans:',summary['eligible_for_draft_plan'],'provider attempts: 0')
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit('batch review incomplete: '+str(e)) from None
if __name__=='__main__':main()
