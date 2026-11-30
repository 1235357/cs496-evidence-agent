"""Recompute local retrieval and construct explicitly reviewed support evidence.

The caller asserts relevance for each selected section. This is not publisher
authentication, semantic entailment, or answer/publication approval.
"""
import hashlib
from urllib.parse import urlsplit
from archive_sections import candidate_section
from archive_workflow import gather
from evidence_intake import Excerpt,eligible
from dataclasses import asdict
from operation_search import search as operation_search
from section_search import search
from support_entry import run as support
from run_agent import canonical

def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

def run(*, session, preconditions, draft_review, search_input, selection):
    if not isinstance(session,dict) or set(session)!={'case_id','question','prediction','review','conflict'}:
        raise ValueError('session evidence is derived, never caller supplied')
    if not isinstance(search_input,dict) or set(search_input) not in ({'revision','registry','captures','limit','operation_description'},{'revision','registry','captures','limit','operation_description','release_context'}):
        raise ValueError('invalid retrieval input')
    review=session['review']
    if not isinstance(review,dict) or not isinstance(review.get('task'),dict):
        raise ValueError('reviewed scope required before selecting evidence')
    task=review['task']
    if task.get('scope_review')!='CALLER_ASSERTED' or not all(isinstance(task.get(k),str) and task[k].strip() for k in ('product','document_edition','operation')):
        raise ValueError('explicit reviewed document scope required')
    if not isinstance(selection,dict) or set(selection)!={'case_id','question_sha256','scope_review_sha256','trace_sha256','items'}:
        raise ValueError('invalid selection review')
    q=session['question']
    if not isinstance(q,str) or selection['case_id']!=session['case_id'] or selection['question_sha256']!=hashlib.sha256(q.encode()).hexdigest():
        raise ValueError('selection not bound to case question')
    if selection['scope_review_sha256']!=digest(review):raise ValueError('selection not bound to exact scope review')
    kwargs=dict(question=q,product=task['product'],version=task['document_edition'],revision=search_input['revision'],registry=search_input['registry'],captures=search_input['captures'],limit=search_input['limit'])
    if 'release_context' in search_input:kwargs['release_context']=search_input['release_context']
    desc=search_input['operation_description']
    if desc is None:
        receipt=search(**kwargs);lanes={'original':receipt}
    else:
        if not isinstance(desc,dict) or set(desc)!={'operation','operation_review'}:raise ValueError('invalid operation description')
        receipt=operation_search(**kwargs,**desc);lanes={k:receipt[k] for k in ('original','expanded')}
    if selection['trace_sha256']!=receipt['trace_sha256']:
        raise ValueError('stale or unbound retrieval trace')
    items=selection['items']
    if not isinstance(items,list) or not 1<=len(items)<=20:raise ValueError('bounded reviewed items required')
    evidence=[];seen=set();text_keys=set();bindings=[];selected_captures=[]
    for item in items:
        if not isinstance(item,dict) or set(item)!={'lane','url','anchor','text_sha256','capture_blob','review'} or item['review']!='CALLER_REVIEW_ASSERTED':
            raise ValueError('explicit evidence selection required')
        if not all(isinstance(item[k],str) and item[k] for k in item):raise ValueError('invalid selection field')
        if item['lane'] not in lanes or urlsplit(item['url']).fragment:raise ValueError('invalid lane or capture URL')
        key=(item['url'],item['anchor'])
        if key in seen:raise ValueError('duplicate reviewed section')
        seen.add(key)
        matched=[c for c in lanes[item['lane']]['ranked'] if all(c[k]==item[k] for k in ('url','anchor','text_sha256','capture_blob'))]
        if len(matched)!=1:raise ValueError('selection not in recomputed ranking')
        raw=next(c['raw'] for c in search_input['captures'] if c['url']==item['url'])
        section=candidate_section(raw,url=item['url'],anchor=item['anchor'],registry=search_input['registry'],revision=search_input['revision'])
        if section['status']!='CANDIDATE_SECTION' or any(section[k]!=item[k] for k in ('text_sha256','capture_blob')):raise ValueError('section identity drift')
        e=Excerpt(task['product'],task['document_edition'],task['operation'],item['url'],section['text'],section['text_sha256'],item['review'])
        if not eligible(e):raise ValueError('section not eligible for asserted review')
        text_key=(e.url,e.excerpt_sha256)
        if text_key in text_keys:raise ValueError('ambiguous identical text in same URL')
        text_keys.add(text_key)
        raw_sha256=hashlib.sha256(raw).hexdigest()
        capture_identity=next(c for c in lanes[item['lane']]['input_captures'] if c['url']==item['url'])
        if capture_identity['sha256']!=raw_sha256:raise ValueError('capture raw identity drift')
        evidence.append(asdict(e));bindings.append(dict(item,raw_sha256=raw_sha256));selected_captures.append({'url':item['url'],'anchor':item['anchor'],'raw':raw})
    archive=gather(question=q,product=task['product'],version=task['document_edition'],operation=task['operation'],revision=search_input['revision'],registry=search_input['registry'],captures=selected_captures)
    if draft_review is not None:
        if not isinstance(draft_review,dict) or set(draft_review)!={'mappings','attempts','annotations','coverage_asserted'}:raise ValueError('draft archive must be derived from selected captures')
        mappings=draft_review['mappings']
        exact={(b['url'],b['anchor'],b['text_sha256']) for b in bindings}
        if not isinstance(mappings,list) or any(not isinstance(m,dict) or (m.get('url'),m.get('anchor'),m.get('text_sha256')) not in exact for m in mappings):raise ValueError('draft mappings must bind exact selected section')
        draft_review=dict(draft_review,archive=archive)
    result=support({'session':dict(session,evidence=evidence),'preconditions':preconditions,'draft_review':draft_review})
    out={'schema':'retrieval-reviewed-support/v1','retrieval_trace_sha256':receipt['trace_sha256'],'selection_sha256':digest(selection),'archive_trace_sha256':archive['trace_sha256'],'section_bindings':bindings,'support_result':result,'status':result['status'],'answer_approved':False,'source_authenticity_verified':False,'semantic_entailment_verified':False,'independent_review_verified':False}
    out['trace_sha256']=digest(out)
    return out
