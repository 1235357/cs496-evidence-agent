"""Candidate-only screen for a reviewed EMDK dependency reference and contextual target."""
from html.parser import HTMLParser
import re
from return_consistency import sha,normalized
from retrieval_review import digest
from archive_sections import VOID,EXCLUDE

RULE="EMDK_SDK_REFERENCE_MAINTENANCE_V1"
OLD="https://bintray.com/zebratechnologies/EMDKAndroid/com.symbol.emdk"
LINK_LABEL="real version numbers"
BASE="https://techdocs.zebra.com/emdk-for-android/"
OPERATION="Programming Practices SDK dependency reference maintenance"
TRANSITION="The public repository for Zebra’s EMDK-for-Android API SDK binaries has changed from JFrog's JCenter to Maven."
DEPENDENCY_PREFIX="This repo change might require updates to a project's build.gradle and/or other configuration files to resolve SDK dependencies."
class Scanner(HTMLParser):
    """Markup-only scope detector; not computed CSS, HTTP or artifact resolution."""
    def __init__(self,anchor):
        super().__init__(convert_charrefs=True)
        self.anchor=anchor;self.stack=[];self.ids=0;self.main_count=0;self.active=False;self.level=0
        self.heading=[];self.links=[];self.paragraphs=[];self.pending=[];self.invalid=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);ident=a.get("id");root=ident=="mainContent"
        if len(a)!=len(attrs):self.invalid=True
        if root:self.main_count+=1
        if ident==self.anchor:self.ids+=1
        inside=root or any(x[1] for x in self.stack)
        hidden=tag in EXCLUDE or tag in ("del","ins","template") or "hidden" in a or (a.get("aria-hidden") or "").lower()=="true" or bool(re.search(r"display\s*:\s*none|visibility\s*:\s*hidden",a.get("style") or "",re.I)) or any(x[2] for x in self.stack)
        if inside and re.fullmatch(r"h[1-6]",tag):
            self.active=ident==self.anchor and not hidden
            self.level=int(tag[1]) if self.active else 0
        obj=None
        if inside and self.active and not hidden:
            if tag in ("a","p") or (ident==self.anchor and tag in ("h2","h4")):
                obj={"tag":tag,"text":[],"href":a.get("href"),"depth":len(self.stack)}
                self.pending.append(obj)
        if tag not in VOID:self.stack.append((tag,root,hidden,obj))
    def handle_data(self,data):
        if not any(x[2] for x in self.stack):
            for obj in self.pending:obj["text"].append(data)
    def handle_endtag(self,tag):
        matches=[i for i,x in enumerate(self.stack) if x[0]==tag]
        if not matches:return
        idx=matches[-1]
        for t,root,hidden,obj in self.stack[idx:]:
            if obj is not None:
                if t!=tag:self.invalid=True
                elif obj in self.pending:
                    text=normalized("".join(obj["text"]))
                    if t=="a":self.links.append((obj["href"],text))
                    elif t=="p":self.paragraphs.append(text)
                    else:self.heading.append((t,text))
                    self.pending.remove(obj)
            if root:self.active=False
        del self.stack[idx:]
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)

def scoped(h):
    s=h.get("scope") or {}
    edition=s.get("document_edition")
    if h.get("status")!="DRAFT_REVIEW_REQUIRED" or h.get("scope_mismatch") or s.get("product")!="emdk-for-android" or s.get("intent")!="DOCUMENT_FACT" or s.get("operation")!=OPERATION or edition not in ("14.0","15.0"):return None
    base=BASE+edition.replace(".","-")+"/guide/"
    roles={"source":(base+"programming_practices/","notes"),"target":(base+"setup/","buildconfiguration")}
    chosen=[p["binding"] for p in h["selected_passages"]]
    if len(chosen)!=2 or {(b["url"],b["anchor"]) for b in chosen}!=set(roles.values()) or any(b["lane"]!="original" or b["review"]!="CALLER_REVIEW_ASSERTED" for b in chosen):return None
    return roles,chosen

def scan(i,b):
    caps=[c["raw"] for c in i["captures"] if c["url"]==b["url"] and sha(c["raw"])==b["raw_sha256"]]
    if len(caps)!=1:return None
    p=Scanner(b["anchor"]);p.feed(caps[0].decode("utf-8"));p.close()
    if p.invalid or p.ids!=1 or p.main_count!=1 or p.pending:return None
    return p

def analyze_handoff(h,i):
    r={"schema":"legacy-reference-lint/v1","rule":RULE,"case_id":h["case_id"],"scope":h["scope"],"handoff_trace_sha256":h["trace_sha256"],"status":"INSUFFICIENT_OR_AMBIGUOUS","bindings":[],"evidence":None,"old_http_tested":False,"artifact_resolution_tested":False,"publication_approved":False,"automatic_patch":False}
    s=scoped(h)
    if s:
        roles,chosen=s
        lookup={(b["url"],b["anchor"]):b for b in chosen}
        a=scan(i,lookup[roles["source"]]);b=scan(i,lookup[roles["target"]])
        if a and b and a.heading==[("h4","Notes:")] and b.heading==[("h2","Build Configuration")] and len(b.paragraphs)>=2 and b.paragraphs[0]==TRANSITION and b.paragraphs[1].startswith(DEPENDENCY_PREFIX):
            old=[(u,t) for u,t in a.links if u==OLD]
            if old==[(OLD,LINK_LABEL)]:
                r.update(status="CANDIDATE_LEGACY_REFERENCE_REVIEW",bindings=chosen,evidence={"source_url":roles["source"][0]+"#notes","old_link":OLD,"old_label":LINK_LABEL,"target_url":roles["target"][0]+"#buildconfiguration","target_role":"Repository and dependency configuration, not an exhaustive version catalog."})
    r["trace_sha256"]=digest(r)
    return r

LEGACY_STOP="EDITORIAL_LEGACY_REFERENCE_REVIEW_REQUIRED"
LEGACY_NEXT="Review the old dependency reference against the same-edition setup guidance. No HTTP availability or artifact resolution is asserted."

def linked_legacy(h):
    extra={'original_handoff_status','original_handoff_next_action','original_handoff_trace_sha256','legacy_reference'}
    if h.get('status')!=LEGACY_STOP:return 'legacy_reference' not in h
    try:
        if h['next_action']!=LEGACY_NEXT or h['original_handoff_status']!='DRAFT_REVIEW_REQUIRED':return False
        original={k:v for k,v in h.items() if k not in extra|{'trace_sha256'}}
        original.update(status=h['original_handoff_status'],next_action=h['original_handoff_next_action'])
        if digest(original)!=h['original_handoff_trace_sha256']:return False
        scoped_result=scoped(original)
        if not scoped_result:return False
        roles,chosen=scoped_result
        expected={'schema':'legacy-reference-lint/v1','rule':RULE,'case_id':h['case_id'],'scope':h['scope'],'handoff_trace_sha256':h['original_handoff_trace_sha256'],'status':'CANDIDATE_LEGACY_REFERENCE_REVIEW','bindings':chosen,'evidence':{'source_url':roles['source'][0]+'#notes','old_link':OLD,'old_label':LINK_LABEL,'target_url':roles['target'][0]+'#buildconfiguration','target_role':'Repository and dependency configuration, not an exhaustive version catalog.'},'old_http_tested':False,'artifact_resolution_tested':False,'publication_approved':False,'automatic_patch':False}
        expected['trace_sha256']=digest(expected)
        return h['legacy_reference']==expected
    except (KeyError,TypeError,ValueError,RecursionError):return False
