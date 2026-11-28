"""Evaluate expressly provided context and evidence; never infer an installed version."""
from dataclasses import dataclass
@dataclass(frozen=True)
class PlatformContext:
    product_version:str|None
    document_version:str|None
    platform_major:int|None=None
    minimum_platform_major:int|None=None
    runtime_failure:bool=False
def route(c):
    if not c.product_version:
        return 'CLARIFY_PRODUCT_VERSION'
    if not c.document_version:
        return 'MISSING_VERSIONED_EVIDENCE'
    if c.product_version!=c.document_version:
        return 'VERSION_MISMATCH'
    if c.minimum_platform_major is not None:
        if c.platform_major is None: return 'CLARIFY_PLATFORM'
        if c.platform_major<c.minimum_platform_major: return 'DOCUMENTED_PREREQUISITE_NOT_MET'
    if c.runtime_failure: return 'ENGINEERING_REVIEW_REQUIRED'
    return 'CANDIDATE_REVIEW_REQUIRED'
