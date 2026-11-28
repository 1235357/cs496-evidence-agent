"""Bind explicit reviewer judgments to exact model drafts and source excerpts.

This records human/caller assertions; it never infers entailment, authenticates
reviewers, proves coverage, or approves publication.
"""
import hashlib,json
from run_agent import canonical
from response_contract import _unique

VERDICTS={'SUPPORTED','CONTRADICTED','INSUFFICIENT'}

def review_claims(*, draft, sections, annotations, coverage_asserted=False):
    if not isinstance(draft,str) or not 0<len(draft)<=16384:
        raise ValueError('bounded draft required')
    if type(coverage_asserted) is not bool:
        raise ValueError('coverage assertion must be boolean')
    parsed=json.loads(draft, object_pairs_hook=_unique)
    answer=parsed.get('answer') if isinstance(parsed,dict) else None
    if not isinstance(answer,str) or not answer.strip():
        raise ValueError('structured answer required')
    citations=parsed.get('sources')
    if not isinstance(citations,list) or any(not isinstance(u,str) or not u.strip() for u in citations) or len(citations)!=len(set(citations)):
        raise ValueError('unique citation list required')
    if not isinstance(sections,list) or len(sections)>32 or not isinstance(annotations,list) or len(annotations)>32:
        raise ValueError('bounded source sections and annotations required')
    sources={}
    for s in sections:
        if not isinstance(s,dict): raise ValueError('invalid source')
        key=(s.get('url'),s.get('anchor'),s.get('text_sha256'))
        val=s.get('text')
        if not all(isinstance(k,str) and k for k in key) or not isinstance(val,str) or hashlib.sha256(val.encode()).hexdigest()!=key[2] or key in sources:
            raise ValueError('invalid or ambiguous section binding')
        sources[key]=val
    rows=[]; seen=set()
    for a in annotations:
        if not isinstance(a,dict) or set(a)!={'claim','verdict','url','anchor','text_sha256','excerpt','reason'}:
            raise ValueError('invalid annotation')
        if any(not isinstance(v,str) or not v.strip() for v in a.values()): raise ValueError('nonempty text required')
        if a['claim'] not in answer or a['claim'] in seen or a['verdict'] not in VERDICTS:
            raise ValueError('invalid or duplicate claim')
        key=(a['url'],a['anchor'],a['text_sha256'])
        if key not in sources or a['excerpt'] not in sources[key]:
            raise ValueError('excerpt not bound to source')
        if a['url'] not in citations:
            raise ValueError('annotation source not cited by draft')
        seen.add(a['claim']);rows.append(dict(a))
    if any(a['verdict']=='CONTRADICTED' for a in rows): status='REJECT_CONTRADICTED_CLAIM'
    elif any(a['verdict']=='INSUFFICIENT' for a in rows): status='RETRIEVE_OR_CLARIFY'
    elif rows and coverage_asserted: status='CALLER_SUPPORT_ASSERTED_REVIEW_REQUIRED'
    else: status='SEMANTIC_REVIEW_INCOMPLETE'
    result={'schema':'claim-review/v1','status':status,'draft_sha256':hashlib.sha256(draft.encode()).hexdigest(),'annotations':rows,'coverage_asserted':coverage_asserted,'coverage_verified':False,'semantic_entailment_verified':False,'answer_approved':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
