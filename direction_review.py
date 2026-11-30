"""Review caller-annotated TargetURI roles, never approve or apply a revision."""
import hashlib
import json

SCOPES={
    "2.5":("Transfer/Copy","REMOTE_TO_DEVICE","SOURCE"),
    "5.4":("Upload File(s)","DEVICE_TO_REMOTE","DESTINATION"),
    "5.22":("Upload File(s)","DEVICE_TO_REMOTE","DESTINATION"),
}

def sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def agreement(observed, expected):
    if observed=="UNKNOWN":
        return "UNKNOWN"
    return "MATCH" if observed==expected else "CONFLICT"

def review(*,requested_version,evidence,draft=None):
    """Evidence/draft roles must be independently interpreted by the caller."""
    if requested_version is not None and (type(requested_version) is not str or not requested_version.strip()):
        raise ValueError("invalid requested version")
    if type(evidence) is not dict or set(evidence)!={"edition","url","operation","direction","input_rule_role"}:
        raise ValueError("invalid evidence contract")
    if any(type(v) is not str or not v.strip() for v in evidence.values()):
        raise ValueError("invalid evidence annotations")
    if draft is not None and (type(draft) is not dict or set(draft)!={"uri_role","edit_decision"} or draft["uri_role"] not in ("SOURCE","DESTINATION","UNKNOWN") or draft["edit_decision"] not in ("NO_EDIT","REVIEW_EDIT","UNKNOWN")):
        raise ValueError("invalid draft annotation")
    edition=evidence["edition"]
    expected_url=f"https://techdocs.zebra.com/stagenow/{edition.replace('.','-')}/csp/file/#target-uri"
    state="REVIEW_REQUIRED"
    role=None; edit=None; diagnostic=None; draft_agreement=None
    if requested_version is None:
        state="CLARIFY_VERSION"
    elif edition!=requested_version:
        state="RETRIEVE_APPLICABLE_VERSION"
    elif edition not in SCOPES or evidence["url"]!=expected_url:
        state="REVIEW_UNRECOGNIZED_SCOPE"
    else:
        operation,direction,role_candidate=SCOPES[edition]
        if evidence["operation"]!=operation or evidence["direction"]!=direction or evidence["input_rule_role"] not in ("SOURCE","DESTINATION"):
            state="REVIEW_CONFLICTING_OR_INCOMPLETE_ANNOTATION"
        else:
            role=role_candidate
            edit="NO_EDIT" if evidence["input_rule_role"]==role else "REVIEW_EDIT"
            diagnostic="ROLE_WORDING_CONSISTENT" if edit=="NO_EDIT" else "ROLE_WORDING_CONFLICT"
            state="CANDIDATE_EDITORIAL_REVIEW_REQUIRED"
            if draft is not None:
                draft_agreement={"uri_role":agreement(draft["uri_role"],role),"edit_decision":agreement(draft["edit_decision"],edit)}
    result={"schema":"target-uri-role-review/v2","requested_version":requested_version,"evidence_sha256":sha(evidence),"draft_sha256":sha(draft),"status":state,"expected_remote_uri_role":role,"candidate_editorial_action":edit,"diagnostic":diagnostic,"draft_agreement":draft_agreement,"source_authenticity_verified":False,"annotation_semantics_verified":False,"device_behavior_verified":False,"publication_approved":False}
    result["trace_sha256"]=sha(result)
    return result
