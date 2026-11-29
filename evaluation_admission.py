"""Caller-attested prospective evaluation admission. No inference or network."""
from urllib.parse import urlsplit
import re,json,hashlib
from collections import Counter

IDENTITY = {"case_id","source_url","question_sha256","families","document_lineages","product","author_capture_sha256","source_binding_sha256s","passage_sha256s"}
CANDIDATE = IDENTITY | {"curation_exposure","annotation_status","annotation_receipt_sha256","curation_receipt_sha256","evidence"}
EVIDENCE = {"url","anchor","capture_sha256","passage_sha256","edition","review_status","document_lineage"}
SHA = re.compile(r"[0-9a-f]{64}\Z")
ATOM = re.compile(r"[a-z0-9][a-z0-9._:-]{0,127}\Z")
PRODUCT = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
RESERVED={"unknown","uncertain","pending","unverified","none","tbd","na","n-a"}

def _atom(v):
    return isinstance(v,str) and v not in RESERVED and bool(ATOM.fullmatch(v))
def _hash(v):
    return isinstance(v,str) and bool(SHA.fullmatch(v))
def _url(v,official=False):
    if not isinstance(v,str) or len(v)>2048 or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in v) or '?' in v or '#' in v:
        return False
    try:
        p=urlsplit(v)
        # Canonical strings are caller asserted: exact authority and lowercase scheme.
        if not (v.startswith("https://") and p.scheme=="https" and p.netloc in
                ({"techdocs.zebra.com"} if official else {"developer.zebra.com","stackoverflow.com"}) and
                p.path.startswith("/") and p.path!="/" and not any(x in p.path for x in ("//","%","\\")) and not any(x in (".","..") for x in p.path.split("/"))):
            return False
        if official:return True
        if p.netloc=="stackoverflow.com":return bool(re.fullmatch(r"/questions/[1-9][0-9]*",p.path))
        return bool(re.fullmatch(r"/(?:content/[a-z0-9][a-z0-9-]*|thread/[1-9][0-9]*)",p.path))
    except ValueError:
        return False

def _ident(row,keys):
    return (type(row) is dict and set(row)==keys and _atom(row["case_id"]) and
            _url(row["source_url"]) and _hash(row["question_sha256"]) and
            isinstance(row["product"],str) and row["product"] not in RESERVED and bool(PRODUCT.fullmatch(row["product"])) and _hash(row["author_capture_sha256"]) and
            all(type(row[f]) is list and 0<len(row[f])<=32 and all(_hash(x) for x in row[f]) and len(set(row[f]))==len(row[f]) for f in ("source_binding_sha256s","passage_sha256s")) and
            all(type(row[f]) is list and 0<len(row[f])<=32 and all(_atom(x) for x in row[f]) and
                len(set(row[f]))==len(row[f]) for f in ("families","document_lineages")))

def _binding_key(r):
    return hashlib.sha256(json.dumps([r["url"],r["anchor"]],separators=(",",":"),ensure_ascii=True).encode()).hexdigest()

def _evidence(v,lineages,source_keys,passage_keys):
    return (type(v) is list and 0<len(v)<=32 and all(type(r) is dict and set(r)==EVIDENCE and
            _url(r["url"],official=True) and isinstance(r["anchor"],str) and bool(r["anchor"]) and
            len(r["anchor"])<=512 and not any(ord(c)<32 or ord(c)==127 for c in r["anchor"]) and
            _hash(r["capture_sha256"]) and _hash(r["passage_sha256"]) and
            _atom(r["edition"]) and _atom(r["document_lineage"]) and r["review_status"]=="CALLER_ADJUDICATED" for r in v) and set(r["document_lineage"] for r in v)==set(lineages) and {_binding_key(r) for r in v}==set(source_keys) and {r["passage_sha256"] for r in v}==set(passage_keys))

def admit(exposed,candidates):
    """Do not call with incomplete exposed index. Indexed lineage and review are assertions, not verified facts."""
    if type(exposed) is not list or not exposed or len(exposed)>10000 or not all(_ident(x,IDENTITY) for x in exposed):
        raise ValueError("complete caller-asserted exposed index required")
    if type(candidates) is not list or not 0<len(candidates)<=1000:
        raise ValueError("bounded candidate list required")
    valid=[x for x in candidates if _ident(x,CANDIDATE)]
    malformed=len(valid)!=len(candidates)
    evidence_valid={id(row):_evidence(row["evidence"],row["document_lineages"],row["source_binding_sha256s"],row["passage_sha256s"]) for row in valid}
    inconsistent_evidence=not all(evidence_valid.values())
    fields=("case_id","source_url","question_sha256","families","document_lineages","author_capture_sha256","source_binding_sha256s","passage_sha256s")
    def values(x,f):return x[f] if f in ("families","document_lineages","source_binding_sha256s","passage_sha256s") else [x[f]]
    known={f:{v for x in exposed for v in values(x,f)} for f in fields}
    seen={f:Counter(v for x in valid for v in values(x,f)) for f in fields}
    products={x["product"] for x in exposed}
    rows=[]
    for index,row in enumerate(candidates):
        reasons=[]
        if not _ident(row,CANDIDATE):
            rows.append({"index":index,"status":"REJECTED","reasons":["INVALID_CANDIDATE_IDENTITY"]})
            continue
        if urlsplit(row["source_url"]).netloc!="developer.zebra.com":reasons.append("CANDIDATE_SOURCE_NOT_ZEBRA_FORUM")
        if malformed:reasons.append("BATCH_HAS_INVALID_IDENTITY")
        if inconsistent_evidence:reasons.append("BATCH_HAS_INCOMPLETE_EVIDENCE_IDENTITY")
        for f in fields:
            if known[f].intersection(values(row,f)):reasons.append("EXPOSED_"+f.upper())
            if any(seen[f][v]>1 for v in values(row,f)):reasons.append("DUPLICATE_"+f.upper())
        if row["curation_exposure"]!="AUTHOR_ONLY_ATTESTED" or not _hash(row["curation_receipt_sha256"]):reasons.append("CURATION_EXPOSURE_UNKNOWN_OR_REPLIES")
        if row["annotation_status"]!="CALLER_ADJUDICATED_PRE_OUTPUT" or not _hash(row["annotation_receipt_sha256"]):reasons.append("PRE_OUTPUT_REVIEW_MISSING")
        if not evidence_valid[id(row)]:reasons.append("OFFICIAL_EVIDENCE_BINDING_MISSING")
        rows.append({"index":index,"case_id":row["case_id"],"status":"REJECTED" if reasons else "ELIGIBLE_FOR_INDEPENDENT_REVIEW",
                     "cohort":"WITHIN_PRODUCT_NEW_FAMILY" if row["product"] in products else "NEW_PRODUCT_TRANSFER_CANDIDATE",
                     "reasons":reasons})
    try: candidate_digest=hashlib.sha256(json.dumps(candidates,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    except (ValueError,TypeError): candidate_digest=None
    return {"schema":"prospective-admission/v1","rows":rows,"candidate_set_sha256":candidate_digest,
            "exposed_index_sha256":hashlib.sha256(json.dumps(exposed,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "source_family_independence_verified":False,"pretraining_clean_verified":False,
            "certified_holdout":False,"annotation_truth_verified":False,
            "limitation":"Caller-attested index, canonical identities, evidence and adjudication; no search, identity normalization, near-duplicate detection, independent source authentication or ground-truth verification."}
