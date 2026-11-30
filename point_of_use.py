"""Narrow local omission screen for reviewed EMDK 14.0 VersionManager fragments."""
from return_consistency import DirectNodes, normalized, sha
from html.parser import HTMLParser
import re
from retrieval_review import digest

POINT_STOP="POINT_OF_USE_PREREQUISITE_REVIEW_REQUIRED"
POINT_NEXT="Review the exact same-edition API prerequisite and bounded Option 2 fragment for a local reminder; no model draft or automatic edit was generated."
RULE = "EMDK14_VERSION_MANAGER_POINT_OF_USE_V1"
API = "https://techdocs.zebra.com/emdk-for-android/14-0/api/reference/com/symbol/emdk/emdkmanager"
GUIDE = "https://techdocs.zebra.com/emdk-for-android/14-0/guide/programming_practices/"
API_ANCHOR = "getInstance-com.symbol.emdk.EMDKManager.FEATURE_TYPE-"
GUIDE_ANCHOR = "programmaticsteps"
API_TEXT = "Calling this method before EMDKManager opened will return null."
API_CODE = "VersionManager mVersionManager = (VersionManager) emdkManager.getInstance(EMDKManager.FEATURE_TYPE.VERSION);"
GUIDE_TEXT = "Use EMDK VersionManager to get the EMDK version as described in the VersionManager API reference."
REMINDER = "Wait until EMDKManager is opened before calling EMDKManager.getInstance(VERSION)."

def scope(h):
    s=h.get("scope") or {}
    if (h.get("scope_mismatch") or h.get("status") != "DRAFT_REVIEW_REQUIRED"
        or s.get("product") != "emdk-for-android" or s.get("document_edition") != "14.0"
        or s.get("intent") != "DOCUMENT_FACT"
        or s.get("operation") != "VersionManager programming practices initialization prerequisite"):
        return None
    chosen=[p["binding"] for p in h["selected_passages"]]
    if len(chosen)!=2 or {(x["url"],x["anchor"]) for x in chosen}!={(API,API_ANCHOR),(GUIDE,GUIDE_ANCHOR)}:
        return None
    if any(b.get("lane")!="original" or b.get("review")!="CALLER_REVIEW_ASSERTED" for b in chosen):return None
    return chosen

class FragmentShape(HTMLParser):
    """Reject any unexamined visible content or nested structure in the fragment."""
    def __init__(self, anchor):
        super().__init__(convert_charrefs=True)
        self.anchor=anchor;self.stack=[];self.valid=True;self.root_count=0;self.headings=0;self.heading_parts=[]
        self.heading_tag,self.heading_text=("h4","getInstance") if anchor==API_ANCHOR else ("h3","Programmatic Steps")
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if len(a)!=len(attrs) or any(v is None for v in a.values()):self.valid=False
        allowed={"main":({"id":"mainContent"},),self.heading_tag:({"id":self.anchor},),"p":({},),"pre":({},{"class":"prettyprint prettyprinted","style":""},{"class":"prettyprint prettyprinted"}),"code":({},),"span":({},{"class":"pln"},{"class":"typ"},{"class":"kwd"},{"class":"pun"})}
        if a not in allowed.get(tag,()):self.valid=False
        parent=self.stack[-1] if self.stack else None
        if parent is None:
            if tag!="main" or a!={"id":"mainContent"}:self.valid=False
            self.root_count+=1
        elif parent=="main":
            if tag==self.heading_tag and a=={"id":self.anchor}:self.headings+=1
            elif tag not in ("p","pre") or "id" in a:self.valid=False
            elif self.headings!=1:self.valid=False
        elif parent=="pre":
            if tag!="code":self.valid=False
        elif parent=="code":
            if tag!="span":self.valid=False
        else:self.valid=False
        self.stack.append(tag)
    def handle_endtag(self,tag):
        if not self.stack or self.stack.pop()!=tag:self.valid=False
    def handle_data(self,text):
        if self.stack and self.stack[-1]==self.heading_tag:self.heading_parts.append(text)
        if text.strip() and (not self.stack or self.stack[-1]=="main"):self.valid=False
    def handle_startendtag(self,tag,attrs):self.valid=False
    def handle_comment(self,data):self.valid=False
    def handle_decl(self,decl):self.valid=False
    def handle_pi(self,data):self.valid=False

def nodes(search_input, binding):
    matches=[x["raw"] for x in search_input["captures"] if x["url"]==binding["url"] and sha(x["raw"])==binding["raw_sha256"]]
    if len(matches)!=1:return None
    raw=matches[0].decode("utf-8")
    shape=FragmentShape(binding["anchor"]);shape.feed(raw);shape.close()
    if not shape.valid or shape.stack or shape.root_count!=1 or shape.headings!=1 or normalized("".join(shape.heading_parts))!=shape.heading_text:return None
    p=DirectNodes(raw,[binding["anchor"]]);p.feed(raw);p.close()
    if p.invalid or p.container_count!=1 or p.closed_container!=1 or p.counts[binding["anchor"]]!=1 or p.pending is not None:
        return None
    # Deliberately accept only exact fragment shape, not arbitrary omitted context.
    if not raw.startswith('<main id="mainContent">') or not raw.rstrip().endswith('</main>'):return None
    return p.nodes[binding["anchor"]]

def analyze_handoff(h,search_input):
    out={"schema":"point-of-use-lint/v1","rule":RULE,"case_id":h["case_id"],"scope":h["scope"],
         "handoff_trace_sha256":h["trace_sha256"],"status":"INSUFFICIENT_OR_AMBIGUOUS",
         "bindings":[],"evidence":None,"complete_page_verified":False,"runtime_verified":False,
         "answer_approved":False,"publication_approved":False,"automatic_patch":False}
    chosen=scope(h)
    if chosen:
        by_url={b["url"]:b for b in chosen}
        a=nodes(search_input,by_url[API]);g=nodes(search_input,by_url[GUIDE])
        # The exact positive match is intentionally narrow. Any changed wording or
        # additional paragraph must be reviewed rather than interpreted as absence.
        if a and g and [(n["tag"],normalized(n["text"])) for n in a]==[("p",API_TEXT),("pre",API_CODE)]:
            observed=[(n["tag"],normalized(n["text"])) for n in g]
            if observed==[("p","Option 2:"),("pre",GUIDE_TEXT)]:
                status="CANDIDATE_LOCAL_PREREQUISITE_REMINDER"
            elif observed==[("p","Option 2:"),("pre",GUIDE_TEXT),("p",REMINDER)]:
                status="EXACT_REMINDER_PRESENT_IN_FRAGMENT"
            else:status=None
            if status:
                out.update(status=status,bindings=chosen,evidence={"reference":a,"local_fragment":g,
                    "scope_limit":"Reviewed partial fragments only; no whole-page omission or device behavior proven."})
    out["trace_sha256"]=digest(out)
    return out

def linked_point(h):
    """Verify receipt linkage, not source authenticity or complete-page absence."""
    try:
        extra={"original_handoff_status","original_handoff_next_action","original_handoff_trace_sha256","point_of_use"}
        if h.get("status")!=POINT_STOP:return not (extra&set(h))
        if h.get("scope_mismatch") or h.get("next_action")!=POINT_NEXT or h.get("original_handoff_status")!="DRAFT_REVIEW_REQUIRED":return False
        old={k:v for k,v in h.items() if k not in extra|{"trace_sha256"}}
        old.update(status=h["original_handoff_status"],next_action=h["original_handoff_next_action"])
        if digest(old)!=h["original_handoff_trace_sha256"]:return False
        chosen=scope(old)
        if not chosen:return False
        p=h["point_of_use"]
        if set(p)!={"schema","rule","case_id","scope","handoff_trace_sha256","status","bindings","evidence","complete_page_verified","runtime_verified","answer_approved","publication_approved","automatic_patch","trace_sha256"}:return False
        if p["schema"]!="point-of-use-lint/v1" or p["rule"]!=RULE or p["status"]!="CANDIDATE_LOCAL_PREREQUISITE_REMINDER" or p["case_id"]!=h["case_id"] or p["scope"]!=h["scope"] or p["bindings"]!=chosen or p["handoff_trace_sha256"]!=h["original_handoff_trace_sha256"]:return False
        if p["trace_sha256"]!=digest({k:v for k,v in p.items() if k!="trace_sha256"}):return False
        if any(p[k] is not False for k in ("complete_page_verified","runtime_verified","answer_approved","publication_approved","automatic_patch")):return False
        e=p["evidence"]
        if set(e)!={"reference","local_fragment","scope_limit"} or e["scope_limit"]!="Reviewed partial fragments only; no whole-page omission or device behavior proven.":return False
        for label,expected in (("reference",[("p",API_TEXT),("pre",API_CODE)]),("local_fragment",[("p","Option 2:"),("pre",GUIDE_TEXT)])):
            nodes=e[label]
            if len(nodes)!=len(expected):return False
            for n,(tag,txt) in zip(nodes,expected):
                if set(n)!={"tag","text","raw_sha256","text_sha256"} or n["tag"]!=tag or normalized(n["text"])!=txt or sha(n["text"].encode())!=n["text_sha256"] or not re.fullmatch("[a-f0-9]{64}",n["raw_sha256"]):return False
        return True
    except (KeyError,TypeError,ValueError,UnicodeError,RecursionError,AttributeError):return False
