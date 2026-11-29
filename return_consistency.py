"""Conservative DataWedge result-description lint from reviewed local captures."""
import argparse,re,hashlib,json
from html.parser import HTMLParser
from pathlib import Path
from archive_sections import VOID,EXCLUDE
from retrieval_cli import load_manifest,read_json
from reviewer_handoff import build
from retrieval_review import digest

RULE='DW_RESULT_DESCRIPTION_LITERAL_CONSISTENCY_V1'
# Deliberately small allowlist from observed public edition-specific wording.
MEANINGS={
 'SCANNER_STATUS':{
  'sentences':(r'returns the status of the scanner currently selected by datawedge as the default\.?',r'returns a string representing the current state of the selected default scanner\.?'),
  'key':'RESULT_SCANNER_STATUS','variable':'scannerStatus'},
 'ACTIVE_PROFILE_NAME':{
  'sentences':(r'gets the name of the profile currently in use by datawedge\.?',r'returns a string of the name of the active datawedge profile\.?'),
  'key':'RESULT_GET_ACTIVE_PROFILE','variable':'activeProfile'}
}
BASE='com.symbol.datawedge.api.'
PAGES={'getscannerstatus':('get_scanner_status','receivequeryresults'),'getactiveprofile':('get_active_profile','examplecode')}

def sha(raw):return hashlib.sha256(raw).hexdigest()

class DirectNodes(HTMLParser):
    """Collect direct, visible-markup paragraph/PRE siblings up to next heading."""
    def __init__(self,raw,anchors):
        super().__init__(convert_charrefs=True)
        self.raw=raw;self.anchors=set(anchors);self.stack=[];self.counts={a:0 for a in anchors}
        self.nodes={a:[] for a in anchors};self.container_count=0;self.closed_container=0
        self.active=None;self.parent_depth=None;self.pending=None;self.invalid=False
        self.starts=[0]+[m.end() for m in re.finditer('\n',raw)]
    def source_offset(self):l,c=self.getpos();return self.starts[l-1]+c
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);ident=a.get('id')
        if sum(k=='id' for k,_ in attrs)>1:self.invalid=True
        if ident in self.counts:self.counts[ident]+=1
        container=ident=='mainContent'
        if container:self.container_count+=1
        hidden=any(x[2] for x in self.stack) or tag in EXCLUDE or 'hidden' in a or (a.get('aria-hidden') or '').lower()=='true'
        # Reject inline CSS-hidden nodes as well; computed CSS visibility is outside this lint.
        if re.search(r'(?:display\s*:\s*none|visibility\s*:\s*hidden)',a.get('style') or '',re.I):hidden=True
        inside=container or any(x[1] for x in self.stack)
        if inside and (tag in ('del','ins') or any(t in ('del','ins') for t,_,_ in self.stack)):self.invalid=True
        if self.pending is not None and hidden:self.invalid=True
        if inside and not hidden and re.fullmatch(r'h[1-6]',tag):
            self.active=ident if ident in self.anchors else None
            self.parent_depth=len(self.stack) if self.active else None
            if self.pending is not None:self.invalid=True
        if inside and not hidden and self.active and len(self.stack)==self.parent_depth and tag in ('p','pre'):
            if self.pending is not None:self.invalid=True
            self.pending={'tag':tag,'start':self.source_offset(),'depth':len(self.stack),'anchor':self.active,'parts':[]}
        if tag not in VOID:self.stack.append((tag,container,hidden))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_data(self,data):
        if self.pending is not None and not any(x[2] for x in self.stack):self.pending['parts'].append(data)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]!=tag:continue
            if self.pending is not None:
                p=self.pending
                if i<p['depth']:self.invalid=True;self.pending=None
                elif i==p['depth']:
                    if tag!=p['tag']:self.invalid=True
                    else:
                        end=self.source_offset()+len('</'+tag+'>')
                        text=''.join(p['parts'])
                        self.nodes[p['anchor']].append({'tag':tag,'text':text,'raw_sha256':sha(self.raw[p['start']:end].encode()),'text_sha256':sha(text.encode())})
                    self.pending=None
            if any(x[1] for x in self.stack[i:]):
                if not self.stack[i][1]:self.invalid=True
                self.closed_container+=1
            if self.active and i<self.parent_depth:self.active=None;self.parent_depth=None
            del self.stack[i:];break

def normalized(text):return ' '.join(text.split())
def meaning(text):
    t=normalized(text).lower()
    matches=[c for c,rule in MEANINGS.items() if any(re.fullmatch(p,t) for p in rule['sentences'])]
    return matches[0] if len(matches)==1 else None

def analyze_nodes(nodes,overview_anchor,example_anchor):
    overview=[x for x in nodes[overview_anchor] if x['tag']=='p' and normalized(x['text'])]
    ret=[x for x in nodes['returnvalues'] if x['tag']=='p' and normalized(x['text'])]
    examples=[x for x in nodes[example_anchor] if x['tag']=='pre']
    if not overview or len(ret)<2 or len(examples)!=1:return None
    # For overview, allow one known introduction sentence before the actual direct assertion.
    assertions=[x for x in overview if not re.fullmatch(r'Introduced in DataWedge [0-9.]+\.?',normalized(x['text']),re.I)]
    if len(assertions)!=1:return None
    ov=assertions[0];rp=ret[0]
    # Do not count a second return assertion or result key as corroboration.
    if any(not re.match(r'(?i)extra (?:name|type)\b',normalized(x['text'])) for x in ret[1:]):return None
    keys=[x for x in ret if re.match(r'(?i)extra name\s*:',normalized(x['text']))]
    if len(keys)!=1:return None
    key=keys[0]
    recognized=[c for c,r in MEANINGS.items() if normalized(key['text'])==f'EXTRA NAME: "{BASE}{r["key"]}"']
    if len(recognized)!=1:return None
    key_class=recognized[0]
    example=examples[0]
    # A small tokenized Java-like assignment cue, not execution or a Java parser.
    # Comments and quoted literals are single tokens, so text inside them cannot
    # masquerade as an assignment. Unknown/malformed quotes stop conservatively.
    token_re=re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_$][A-Za-z0-9_$]*|[^\s]',re.S)
    tokens=[t for t in token_re.findall(example['text']) if not t.startswith(('//','/*'))]
    if any(t in ('"',"'") for t in tokens) or any(tokens[i:i+2] in (['/','*'],['*','/']) for i in range(len(tokens)-1)):return None
    observed=[]
    for j in range(len(tokens)-9):
        a=tokens[j:j+10]
        for c,r in MEANINGS.items():
            if a[:3]==['String',r['variable'],'='] and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',a[3]) and a[4]=='.' and a[5] in ('getString','getStringExtra') and a[6:]==['(','"'+BASE+r['key']+'"',')',';']:
                observed.append(c)
    vendor_reads=0
    for j in range(len(tokens)-3):
        a=tokens[j:j+4]
        if a[0] in ('getString','getStringExtra') and a[1]=='(' and re.fullmatch('"'+re.escape(BASE)+r'RESULT_[A-Z_]+"',a[2]) and a[3]==')':
            vendor_reads+=1
    if len(observed)!=1 or vendor_reads!=1:return None
    classes={'overview':meaning(ov['text']),'return_description':meaning(rp['text']),'result_key':key_class,'example':observed[0]}
    if None in classes.values() or len({classes[x] for x in ('overview','result_key','example')})!=1:return None
    roles={'overview':ov,'return_description':rp,'result_key':key,'example':example}
    # Store exact text except code: retain the matched node digest and succinct key/variable cue.
    evidence={k:{'raw_sha256':v['raw_sha256'],'text_sha256':v['text_sha256'],'text':normalized(v['text']) if k!='example' else None} for k,v in roles.items()}
    for role,anchor in (('overview',overview_anchor),('return_description','returnvalues'),('result_key','returnvalues'),('example',example_anchor)):
        evidence[role]['source_anchor']=anchor
    evidence['example']['textual_assignment_cue']={'variable':MEANINGS[observed[0]]['variable'],'result_key':BASE+MEANINGS[observed[0]]['key']}
    return classes,evidence

def role_scope(h):
    """Shared structural eligibility for fresh analysis and receipt linkage."""
    task=h['scope'] or {}
    if task.get('product')!='datawedge' or task.get('intent')!='DOCUMENT_FACT' or h['status']!='DRAFT_REVIEW_REQUIRED' or h['scope_mismatch']:return None
    edition=task.get('document_edition')
    if not isinstance(edition,str) or not re.fullmatch(r'[0-9]+\.[0-9]+',edition):return None
    chosen=[p['binding'] for p in h['selected_passages']]
    if len(chosen)!=3:return None
    urls={b['url'] for b in chosen}
    if len(urls)!=1:return None
    url=next(iter(urls));m=re.fullmatch(r'https://techdocs\.zebra\.com/datawedge/'+re.escape(edition.replace('.','-'))+r'/guide/api/(getscannerstatus|getactiveprofile)/',url)
    expected_op={'getscannerstatus':'GET_SCANNER_STATUS','getactiveprofile':'GET_ACTIVE_PROFILE'}
    if not m or not re.match(r'^'+expected_op[m[1]]+r'\b',task.get('operation',''),re.I):return None
    overview,example=PAGES[m[1]];anchors=(overview,'returnvalues',example)
    rawsha={b['raw_sha256'] for b in chosen}
    if {b['anchor'] for b in chosen}!=set(anchors) or len(rawsha)!=1:return None
    raw_digest=next(iter(rawsha))
    if not isinstance(raw_digest,str) or not re.fullmatch('[0-9a-f]{64}',raw_digest):return None
    return url,overview,example,chosen,raw_digest

def analyze_handoff(h,search_input):
    # Internal pure step: h must be freshly recomputed from caller-reviewed inputs.
    # The authoritative standalone entry point is run below.
    out={'schema':'return-consistency-lint/v1','rule':RULE,'case_id':h['case_id'],'handoff_trace_sha256':h['trace_sha256'],
       'status':'INSUFFICIENT_OR_AMBIGUOUS','scope':h['scope'],'bindings':[],'classes':None,'evidence':None,
       'runtime_verified':False,'answer_approved':False,'publication_approved':False,'automatic_patch':False}
    scoped=role_scope(h)
    if scoped:
        url,overview,example,chosen,rawsha=scoped
        anchors=(overview,'returnvalues',example)
        caps=[x['raw'] for x in search_input['captures'] if x['url']==url and sha(x['raw'])==rawsha]
        if len(caps)==1:
            parser=DirectNodes(caps[0].decode('utf-8'),anchors)
            parser.feed(parser.raw);parser.close()
            if not parser.invalid and parser.container_count==parser.closed_container==1 and all(parser.counts[a]==1 for a in anchors) and parser.pending is None:
                result=analyze_nodes(parser.nodes,overview,example)
                if result:
                    classes,evidence=result
                    out.update(bindings=chosen,classes=classes,evidence=evidence,
                       status='NO_CONTRADICTION_DETECTED' if classes['return_description']==classes['overview'] else 'CANDIDATE_INTERNAL_RETURN_DESCRIPTION_CONTRADICTION')
    out['trace_sha256']=digest(out)
    return out

def run(session,search_input,judgment,role_judgment=None):
    h=build(session,search_input,judgment=judgment,role_judgment=role_judgment)
    return analyze_handoff(h,search_input)

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('manifest',type=Path);a.add_argument('--judgment',required=True,type=Path);a.add_argument('--role-judgment',type=Path);a.add_argument('--output',type=Path,required=True)
    p=a.parse_args()
    try:
        s,i=load_manifest(p.manifest);j=read_json(p.judgment);v=read_json(p.role_judgment) if p.role_judgment else None
        r=run(s,i,j,v);b=(json.dumps(r,ensure_ascii=False,indent=2)+'\n').encode()
        with p.output.open('xb') as f:f.write(b)
        print(r['status'])
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:raise SystemExit('return lint incomplete: '+type(e).__name__) from None
if __name__=='__main__':main()
