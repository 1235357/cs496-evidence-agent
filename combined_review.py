"""Single private, reviewed-case handoff to the pinned offline planner."""
import argparse
import json
from pathlib import Path
import subprocess
from case_workbench import json_bytes, write_bundle
from planner_input import build as build_input
from planner_replay import replay, sha, UPSTREAM_COMMIT, UPSTREAM_HASHES
from retrieval_cli import load_manifest, read_json
from retrieval_review import digest
from reviewer_handoff import build as build_review, render

def prepare(session, search_input, judgment, role_judgment, upstream_dir):
    if not isinstance(judgment, dict):
        raise ValueError('explicit evidence judgment required')
    if role_judgment is not None and not isinstance(role_judgment, dict):
        raise ValueError('explicit role judgment must be an object')
    h = build_review(session, search_input, judgment=judgment, role_judgment=role_judgment)
    if h['scope_mismatch']:
        raise ValueError('reviewed version role conflicts with scope; resolve before planning')
    # The existing explicit passage selection is the only URL selection.
    # Do not consult the topic router or select ranked but unreviewed candidates.
    urls = list(dict.fromkeys(p['binding']['url'] for p in h['selected_passages']))
    if not 1 <= len(urls) <= 2:
        raise ValueError('combined planner requires one or two explicitly reviewed source URLs')
    inp = build_input(session, search_input, urls, judgment)
    out = replay(inp, upstream_dir)
    bindings = [p['binding'] for p in h['selected_passages']]
    link = {'schema':'combined-reviewed-plan/v1','case_id':h['case_id'],
            'question_sha256':h['question_sha256'],'review_trace_sha256':h['trace_sha256'],
            'retrieval_trace_sha256':h['retrieval_trace_sha256'],
            'decision_trace_sha256':h['decision_trace_sha256'],
            'review_status':h['status'],'planner_status':out['state'],
            'planner_input_sha256':sha(json_bytes(inp)),'planner_output_sha256':sha(json_bytes(out)),
            'source_urls_from_reviewed_passages':urls,'selected_section_bindings':bindings,
            'scope_mismatch':False,'source_applicability_reviewed':False,
            'answer_approved':False,'publication_approved':False,'device_verified':False}
    files={'handoff.json':json_bytes(h),'handoff.html':render(h).encode(),
           'planner-input.json':json_bytes(inp),'planner-output.json':json_bytes(out),
           'alignment.json':json_bytes(link)}
    return files, h, out

def run(manifest, judgment, role_judgment, upstream_dir, output_dir):
    session, si, manifest_sha = load_manifest(manifest, include_manifest_sha256=True)
    files,h,out = prepare(session,si,judgment,role_judgment,upstream_dir)
    identity={'case_id':session['case_id'],'question_sha256':h['question_sha256'],
              'manifest_sha256':manifest_sha,'registry_sha256':digest(si['registry']),
              'evidence_judgment_sha256':digest(judgment),
              'version_role_judgment_sha256':digest(role_judgment) if role_judgment is not None else None,
              'captures':[{'url':c['url'],'sha256':sha(c['raw'])} for c in si['captures']],
              'upstream_commit':UPSTREAM_COMMIT,'upstream_files':UPSTREAM_HASHES}
    return write_bundle(output_dir,files,stage='combined-reviewed-plan',status='REVIEWED_WORKFLOW_CLARIFICATION_REQUIRED',input_identity=identity)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--judgment',type=Path,required=True)
    p.add_argument('--version-role-judgment',type=Path)
    p.add_argument('--upstream-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    try:
        j=read_json(a.judgment)
        v=read_json(a.version_role_judgment) if a.version_role_judgment else None
        if a.version_role_judgment and not isinstance(v,dict):
            raise ValueError('explicit role judgment object required')
        receipt=run(a.manifest,j,v,a.upstream_dir,a.output)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError,subprocess.TimeoutExpired) as exc:
        raise SystemExit('combined review incomplete: '+str(exc)) from None
    print(json.dumps(receipt,indent=2))

if __name__=='__main__': main()
