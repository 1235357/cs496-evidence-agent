"""Compose a stage-one caller selection from a previously inspected ranking.

The caller must explicitly assert relevance and provide the exact trace digest
shown in the candidate view. Recompute from the manifest. Never infer review,
accept a saved search result as authority, or approve an answer.
"""
import argparse,json,re,sys
from pathlib import Path
from retrieval_cli import load_manifest,candidates
from urllib.parse import urlsplit
from evidence_intake import Excerpt,eligible

def compose(session,search_input,*,trace,scope_trace,selectors,assert_relevance=False):
    if assert_relevance is not True:
        raise ValueError('explicit caller relevance assertion required')
    if any(not isinstance(t,str) or not re.fullmatch(r'[0-9a-f]{64}',t) for t in (trace,scope_trace)):
        raise ValueError('exact previously inspected ranking and scope digests required')
    if not isinstance(selectors,list) or not 1<=len(selectors)<=20:
        raise ValueError('one to twenty explicit lane:rank selectors required')
    s=candidates(session,search_input); template=s['selection_template']
    if not template or (template['trace_sha256']!=trace or template['scope_review_sha256']!=scope_trace):
        raise ValueError('stale ranking, scope, or no selectable evidence')
    items=[];seen=set();texts=set()
    for key in selectors:
        if not isinstance(key,str) or not re.fullmatch(r'(original|expanded):(?:[1-9]|1[0-9]|20)',key):
            raise ValueError('expected exact lane:rank')
        lane,rank=key.split(':')
        matches=[c for c in s['candidate_excerpts'] if c['selection_item']['lane']==lane and c['rank']==int(rank)]
        if len(matches)!=1:
            raise ValueError('selection not in current ranking')
        candidate=matches[0];item=candidate['selection_item'];task=session['review']['task']
        e=Excerpt(task['product'],task['document_edition'],task['operation'],item['url'],candidate['excerpt'],item['text_sha256'],'CALLER_REVIEW_ASSERTED')
        if urlsplit(item['url']).fragment or not eligible(e):raise ValueError('selected section is not eligible for reviewed evidence')
        identity=(item['url'],item['anchor'])
        if identity in seen:
            raise ValueError('duplicate source section')
        seen.add(identity)
        text_key=(item['url'],item['text_sha256'])
        if text_key in texts:raise ValueError('ambiguous identical section text')
        texts.add(text_key)
        items.append(dict(item,review='CALLER_REVIEW_ASSERTED'))
    return {'selection':dict(template,items=items),'preconditions':None,'draft_review':None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('--trace',required=True);p.add_argument('--scope-trace',required=True)
    p.add_argument('--select',action='append',required=True)
    p.add_argument('--assert-relevance',action='store_true')
    a=p.parse_args()
    try:
        session,si=load_manifest(a.manifest)
        j=compose(session,si,trace=a.trace,scope_trace=a.scope_trace,selectors=a.select,assert_relevance=a.assert_relevance)
        sys.stdout.buffer.write((json.dumps(j,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit('invalid selection input: '+str(e)) from None

if __name__=='__main__':main()
