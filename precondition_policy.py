"""Bound a reviewed document precondition to one operation and version.

State observations and rule interpretation are caller assertions, not device
telemetry, source authentication, or automatic semantic extraction.
"""
from dataclasses import dataclass
import hashlib
from evidence_intake import Excerpt, eligible
from run_agent import canonical

@dataclass(frozen=True)
class Requirement:
    product: str
    version: str
    operation: str
    state_key: str
    expected: bool
    url: str
    excerpt_sha256: str
    review: str

def run(payload):
    if not isinstance(payload,dict) or set(payload)!={'product','version','operation','evidence','requirements','state'}:
        raise ValueError('invalid prerequisite payload')
    scope=tuple(payload[k] for k in ('product','version','operation'))
    if any(not isinstance(v,str) or not v.strip() for v in scope):
        raise ValueError('nonempty scope required')
    if any(not isinstance(payload[k],list) or len(payload[k])>32 for k in ('requirements','evidence')):
        raise ValueError('bounded evidence and rules required')
    try:
        excerpts=[Excerpt(**x) for x in payload['evidence']]
        rules=[Requirement(**x) for x in payload['requirements']]
    except TypeError as e:
        raise ValueError('invalid typed input') from e
    state=payload['state']
    if not isinstance(state,dict) or len(state)>32 or any(not isinstance(k,str) or not k.strip() or (v is not None and type(v) is not bool) for k,v in state.items()):
        raise ValueError('state must contain boolean or null observations only')
    matches={(e.url,e.excerpt_sha256) for e in excerpts if eligible(e) and (e.product,e.version,e.operation)==scope}
    bindings=[]; seen=set()
    for r in rules:
        if any(not isinstance(v,str) or not v.strip() for v in (r.product,r.version,r.operation,r.url,r.excerpt_sha256,r.review)):
            raise ValueError('nonempty rule identity required')
        if (r.product,r.version,r.operation)!=scope or (r.url,r.excerpt_sha256) not in matches:
            raise ValueError('rule not bound to same scoped evidence')
        if not isinstance(r.state_key,str) or not r.state_key.strip() or type(r.expected) is not bool or r.review!='CALLER_REVIEW_ASSERTED':
            raise ValueError('explicit reviewed boolean requirement required')
        fingerprint=(r.state_key,r.expected,r.url,r.excerpt_sha256)
        if fingerprint in seen:raise ValueError('duplicate requirement')
        seen.add(fingerprint)
        observed=state.get(r.state_key)
        condition='UNKNOWN' if observed is None else 'SATISFIED' if observed==r.expected else 'NOT_MET'
        bindings.append({'state_key':r.state_key,'expected':r.expected,'observed':observed,'condition':condition,'url':r.url,'excerpt_sha256':r.excerpt_sha256})
    if any(k not in {r.state_key for r in rules} for k in state):
        raise ValueError('unrecognized observation')
    conflicts=any(len({r.expected for r in rules if r.state_key==k})>1 for k in {r.state_key for r in rules})
    status='ESCALATE_RULE_CONFLICT' if conflicts else 'RETRIEVE_REVIEWED_RULE' if not bindings else 'DOCUMENTED_PRECONDITION_NOT_MET' if any(b['condition']=='NOT_MET' for b in bindings) else 'CLARIFY_PRECONDITION_STATE' if any(b['condition']=='UNKNOWN' for b in bindings) else 'REVIEW_CANDIDATE_PRECONDITIONS_MET'
    result={'schema':'document-precondition/v1','input_sha256':hashlib.sha256(canonical(payload)).hexdigest(),'product':scope[0],'version':scope[1],'operation':scope[2],'status':status,'bindings':bindings,'answer_approved':False,'execution_approved':False,'publication_approved':False,'device_observation_verified':False,'semantic_rule_extraction_verified':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
