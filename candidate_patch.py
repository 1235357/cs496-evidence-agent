"""Private reversible paragraph patch from a reviewed editorial candidate; never renders raw HTML."""
from pathlib import Path
from html.parser import HTMLParser
import hashlib,html,json,re

def sha(data):return hashlib.sha256(data).hexdigest()
class Locator(HTMLParser):
    """Conservative visible exact paragraph locator inside mainContent.
    Stops at any subsequent visible heading (narrower than retrieval)."""
    def __init__(self,s,anchor):
        from archive_sections import VOID,EXCLUDE
        super().__init__(convert_charrefs=True)
        self.void=VOID;self.exclude=EXCLUDE;self.s=s;self.anchor=anchor
        self.starts=[0]+[m.end() for m in re.finditer('\n',s)]
        self.stack=[];self.heads=0;self.containers=0;self.closed=0;self.active=False
        self.paragraphs=[];self.pending=None;self.invalid=False
    def source_offset(self):
        line,col=self.getpos();return self.starts[line-1]+col
    def handle_starttag(self,tag,attrs):
        i=self.source_offset();a=dict(attrs);ident=a.get('id')
        if sum(k=='id' for k,_ in attrs)>1:self.invalid=True
        container=ident=='mainContent'
        if container:self.containers+=1
        visible=not (any(h for _,_,h in self.stack) or tag in self.exclude or 'hidden' in a or (a.get('aria-hidden') or '').lower()=='true')
        inside=container or any(c for _,c,_ in self.stack)
        if tag not in self.void:self.stack.append((tag,container,not visible))
        if not visible or not inside:return
        if re.fullmatch(r'h[1-6]',tag):
            self.active=ident==self.anchor
            if self.active:self.heads+=1
        if tag=='p' and self.active:
            if self.pending is not None:self.invalid=True
            self.pending=(i,self.get_starttag_text(),any(t in ('pre','code') for t,_,_ in self.stack))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in self.void:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for pos in range(len(self.stack)-1,-1,-1):
            if self.stack[pos][0]!=tag:continue
            if tag=='p' and self.pending is not None and not any(h for _,_,h in self.stack) and self.active:
                i,start,code=self.pending
                self.paragraphs.append((i,self.source_offset()+len('</p>'),start,code))
                self.pending=None
            popped=self.stack[pos:]
            if any(c for _,c,_ in popped):
                if not self.stack[pos][1]:self.invalid=True
                self.closed+=1;self.active=False
                self.pending=None
            del self.stack[pos:];break

def apply(raw,record,*,operation,expected_text):
    """Low-level byte transform, not authoritative; use write_patch for bound output."""
    if not isinstance(raw,bytes) or len(raw)>8_000_000:raise ValueError('bounded original capture required')
    if not isinstance(record,dict) or record.get('status')!='EDITORIAL_REVIEW_REQUIRED' or record.get('publication_approved') is not False:raise ValueError('editorial candidate only')
    binding=record.get('binding') or {};anchor=binding.get('anchor')
    if not isinstance(anchor,str) or not anchor or binding.get('raw_sha256')!=sha(raw):raise ValueError('source binding mismatch')
    new=record.get('proposed_text')
    if operation not in ('REPLACE_PARAGRAPH','INSERT_AFTER_PARAGRAPH') or not all(isinstance(v,str) and v.strip() and len(v)<=16000 for v in (expected_text,new)) or expected_text==new:raise ValueError('explicit distinct bounded text and operation required')
    text=raw.decode('utf-8'); parser=Locator(text,anchor);parser.feed(text);parser.close()
    if parser.invalid or parser.containers!=1 or parser.closed!=1 or parser.heads!=1 or parser.pending is not None or any(c for _,c,_ in parser.stack):raise ValueError('unique eligible reviewed heading and container required')
    old='<p>'+html.escape(expected_text,quote=False)+'</p>';replacement=html.escape(new,quote=False)
    matches=[(i,j) for i,j,st,d in parser.paragraphs if st=='<p>' and not d and text[i:j]==old]
    if len(matches)!=1 or text.count(old)!=1:raise ValueError('unique exact paragraph required')
    i,j=matches[0];old_inner=html.escape(expected_text,quote=False)
    if operation=='REPLACE_PARAGRAPH':clean_piece='<p>'+replacement+'</p>';marked_piece='<p><del>'+old_inner+'</del> <ins>'+replacement+'</ins></p>'
    else:clean_piece=old+'<p>'+replacement+'</p>';marked_piece=old+'<p><ins>'+replacement+'</ins></p>'
    clean=(text[:i]+clean_piece+text[j:]).encode();marked=(text[:i]+marked_piece+text[j:]).encode()
    for data,piece in ((clean,clean_piece),(marked,marked_piece)):
        b=piece.encode();k=len(text[:i].encode())
        if data[k:k+len(b)]!=b or data[:k]+old.encode()+data[k+len(b):]!=raw:raise ValueError('inverse mismatch')
    pre=lambda b:re.findall(rb'<pre\b[^>]*>.*?</pre>',b,re.S|re.I)
    if pre(raw)!=pre(clean) or pre(raw)!=pre(marked):raise ValueError('code changed')
    return {'original':raw,'clean':clean,'marked':marked}

def recompute(manifest,evidence_judgment,role_judgment,editorial_judgment,directory):
    """Recompute authoritative caller inputs; never treat a standalone candidate as authority."""
    from retrieval_cli import load_manifest,read_json,bounded_bytes
    from reviewer_handoff import build
    from writer_intake import _group
    from retrieval_review import digest
    from case_workbench import json_bytes,MAX_OUTPUT
    from editorial_view import render
    s,i=load_manifest(manifest)
    h=build(s,i,judgment=read_json(evidence_judgment),role_judgment=read_json(role_judgment) if role_judgment else None)
    j=read_json(editorial_judgment)
    report=_group([(h,j)])
    if len(report['records'])!=1 or report['no_edit']:raise ValueError('one editorial candidate required')
    record=report['records'][0]
    files={'writer-candidates.json':json_bytes(report),'writer-candidates.html':render(report).encode()}
    complete={'schema':'private-case-workbench/v1','stage':'editorial-candidate-review','status':'EDITORIAL_REVIEW_REQUIRED','input':{'cases':[{'case_id':record['case_id'],'review_trace_sha256':h['trace_sha256'],'editorial_judgment_sha256':digest(j)}]},'files':{k:{'sha256':sha(v),'bytes':len(v)} for k,v in sorted(files.items())},'network_called':False,'model_inference_performed':False,'answer_approved':False,'publication_approved':False,'device_verified':False}
    directory=Path(directory)
    if {p.name for p in directory.iterdir()}!=set(files)|{'COMPLETE.json'}:raise ValueError('unexpected writer bundle members')
    for k,v in files.items():
        if bounded_bytes(directory/k,MAX_OUTPUT)!=v:raise ValueError('writer artifact differs from recomputation')
    receipt_bytes=bounded_bytes(directory/'COMPLETE.json',512000)
    if receipt_bytes!=json_bytes(complete):raise ValueError('writer receipt differs from recomputation')
    b=record['binding']
    raws=[c['raw'] for c in i['captures'] if c['url']==b['url'] and sha(c['raw'])==b['raw_sha256']]
    if len(raws)!=1:raise ValueError('selected capture not unique')
    return record,raws[0],sha(receipt_bytes),digest(j)

def judgment_template(record,receipt_sha,editorial_sha,operation,expected_text):
    from retrieval_review import digest
    return {'schema':'writer-patch-judgment/v1','review':None,'case_id':record['case_id'],'candidate_sha256':digest(record),'writer_receipt_sha256':receipt_sha,'editorial_judgment_sha256':editorial_sha,'binding':record['binding'],'operation':operation,'expected_text':expected_text,'paragraph_sha256':sha(('<p>'+html.escape(expected_text,quote=False)+'</p>').encode()),'publication_approved':False}

def prepare_patch(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory,patch_judgment):
    from retrieval_cli import read_json
    from retrieval_review import digest
    from case_workbench import MAX_OUTPUT
    record,raw,receipt_sha,editorial_sha=recompute(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory)
    p=read_json(patch_judgment)
    if not isinstance(p,dict) or not isinstance(p.get('expected_text'),str):raise ValueError('explicit patch judgment required')
    expected=judgment_template(record,receipt_sha,editorial_sha,p.get('operation'),p['expected_text'])
    expected['review']='CALLER_REVIEW_ASSERTED'
    if p!=expected:raise ValueError('patch judgment differs from bound target')
    # Candidate source is never rendered as active HTML. Only operator text is escaped below.
    result=apply(raw,record,operation=p['operation'],expected_text=p['expected_text'])
    safe='<html lang="en"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; base-uri &apos;none&apos;; form-action &apos;none&apos;"><title>Private editorial candidate</title><main><h1>Editorial candidate, not approved</h1><p>'+html.escape(record['binding']['url']+'#'+record['binding']['anchor'])+'</p><h2>Original paragraph</h2><p>'+html.escape(p['expected_text'])+'</p><h2>Proposed text</h2><p>'+html.escape(record['proposed_text'])+'</p><p>Operation: '+html.escape(p['operation'])+'</p></main></html>'
    files={k+'.source.txt':v for k,v in result.items()}
    files['review.html']=safe.encode()
    identity={'case_id':record['case_id'],'writer_receipt_sha256':receipt_sha,'editorial_judgment_sha256':editorial_sha,'patch_judgment_sha256':digest(p),'candidate_sha256':digest(record),'binding':record['binding'],'operation':p['operation'],'paragraph_sha256':p['paragraph_sha256'],'inverse_exact':True,'pre_blocks_unchanged':True,'publication_approved':False}
    if sum(map(len,files.values()))>MAX_OUTPUT:raise ValueError("patch output exceeds bound")
    return files,identity

def write_patch(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory,patch_judgment,output):
    from case_workbench import write_bundle
    files,identity=prepare_patch(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory,patch_judgment)
    return write_bundle(output,files,stage='bound-writer-patch',status='EDITORIAL_REVIEW_REQUIRED',input_identity=identity)

def verify_patch(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory,patch_judgment,output):
    """Check exact correspondence with independently retained caller inputs."""
    from case_workbench import json_bytes,MAX_OUTPUT
    from retrieval_cli import bounded_bytes
    files,identity=prepare_patch(manifest,evidence_judgment,role_judgment,editorial_judgment,writer_directory,patch_judgment)
    receipt={'schema':'private-case-workbench/v1','stage':'bound-writer-patch','status':'EDITORIAL_REVIEW_REQUIRED','input':identity,'files':{k:{'sha256':sha(v),'bytes':len(v)} for k,v in sorted(files.items())},'network_called':False,'model_inference_performed':False,'answer_approved':False,'publication_approved':False,'device_verified':False}
    if {p.name for p in output.iterdir()}!=set(files)|{'COMPLETE.json'}:raise ValueError('unexpected patch members')
    for k,v in files.items():
        if bounded_bytes(output/k,MAX_OUTPUT)!=v:raise ValueError('patch artifact differs from recomputation')
    if bounded_bytes(output/'COMPLETE.json',512000)!=json_bytes(receipt):raise ValueError('patch receipt differs from recomputation')
    return receipt

def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['template','write','verify'])
    parser.add_argument('manifest',type=Path)
    for name in ('evidence-judgment','editorial-judgment','writer-directory','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--role-judgment',type=Path)
    parser.add_argument('--patch-judgment',type=Path)
    parser.add_argument('--operation',choices=['REPLACE_PARAGRAPH','INSERT_AFTER_PARAGRAPH'])
    parser.add_argument('--expected-text')
    a=parser.parse_args()
    args=(a.manifest,a.evidence_judgment,a.role_judgment,a.editorial_judgment,a.writer_directory)
    try:
        if a.action=='template':
            if not a.operation or not a.expected_text or a.patch_judgment:raise ValueError('operation and expected text required; no patch judgment yet')
            r,raw,receipt,j=recompute(*args)
            apply(raw,r,operation=a.operation,expected_text=a.expected_text)
            template=judgment_template(r,receipt,j,a.operation,a.expected_text)
            from case_workbench import json_bytes
            with a.output.open('xb') as f:f.write(json_bytes(template))
            result={'status':'CALLER_PATCH_REVIEW_REQUIRED','publication_approved':False}
        else:
            if not a.patch_judgment or a.operation or a.expected_text:raise ValueError('explicit patch judgment required')
            result=(write_patch if a.action=='write' else verify_patch)(*args,a.patch_judgment,a.output)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,TypeError,KeyError,OSError,UnicodeError,RecursionError) as e:
        raise SystemExit('patch workflow incomplete: '+type(e).__name__) from None
if __name__=='__main__':main()
