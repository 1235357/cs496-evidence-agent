"""Candidate-only writer intake from a recomputed trusted handoff."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from retrieval_review import digest

FIELDS={'trace_sha256','verdict','family','category','binding','rationale','proposed_text'}

def text(v):
    if not isinstance(v,str) or not v.strip() or len(v)>16000:
        raise ValueError('nonempty bounded text required')
    return v.strip()

def _candidate(h, j):
    if set(j)!=FIELDS or j['trace_sha256']!=h['trace_sha256']:
        raise ValueError('judgment is not bound to handoff')
    if digest({k:v for k,v in h.items() if k!='trace_sha256'})!=h['trace_sha256']:
        raise ValueError('handoff mismatch')
    if h.get('scope_mismatch') or not h.get('decision_trace_sha256'):
        raise ValueError('unreviewed scope or evidence')
    if j['verdict']=='NO_EDIT':
        if any(j[k] is not None for k in ('family','category','binding','proposed_text')):
            raise ValueError('contradictory no-edit judgment')
        text(j['rationale']);return None
    if j['verdict']!='CANDIDATE':
        raise ValueError('unknown writer verdict')
    matches=[p for p in h['selected_passages'] if p['binding']==j['binding']]
    if len(matches)!=1:raise ValueError('writer anchor not selected')
    scope=h['scope']; edition=text(scope['document_edition'])
    binding=deepcopy(matches[0]['binding'])
    return dict(case_id=text(h['case_id']),question_sha256=h['question_sha256'],review_trace_sha256=h['trace_sha256'],
                product=text(scope['product']),edition=edition,
                family_caller_asserted=text(j['family']),category=text(j['category']),binding=binding,
                rationale=text(j['rationale']),proposed_text=text(j['proposed_text']),
                status='EDITORIAL_REVIEW_REQUIRED',independence_verified=False,
                source_authenticity_verified=False,applicability_verified=False,publication_approved=False)

def _group(pairs):
    records=[];no_edit=[];seen=set();groups=defaultdict(list)
    for h,j in pairs:
        case_id=text(h['case_id'])
        if case_id in seen:raise ValueError('duplicate case')
        seen.add(case_id)
        r=_candidate(h,j)
        if r is None:
            no_edit.append(dict(case_id=case_id,review_trace_sha256=h["trace_sha256"],rationale=text(j["rationale"]),status="NO_EDIT_CANDIDATE_AT_THIS_REVIEW",publication_approved=False));continue
        records.append(r);b=r['binding']
        groups[(r['product'],r['edition'],b['url'],b['anchor'],r['category'])].append(r)
    out=[]
    for (product,edition,url,anchor,category),members in sorted(groups.items()):
        out.append(dict(product=product,edition=edition,url=url,anchor=anchor,category=category,
                        caller_asserted_family_count=len({r['family_caller_asserted'] for r in members}),
                        cases=[r['case_id'] for r in members],status='EDITORIAL_REVIEW_REQUIRED',independence_verified=False))
    return dict(schema='writer-candidate/v1',records=records,no_edit=no_edit,groups=out,publication_approved=False)

def _from_manifest(manifest, evidence_judgment, role_judgment, editorial_judgment):
    from retrieval_cli import load_manifest,read_json
    from reviewer_handoff import build
    s,i=load_manifest(manifest)
    h=build(s,i,judgment=read_json(evidence_judgment),role_judgment=read_json(role_judgment) if role_judgment else None)
    return h,read_json(editorial_judgment)

def write_report(manifests,output):
    # The only public export path reconstructs handoffs from original inputs.
    pairs=[_from_manifest(*args) for args in manifests]
    from case_workbench import write_bundle,json_bytes
    from html import escape
    report=_group(pairs)
    blocks=[]
    for r in report['records']:
        b=r['binding']
        blocks.append('<article><h2>'+escape(r['category'])+'</h2><dl><dt>Case</dt><dd>'+escape(r['case_id'])+'</dd><dt>Document target</dt><dd>'+escape(b['url']+'#'+b['anchor'])+'</dd><dt>Edition</dt><dd>'+escape(r['edition'])+'</dd><dt>Why review</dt><dd>'+escape(r['rationale'])+'</dd><dt>Candidate change</dt><dd>'+escape(r['proposed_text'])+'</dd><dt>Review trace</dt><dd>'+escape(r['review_trace_sha256'])+'</dd></dl></article>')
    for r in report['no_edit']:
        blocks.append('<article><h2>No edit proposed at this review</h2><dl><dt>Case</dt><dd>'+escape(r['case_id'])+'</dd><dt>Reason</dt><dd>'+escape(r['rationale'])+'</dd></dl></article>')
    for g in report["groups"]:
        blocks.append("<article><h2>Candidate group</h2><dl><dt>Product</dt><dd>"+escape(g["product"])+"</dd><dt>Edition</dt><dd>"+escape(g["edition"])+"</dd><dt>Target</dt><dd>"+escape(g["url"]+"#"+g["anchor"])+"</dd><dt>Caller-asserted families</dt><dd>"+str(g["caller_asserted_family_count"])+"</dd><dt>Cases</dt><dd>"+escape(", ".join(g["cases"]))+"</dd></dl></article>")
    html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Editorial candidate review</title><style>body{font:1rem/1.55 system-ui,sans-serif;margin:0;background:#f7f9fa;color:#192a37}main{max-width:65rem;margin:auto;padding:1rem}article{background:white;padding:1rem;margin:1rem 0;border:1px solid #b9c6cc}dd{overflow-wrap:anywhere}dt{font-weight:600}</style></head><body><main><h1>Editorial candidate review</h1><p>Candidate only. No publication approval, independently verified groups, or confirmed device applicability.</p>'+''.join(blocks)+'</main></body></html>'
    return write_bundle(output,{'writer-candidates.json':json_bytes(report),'writer-candidates.html':html.encode()},stage='editorial-candidate-review',status='EDITORIAL_REVIEW_REQUIRED',input_identity={'cases':[{'case_id':text(h['case_id']),'review_trace_sha256':h['trace_sha256'],'editorial_judgment_sha256':digest(j)} for h,j in pairs]})

if __name__=="__main__":
    import argparse,json
    from retrieval_cli import read_json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path,help="JSON list of manifest, evidence judgment, optional role judgment, editorial judgment paths")
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    try:
        entries=read_json(a.input)
        if not isinstance(entries,list) or not 1<=len(entries)<=128: raise ValueError("expected 1–128 entries")
        paths=[]
        for row in entries:
            if not isinstance(row,list) or len(row)!=4 or not all(isinstance(row[i],str) and row[i] for i in (0,1,3)) or not (row[2] is None or isinstance(row[2],str) and row[2]): raise ValueError("invalid input row")
            paths.append(tuple(a.input.parent/Path(x) if x is not None else None for x in row))
        print(json.dumps(write_report(paths,a.output),indent=2))
    except (ValueError,TypeError,KeyError,OSError,UnicodeError,RecursionError) as exc:
        raise SystemExit("writer intake incomplete: "+str(exc)) from None
