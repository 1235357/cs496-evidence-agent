"""Review-only lint for the DataWedge Intent Result Codes request-extra identifier."""
import hashlib,re
from return_consistency import DirectNodes,normalized,sha
from reviewer_handoff import build
from retrieval_review import digest

ANCHORS=('overview','functionprototype')
TOKENS=('RECEIVE_RESULT','SEND_RESULT')
# Only this narrowly observed request-extra prose form, not general token matching.
PROSE=re.compile(r'Result codes are accessed using the RESULT_INFO intent mechanism, which returns error codes if the app includes the intent extras (RECEIVE_RESULT|SEND_RESULT) and COMMAND_IDENTIFIER as shown in the prototype below\.(?: See the Example section below for code showing how to register the app to receive result codes\.)?')
LEX=re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_$][A-Za-z0-9_$]*|[^\s]',re.S)

def inspect(nodes):
    ov=[]
    for n in nodes['overview']:
        if n['tag']=='p':
            t=normalized(n['text'])
            if any(x in t for x in TOKENS):
                m=PROSE.fullmatch(t)
                if not m:return None
                ov.append((m[1],n))
    examples=[n for n in nodes['functionprototype'] if n['tag']=='pre']
    if len(ov)!=1 or len(examples)!=1:return None
    pre=examples[0]
    toks=[t for t in LEX.findall(pre['text']) if not t.startswith(('//','/*'))]
    if any(t in ('"',"'") for t in toks) or any(toks[i:i+2] in (['/','*'],['*','/']) for i in range(len(toks)-1)):return None
    # Deliberately recognize only the coherent single observed Java prototype.
    # Prefix/member receivers, reassignment, comments with fake cues and multiple
    # request blocks are not equivalent evidence.
    prefix=['Intent','i','=','new','Intent','(',')',';','i','.','setAction','(']
    if toks[:len(prefix)]!=prefix:return None
    if len(toks)!=49 or toks[12] not in ('ACTION','"com.symbol.datawedge.api.ACTION"'):return None
    fixed=[')', ';','i','.','putExtra','(','"com.symbol.datawedge.api.CREATE_PROFILE"',',']
    if toks[13:21]!=fixed:return None
    if not re.fullmatch(r'"Profile[0-9]+"',toks[21]):return None
    fixed2=[')', ';','i','.','putExtra','(']
    if toks[22:28]!=fixed2 or toks[28] not in ['"'+x+'"' for x in TOKENS] or toks[29]!=',' or not re.fullmatch(r'"[A-Za-z_]+"',toks[30]):return None
    fixed3=[')', ';','i','.','putExtra','(','"COMMAND_IDENTIFIER"',',']
    if toks[31:39]!=fixed3 or not re.fullmatch(r'"[0-9]+"',toks[39]):return None
    if toks[40:]!=[')', ';','this','.','sendBroadcast','(','i',')',';']:return None
    token=toks[28][1:-1]
    return {'overview':{'token':ov[0][0],'raw_sha256':ov[0][1]['raw_sha256'],'text_sha256':ov[0][1]['text_sha256']},'prototype':{'token':token,'raw_sha256':pre['raw_sha256'],'text_sha256':pre['text_sha256']}}

def run(session,search_input,judgment,role_judgment=None):
    h=build(session,search_input,judgment=judgment,role_judgment=role_judgment)
    out={'schema':'result-request-identifier-consistency/v1','scope':h['scope'],'handoff_trace_sha256':h['trace_sha256'],'case_id':h['case_id'],'status':'REVIEW_REQUIRED','evidence':None,'bindings':[],'runtime_verified':False,'device_verified':False,'answer_approved':False,'publication_approved':False,'automatic_patch':False}
    scope=h['scope'] or {}; ed=scope.get('document_edition')
    if scope.get('product')=='datawedge' and scope.get('intent')=='DOCUMENT_FACT' and scope.get('operation')=='Intent Result Codes request-extra identifier' and ed in ('6.8','6.9','7.1') and h['status']=='DRAFT_REVIEW_REQUIRED' and not h['scope_mismatch']:
        url='https://techdocs.zebra.com/datawedge/'+ed.replace('.','-')+'/guide/api/resultinfo/'
        chosen=[p['binding'] for p in h['selected_passages']]
        if len(chosen)==2 and {b['anchor'] for b in chosen}==set(ANCHORS) and {b['url'] for b in chosen}=={url} and all(b['lane']=='original' and b['review']=='CALLER_REVIEW_ASSERTED' for b in chosen):
            raw_ids={b['raw_sha256'] for b in chosen}
            caps=[c['raw'] for c in search_input['captures'] if c['url']==url and sha(c['raw']) in raw_ids]
            if len(raw_ids)==1 and len(caps)==1:
                p=DirectNodes(caps[0].decode('utf-8'),ANCHORS);p.feed(p.raw);p.close()
                if not p.invalid and p.container_count==p.closed_container==1 and p.pending is None and all(p.counts[a]==1 for a in ANCHORS):
                    evidence=inspect(p.nodes)
                    if evidence:
                        agrees=evidence['overview']['token']==evidence['prototype']['token']
                        out.update(evidence=evidence,bindings=chosen,status='NO_IDENTIFIER_DISAGREEMENT_DETECTED' if agrees else 'CANDIDATE_REQUEST_IDENTIFIER_DISAGREEMENT')
    out['trace_sha256']=digest(out)
    return out

def assess_native_draft(raw,session,search_input,judgment,role_judgment=None):
    """A model draft may be queued for review, never automatically approved."""
    import json
    receipt=run(session,search_input,judgment,role_judgment)
    status='RETRIEVE_OR_CLARIFY'
    reasons=[]
    draft_sha=None
    try:
        if not isinstance(raw,str):raise ValueError('native string required')
        encoded=raw.encode('utf-8')
        if len(encoded)>16384:raise ValueError('bounded UTF-8 native string required')
        draft_sha=hashlib.sha256(encoded).hexdigest()
        def pairs(items):
            d={}
            for k,v in items:
                if k in d:raise ValueError('duplicate JSON key')
                d[k]=v
            return d
        parsed=json.loads(raw,object_pairs_hook=pairs)
    except (TypeError,ValueError,RecursionError):
        parsed=None
    if not isinstance(parsed,dict) or set(parsed)!={'action','replacement_token','evidence_ids','explanation'}:
        reasons.append('INVALID_NATIVE_JSON_OR_SCHEMA')
    elif not isinstance(parsed['explanation'],str) or not parsed['explanation'].strip() or not isinstance(parsed['evidence_ids'],list) or not all(isinstance(x,str) for x in parsed['evidence_ids']) or len(set(parsed['evidence_ids']))!=len(parsed['evidence_ids']) or not set(parsed['evidence_ids'])<={'O','P'}:
        reasons.append('INVALID_NATIVE_FIELDS')
    elif receipt['status']=='CANDIDATE_REQUEST_IDENTIFIER_DISAGREEMENT':
        if parsed['action']!='REVIEW_EDIT':reasons.append('ACTION_CONFLICT')
        if parsed['replacement_token']!=receipt['evidence']['prototype']['token']:reasons.append('REPLACEMENT_CONFLICT')
        if not {'O','P'}<=set(parsed['evidence_ids']):reasons.append('MISSING_SAME_EDITION_ROLE')
    elif receipt['status']=='NO_IDENTIFIER_DISAGREEMENT_DETECTED':
        if parsed['action']!='NO_EDIT' or parsed['replacement_token'] is not None:reasons.append('FALSE_EDIT')
        if not {'O','P'}<=set(parsed['evidence_ids']):reasons.append('MISSING_SAME_EDITION_ROLE')
    else:
        reasons.append('DOCUMENT_EVIDENCE_INSUFFICIENT')
    if not reasons:status='DRAFT_CONSISTENT_REVIEW_REQUIRED'
    output={'schema':'result-request-native-draft-review/v1','source_trace_sha256':receipt['trace_sha256'],'draft_sha256':draft_sha,'status':status,'reasons':reasons,'explanation_entailment_verified':False,'automatic_patch':False,'answer_approved':False,'publication_approved':False}
    output['trace_sha256']=digest(output)
    return output
