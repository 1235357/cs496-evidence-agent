"""Bind candidate-section trace to a bounded draft-review replay.

Role interpretations are caller-supplied and must be independently checked.
Neither a trace nor a valid draft proves source truth or authorizes publication.
"""
import hashlib
from run_agent import canonical
from response_workflow import evaluate_attempts

def review_candidate(archive_result, mappings, attempts):
    if not isinstance(archive_result,dict) or archive_result.get('schema')!='archive-candidate-workflow/v1':
        raise ValueError('archive workflow result required')
    source=dict(archive_result)
    trace=source.pop('trace_sha256',None)
    if trace!=hashlib.sha256(canonical(source)).hexdigest():
        raise ValueError('archive trace mismatch')
    if source.get('answer_approved') is not False or not isinstance(source.get('sections'),list):
        raise ValueError('invalid archive candidate packet')
    if not isinstance(mappings,list) or len(mappings)>32: raise ValueError('bounded mappings required')
    if source.get('status')!='CANDIDATE_REVIEW_REQUIRED':
        if mappings or attempts: raise ValueError('no attempts or mappings without candidate evidence')
        return {'status':source.get('status'),'archive_trace_sha256':trace,'answer_approved':False,'review_replay':None}
    sections={}
    for s in source['sections']:
        if s.get('status')!='CANDIDATE_SECTION':continue
        key=(s.get('url'),s.get('anchor'),s.get('text_sha256'))
        val=s.get('text')
        if not all(isinstance(x,str) and x for x in key) or not isinstance(val,str) or hashlib.sha256(val.encode()).hexdigest()!=key[2]:
            raise ValueError('candidate section digest mismatch')
        if key in sections: raise ValueError('ambiguous candidate section')
        sections[key]=val
    roles=[]; mapped=set()
    for m in mappings:
        if not isinstance(m,dict) or set(m)!={'url','anchor','text_sha256','role','statement','conflict_group','value'}:
            raise ValueError('invalid role mapping')
        key=(m['url'],m['anchor'],m['text_sha256'])
        if key not in sections or key in mapped: raise ValueError('unbound or duplicate mapping')
        mapped.add(key)
        roles.append({k:m[k] for k in ('url','role','statement','conflict_group','value')})
    if not roles or not attempts: raise ValueError('candidate review needs caller role mapping and recorded attempt')
    review=evaluate_attempts({'question':source['question'],'sources':roles,'attempts':attempts})
    return {'status':review['status'],'archive_trace_sha256':trace,'mapping_sha256':hashlib.sha256(canonical(mappings)).hexdigest(),'mapping_bindings':[{k:m[k] for k in ('url','anchor','text_sha256','role')} for m in mappings],'review_replay':review,'answer_approved':False,'source_mapping_verified':False}
