"""Bind human version-role judgments to an exact question and mention span.

A matching literal is not proof of an installed release or source applicability.
Unselected mentions remain unresolved. This module never modifies task scope.
"""
from version_mentions import mentions
from retrieval_review import digest
from copy import deepcopy
ROLES={'AFFECTED_REPORTED','PREVIOUS_REPORTED','COMPARISON_REPORTED','DOCUMENT_REFERENCE','PLANNED_TARGET','API_CONTEXT_REPORTED','OTHER_OR_UNCERTAIN'}

def inspect(question,case_id):
    if not isinstance(case_id,str) or not case_id.strip() or len(case_id)>256:raise ValueError('bounded case ID required')
    out=mentions(question)
    out['case_id']=case_id
    out['mentions_sha256']=digest(out)
    return out

def bind(question,judgment,case_id):
    if not isinstance(judgment,dict) or set(judgment)!={'case_id','question_sha256','mentions_sha256','assignments','review'} or judgment['review']!='CALLER_ASSERTED':
        raise ValueError('explicit caller role review required')
    current=inspect(question,case_id)
    if (judgment['case_id'],judgment['question_sha256'],judgment['mentions_sha256'])!=(case_id,current['question_sha256'],current['mentions_sha256']):raise ValueError('stale question or mention candidates')
    assignments=judgment['assignments']
    if not isinstance(assignments,list) or len(assignments)>32:raise ValueError('bounded review list required')
    byspan={(m['start'],m['end']):m for m in current['mentions']};seen=set(); reviewed=[]
    for a in assignments:
        if not isinstance(a,dict) or set(a)!={'start','end','literal','role'} or type(a['start']) is not int or type(a['end']) is not int or not isinstance(a['role'],str) or a['role'] not in ROLES:raise ValueError('invalid assignment')
        k=(a['start'],a['end']);m=byspan.get(k)
        if not m or k in seen or a['literal']!=m['literal']:raise ValueError('stale, duplicate or unbound candidate')
        seen.add(k);reviewed.append(dict(m,role=a['role'],role_review='CALLER_ASSERTED'))
    affected={m['literal'] for m in reviewed if m['role']=='AFFECTED_REPORTED'}
    unresolved=any(m['role']=='OTHER_OR_UNCERTAIN' for m in reviewed)
    range_only=any(v.endswith('+') for v in affected)
    remaining=[deepcopy(m) for k,m in byspan.items() if k not in seen]
    out={'schema':'version-role-review/v2' if any(m['role']=='API_CONTEXT_REPORTED' for m in reviewed) else 'version-role-review/v1','case_id':case_id,'question_sha256':current['question_sha256'],'mentions_sha256':current['mentions_sha256'],'judgment_sha256':digest(judgment),'reviewed_mentions':reviewed,'unreviewed_mentions':remaining,
         'status':'NO_VERSION_MENTIONS' if not byspan else 'CONFLICTING_AFFECTED_REPORTS' if len(affected)>1 else 'MENTION_REVIEW_INCOMPLETE' if remaining else 'ROLE_UNCERTAINTY_REMAINS' if unresolved else 'AFFECTED_RANGE_REQUIRES_CLARIFICATION' if range_only else 'ROLE_CANDIDATES_REVIEWED',
         'affected_reported_release_candidate':next(iter(affected)) if len(affected)==1 and not remaining and not unresolved and not range_only else None,
         'scope_modified':False,'device_verified':False,'source_applicability_reviewed':False,'answer_approved':False,'publication_approved':False}
    out['trace_sha256']=digest(out);return out


def main():
    import argparse,json,sys
    from pathlib import Path
    from retrieval_cli import load_manifest,read_json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['inspect','bind']);p.add_argument('manifest',type=Path);p.add_argument('--judgment',type=Path);a=p.parse_args()
    try:
        s,_=load_manifest(a.manifest)
        from support_session import run_session
        run_session(dict(s,evidence=[]))
        if a.mode=='inspect':
            if a.judgment is not None:raise ValueError('inspect does not accept judgment')
            out=inspect(s['question'],s['case_id'])
        else:
            if a.judgment is None:raise ValueError('explicit role judgment required')
            out=bind(s['question'],read_json(a.judgment),s['case_id'])
        sys.stdout.buffer.write((json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8'))
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:raise SystemExit('invalid version role review: '+str(e)) from None
if __name__=='__main__':main()
