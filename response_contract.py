"""Validate model response structure before review; never authorize an answer."""
import json
from dataclasses import dataclass

ACTIONS={'ANSWER','CLARIFY','RETRIEVE_MORE','ESCALATE'}

@dataclass(frozen=True)
class SourceRole:
    url:str
    role:str
    statement:str
    # Caller-provided group must be scoped to product, version, and comparable subject.
    # This is not a semantic conflict detector or source-review certificate.
    conflict_group:str|None=None
    value:str|None=None

def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError('duplicate field')
        result[k]=v
    return result

def assess_response(draft, finish_reason, roles):
    result={'answer_approved':False,'draft_accepted':False,'next_action':'ESCALATE','reason':None}
    if not isinstance(roles,(list,tuple)) or len(roles)>32: raise ValueError('bounded source role list required')
    groups={}
    for r in roles:
        if not isinstance(r,SourceRole): raise ValueError('typed source role required')
        if any(not isinstance(x,str) or not x.strip() for x in (r.url,r.role,r.statement)): raise ValueError('invalid role fields')
        if (r.conflict_group is None)!=(r.value is None): raise ValueError('conflict group and value must be paired')
        if r.conflict_group is not None and any(not isinstance(x,str) or not x.strip() for x in (r.conflict_group,r.value)): raise ValueError('invalid conflict fields')
        if r.conflict_group and r.value:
            groups.setdefault(r.conflict_group,set()).add(r.value)
    conflict=any(len(v)>1 for v in groups.values())
    result['source_conflict']=conflict
    if finish_reason!='EOS':
        result['reason']='GENERATION_INCOMPLETE'
        return result
    try:
        obj=json.loads(draft,object_pairs_hook=_unique)
        if not isinstance(obj,dict) or set(obj)!={'answer','unknown','sources','action'}: raise ValueError('unexpected fields')
        if obj['action'] not in ACTIONS: raise ValueError('invalid action')
        if any(not isinstance(obj[k],str) or not obj[k].strip() for k in ('answer','unknown')): raise ValueError('invalid text')
        if len(obj['answer'].split())>25 or len(obj['unknown'].split())>15: raise ValueError('word limit exceeded')
        if not isinstance(obj['sources'],list) or any(not isinstance(u,str) for u in obj['sources']): raise ValueError('invalid citation list')
        if len(set(obj['sources']))!=len(obj['sources']) or not set(obj['sources'])<={r.url for r in roles}: raise ValueError('unbound citation')
    except (ValueError,TypeError,RecursionError):
        result['reason']='INVALID_RESPONSE_CONTRACT'
        return result
    if conflict:
        result['reason']='CONFLICTING_ROLE_OBSERVATIONS'
        return result
    if obj['action']=='ANSWER' and (not roles or not obj['sources']):
        result['next_action']='RETRIEVE_MORE';result['reason']='MISSING_CITATION'
        return result
    result.update(draft_accepted=True,next_action=obj['action'],reason='CANDIDATE_REVIEW_REQUIRED')
    return result
