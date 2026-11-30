"""Caller-reviewed operation expansion for version-scoped lexical retrieval.

No autonomous intent inference, evidence approval, or version substitution.
"""
import hashlib
from run_agent import canonical
from section_search import search as lexical_search, tokens

def search(*, question, product, version, revision, registry, captures, operation, operation_review, limit=5,release_context=False):
    if operation_review != 'CALLER_ASSERTED':
        raise ValueError('caller-reviewed operation required')
    if not isinstance(question,str) or not question.strip() or len(question)>15500:
        raise ValueError('bounded original question required')
    if not isinstance(operation,str) or not operation.strip() or len(operation)>400 or len(set(tokens(operation)))<2:
        raise ValueError('bounded descriptive operation required')
    kwargs=dict(product=product,version=version,revision=revision,registry=registry,captures=captures,limit=limit,release_context=release_context)
    original=lexical_search(question=question,**kwargs)
    expanded=lexical_search(question=question+' '+operation,**kwargs)
    out={'schema':'operation-search/v1','question_sha256':hashlib.sha256(question.encode()).hexdigest(),
         'operation':operation,'operation_review':operation_review,'operation_review_independent':False,
         'original':original,'expanded':expanded,'ranking_status':'CANDIDATE_REVIEW_REQUIRED',
         'answer_approved':False,'semantic_operation_verified':False,'source_authenticity_verified':False}
    out['trace_sha256']=hashlib.sha256(canonical(out)).hexdigest()
    return out
