"""Produce a reversible candidate from a recomputed D4 evidence handoff, never auto-publish."""
import hashlib,json,io,zipfile,re
from pathlib import Path
from html import escape
from api_workbench import plan,LEGACY_STOP
from legacy_reference import linked_legacy,OLD,LINK_LABEL,Scanner
from retrieval_cli import load_manifest,read_json
from case_workbench import json_bytes

OLD_ITEM=f'<li><strong>The x\'s in the sample above MUST be replaced with <a href="{OLD}">{LINK_LABEL}</a></strong>.</li>'
class ItemLocator(Scanner):
    """Locate the raw exact LI only if its opening appears in the active visible reviewed section."""
    def __init__(self,text):
        super().__init__('notes')
        self.text=text
        self.starts=[0]+[m.end() for m in re.finditer('\n',text)]
        self.matches=[]
    def handle_starttag(self,tag,attrs):
        # Scanner tracks the reviewed heading, hidden ancestry, and mainContent.
        if tag=='li' and self.active and any(x[1] for x in self.stack) and not any(x[2] for x in self.stack):
            line,col=self.getpos()
            start=self.starts[line-1]+col
            if self.text.startswith(OLD_ITEM,start):
                self.matches.append(len(self.text[:start].encode()))
        super().handle_starttag(tag,attrs)

def locate(raw):
    p=ItemLocator(raw.decode('utf-8'));p.feed(p.text);p.close()
    if p.invalid or p.ids!=1 or p.main_count!=1 or p.pending or len(p.matches)!=1:
        raise ValueError('unique visible exact list item required')
    return p.matches[0]

def build(s,i,j,v=None):
    h,p=plan(s,i,j,v)
    if p is not None or h['status']!=LEGACY_STOP or not linked_legacy(h):raise ValueError('no eligible D4 review candidate')
    evidence=h['legacy_reference']['evidence']
    b=next(x['binding'] for x in h['selected_passages'] if x['binding']['url']+'#'+x['binding']['anchor']==evidence['source_url'])
    raws=[x['raw'] for x in i['captures'] if x['url']==b['url'] and sha(x['raw'])==b['raw_sha256']]
    if len(raws)!=1:raise ValueError('source not unique')
    raw=raws[0]; old=OLD_ITEM.encode()
    if raw.count(old)!=1:raise ValueError('exact known list item required')
    target=evidence['target_url']
    # Label matches setup guidance, not a promise that it is a version catalog.
    new='Replace <code>x.x.x</code> with the EMDK SDK version required by your project. See <a href="'+escape(target,quote=True)+'">Build Configuration</a> for repository and dependency setup.'
    clean=b'<li>'+new.encode()+b'</li>'
    marked=b'<li><del>'+old[4:-5]+b'</del> <ins>'+new.encode()+b'</ins> <sup>[D4]</sup></li>'
    pos=locate(raw)
    def splice(piece):
        out=raw[:pos]+piece+raw[pos+len(old):]
        if out[:pos]+old+out[pos+len(piece):]!=raw:raise ValueError('inverse differs')
        return out
    files={'original.source.txt':raw,'marked.source.txt':splice(marked),'clean.source.txt':splice(clean)}
    # Do not embed arbitrary source HTML as active markup; offer an accessible escaped comparison.
    html='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'"><title>Documentation review</title><style>body{font:1rem/1.6 system-ui,sans-serif;max-width:70rem;margin:auto;padding:1rem}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f6fa;padding:1rem}del{background:#ffefed}ins{background:#e8f6e8}</style><main><h1>EMDK dependency reference revision candidate</h1><p>Editorial review required. The replacement points to same-edition setup guidance, not a verified version catalog. HTTP availability, artifact resolution, device and publication are unverified.</p><p>Source: '+escape(evidence['source_url'])+'</p><h2>Original list item</h2><pre><code>'+escape(old.decode())+'</code></pre><h2>Proposed list item (clean)</h2><pre><code>'+escape(clean.decode())+'</code></pre><h2>Proposed list item (marked)</h2><pre><code>'+escape(marked.decode())+'</code></pre></main></html>'
    files['review.html']=html.encode()
    receipt={'schema':'legacy-reference-patch-candidate/v1','status':'EDITORIAL_REVIEW_REQUIRED','handoff_trace_sha256':h['trace_sha256'],'lint_trace_sha256':h['legacy_reference']['trace_sha256'],'source_sha256':sha(raw),'evidence':evidence,'source_byte_offset':pos,'files':{k:sha(x) for k,x in files.items()},'model_called':False,'publication_approved':False,'device_verified':False,'full_article_verified':False}
    files['COMPLETE.json']=json_bytes(receipt)
    return files,receipt

def sha(b):return hashlib.sha256(b).hexdigest()
def archive(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(files.items()):
            zi=zipfile.ZipInfo(name,(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;z.writestr(zi,data)
    return out.getvalue()
def verify(blob,files):
    if blob!=archive(files):raise ValueError('archive differs from recomputed candidate')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if z.namelist()!=sorted(files) or any(z.read(k)!=v for k,v in files.items()):raise ValueError('member mismatch')

def main(argv=None):
    import argparse
    from retrieval_cli import bounded_bytes
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--judgment",type=Path,required=True)
    parser.add_argument("--role-judgment",type=Path)
    parser.add_argument("--output",type=Path,required=True,help="New ZIP for write; existing ZIP for verify.")
    parser.add_argument("--verify",action="store_true")
    a=parser.parse_args(argv)
    try:
        s,i=load_manifest(a.manifest)
        j=read_json(a.judgment)
        v=read_json(a.role_judgment) if a.role_judgment else None
        files,r=build(s,i,j,v)
        if a.verify:
            verify(bounded_bytes(a.output,16_000_000),files)
        else:
            blob=archive(files)
            if len(blob)>16_000_000:raise ValueError("candidate archive exceeds limit")
            verify(blob,files)
            with a.output.open("xb") as f:f.write(blob)
        print(r["status"],r["handoff_trace_sha256"])
        return 0
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as exc:
        print("Candidate not completed:",type(exc).__name__)
        return 1

if __name__=="__main__":raise SystemExit(main())
