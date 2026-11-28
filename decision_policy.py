"""Typed candidate decisions from explicit, review-asserted prerequisite observations.
No automatic extraction, publisher authentication, independent review or answer approval.
"""
from dataclasses import dataclass
from evidence_intake import Excerpt,eligible

@dataclass(frozen=True)
class Context:
    product:str
    version:str|None
    operation:str
    platform_major:int|None

@dataclass(frozen=True)
class MinimumObservation:
    evidence:Excerpt
    minimum_major:int
    # The caller must map the evidence sentence to a typed threshold.
    # The policy cannot infer this mapping from natural language.
    mapping_status:str

def decide(c, observations):
    def result(status, reason, refs=()):
        return {'status':status,'reason':reason,'references':list(refs),
                'answer_approved':False,'mapping_independently_verified':False}
    if not isinstance(c,Context): raise ValueError("typed context required")
    if c.platform_major is not None and (type(c.platform_major) is not int or c.platform_major<=0): raise ValueError("invalid platform")
    if not c.version: return result('CLARIFY','PRODUCT_VERSION_UNKNOWN')
    relevant=[]
    for obs in observations:
        if not isinstance(obs,MinimumObservation) or obs.mapping_status!='CALLER_ASSERTED': continue
        if type(obs.minimum_major) is not int or obs.minimum_major<=0: continue
        e=obs.evidence
        if not eligible(e) or (e.product,e.version,e.operation)!=(c.product,c.version,c.operation): continue
        relevant.append(obs)
    if not relevant: return result('RETRIEVE_MORE','NO_SCOPED_MINIMUM_OBSERVATION')
    thresholds={o.minimum_major for o in relevant}
    refs=tuple(sorted({o.evidence.url for o in relevant}))
    if len(thresholds)!=1: return result('ESCALATE','CONFLICTING_MINIMUM_OBSERVATIONS',refs)
    if c.platform_major is None: return result('CLARIFY','PLATFORM_VERSION_UNKNOWN',refs)
    minimum=next(iter(thresholds))
    if c.platform_major<minimum:
        return result('REVIEW_CANDIDATE','CALLER_ASSERTED_MINIMUM_NOT_MET',refs)
    return result('REVIEW_CANDIDATE','CALLER_ASSERTED_MINIMUM_MET_NOT_FULL_COMPATIBILITY',refs)
