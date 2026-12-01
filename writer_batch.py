"""One-command offline review-to-editorial-candidate bundle, never publishes or calls a model."""
import argparse,hashlib,html,io,json,tempfile,zipfile
from pathlib import Path
from batch_review import prepare as prepare_review,write as write_review
from batch_writer_export import export
from legacy_reference import LEGACY_STOP
from target_uri_handoff import TARGET_STOP
from case_workbench import json_bytes
from retrieval_cli import bounded_bytes

MAX_TOTAL=48_000_000
def sha(b):return hashlib.sha256(b).hexdigest()

def build(batch):
    files,summary=prepare_review(batch)
    result={'review/'+k:v for k,v in files.items()}
    rows=[]
    with tempfile.TemporaryDirectory(prefix='writer-batch-') as tmp:
        reviewed=Path(tmp)/'review';write_review(reviewed,files)
        for case in summary['cases']:
            n=case['ordinal'];status=case['status'];row={'ordinal':n,'case_id':case['case_id'],'review_status':status,'handoff_trace_sha256':case.get('handoff_trace_sha256'),'candidate_status':'NOT_ELIGIBLE'}
            if case.get('review_path'):
                row['evidence_path']='review/'+case['review_path']
                handoff=json.loads(files[f'case-{n:02d}/handoff.json'])
                scope=handoff.get('scope') or {}
                row['product']=scope.get('product')
                row['document_edition']=scope.get('document_edition')
            if status in (LEGACY_STOP,TARGET_STOP) and not case['model_request_planned']:
                try:blob,receipt=export(batch,reviewed,n)
                except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError):
                    row['candidate_status']='CANDIDATE_EXPORT_FAILED'
                else:
                    name=f'candidate-{n:02d}.zip';view=f'candidate-{n:02d}.html'
                    with zipfile.ZipFile(io.BytesIO(blob)) as z:
                        review=z.read('review.html')
                        patch_receipt=json.loads(z.read('COMPLETE.json'))
                    if status==TARGET_STOP:
                        b=patch_receipt['binding']; target=b['url']+'#'+b['anchor']
                    else:target=patch_receipt['evidence']['source_url']
                    if sum(map(len,result.values()))+len(blob)+len(review)>MAX_TOTAL:raise ValueError('delivery output exceeds limit')
                    result[name]=blob;result[view]=review
                    row.update(candidate_status='EDITORIAL_REVIEW_REQUIRED',zip_path=name,review_path=view,review_fragment='target-uri-change' if status==TARGET_STOP else None,zip_sha256=receipt['zip_sha256'],target_section=target)
            rows.append(row)
    def e(x):return html.escape(str(x),quote=True)
    def render_row(r):
        evidence='<a href="'+e(r['evidence_path'])+'">Evidence review</a>' if 'evidence_path' in r else 'No reviewed evidence'
        target='<a href="'+e(r['review_path']+('#'+r['review_fragment'] if r.get('review_fragment') else ''))+'">'+'Review candidate at '+e(r['target_section'])+'</a>' if 'target_section' in r else 'No candidate target'
        download='<a href="'+e(r['zip_path'])+'">Download ZIP</a>' if 'zip_path' in r else 'No candidate generated'
        return '<tr><th scope="row">'+str(r['ordinal'])+'</th><td>'+e(r['case_id'] or 'Unknown')+'</td><td>'+e(r.get('product') or 'Unknown')+' / '+e(r.get('document_edition') or 'Unknown')+'</td><td>'+e(r['review_status'])+'</td><td>'+target+'</td><td>'+e(r['candidate_status'])+'</td><td>'+evidence+' · '+download+'</td></tr>'
    body=''.join(render_row(r) for r in rows)
    result['index.html']=('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Private documentation writer queue</title><style>body{margin:0;color:#172a36;background:#f5f8fa;font:1rem/1.5 system-ui,sans-serif}main{max-width:80rem;margin:auto;padding:clamp(1rem,3vw,2rem)}.scroll{overflow:auto;max-height:70vh;scroll-padding-top:4rem}table{width:100%;min-width:64rem;border-collapse:collapse;background:white}caption{text-align:left;font-weight:bold}th,td{text-align:left;vertical-align:top;padding:.75rem;border-bottom:1px solid #b9ccd5;overflow-wrap:anywhere}thead th{background:#e1eef3;position:sticky;top:0;z-index:1}a:focus-visible,.scroll:focus-visible{outline:3px solid #a34b19;outline-offset:2px}</style><main><h1>Private documentation writer queue</h1><p>Candidate generation only. No model request, vendor publication or device validation.</p><p><a href="review/index.html">Open evidence review queue</a></p><div class="scroll" role="region" aria-label="Editorial candidates" tabindex="0"><table><caption>Review and export status by case</caption><thead><tr><th scope="col">No.</th><th scope="col">Case ID</th><th scope="col">Product / edition</th><th scope="col">Evidence review</th><th scope="col">Target documentation section (candidate)</th><th scope="col">Candidate status</th><th scope="col">Actions</th></tr></thead><tbody>'''+body+'</tbody></table></div></main></html>\n').encode()
    report={'schema':'private-writer-batch/v2','batch_manifest_sha256':summary['batch_manifest_sha256'],'status':'COMPLETED_WITH_FAILURES' if any(r['candidate_status']=='CANDIDATE_EXPORT_FAILED' or r['review_status']=='INVALID_INPUT' for r in rows) else 'CANDIDATE_WORKFLOW_COMPLETED','cases':rows,'provider_requests_attempted':0,'publication_approved':False,'device_verified':False,'full_page_verified':False}
    result['summary.json']=json_bytes(report)
    receipt={'schema':'private-writer-batch-complete/v1','summary_sha256':sha(result['summary.json']),'files':{k:{'sha256':sha(v),'bytes':len(v)} for k,v in sorted(result.items())},'publication_approved':False}
    result['COMPLETE.json']=json_bytes(receipt)
    if sum(map(len,result.values()))>MAX_TOTAL:raise ValueError('delivery output exceeds limit')
    return result,report

def write(batch,output):
    files,report=build(batch)
    output.mkdir(exist_ok=False)
    for name,data in files.items():
        if name=='COMPLETE.json':continue
        p=output/name;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(data)
    with (output/'COMPLETE.json').open('xb') as f:f.write(files['COMPLETE.json'])
    return report

def verify(batch,output):
    files,report=build(batch)
    if not output.is_dir() or output.is_symlink():raise ValueError('invalid output directory')
    expected_dirs={p.as_posix() for name in files for p in Path(name).parents if p.as_posix()!='.'}
    seen=set();dirs=set()
    for p in output.rglob('*'):
        name=p.relative_to(output).as_posix()
        if p.is_symlink():raise ValueError('unexpected symlink')
        if p.is_dir():dirs.add(name)
        elif p.is_file():seen.add(name)
        else:raise ValueError('unexpected output member')
    if seen!=set(files) or dirs!=expected_dirs:raise ValueError('output members differ')
    for name,data in files.items():
        if bounded_bytes(output/name,len(data))!=data:raise ValueError('output differs')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('batch',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--all-eligible',action='store_true',required=True);p.add_argument('--verify',action='store_true');a=p.parse_args()
    if not a.verify:write(a.batch,a.output)
    r=verify(a.batch,a.output)
    print(r['status'],sum(x['candidate_status']=='EDITORIAL_REVIEW_REQUIRED' for x in r['cases']),'candidate(s)')
if __name__=='__main__':main()
