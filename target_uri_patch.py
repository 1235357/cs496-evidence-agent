"""Candidate-only, reversible TargetURI list-item revision on reviewed 5.4 evidence."""
import hashlib,re
from html import escape
from legacy_reference import Scanner
from target_uri_handoff import TARGET_STOP,linked_target_uri
from api_workbench import plan
from case_workbench import json_bytes

OLD=b'<li>String containing the URI of the source file</li>'
NEW=b'<li>String specifying the destination URI on the remote server.</li>'
MARKED=b'<li><del>String containing the URI of the source file</del> <ins>String specifying the destination URI on the remote server.</ins> <sup>[1]</sup></li>'
def sha(b):return hashlib.sha256(b).hexdigest()

class Locator(Scanner):
    def __init__(self,text):
        super().__init__('target-uri')
        self.text=text
        self.starts=[0]+[m.end() for m in re.finditer('\n',text)]
        self.matches=[]
        self.heading_depth=None
        self.scope_depth=None
        self.heading_closed=False
    def handle_starttag(self,tag,attrs):
        if tag=='li' and not attrs and self.active and self.heading_closed and self.scope_depth is not None and len(self.stack)>=self.scope_depth and self.stack and self.stack[-1][0] in ('ul','ol') and any(x[1] for x in self.stack) and not any(x[2] or x[0] in ('pre','code') for x in self.stack):
            line,col=self.getpos()
            start=self.starts[line-1]+col
            if self.text.startswith(OLD.decode(),start):
                self.matches.append(len(self.text[:start].encode()))
        super().handle_starttag(tag,attrs)
        if tag in ('h2','h4') and dict(attrs).get('id')==self.anchor and self.active:
            self.heading_depth=len(self.stack)
            self.scope_depth=self.heading_depth-1
            self.heading_closed=False
    def handle_endtag(self,tag):
        depth=len(self.stack)
        closes_heading=(self.heading_depth is not None and tag in ('h2','h4') and depth>=self.heading_depth and self.stack[self.heading_depth-1][0]==tag)
        super().handle_endtag(tag)
        if closes_heading and len(self.stack)==self.heading_depth-1:self.heading_closed=True
        if self.scope_depth is not None and len(self.stack)<self.scope_depth:
            self.active=False;self.heading_closed=False
def locate(raw):
    p=Locator(raw.decode('utf-8'));p.feed(p.text);p.close()
    if p.invalid or p.ids!=1 or p.main_count!=1 or p.pending or p.stack or len(p.matches)!=1:
        raise ValueError('unique statically non-hidden exact list item required')
    return p.matches[0]

def build(s,i,j,v=None):
    h,payload=plan(s,i,j,v)
    if payload is not None or h['status']!=TARGET_STOP or not linked_target_uri(h):
        raise ValueError('no reviewed TargetURI conflict')
    b=h['target_uri_review']['binding']
    raws=[c['raw'] for c in i['captures'] if c['url']==b['url'] and sha(c['raw'])==b['raw_sha256']]
    if len(raws)!=1:raise ValueError('source binding mismatch')
    raw=raws[0];pos=locate(raw)
    def splice(piece):
        data=raw[:pos]+piece+raw[pos+len(OLD):]
        if data[:pos]+OLD+data[pos+len(piece):]!=raw:raise ValueError('inverse mismatch')
        return data
    files={'original.source.txt':raw,'clean.source.txt':splice(NEW),'marked.source.txt':splice(MARKED)}
    # Only authored markup and escaped metadata; original capture is never active HTML.
    source=escape(b['url']+'#'+b['anchor'],quote=True)
    files['review.html']=('''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Target URI review</title><style>body{font:1rem/1.6 system-ui,sans-serif;color:#172a36;margin:0;background:#f5f8fa}main{max-width:54rem;margin:auto;padding:1rem;overflow-wrap:anywhere}section{background:white;border:1px solid #b9ccd5;padding:1rem;margin:1rem 0}nav ul{display:flex;flex-wrap:wrap;gap:1rem;list-style:none;padding:0}del{background:#ffefed}ins{background:#e8f6e8}a:focus-visible{outline:3px solid #a34b19;outline-offset:2px}</style></head><body><main><h1>Target URI editorial candidate</h1><p>StageNow 5.4, Upload File(s). Not approved. Source capture completeness and device behavior unverified.</p><p>Official source: <a href="'''+source+'">'+source+'''</a></p><nav aria-label="Revision views"><ul><li><a href="#original">Original</a></li><li><a href="#target-uri-change">Marked revision</a></li><li><a href="#clean">Clean candidate</a></li></ul></nav><section id="original"><h2>Original input rule</h2><ul>'''+OLD.decode()+'''</ul></section><section id="target-uri-change"><h2>Marked revision</h2><p>Removed wording appears with a deletion marker; added wording appears with an insertion marker.</p><ul><li>Removed: <del>String containing the URI of the source file</del>. Added: <ins>String specifying the destination URI on the remote server.</ins> <sup>[1]</sup></li></ul><p>[1] Align terminology with the documented device-to-server direction.</p></section><section id="clean"><h2>Clean candidate input rule</h2><ul>'''+NEW.decode()+'''</ul></section></main></body></html>''').encode()
    receipt={'schema':'target-uri-patch-candidate/v1','status':'EDITORIAL_REVIEW_REQUIRED','binding':b,'handoff_trace_sha256':h['trace_sha256'],'source_byte_offset':pos,'inverse_exact':True,'model_called':False,'publication_approved':False,'device_verified':False,'full_page_verified':False,'files':{k:sha(x) for k,x in files.items()}}
    files['COMPLETE.json']=json_bytes(receipt)
    return files,receipt

def main(argv=None):
    import argparse
    from pathlib import Path
    from retrieval_cli import load_manifest,read_json,bounded_bytes
    from legacy_patch import archive,verify
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("--judgment",required=True,type=Path)
    p.add_argument("--role-judgment",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--verify",action="store_true")
    a=p.parse_args(argv)
    try:
        s,i=load_manifest(a.manifest)
        files,r=build(s,i,read_json(a.judgment),read_json(a.role_judgment) if a.role_judgment else None)
        if a.verify:
            verify(bounded_bytes(a.output,16_000_000),files)
        else:
            blob=archive(files)
            if len(blob)>16_000_000:raise ValueError("candidate archive exceeds limit")
            verify(blob,files)
            with a.output.open("xb") as f:f.write(blob)
        print(r["status"],r["handoff_trace_sha256"])
        return 0
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        print("Target URI candidate not completed:",type(e).__name__)
        return 1
if __name__=="__main__":raise SystemExit(main())
