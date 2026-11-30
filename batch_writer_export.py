"""Export explicitly selected eligible editorial candidate from verified offline batch."""
from pathlib import Path
from batch_review import verify as verify_batch
from retrieval_cli import load_manifest,read_json,confined,bounded_bytes
from legacy_patch import build,archive,verify
from target_uri_patch import build as build_target_uri
from target_uri_handoff import TARGET_STOP
from hashlib import sha256
import json
from retrieval_review import digest
MAX_ZIP=16_000_000

def export(batch_path,batch_directory,ordinal):
    if type(ordinal) is not int or not 1<=ordinal<=16:raise ValueError('explicit single ordinal required')
    summary=verify_batch(batch_directory,batch_path)
    matches=[x for x in summary['cases'] if x['ordinal']==ordinal]
    if len(matches)!=1 or matches[0]['status'] not in ('EDITORIAL_LEGACY_REFERENCE_REVIEW_REQUIRED',TARGET_STOP) or matches[0]['model_request_planned']:raise ValueError('ordinal not eligible for bound candidate export')
    row=matches[0]
    raw=bounded_bytes(batch_path,512000)
    if sha256(raw).hexdigest()!=summary['batch_manifest_sha256']:raise ValueError('batch manifest drift')
    spec=json.loads(raw.decode())
    base=batch_path.resolve().parent;item=spec['cases'][ordinal-1]
    s,i,msha=load_manifest(confined(base,item['manifest'],512000),include_manifest_sha256=True)
    j=read_json(confined(base,item['judgment'],512000))
    v=read_json(confined(base,item['role_judgment'],512000)) if item['role_judgment'] is not None else None
    identity={'manifest_sha256':msha,'judgment_sha256':digest(j),'role_judgment_sha256':digest(v) if v is not None else None,'captures':[{'url':c['url'],'sha256':sha256(c['raw']).hexdigest()} for c in i['captures']]}
    if identity!=row['input']:raise ValueError('batch case input drift')
    writer=build_target_uri if row['status']==TARGET_STOP else build
    files,r=writer(s,i,j,v)
    if r['handoff_trace_sha256']!=row['handoff_trace_sha256']:raise ValueError('batch handoff drift')
    blob=archive(files)
    if len(blob)>MAX_ZIP:raise ValueError('export archive exceeds limit')
    verify(blob,files)
    return blob,{'schema':'private-batch-writer-export/v1','ordinal':ordinal,'case_id':row['case_id'],'batch_manifest_sha256':summary['batch_manifest_sha256'],'handoff_trace_sha256':row['handoff_trace_sha256'],'zip_sha256':sha256(blob).hexdigest(),'publication_approved':False}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('batch',type=Path);p.add_argument('--review',required=True,type=Path);p.add_argument('--ordinal',required=True,type=int);p.add_argument('--output',required=True,type=Path);p.add_argument('--verify',action='store_true');a=p.parse_args()
    blob,receipt=export(a.batch,a.review,a.ordinal)
    if a.verify:
        if bounded_bytes(a.output,MAX_ZIP)!=blob:raise ValueError('export archive mismatch')
    else:
        with a.output.open('xb') as f:f.write(blob)
    print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
