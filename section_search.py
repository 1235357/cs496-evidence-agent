"""Rank same-edition headings from pinned local documentation captures.

This is candidate retrieval, not semantic entailment or evidence approval.
No network access, inferred version, or automatic fallback is provided.
"""
import hashlib,math,re
from collections import Counter
from html.parser import HTMLParser
from archive_discovery import scope, git_blob
from archive_sections import candidate_section
from run_agent import canonical
from release_heading_context import classify

STOP={'a','an','the','to','in','on','of','is','it','be','can','i','how','what','which','does','do','with','for','and','or','my','this','from','using','use','used','get','check'}
class Headings(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.cur=None
    def handle_starttag(self,t,a):
        if re.fullmatch(r'h[1-6]',t):
            attrs=dict(a);identity=attrs.get('id')
            if identity:self.cur=[t,identity,[]]
    def handle_data(self,d):
        if self.cur:self.cur[2].append(d)
    def handle_endtag(self,t):
        if self.cur and self.cur[0]==t:
            self.ids.append((self.cur[1],' '.join(' '.join(self.cur[2]).split())));self.cur=None

def tokens(s):
    compounds=[x.casefold() for x in re.findall(r'[A-Za-z][A-Za-z0-9]*',s) if re.search(r'[a-z0-9][A-Z]',x)]
    s=re.sub(r'([a-z0-9])([A-Z])',r'\1 \2',s)
    words=[x for x in re.findall(r'[a-z][a-z0-9]+',s.casefold()) if x not in STOP]
    return [x[:-3]+'y' if x.endswith('ies') and len(x)>4 else x[:-1] if x.endswith('s') and len(x)>4 and not x.endswith(('ss','us','is')) else x for x in words]+compounds

def search(*,question,product,version,revision,registry,captures,limit=5,release_context=False):
    if not all(isinstance(x,str) and x.strip() for x in (question,product,revision)) or len(question)>16000 or type(limit) is not int or not 1<=limit<=20:raise ValueError('invalid query')
    if type(release_context) is not bool:raise ValueError('release context mode must be boolean')
    if version is not None and (not isinstance(version,str) or not re.fullmatch(r'\d+(?:\.\d+)+',version)):raise ValueError('explicit numeric document edition required')
    if not isinstance(captures,list) or len(captures)>32:raise ValueError('bounded capture list required')
    if not isinstance(registry,dict) or not isinstance(registry.get('rows'),list) or len(registry['rows'])>10000:raise ValueError('bounded registry required')
    inputs=[];seen=set();total_bytes=0
    for row in captures:
        if not isinstance(row,dict) or set(row)!={'url','raw'} or not isinstance(row['url'],str) or not isinstance(row['raw'],bytes) or len(row['raw'])>8_000_000:raise ValueError('invalid capture')
        url=row['url']
        if url in seen:raise ValueError('duplicate capture URL')
        seen.add(url);total_bytes+=len(row['raw'])
        inputs.append({'url':url,'sha256':hashlib.sha256(row['raw']).hexdigest(),'git_blob':git_blob(row['raw'])})
    if total_bytes>32_000_000:raise ValueError('capture budget exceeded')
    receipt={'schema':'section-search/v1','archive_revision':revision,'question_sha256':hashlib.sha256(question.encode()).hexdigest(),'product':product,'version':version,'limit':limit,'ranked':[],'rejected_captures':[],'eligible_section_count':0,'input_captures':inputs,'candidate_count':0,'omitted_count':0,'registry_sha256':hashlib.sha256(canonical(registry)).hexdigest(),'ranking_order':'matched_term_count descending, score descending, URL and anchor ascending','answer_approved':False,'source_authenticity_verified':False,'completeness_verified':False}
    if release_context:
        receipt.update(release_context_mode='CURRENT_RELEASE_ONLY',contextual_candidates=[],contextual_candidate_count=0,contextual_omitted_count=0)
    if version is None:receipt['status']='CLARIFY_DOCUMENT_EDITION'
    else:
        expected=(product,version.replace('.','-'));candidates=[];contextual=[]
        query=set(tokens(question))-set(tokens(product))
        for row in captures:
            url=row['url']
            if scope(url)!=expected:
                receipt['rejected_captures'].append({'url':url,'reason':'SCOPE_MISMATCH'});continue
            p=Headings()
            try:p.feed(row['raw'].decode('utf-8'));p.close()
            except (UnicodeError,ValueError):receipt['rejected_captures'].append({'url':url,'reason':'INVALID_HTML'});continue
            if len(p.ids)>128:raise ValueError('heading limit exceeded')
            contexts=classify(row['raw'],product,version) if release_context else {}
            valid=0
            for anchor,title in p.ids:
                sec=candidate_section(row['raw'],url=url,anchor=anchor,registry=registry,revision=revision)
                if sec['status']!='CANDIDATE_SECTION':continue
                valid+=1
                body=tokens(sec['text']); count=Counter(body); heading=set(tokens(title+' '+anchor))
                overlap=query&set(count); heading_overlap=query&heading
                score=sum(1+math.log(count[t]) for t in (sorted(overlap) if release_context else overlap))/math.sqrt(max(1,len(body)))+2*len(heading_overlap)
                if score:
                    c={'url':url,'anchor':anchor,'title':title,'text_sha256':sec['text_sha256'],'capture_blob':sec['capture_blob'],'score':round(score,8),'matched_terms':sorted(overlap|heading_overlap),'status':'CANDIDATE_SECTION_REVIEW_REQUIRED'}
                    if release_context:
                        context=contexts.get(anchor,{'release_context_lane':'UNVERIFIED_HEADING_CONTEXT','heading_ancestry':[]})
                        c.update(context);c['section_applicability_verified']=False
                        if context['release_context_lane'] in ('HISTORICAL_CONTEXT_REVIEW_REQUIRED','MIXED_RELEASE_CONTEXT_REVIEW_REQUIRED','UNVERIFIED_HEADING_CONTEXT'):
                            contextual.append(dict(c,status='CONTEXT_ONLY_NOT_SELECTABLE'));continue
                    candidates.append(c)
            receipt['eligible_section_count']+=valid
            if not valid:receipt['rejected_captures'].append({'url':url,'reason':'NO_VERIFIED_SECTIONS'})
        candidates.sort(key=lambda v:(-len(v['matched_terms']),-v['score'],v['url'],v['anchor']))
        if release_context:
            contextual.sort(key=lambda v:(-len(v['matched_terms']),-v['score'],v['url'],v['anchor']))
            receipt.update(contextual_candidates=contextual[:limit],contextual_candidate_count=len(contextual),contextual_omitted_count=max(0,len(contextual)-limit))
        receipt['ranked']=candidates[:limit]
        receipt['candidate_count']=len(candidates);receipt['omitted_count']=max(0,len(candidates)-limit)
        receipt['status']='LEXICAL_CANDIDATES_REVIEW_REQUIRED' if candidates and len(candidates[0]['matched_terms'])>=2 else 'WEAK_MATCH_REVIEW_REQUIRED' if candidates else 'NO_MATCHING_LOCAL_SECTIONS'
        receipt['top_score_tied']=len(candidates)>1 and (len(candidates[0]['matched_terms']),candidates[0]['score'])==(len(candidates[1]['matched_terms']),candidates[1]['score'])
    receipt['trace_sha256']=hashlib.sha256(canonical(receipt)).hexdigest()
    return receipt
