"""Development-only deterministic disposition. Does not certify arbitrary model text."""
from dataclasses import dataclass
from urllib.parse import urlsplit
import hashlib
@dataclass(frozen=True)
class Case:
    case_id:str
    installed_version:str|None
    evidence_version:str
    source_url:str
    required_literal:str
CASES={
    'dev-dw-trigger':Case('dev-dw-trigger','15.0','15.0','https://techdocs.zebra.com/datawedge/15-0/guide/api/softscantrigger/','START_SCANNING'),
    'dev-unknown-version':Case('dev-unknown-version',None,'15.0','https://techdocs.zebra.com/datawedge/15-0/guide/output/intent/',''),
}
def disposition(case, draft):
    if not isinstance(case,Case): raise TypeError('expected Case')
    if not isinstance(draft,str): raise TypeError('expected draft string')
    decision={'case_id':case.case_id,'draft_sha256':hashlib.sha256(draft.encode()).hexdigest(),'answer_approved':False,'source_url':case.source_url}
    if not case.installed_version:
        return {**decision,'status':'CLARIFY_VERSION','display_text':'Which DataWedge version and Android version are installed? A version-specific fix cannot be established yet.'}
    if case.installed_version!=case.evidence_version:
        return {**decision,'status':'VERSION_MISMATCH','display_text':'The available documentation is for a different version; obtain matching documentation.'}
    if not case.required_literal or case.required_literal not in draft:
        return {**decision,'status':'MISSING_REQUIRED_OPERATION','display_text':'The draft omits the expected operation; review required.'}
    if case.source_url not in draft:
        return {**decision,'status':'MISSING_SOURCE_CITATION','display_text':'The draft does not cite the supplied source; review required.'}
    return {**decision,'status':'CANDIDATE_REVIEW_REQUIRED','display_text':draft}
