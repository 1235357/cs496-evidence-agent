"""Conservative structural release-context hints in a local pinned HTML capture.

Only used for explicitly requested current-edition retrieval. History is not
false or obsolete by definition; it is kept out of the direct selection lane.
"""
from html.parser import HTMLParser
import re
from archive_sections import EXCLUDE,VOID

class VisibleHeadings(HTMLParser):
    def __init__(self,container='mainContent'):
        super().__init__();self.container=container;self.stack=[];self.items=[];self.current=None;self.container_count=0;self.closed=0;self.invalid=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);ident=a.get('id')
        if sum(k=='id' for k,_ in attrs)>1:self.invalid=True
        if self.current and re.fullmatch(r'h[1-6]',tag):self.invalid=True
        is_container=ident==self.container
        if is_container:self.container_count+=1
        hidden=tag in EXCLUDE or 'hidden' in a or (a.get('aria-hidden') or '').lower()=='true' or any(r[2] for r in self.stack)
        in_scope=is_container or any(r[1] for r in self.stack)
        if tag not in VOID:self.stack.append((tag,is_container,hidden))
        if self.current and not hidden and tag=='br':self.current[2].append(' ')
        if in_scope and not hidden and re.fullmatch(r'h[1-6]',tag):self.current=[tag,ident,[]]
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_data(self,text):
        if self.current and not any(r[2] for r in self.stack):self.current[2].append(text)
    def handle_endtag(self,tag):
        if self.current and tag==self.current[0]:
            level,anchor,parts=self.current;self.items.append({'level':int(level[1]),'anchor':anchor,'title':' '.join(''.join(parts).split())});self.current=None
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                if any(r[1] for r in self.stack[i+1:]):self.invalid=True
                if self.stack[i][1]:self.closed+=1
                del self.stack[i:];break

def release_marker(title,product):
    title=title.strip().rstrip(':').strip()
    words=product.replace('-',' ')
    pat=r"^(?:what['’]s new in|added in)\s+(?:"+re.escape(words)+r'\s+)?(\d+(?:\.\d+)+)\s*$'
    m=re.fullmatch(pat,title,re.I)
    return m.group(1) if m else None

def classify(raw,product,edition):
    parser=VisibleHeadings()
    try:parser.feed(raw.decode('utf-8'));parser.close()
    except (ValueError,UnicodeError):return {}
    if parser.invalid or parser.current or parser.container_count!=1 or parser.closed!=1 or any(r[1] for r in parser.stack):return {}
    chain=[];entries=[];unique={}
    for i,item in enumerate(parser.items):
        chain=[j for j in chain if entries[j]['heading']['level']<item['level']]
        ancestry=[entries[j]['heading'] for j in chain]+[item]
        marker=[release_marker(h['title'],product) for h in ancestry]
        versions=[m for m in marker if m is not None]
        historical=any(h['title'].strip().rstrip(':').strip().casefold() in ('version history','release history') for h in ancestry) or any(v!=edition for v in versions)
        lane='HISTORICAL_CONTEXT_REVIEW_REQUIRED' if historical else 'CURRENT_RELEASE_MARKER_REVIEW_REQUIRED' if versions else 'UNCLASSIFIED_RELEASE_CONTEXT_REVIEW_REQUIRED'
        entries.append({'heading':item,'ancestor_indices':chain[:],'release_context_lane':lane,'heading_ancestry':ancestry})
        chain.append(i)
        if item['anchor']:unique.setdefault(item['anchor'],[]).append(i)
    # A parent excerpt can contain the history even if its own title is current.
    for e in entries:
        if e['release_context_lane']=='HISTORICAL_CONTEXT_REVIEW_REQUIRED':
            for j in e['ancestor_indices']:
                if entries[j]['release_context_lane']!='HISTORICAL_CONTEXT_REVIEW_REQUIRED':entries[j]['release_context_lane']='MIXED_RELEASE_CONTEXT_REVIEW_REQUIRED'
    return {a:{k:entries[ids[0]][k] for k in ('release_context_lane','heading_ancestry')} for a,ids in unique.items() if len(ids)==1}
