"""Strictly bind one recorded, label-citing model draft to reviewed source URLs.

This adapter preserves canonical record and exact draft hashes. It neither executes a model nor
establishes the factual accuracy of a caller-reviewed evidence summary.
"""
import hashlib, json
from response_contract import SourceRole, assess_response, _unique
from run_agent import canonical

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def run(record, question, evidence, bindings):
    if not isinstance(record,dict) or not isinstance(question,str) or not isinstance(evidence,str) or not 1<=len(question)<=16000 or not 1<=len(evidence)<=128000:
        raise ValueError('invalid inputs')
    if record.get('question_sha256')!=sha(question) or record.get('evidence_sha256')!=sha(evidence):
        raise ValueError('question or evidence mismatch')
    if not isinstance(record.get('draft'),str) or not record['draft'] or len(record['draft'])>16384 or record.get('answer_approved') is not False:
        raise ValueError('invalid raw candidate')
    if not isinstance(bindings,dict) or not 1<=len(bindings)<=32:
        raise ValueError('bounded binding map required')
    import re
    from urllib.parse import urlsplit
    labels=set(re.findall(r'\[(S[1-9][0-9]*)\]',evidence))
    if set(bindings)!=labels: raise ValueError('labels must match supplied evidence')
    for label,url in bindings.items():
        if not isinstance(url,str) or not 1<=len(url)<=2048 or any(not 33<=ord(ch)<=126 for ch in url) or '\\' in url or '%' in url:
            raise ValueError('invalid source URL')
        try:
            u=urlsplit(url)
        except (ValueError,UnicodeError) as exc:
            raise ValueError('invalid source URL') from exc
        if u.scheme!='https' or u.netloc!='techdocs.zebra.com' or not u.path.startswith('/') or any(part in ('.','..') for part in u.path.split('/')) or '//' in u.path or u.query:
            raise ValueError('unapproved source URL')
    if len(set(bindings.values()))!=len(bindings): raise ValueError('ambiguous source mapping')
    roles=[SourceRole(label,'frozen_source_label','caller reviewed binding') for label in sorted(bindings)]
    raw=assess_response(record['draft'],record.get('finish_reason'),roles)
    result={'schema':'structured-intake/v1','canonical_record_sha256':hashlib.sha256(canonical(record)).hexdigest(),'raw_draft_sha256':sha(record['draft']),'question_sha256':sha(question),'evidence_sha256':sha(evidence),'binding_map':dict(sorted(bindings.items())),'binding_map_sha256':hashlib.sha256(canonical(bindings)).hexdigest(),'binding_provenance':'CALLER_REVIEW_ASSERTED_NOT_AUTHENTICATED','raw_assessment':raw,'projection':None,'projection_sha256':None,'status':raw['reason'],'answer_approved':False,'publication_approved':False,'semantic_entailment_verified':False,'publisher_authenticity_verified':False}
    if raw['draft_accepted']:
        obj=json.loads(record['draft'],object_pairs_hook=_unique)
        obj['sources']=[bindings[label] for label in obj['sources']]
        projection=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
        projected=assess_response(projection,'EOS',[SourceRole(url,'caller_reviewed_binding','not authenticated') for url in bindings.values()])
        if not projected['draft_accepted']: raise ValueError('projection invalid')
        result.update(projection=projection,projection_sha256=sha(projection),status='URL_BOUND_REVIEW_REQUIRED')
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
