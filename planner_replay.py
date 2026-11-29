"""Replay the exact pinned upstream offline planner and write a private receipt."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from case_workbench import json_bytes, write_bundle
from planner_input import build
from retrieval_cli import bounded_bytes, load_manifest, read_json
from retrieval_review import digest

UPSTREAM_COMMIT = '29c75f27a91aa74deb67be6be138311a9fbd0a4c'
UPSTREAM_HASHES = {
    'guidance-planner.js': 'a00644ae09cf3b4c10a933e542cc9defa17b0dff9086940437e1e01d3b1251c5',
    'answer-strategies.js': 'be00b08312d9840303bb98d4836cf7dca74f13f77ec194eec62057cea1896321',
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def replay(plan_input, upstream_dir):
    """Execute only pinned bytes copied to an isolated temporary directory."""
    sources = {name: bounded_bytes(upstream_dir / name, 512000) for name in UPSTREAM_HASHES}
    if {k: sha(v) for k, v in sources.items()} != UPSTREAM_HASHES:
        raise ValueError('upstream source digest mismatch')
    node = shutil.which('node')
    if not node:
        raise ValueError('Node.js unavailable')
    with tempfile.TemporaryDirectory(prefix='offline-planner-') as tmp:
        root = Path(tmp)
        for name, raw in sources.items():
            (root / name).write_bytes(raw)
        command = "const fs=require('node:fs');const p=require('./guidance-planner.js');const x=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(p.prepare(x)));"
        result = subprocess.run([node, '-e', command], input=json_bytes(plan_input),
                                capture_output=True, timeout=10, cwd=root,
                                env={'PATH': os.defpath, 'LANG':'C.UTF-8'}, check=False)
    if result.returncode or len(result.stdout) > 512000:
        raise ValueError('upstream planner did not return bounded successful output')
    output = json.loads(result.stdout.decode('utf-8'))
    verify_output(plan_input, output)
    return output

def verify_output(plan_input, output):
    if not isinstance(output, dict) or output.get('schema') != 'zebra-answer-plan/v1':
        raise ValueError('invalid upstream plan schema')
    for k in ('case_id', 'question', 'product', 'version', 'version_context', 'source_urls', 'action'):
        if output.get(k) != plan_input[k]:
            raise ValueError('upstream identity mismatch: ' + k)
    expected_clarification = []
    context = plan_input['version_context']
    if context['installed_version_relevant'] and not context['reported_installed_version']:
        expected_clarification.append('What exact software version or build is installed?')
    if context['target_configuration_state'] == 'undecided':
        expected_clarification.append('Which target devices, Android versions, and software configurations are you considering?')
    expected_clarification.append('Confirm that the selected TechDocs articles apply to the reported setup or intended task.')
    if (output.get('state') != 'clarification_required'
        or output.get('source_selection') != 'user_selected'
        or output.get('source_applicability') != 'unreviewed'
        or output.get('installed_version_verified') is not False
        or output.get('global_pattern_validated') is not False
        or output.get('clarification') != expected_clarification):
        raise ValueError('unexpected upstream decision or approval state')

def run(manifest, upstream_dir, source_urls, output_dir, judgment=None):
    s, si, manifest_sha = load_manifest(manifest, include_manifest_sha256=True)
    inp = build(s, si, source_urls, judgment)
    out = replay(inp, upstream_dir)
    captured = [{'url':x['url'],'sha256':sha(x['raw'])} for x in si['captures']]
    selected = [{'url':url,'capture_status':'LOCALLY_CAPTURED' if any(x['url']==url for x in captured) else 'NOT_CAPTURED',
                 'matching_capture_sha256':[x['sha256'] for x in captured if x['url']==url]} for url in inp['source_urls']]
    identity = {'case_id':s['case_id'],'question_sha256':sha(s['question'].encode()),
                'manifest_sha256':manifest_sha,'registry_sha256':digest(si['registry']),
                'judgment_sha256':digest(judgment) if judgment is not None else None,
                'captures':captured,'selected_urls':selected,
                'upstream_commit':UPSTREAM_COMMIT,'upstream_files':UPSTREAM_HASHES}
    return write_bundle(output_dir, {'planner-input.json':json_bytes(inp),'planner-output.json':json_bytes(out)},
                        stage='offline-planner-replay',status=out['state'],input_identity=identity)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--upstream-dir',type=Path,required=True)
    p.add_argument('--source-url',action='append',required=True)
    p.add_argument('--judgment',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    try:
        j=read_json(a.judgment) if a.judgment else None
        if a.judgment and not isinstance(j,dict):
            raise ValueError('explicit judgment object required')
        result=run(a.manifest,a.upstream_dir,a.source_url,a.output,j)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError,subprocess.TimeoutExpired) as exc:
        raise SystemExit('planner replay incomplete: '+str(exc)) from None
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
