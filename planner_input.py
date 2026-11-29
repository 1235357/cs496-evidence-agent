"""Build an inert, private input for the pinned upstream offline planner."""
import argparse
import json
import re
import sys
from pathlib import Path
from retrieval_cli import load_manifest, read_json
from scope_handoff import build as build_scope

PRODUCTS = frozenset(('datawedge','ehs','enterprise-browser','emdk-for-android','stagenow'))
STATES = frozenset(('EVIDENCE_REVIEW_REQUIRED','NO_MATCHING_LOCAL_SECTIONS','RETRIEVE_MORE','CLARIFY'))
JS_TRIM = '\t\v\f \xa0\ufeff\n\r\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'
EDITION = re.compile(r'(?:0|[1-9][0-9]{0,2})(?:\.(?:0|[1-9][0-9]{0,2})){1,2}')
URL = re.compile(r'https://techdocs\.zebra\.com(?P<path>/[a-zA-Z0-9._/-]+)(?:#[A-Za-z0-9_.:-]{1,100})?')

def exact_text(value, minimum, maximum, name):
    if not isinstance(value,str) or value.strip(JS_TRIM)!=value:
        raise ValueError('invalid '+name)
    try:
        size=len(value.encode('utf-16-le'))//2
    except UnicodeError:
        raise ValueError('invalid '+name) from None
    if not minimum<=size<=maximum:
        raise ValueError('invalid '+name)
    return value

def build(session, search_input, source_urls, judgment=None):
    """Recompute locally; only explicit URLs, never automatic applicability."""
    if not isinstance(session,dict):
        raise ValueError('invalid session')
    question=exact_text(session.get('question'),12,1800,'question')
    case_id=session.get('case_id')
    if not isinstance(case_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',case_id):
        raise ValueError('invalid case ID')
    h=build_scope(session,search_input,judgment)
    legacy=h['legacy_projection']
    if legacy['disposition']!='PROVISIONAL_PROJECTION' or h['source_status'] not in STATES:
        raise ValueError('unsupported scope or retrieval state')
    kind=legacy['kind']
    if kind not in ('runtime','planning'):
        raise ValueError('unsupported purpose')
    product=h['scope_review']['task']['product']
    version=legacy['version']
    if product not in PRODUCTS or not isinstance(version,str) or not EDITION.fullmatch(version):
        raise ValueError('invalid product or canonical edition')
    reported=legacy['reported_installed_version']
    if reported is not None:
        exact_text(reported,1,64,'reported release')
    if not isinstance(source_urls,list) or not 1<=len(source_urls)<=2:
        raise ValueError('select one or two URLs')
    urls=[]
    for raw in source_urls:
        m=URL.fullmatch(raw) if isinstance(raw,str) and len(raw)<=1200 else None
        if not m or raw in urls:
            raise ValueError('invalid or duplicate source URL')
        parts=m.group('path').split('/')
        if parts[1:3]!=[product,version.replace('.','-')] or any(x in ('.','..') for x in parts):
            raise ValueError('source must match product and edition')
        urls.append(raw)
    return {'case_id':case_id,'question':question,'product':product,'version':version,
            'version_context':{'kind':kind,'reported_installed_version':reported,
            'target_configuration_state':'undecided' if kind=='planning' else 'not_applicable',
            'target_configuration':None,'installed_version_relevant':kind=='runtime'},
            'source_urls':urls,'source_applicability_reviewed':False,'action':'plan'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--judgment',type=Path)
    p.add_argument('--source-url',action='append',required=True)
    a=p.parse_args()
    try:
        s,si=load_manifest(a.manifest)
        j=read_json(a.judgment) if a.judgment else None
        if a.judgment and not isinstance(j,dict):
            raise ValueError('explicit judgment object required')
        out=build(s,si,a.source_url,j)
        sys.stdout.buffer.write((json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as exc:
        raise SystemExit('invalid planner input: '+str(exc)) from None

if __name__=='__main__':
    main()
