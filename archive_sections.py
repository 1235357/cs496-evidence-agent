"""Extract normalized candidate text from a unique heading in a caller-pinned article.
No browser visibility, publisher authentication, or answer approval is established.
"""
from html.parser import HTMLParser
import hashlib
from archive_discovery import scope,git_blob

VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
EXCLUDE={'script','style','template','noscript','nav','footer','aside','header'}

class Sections(HTMLParser):
    def __init__(self,anchor,container):
        super().__init__();self.anchor=anchor;self.container=container
        self.matches=0;self.containers=0;self.heading_matches=0;self.active=False;self.level=None;self.parts=[];self.stack=[];self.invalid=False;self.closed_containers=0
    def handle_starttag(self,tag,attrs):
        props=dict(attrs); ident=props.get('id')
        if sum(k=='id' for k,_ in attrs)>1:self.invalid=True
        if ident==self.anchor:self.matches+=1
        if ident==self.container:self.containers+=1
        in_container=any(c for _,c,_ in self.stack)
        hidden=any(h for _,_,h in self.stack) or tag in EXCLUDE or 'hidden' in props or (props.get('aria-hidden') or '').lower()=='true'
        is_container=ident==self.container
        if tag not in VOID:self.stack.append((tag,is_container,hidden))
        if hidden or not (in_container or is_container):return
        if len(tag)==2 and tag[0]=='h' and tag[1] in '123456':
            level=int(tag[1])
            if self.active and level<=self.level:self.active=False
            if ident==self.anchor:
                self.heading_matches+=1;self.active=True;self.level=level
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                if any(c for _,c,_ in self.stack[i+1:]):self.invalid=True
                if self.stack[i][1]:self.closed_containers+=1
                if any(c for _,c,_ in self.stack[i:]):self.active=False
                del self.stack[i:];break
    def handle_data(self,data):
        if self.active and not any(h for _,_,h in self.stack):self.parts.append(data)

def candidate_section(raw,*,url,anchor,registry,revision,container='mainContent'):
    result={'url':url,'anchor':anchor,'status':'UNVERIFIED_CAPTURE','answer_approved':False,'publisher_authenticity_verified':False,'normalized_not_verbatim':True,'normalization':'whitespace-separated text nodes; inline adjacency may change'}
    if not isinstance(raw,bytes) or len(raw)>8_000_000 or not scope(url) or not isinstance(anchor,str) or not anchor or not isinstance(container,str) or not container:return result
    if not isinstance(revision,str) or not revision or not isinstance(registry,dict) or revision!=registry.get('archive_commit'):return result
    if not isinstance(registry.get('rows'),list) or any(not isinstance(r,dict) for r in registry['rows']):return result
    blob=git_blob(raw)
    rows=[r for r in registry['rows'] if r.get('url')==url]
    if len(rows)!=1 or rows[0].get('blob')!=blob or any(r.get('blob')==blob and r.get('review')=='QUARANTINE_FOR_VERSION_EVIDENCE' for r in registry.get('rows',[])):return result
    result.update(capture_blob=blob,archive_revision=revision,container=container)
    try:
        parser=Sections(anchor,container);parser.feed(raw.decode('utf-8'));parser.close()
    except (UnicodeError,ValueError):return result
    if parser.invalid or parser.closed_containers!=1 or parser.containers!=1 or parser.matches!=1 or parser.heading_matches!=1 or any(c for _,c,_ in parser.stack):
        result['status']='ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS';return result
    value=' '.join(' '.join(parser.parts).split())
    if not value or len(value)>12000:
        result['status']='SECTION_EMPTY_OR_TOO_LARGE';return result
    result.update(status='CANDIDATE_SECTION',text=value,text_sha256=hashlib.sha256(value.encode()).hexdigest())
    return result
