"""Candidate-only TargetURI screen linked to freshly reviewed retrieval evidence.

Recognizes pinned normalized fragments for 2.5 and 5.4, not arbitrary sections.
It does not authenticate a publisher, assert a complete page, or apply an edit.
"""
import hashlib
from archive_sections import candidate_section
from capture_review import capture_review
from retrieval_review import digest
from reviewer_handoff import build

OPERATION="File Manager TargetURI documentation role"
ANCHOR="target-uri"
TARGET_STOP="EDITORIAL_ROLE_CONFLICT_REVIEW_REQUIRED"
TARGET_NEXT="Review the URI-role wording at the exact selected section; no model draft or automatic edit was generated."
KNOWN={
 "2.5":{"6d4ca506306a93781a08b644b153ae875ddc675576cfcfabed510578c4af95cd":"SOURCE",
        "40976d24e6564e0d0192c1a104d2063e8cf36d9b812c9525485775d3f55ebcc2":"DESTINATION"},
 "5.4":{"b872921050376017a40dddd03ea3918cd5531643d0b2a25b5fe7bdf1f4fe0247":"SOURCE",
        "8e44a509f7a230e4a2d09edf6bd2722d1eaa9bb9d0e32f7a1cfd737351784921":"DESTINATION"},
}
DIR={"2.5":("Used to specify the location (URI) of the file to copy from a remote server to the device.","Transfer/Copy","4.3"),
     "5.4":("Used to enter the location (URI) of the file to copy from the device to a remote server.","Upload File(s)","10.1")}
RULE={"SOURCE":"String containing the URI of the source file","DESTINATION":"String specifying the destination URI on the remote server."}

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def _new_result(h):
    return {"schema":"target-uri-handoff-review/v1","case_id":h.get("case_id"),"handoff_trace_sha256":h.get("trace_sha256"),
            "status":"INSUFFICIENT_OR_AMBIGUOUS","binding":None,"candidate":None,
            "source_authenticity_verified":False,"whole_page_verified":False,"device_verified":False,"publication_approved":False}

def _finish(result):
    result["trace_sha256"]=digest(result)
    return result

def _candidate_from_handoff(h):
    """Recompute a candidate from the pinned normalized selected excerpt only."""
    result=_new_result(h)
    if digest({k:v for k,v in h.items() if k!="trace_sha256"})!=h.get("trace_sha256"):
        raise ValueError("handoff identity mismatch")
    scope=h.get("scope") or {}
    if h.get("status")!="DRAFT_REVIEW_REQUIRED" or h.get("scope_mismatch") or not h.get("decision_trace_sha256"):
        return _finish(result)
    if scope.get("product")!="stagenow" or scope.get("intent")!="DOCUMENT_FACT" or scope.get("operation")!=OPERATION:
        return _finish(result)
    edition=scope.get("document_edition")
    if edition not in KNOWN or len(h["selected_passages"])!=1:return _finish(result)
    p=h["selected_passages"][0]; b=p["binding"]
    url=f"https://techdocs.zebra.com/stagenow/{edition.replace('.','-')}/csp/file/"
    if (b["url"],b["anchor"],b["lane"],b["review"])!=(url,ANCHOR,"original","CALLER_REVIEW_ASSERTED"):return _finish(result)
    rule_role=KNOWN[edition].get(b["text_sha256"])
    if rule_role is None or _sha(p["excerpt"].encode())!=b["text_sha256"]:return _finish(result)
    direction,operation,mx=DIR[edition]
    projected=dict(edition=edition,url=url+"#"+ANCHOR,heading="Target URI",direction_text=direction,input_rule_text=RULE[rule_role],operation=operation,mx_min=mx,parameter="TargetURI")
    candidate=capture_review(requested_version=edition,capture=projected)
    action=candidate["review"]["candidate_editorial_action"]
    if action not in ("REVIEW_EDIT","NO_EDIT"):return _finish(result)
    result.update(binding=dict(b),candidate=candidate,status=TARGET_STOP if action=="REVIEW_EDIT" else "NO_CONFLICT_IN_PINNED_FRAGMENT")
    return _finish(result)

def analyze_handoff(h,search_input):
    """Internal step for a freshly recomputed handoff, not imported authorization."""
    result=_candidate_from_handoff(h)
    b=result["binding"]
    if b is None:return result
    url=b["url"]
    raws=[x["raw"] for x in search_input["captures"] if x["url"]==url and _sha(x["raw"])==b["raw_sha256"]]
    if len(raws)!=1:return _finish(_new_result(h))
    sec=candidate_section(raws[0],url=url,anchor=ANCHOR,registry=search_input["registry"],revision=search_input["revision"])
    if sec["status"]!="CANDIDATE_SECTION" or any(sec[k]!=b[k] for k in ("text_sha256","capture_blob")) or sec["text"]!=h["selected_passages"][0]["excerpt"]:
        return _finish(_new_result(h))
    return result

def linked_target_uri(h):
    """Verify stored route identity without claiming original capture authentication."""
    try:
        extra={"original_handoff_status","original_handoff_next_action","original_handoff_trace_sha256","target_uri_review"}
        if h.get("status")!=TARGET_STOP:return "target_uri_review" not in h
        if h.get("scope_mismatch") or h.get("next_action")!=TARGET_NEXT or h.get("original_handoff_status")!="DRAFT_REVIEW_REQUIRED":return False
        original={k:v for k,v in h.items() if k not in extra|{"trace_sha256"}}
        original.update(status=h["original_handoff_status"],next_action=h["original_handoff_next_action"])
        if digest(original)!=h["original_handoff_trace_sha256"]:return False
        original["trace_sha256"]=h["original_handoff_trace_sha256"]
        expected=_candidate_from_handoff(original)
        return expected["status"]==TARGET_STOP and expected==h["target_uri_review"]
    except (ValueError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError):
        return False

def run(session,search_input,judgment,role_judgment=None):
    h=build(session,search_input,judgment=judgment,role_judgment=role_judgment)
    return analyze_handoff(h,search_input)
