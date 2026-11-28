"""Discover same-version candidate document links in pinned offline landing copies.
No network, source authenticity or answer approval. Derived copies may be incomplete.
"""
import hashlib,re
from html.parser import HTMLParser
from urllib.parse import urlsplit

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            title=dict(attrs).get('title','')
            self.current=[title,[]]
    def handle_data(self,data):
        if self.current is not None: self.current[1].append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.current is not None:
            title,parts=self.current; self.current=None
            for prefix in ('Source: ','Original reference (inactive): '):
                if title.startswith(prefix):
                    self.links.append((title[len(prefix):], ' '.join(' '.join(parts).split())))
                    break

def git_blob(raw):
    return hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()

def scope(url):
    try:
        u=urlsplit(url); parts=u.path.strip('/').split('/')
        if u.scheme=='https' and u.netloc=='techdocs.zebra.com' and not u.query and len(parts)>=2 and re.fullmatch(r'\d+(?:-\d+)+',parts[1]):
            return tuple(parts[:2])
    except ValueError:
        pass
    return None

def discover(registry, revision, root_url, raw, terms=()):
    out={'root_url':root_url,'archive_revision':revision,'status':'UNVERIFIED_CAPTURE',
         'links':[],'answer_approved':False,'source_authenticity_verified':False}
    if revision!=registry.get('archive_commit'): return out
    if not isinstance(raw,bytes): return out
    blob=git_blob(raw); out['capture_blob']=blob
    rows=registry['rows']
    if any(r['blob']==blob and r['review']=='QUARANTINE_FOR_VERSION_EVIDENCE' for r in rows):
        out['status']='QUARANTINED_CAPTURE'; return out
    row=next((r for r in rows if r['url']==root_url and r['blob']==blob),None)
    root_scope=scope(root_url)
    if not row or not root_scope: return out
    parser=Links(); parser.feed(raw.decode('utf-8')); parser.close()
    tokens={t.casefold() for t in terms if isinstance(t,str) and t.strip()}
    unique={}
    for url,label in parser.links:
        if scope(url)!=root_scope or url.rstrip('/')==root_url.rstrip('/'): continue
        if not all(t in (label+' '+url).casefold() for t in tokens): continue
        unique.setdefault(url,label)
    out['status']='DOCUMENT_LINK_CANDIDATES' if unique else 'NO_MATCHING_LINKS'
    out['root_review']=row['review']
    out['links']=[{'url':u,'label':unique[u],'status':'TARGET_CONTENT_NOT_VERIFIED'} for u in sorted(unique)]
    return out
