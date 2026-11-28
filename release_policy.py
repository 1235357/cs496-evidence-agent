"""Candidate release-introduction disposition for explicit numeric build metadata.
A documentation series is not an installed build. No source approval or compatibility certification.
"""
import re
from dataclasses import dataclass
from evidence_intake import Excerpt,eligible

@dataclass(frozen=True)
class ReleaseContext:
    product:str
    series:str|None
    installed_build:str|None
    operation:str
    platform_major:int|None=None

@dataclass(frozen=True)
class Introduction:
    evidence:Excerpt
    first_build:str
    mapping_status:str
    platform_major:int|None=None

def _parts(value,n):
    if not isinstance(value,str) or len(value)>32 or not re.fullmatch(r'(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){'+str(n-1)+'}',value): return None
    return tuple(int(x) for x in value.split('.'))

def decide_release(c,observations):
    if not isinstance(c,ReleaseContext) or (c.platform_major is not None and (type(c.platform_major) is not int or c.platform_major<=0)):
        raise ValueError('invalid release context')
    def result(reason,refs=(),bindings=()):
        return {'reason':reason,'references':sorted(set(refs)),'answer_approved':False,
                'mapping_independently_verified':False,'publisher_authenticity_verified':False,
                'bindings':sorted(bindings,key=lambda x:(x['url'],x['excerpt_sha256'],x['first_build'],x['platform_major'] or 0))}
    series=_parts(c.series,2)
    if series is None: return result('CLARIFY_DOCUMENT_SERIES')
    build=_parts(c.installed_build,3)
    if build is None: return result('CLARIFY_INSTALLED_BUILD')
    if build[:2]!=series: return result('SERIES_BUILD_MISMATCH')
    relevant=[];platform_unknown=False
    for o in observations:
        if not isinstance(o,Introduction) or o.mapping_status!='CALLER_ASSERTED':continue
        e=o.evidence
        if not eligible(e) or (e.product,e.version,e.operation)!=(c.product,c.series,c.operation):continue
        first=_parts(o.first_build,3)
        if first is None or first[:2]!=series:continue
        if o.platform_major is not None:
            if type(o.platform_major) is not int or o.platform_major<=0:continue
            if c.platform_major is None:platform_unknown=True;continue
            if o.platform_major!=c.platform_major:continue
        relevant.append((first,e.url,{'url':e.url,'excerpt_sha256':e.excerpt_sha256,'first_build':o.first_build,'platform_major':o.platform_major}))
    if platform_unknown:return result('CLARIFY_PLATFORM')
    if not relevant:return result('RETRIEVE_RELEASE_EVIDENCE')
    refs=[u for _,u,_ in relevant];values={p for p,_,_ in relevant};bindings=[b for _,_,b in relevant]
    if len(values)!=1:return result('CONFLICTING_RELEASE_OBSERVATIONS',refs,bindings)
    first=next(iter(values))
    return result('CANDIDATE_BEFORE_ASSERTED_INTRODUCTION' if build<first else 'CANDIDATE_AT_OR_AFTER_ASSERTED_INTRODUCTION_NOT_FULL_COMPATIBILITY',refs,bindings)
