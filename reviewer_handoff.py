"""Recompute a compact private handoff for the next human reviewer.

This does not compose an answer, modify scope, execute a model or approve a case.
"""
import argparse
from copy import deepcopy
import json
import sys
from pathlib import Path
from retrieval_cli import load_manifest, candidates, read_json
from retrieval_review import run, digest
from retrieval_view import NEXT_ACTION, action_text, esc, block, dl, decision_summary
from version_role_review import bind

def build(session, search_input, *, judgment=None, role_judgment=None):
    search = candidates(session, search_input)
    result = None
    passages = []
    if judgment is not None:
        if not isinstance(judgment, dict) or set(judgment) != {"selection", "preconditions", "draft_review"}:
            raise ValueError("explicit evidence judgment fields required")
        result = run(session=session, search_input=search_input, **judgment)
        if not search["receipt"] or search["receipt"]["trace_sha256"] != result["retrieval_trace_sha256"]:
            raise ValueError("retrieval trace mismatch")
        keys = ("lane", "url", "anchor", "text_sha256", "capture_blob")
        for selected in result["section_bindings"]:
            matches = [x for x in search["candidate_excerpts"] if all(x["selection_item"][k] == selected[k] for k in keys)]
            if len(matches) != 1:
                raise ValueError("selected passage identity mismatch")
            passages.append({"binding": deepcopy(selected), "title": matches[0]["title"], "excerpt": matches[0]["excerpt"], "source_kind_caller_metadata": matches[0]["source_kind_caller_metadata"]})
    role = bind(session["question"],role_judgment,session["case_id"]) if role_judgment is not None else None
    task = (session.get("review") or {}).get("task")
    status = result["status"] if result else search["status"]
    role_candidate = role["affected_reported_release_candidate"] if role else None
    scope_mismatch = role_candidate is not None and (not task or task.get("product") != "datawedge" or task.get("installed_release") != role_candidate)
    action = action_text(status,True) if session["prediction"] is None and status=="SCOPE_REVIEW_REQUIRED" else NEXT_ACTION.get(status,"Inspect the exact decision with the responsible reviewer; no approval is implied.")
    if scope_mismatch and status in {"CLARIFY","SCOPE_REVIEW_REQUIRED","SCOPE_CLARIFICATION_REQUIRED"}:
        action = ("Review the caller scope against the already reported release candidate. "
                  "Do not ask for the same reported version again solely because it is missing from scope. "
                  "No scope has been changed.")
    elif status == "RETRIEVE_MORE" and task and task.get("intent") == "RUNTIME" and task.get("installed_release") and task.get("document_edition") and not task.get("release_mapping"):
        action = ("Retrieve and review applicability evidence between the caller-reported installed release "
                  "and selected document edition. The mapping has not been supplied; do not treat the edition as exact patch compatibility.")
    elif status == "DRAFT_REVIEW_REQUIRED" and (not result or result["support_result"]["draft_result"] is None):
        action = "Obtain or prepare a draft and review it against the selected evidence before making any claim of approval."
    handoff = {"schema":"reviewer-handoff/v1","case_id":session["case_id"],
        "question":session["question"],"question_sha256":search["question_sha256"],
        "status":status,"next_action":action,
        "scope":deepcopy(task),"role_review":role,"scope_mismatch":scope_mismatch,
        "candidate_entries_shown_across_lanes":len(search["candidate_excerpts"]),
        "retrieval_trace_sha256":search["receipt"]["trace_sha256"] if search["receipt"] else None,
        "decision_trace_sha256":result["trace_sha256"] if result else None,
        "selected_passages":passages,
        "caller_precondition_result":result["support_result"]["precondition_result"] if result else None,
        "caller_draft_result":result["support_result"]["draft_result"] if result else None,
        "answer_approved":False,"publication_approved":False,"device_verified":False,
        "source_authenticity_verified":False,"semantic_entailment_verified":False}
    if session["prediction"] is None:handoff.update(schema="reviewer-handoff/v2",model_inference_status="NOT_RUN")
    handoff["trace_sha256"]=digest(handoff)
    return handoff

def render(h):
    text = '<h2>Decision and next action</h2>'+dl({"status":h["status"],"next action":h["next_action"],"case ID":h["case_id"],"question":h["question"]})
    text += '<h2>Scope (caller asserted or not yet supplied)</h2>'
    if h["scope"]:
        text += dl({k:h["scope"].get(k) if h["scope"].get(k) is not None else "Unknown / not supplied" for k in ("product","operation","intent","document_edition","installed_release","target_release","scope_review","release_mapping")})
        text += '<details><summary>Exact caller scope</summary>'+block(h["scope"])+'</details>'
    else:
        text += '<p>No caller scope supplied.</p>' 
    if h["scope_mismatch"]:
        text += '<p><strong>Version candidate differs from caller scope or scope is missing. Review manually; nothing has been changed.</strong></p>'
    if h.get("model_inference_status")=="NOT_RUN":text+=dl({"model inference":"NOT_RUN"})
    if h["role_review"]:
        text += dl({"role review state":h["role_review"]["status"],"affected reported release candidate":h["role_review"]["affected_reported_release_candidate"] or "None / unresolved"})
        text += '<details><summary>Exact caller role review</summary>'+block(h["role_review"])+'</details>' 
    text += '<h2>Selected evidence (caller asserted relevance)</h2><p>Candidate entries shown across lanes: '+esc(h['candidate_entries_shown_across_lanes'])+'. Excerpts are normalized portions of supplied captures; they are not necessarily complete articles.</p>'
    if not h["selected_passages"]:
        text += '<p>No reviewed passage selected. Candidate passages are not evidence judgments.</p>'
    for p in h["selected_passages"]:
        text += '<article><h3>'+esc(p["title"])+'</h3>'+dl({"source and anchor":p["binding"]["url"]+"#"+p["binding"]["anchor"],"retrieval lane":p["binding"]["lane"],"source kind (caller metadata)":p["source_kind_caller_metadata"] or "Unspecified","passage SHA-256":p["binding"]["text_sha256"],"raw capture SHA-256":p["binding"]["raw_sha256"]})+'<pre>'+esc(p["excerpt"])+'</pre></article>'
    text += '<h2>Caller judgments</h2>'
    if h["caller_precondition_result"] is None and h["caller_draft_result"] is None:
        text += '<p>No prerequisite or draft judgment recorded.</p>'
    else:
        summary = decision_summary({"status":h["status"],"support_result":{"precondition_result":h["caller_precondition_result"],"draft_result":h["caller_draft_result"]}})
        text += summary.partition("</p>")[2]
        text += '<details><summary>Exact caller judgments</summary>'+block({"precondition":h["caller_precondition_result"],"draft":h["caller_draft_result"]})+'</details>' 
    if h.get('status')=='CALLBACK_EDITORIAL_REVIEW_REQUIRED':
        cb=h['callback_review'];diagnostic=cb.get('diagnostic') or {}
        text += '<h2>Callback result-source review</h2><p>No model draft or automatic correction.</p>'+dl({"Diagnostic":cb["status"],"Reason":diagnostic.get("reason","Scope or complete source not established")})+'<details><summary>Exact private review receipt</summary>'+block(cb)+'</details>'
    if h.get('status')=='EDITORIAL_CONSISTENCY_REVIEW_REQUIRED':
        lint=h['return_consistency']
        text += '<h2>Narrow editorial consistency candidate</h2><p>Corroborating structural cues from one source; no model draft, device verification, or approved correction.</p>'
        text += dl({role:meaning+' · #'+lint['evidence'][role]['source_anchor'] for role,meaning in lint['classes'].items()})
        text += '<details><summary>Exact candidate lint receipt</summary>'+block(lint)+'</details>'
    if h.get('status')=='POINT_OF_USE_PREREQUISITE_REVIEW_REQUIRED':
        text += '<h2>Point-of-use prerequisite reminder candidate</h2><p>Reviewed partial fragments only; no whole-page omission or device behavior proven.</p><details><summary>Exact candidate lint receipt</summary>'+block(h['point_of_use'])+'</details>'
    if h.get('status')=='EDITORIAL_LEGACY_REFERENCE_REVIEW_REQUIRED':
        lint=h['legacy_reference']
        text += '<h2>Legacy dependency reference candidate</h2><p>Same-edition guidance; no HTTP or artifact resolution verified.</p>'+dl(lint['evidence'])+'<details><summary>Exact candidate lint receipt</summary>'+block(lint)+'</details>'
    if h.get('status')=='EDITORIAL_ROLE_CONFLICT_REVIEW_REQUIRED':
        u=h['target_uri_review']['candidate']['review']
        text += '<h2>TargetURI role wording conflict candidate</h2><p>Selected document fragment only; no device verification or automatic edit.</p>'+dl({"Remote URI role":u["expected_remote_uri_role"],"Editorial action":u["candidate_editorial_action"]})+'<details><summary>Exact candidate review receipt</summary>'+block(h['target_uri_review'])+'</details>'
    text += '<h2>Trace identity</h2>'+dl({k:h[k] for k in ("question_sha256","retrieval_trace_sha256","decision_trace_sha256","trace_sha256")})
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Private reviewer handoff</title><style>body{font:1rem/1.55 system-ui,sans-serif;color:#192a37;background:#f5f8fa;margin:0}main{max-width:70rem;padding:clamp(1rem,3vw,2rem);margin:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#fff;padding:1rem}dd{overflow-wrap:anywhere}article{background:#edf4f5;padding:1rem;margin:1rem 0}summary:focus-visible{outline:3px solid #b64b14}</style></head><body><main><h1>Private reviewer handoff</h1><p><strong>Not an approved answer or published revision.</strong> Device state and source authenticity not verified. No model execution or external action.</p>"""+text+"</main></body></html>\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("--judgment",type=Path)
    p.add_argument("--version-role-judgment",type=Path);p.add_argument("--format",choices=("json","html"),default="json")
    a=p.parse_args()
    try:
        s,i=load_manifest(a.manifest)
        j=read_json(a.judgment) if a.judgment else None
        v=read_json(a.version_role_judgment) if a.version_role_judgment else None
        if a.judgment and not isinstance(j,dict):raise ValueError("explicit evidence judgment object required")
        if a.version_role_judgment and not isinstance(v,dict):raise ValueError("explicit role judgment object required")
        h=build(s,i,judgment=j,role_judgment=v)
        output=render(h) if a.format=="html" else json.dumps(h,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
        sys.stdout.buffer.write(output.encode("utf-8"))
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit("invalid reviewer handoff: "+str(e)) from None

if __name__=="__main__":main()
