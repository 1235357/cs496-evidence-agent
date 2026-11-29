"""Two-stage private local evidence workbench. No network, inference or approval."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from retrieval_cli import load_manifest, read_json, candidates
from retrieval_view import render as render_candidates
from reviewer_handoff import build as build_handoff, render as render_handoff
from version_role_review import inspect as inspect_roles
from retrieval_review import digest

MAX_OUTPUT = 16_000_000

def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode('utf-8')

def prepare(stage, session, search_input, *, judgment=None, role_judgment=None):
    if stage == 'inspect':
        if judgment is not None or role_judgment is not None:
            raise ValueError('inspect does not accept judgments')
        c = candidates(session, search_input)
        roles = inspect_roles(session['question'], session['case_id'])
        files={'candidates.json':json_bytes(c), 'role-candidates.json':json_bytes(roles),
               'review.html':render_candidates(session, search_input).encode('utf-8'),
               'role-template.json':json_bytes({k:roles[k] for k in ('case_id','question_sha256','mentions_sha256')}|{'review':None,'assignments':[]})}
        if c['selection_template'] is not None:
            files['selection-template.json']=json_bytes({'selection':c['selection_template'],'preconditions':None,'draft_review':None})
        files['START_HERE.txt']=("Private local inspection; not approved. Open review.html. If no selection template exists, resolve the scope/status first.\n"
            "Templates are incomplete and do not constitute judgments. Inspect exact lanes/ordinals and use review_selection.py and review_version_roles.py or prepare a separate explicit judgment.\n"
            "Run case_workbench.py review ORIGINAL_MANIFEST --judgment NEW_EVIDENCE_JUDGMENT [--version-role-judgment NEW_ROLE_JUDGMENT] --output NEW_DIRECTORY.\n"
            "Keep the original manifest and source captures; use a new output directory. Never publish private output.\n").encode('utf-8')
        return files,c['status']
    if stage != 'review' or not isinstance(judgment,dict):
        raise ValueError('review requires an explicit separate evidence judgment')
    if role_judgment is not None and not isinstance(role_judgment,dict):
        raise ValueError('explicit role judgment must be an object')
    h = build_handoff(session,search_input,judgment=judgment,role_judgment=role_judgment)
    return {'handoff.json':json_bytes(h),'handoff.html':render_handoff(h).encode('utf-8')}, h['status']

def write_bundle(directory, files, *, stage, status, input_identity):
    # All bytes are generated and bounded before creating an exclusive directory.
    # Completion receipt is written last; a partial filesystem failure has no
    # successful receipt and must never be treated as a completed bundle.
    if not files or any(not isinstance(k,str) or Path(k).name!=k or k=='COMPLETE.json' or not isinstance(v,bytes) for k,v in files.items()):
        raise ValueError('invalid bundle members')
    if sum(map(len,files.values()))>MAX_OUTPUT:raise ValueError('output exceeds workbench limit')
    receipt={'schema':'private-case-workbench/v1','stage':stage,'status':status,
             'input':input_identity,'files':{k:{'sha256':hashlib.sha256(v).hexdigest(),'bytes':len(v)} for k,v in sorted(files.items())},
             'network_called':False,'model_inference_performed':False,'answer_approved':False,'publication_approved':False,'device_verified':False}
    receipt_bytes=json_bytes(receipt)
    if sum(map(len,files.values()))+len(receipt_bytes)>MAX_OUTPUT:raise ValueError('output exceeds workbench limit')
    directory.mkdir(exist_ok=False)
    for k,v in files.items():
        with (directory/k).open('xb') as f:f.write(v)
    with (directory/'COMPLETE.json').open('xb') as f:f.write(receipt_bytes)
    return receipt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['inspect','review']);p.add_argument('manifest',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--judgment',type=Path);p.add_argument('--version-role-judgment',type=Path)
    a=p.parse_args()
    try:
        s,i,msha=load_manifest(a.manifest,include_manifest_sha256=True)
        j=read_json(a.judgment) if a.judgment else None
        v=read_json(a.version_role_judgment) if a.version_role_judgment else None
        if a.judgment and not isinstance(j,dict):raise ValueError('evidence judgment object required')
        if a.version_role_judgment and not isinstance(v,dict):raise ValueError('version role judgment object required')
        files,status=prepare(a.stage,s,i,judgment=j,role_judgment=v)
        identity={'manifest_sha256':msha,'case_id':s['case_id'],'question_sha256':hashlib.sha256(s['question'].encode('utf-8')).hexdigest(),'registry_sha256':digest(i['registry']),'evidence_judgment_sha256':digest(j) if j is not None else None,'version_role_judgment_sha256':digest(v) if v is not None else None,'captures':[{'url':x['url'],'sha256':hashlib.sha256(x['raw']).hexdigest()} for x in i['captures']]}
        receipt=write_bundle(a.output,files,stage=a.stage,status=status,input_identity=identity)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit('workbench incomplete: '+str(e)) from None
    # The completion marker is authoritative even when stdout is unavailable.
    try:sys.stdout.buffer.write(json_bytes(receipt));sys.stdout.buffer.flush()
    except OSError:print('bundle completed; stdout unavailable; verify COMPLETE.json',file=sys.stderr)

if __name__=='__main__':main()
