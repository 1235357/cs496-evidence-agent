"""Candidate answer routing by task scope and applicable evidence.

A caller supplies reviewed task scope and evidence role, not model confidence.
No semantic inference, independent verification or approval is performed here.
"""
from dataclasses import dataclass
from evidence_intake import Excerpt,eligible

@dataclass(frozen=True)
class ReleaseMapping:
    product:str
    operation:str
    intent:str
    document_edition:str
    release:str
    evidence_sha256:str
    evidence_url:str
    review:str

@dataclass(frozen=True)
class Task:
    product:str
    operation:str
    intent:str
    document_edition:str|None
    installed_release:str|None
    target_release:str|None
    scope_review:str
    release_mapping:ReleaseMapping|None=None

def disposition(t, evidence, *, conflict=False):
    if not isinstance(t,Task) or t.intent not in ('DOCUMENT_FACT','RUNTIME','PLANNING') or t.scope_review!='CALLER_ASSERTED':
        raise ValueError('explicit reviewed scope required')
    for value in (t.product,t.operation):
        if not isinstance(value,str) or not value.strip():raise ValueError('nonempty scope required')
    for value in (t.document_edition,t.installed_release,t.target_release):
        if value is not None and (not isinstance(value,str) or not value.strip()):raise ValueError('invalid release')
    if type(conflict) is not bool or not isinstance(evidence,list) or len(evidence)>32:raise ValueError('bounded evidence and boolean conflict required')
    def result(status, reason, matched=()):
        bindings=sorted({(e.url,e.excerpt_sha256,e.version,e.operation) for e in matched})
        return {'status':status,'reason':reason,'references':sorted({e.url for e in matched}),'bindings':[{'url':u,'excerpt_sha256':h,'version':v,'operation':o} for u,h,v,o in bindings],'answer_approved':False,'semantic_entailment_verified':False,'scope_review_independent':False}
    if conflict:return result('ESCALATE','ASSERTED_SOURCE_CONFLICT')
    # A question about what a chosen document says is not a question about
    # the user's installed release. Its answer cannot imply runtime applicability.
    if not t.document_edition:return result('RETRIEVE_MORE','DOCUMENT_EDITION_UNKNOWN')
    matches=[e for e in evidence if eligible(e) and (e.product,e.version,e.operation)==(t.product,t.document_edition,t.operation)]
    if not matches:return result('RETRIEVE_MORE','MISSING_APPLICABLE_DOCUMENT')
    if t.intent=='DOCUMENT_FACT':return result('REVIEW_CANDIDATE','DOCUMENT_FACT_ONLY',matches)
    version=t.installed_release if t.intent=='RUNTIME' else t.target_release
    if not version:return result('CLARIFY','INSTALLED_RELEASE_UNKNOWN' if t.intent=='RUNTIME' else 'TARGET_RELEASE_UNDECIDED',matches)
    m=t.release_mapping
    if not isinstance(m,ReleaseMapping) or m.review!='CALLER_ASSERTED_APPLICABLE' or (m.product,m.operation,m.intent,m.document_edition,m.release)!=(t.product,t.operation,t.intent,t.document_edition,version) or (m.evidence_url,m.evidence_sha256) not in {(e.url,e.excerpt_sha256) for e in matches}:
        return result('RETRIEVE_MORE','NO_REVIEWED_RELEASE_EDITION_MAPPING',matches)
    out=result('REVIEW_CANDIDATE','SCOPE_MATCH_NOT_DEVICE_VERIFIED',matches)
    out['mapping_binding']={'url':m.evidence_url,'excerpt_sha256':m.evidence_sha256,'release':m.release,'document_edition':m.document_edition,'intent':m.intent}
    return out

def run(payload):
    """Validate a structured input and bind a reproducible candidate receipt."""
    import hashlib
    from run_agent import canonical
    if not isinstance(payload,dict) or set(payload)!={'task','evidence','conflict'}:raise ValueError('invalid workflow fields')
    if not isinstance(payload['task'],dict) or not isinstance(payload['evidence'],list) or len(payload['evidence'])>32:raise ValueError('invalid typed input')
    data=dict(payload['task'])
    try:
        if data.get('release_mapping') is not None:
            data['release_mapping']=ReleaseMapping(**data['release_mapping'])
        task=Task(**data)
        evidence=[Excerpt(**e) for e in payload['evidence']]
    except TypeError as exc:raise ValueError('invalid structured input') from exc
    out=disposition(task,evidence,conflict=payload['conflict'])
    out['schema']='scoped-disposition/v1'
    out['input_sha256']=hashlib.sha256(canonical(payload)).hexdigest()
    out['trace_sha256']=hashlib.sha256(canonical(out)).hexdigest()
    return out

if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    a=p.parse_args()
    try:
        if a.input.stat().st_size>512000:raise ValueError('input too large')
        print(json.dumps(run(json.loads(a.input.read_text(encoding='utf-8'))),indent=2,ensure_ascii=False))
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as exc:raise SystemExit('invalid scoped input: '+str(exc)) from None
