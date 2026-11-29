"""Local scope handoff proposal, not an upstream compatibility assertion."""
from copy import deepcopy
from retrieval_review import run, digest
from support_session import run_session
from retrieval_cli import candidates, load_manifest, read_json


def build(session, search_input, judgment=None):
    """Recompute source receipts. No imported receipt is treated as authority."""
    if not isinstance(session,dict) or set(session)!={'case_id','question','prediction','review','conflict'}:
        raise ValueError('invalid source session')
    initial = run_session(dict(session, evidence=[]))
    review = session['review']
    task = review['task'] if review else None
    purpose = initial['reviewed_intent']
    edition = task.get('document_edition') if task else None
    installed = task.get('installed_release') if task else None
    target = task.get('target_release') if task else None
    result = None
    if judgment is not None:
        if initial['status'] in ('ESCALATE','SCOPE_REVIEW_REQUIRED','SCOPE_CLARIFICATION_REQUIRED'):
            raise ValueError('scope cannot support selection')
        if not isinstance(judgment, dict) or set(judgment) != {'selection','preconditions','draft_review'}:
            raise ValueError('invalid judgment')
        result = run(session=session, search_input=search_input, **judgment)
    candidate = None if result is not None else candidates(session, search_input)
    candidate_trace = None if candidate is None else digest(candidate)
    # Projection deliberately does not claim acceptance by legacy framework.
    kind, disposition = 'unknown', 'LEGACY_PURPOSE_UNMAPPED'
    if purpose == 'RUNTIME' and target is None:
        kind, disposition = 'runtime', 'PROVISIONAL_PROJECTION'
    elif purpose == 'PLANNING' and installed is None:
        kind, disposition = 'planning', 'PROVISIONAL_PROJECTION'
    if initial['status'] == 'ESCALATE':
        kind, disposition = 'unknown', 'BLOCKED_CONFLICT'
    if purpose not in ('DOCUMENT_FACT','RUNTIME','PLANNING') or initial['status']=='ESCALATE':
        edition = None
    projection = {'version': edition, 'kind': kind, 'reported_installed_version': installed if kind == 'runtime' else None,
                  'target_release_candidate': target if kind == 'planning' else None, 'disposition': disposition}
    out = {'schema':'cs496-scope-handoff/v1','case_id':initial['case_id'], 'question_sha256':initial['question_sha256'],
           'prediction_sha256':initial['prediction_sha256'], 'reviewed_purpose':purpose,
           'scope_review':deepcopy(review), 'scope_review_sha256':initial.get('review_sha256'),
           'legacy_projection':projection, 'source_status':result['status'] if result else candidate['status'],
           'candidate_sha256':candidate_trace, 'local_input_trace_sha256':initial['input_sha256'],
           'reviewed_retrieval':deepcopy(result), 'source_applicability_reviewed':False,
           'answer_approved':False,'publication_approved':False,'execution_approved':False,'device_verified':False,
           'upstream_compatibility_verified':False}
    if session['prediction'] is None:out.update(schema='cs496-scope-handoff/v2',model_inference_status='NOT_RUN')
    out['handoff_sha256'] = digest(out)
    return out


def verify(handoff, session, search_input, judgment=None):
    """Replay from trusted local inputs; equality is identity, not approval."""
    if digest(handoff) != digest(build(session, search_input, judgment)):
        raise ValueError('handoff mismatch or unsupported schema')
    return True


def main():
    import argparse,json,sys
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['build','verify']);p.add_argument('manifest',type=Path)
    p.add_argument('--judgment',type=Path);p.add_argument('--handoff',type=Path)
    a=p.parse_args()
    try:
        s,si=load_manifest(a.manifest)
        j=read_json(a.judgment) if a.judgment else None
        if a.judgment and not isinstance(j,dict):raise ValueError('explicit judgment object required')
        if a.mode=='build':
            if a.handoff:raise ValueError('build does not accept a handoff')
            out=build(s,si,j)
        else:
            if not a.handoff:raise ValueError('verify requires a handoff')
            h=read_json(a.handoff,4_000_000);verify(h,s,si,j)
            out={'status':'LOCAL_REPLAY_MATCH','handoff_sha256':h['handoff_sha256'],'upstream_compatibility_verified':False,'answer_approved':False}
        encoded=(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
        if len(encoded)>4_000_000:raise ValueError('handoff exceeds output bound')
        sys.stdout.buffer.write(encoded)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit('invalid handoff input: '+str(e)) from None

if __name__=='__main__':main()
