"""Review a fresh candidate in one invocation without promoting a draft.

Inputs and role/claim assertions are caller supplied. Hashes bind a run but are
not signatures, source authenticity, independent review or proof of entailment.
"""
import hashlib
from run_agent import canonical
from evidence_review_workflow import review_candidate
from claim_review import review_claims

def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def run(archive,mappings,attempts,annotations,coverage_asserted=False):
    """Recompute structure and claims from the same archive and final draft."""
    if not isinstance(annotations,list) or len(annotations)>32 or type(coverage_asserted) is not bool:
        raise ValueError('bounded claim annotations and boolean coverage required')
    structural=review_candidate(archive,mappings,attempts)
    status=structural['status']
    replay=structural['review_replay']
    result={'schema':'combined-review-outcome/v1','input_sha256':digest({'archive':archive,'mappings':mappings,'attempts':attempts,'annotations':annotations,'coverage_asserted':coverage_asserted}),'archive_trace_sha256':structural['archive_trace_sha256'],'structural_result_sha256':digest(structural),'structural_trace_sha256':None if replay is None else replay['trace_sha256'],'structural_status':status,'status':status,'claim_status':None,'claim_trace_sha256':None,'draft_sha256':None,'structural_action':None,'claim_bindings':[],'answer_approved':False,'publication_approved':False,'semantic_entailment_verified':False,'independent_review_verified':False}
    if replay is not None:
        row=replay['attempts'][-1]
        result.update(draft_sha256=row['draft_sha256'],structural_action=row['assessment']['next_action'],structural_reason=row['assessment']['reason'])
    if status!='REVIEW_CANDIDATE':
        if annotations or coverage_asserted:raise ValueError('no claim assertions without structural candidate')
    else:
        final=attempts[row['attempt']-1]['draft']
        sections=[s for s in archive['sections'] if s.get('status')=='CANDIDATE_SECTION']
        claims=review_claims(draft=final,sections=sections,annotations=annotations,coverage_asserted=coverage_asserted)
        if claims['draft_sha256']!=row['draft_sha256']:raise ValueError('draft mismatch')
        mapped={(m['url'],m['anchor'],m['text_sha256']) for m in mappings}
        for a in claims['annotations']:
            k=(a['url'],a['anchor'],a['text_sha256'])
            relation='ROLE_MAPPED' if k in mapped else 'OTHER_ARCHIVED_SECTION'
            if a['verdict']=='SUPPORTED' and relation!='ROLE_MAPPED':raise ValueError('support requires role-mapped evidence')
            result['claim_bindings'].append({'url':a['url'],'anchor':a['anchor'],'text_sha256':a['text_sha256'],'verdict':a['verdict'],'relation':relation})
        action=row['assessment']['next_action']; claim_status=claims['status']
        result.update(claim_status=claim_status,claim_trace_sha256=claims['trace_sha256'])
        # Preserve all conservative structural actions, particularly escalation.
        result['status']=action if action!='ANSWER' else claim_status
    result['trace_sha256']=digest(result)
    return result
