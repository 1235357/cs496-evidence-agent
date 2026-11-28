from dataclasses import dataclass
import hashlib,json
@dataclass(frozen=True)
class Reference:
    source_id:str
    product:str
    version:str
    operation:str
    url:str
    summary:str
@dataclass(frozen=True)
class Question:
    question_id:str
    group_id:str
    product:str
    version:str|None
    operation:str
    text:str
def make_packet(q, references):
    matching=[r for r in references if (r.product,r.version,r.operation)==(q.product,q.version,q.operation) and r.url.startswith('https://')]
    status='REVIEW_REQUIRED' if q.version and matching else 'CLARIFY_VERSION' if not q.version else 'INSUFFICIENT_EVIDENCE'
    packet={'question':q.__dict__,'references':[r.__dict__ for r in matching],'status':status,'answer_approved':False}
    packet['input_sha256']=hashlib.sha256(json.dumps(packet,sort_keys=True).encode()).hexdigest()
    return packet
def writer_groups(records):
    groups={}
    for r in records:
        if r.get('review_status')!='CONFIRMED_DOCUMENTATION_BARRIER': continue
        key=(r['product'],r['version'],r['operation'],r['barrier'])
        groups.setdefault(key,set()).add(r['group_id'])
    return [{'product':k[0],'version':k[1],'operation':k[2],'barrier':k[3],'independent_groups':len(v),'status':'REVIEW_REQUIRED' if len(v)>=2 else 'SINGLE_GROUP'} for k,v in sorted(groups.items())]
