"""Read-only public TechDocs capture-catalog discovery; never opens source bodies.
Metadata records are not verified document content or applicability evidence.
"""
import argparse,hashlib,json,math,re
from collections import Counter
from urllib.parse import urlsplit
from pathlib import Path

MAX_BYTES=8_000_000
MAX_ROWS=20_000
MAX_LINE=100_000
STATES={'CAPTURED_UNCLASSIFIED','NAVIGATION_OR_CAPTURE_FAILED','POLICY_REFUSAL_STOP'}
STOP=set('a an the and or if with without can could would should what which how i my is are was were be being been to from in into of on for at as by does do did it this that these those using use give want know need'.split())

def tokens(s):
    s=re.sub(r'([a-z])([A-Z])',r'\1 \2',s)
    return [t for t in re.findall(r'[a-z0-9]+',s.lower()) if t not in STOP]

def path_identity(value):
    if not isinstance(value,str) or not 1<=len(value)<=2048:return None
    if any(ord(c)<33 or ord(c)>126 for c in value) or any(c in value for c in ('%','\\','?','#')):return None
    try:u=urlsplit(value)
    except ValueError:return None
    if u.scheme!='https' or u.netloc!='techdocs.zebra.com' or u.query or u.fragment:return None
    if not u.path.startswith('/') or '//' in u.path:return None
    parts=u.path.strip('/').split('/') if u.path.strip('/') else []
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]+',p) or p in ('.','..') for p in parts):return None
    return '/'+ '/'.join(parts)

def scope(path):
    p=path.strip('/').split('/') if path else []
    product=p[0] if p else None
    version=p[1].replace('-','.') if len(p)>1 and re.fullmatch(r'\d+(?:-\d+)+',p[1]) else None
    return product,version, len(p)>1 and p[1]=='latest'

def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key')
        d[k]=v
    return d

def load_catalog(raw,pin):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:raise ValueError('bounded catalog required')
    if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{64}',pin) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('catalog digest mismatch')
    lines=raw.decode('utf-8').splitlines()
    if not 0<len(lines)<=MAX_ROWS or any(not l or len(l)>MAX_LINE for l in lines):raise ValueError('invalid row count or length')
    rows=[];seen=set()
    for line_id,line in enumerate(lines,1):
        r=json.loads(line,object_pairs_hook=no_duplicates,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonstandard JSON constant')))
        if not isinstance(r,dict) or r.get('status') not in STATES or not isinstance(r.get('url'),str):raise ValueError('invalid row metadata')
        if r['url'] in seen:raise ValueError('duplicate requested URL')
        seen.add(r['url'])
        path=path_identity(r['url'])
        row={'line_id':line_id,'requested_url':r['url'],'path':path,'state':r['status'],'final_url':None,'final_path':None,'file':None,'title':None}
        if r['status']=='CAPTURED_UNCLASSIFIED':
            required={'url','finalUrl','file','title','status','chars','resources'}
            if set(r) not in (required,required|{'options'}) or type(r.get('chars')) is not int or r['chars']<0 or not isinstance(r.get('resources'),list) or ('options' in r and not isinstance(r['options'],list)):raise ValueError('invalid capture schema')
            if not isinstance(r.get('title'),str) or len(r['title'])>1000 or not isinstance(r.get('file'),str) or not re.fullmatch(r'raw/[a-f0-9]{24}\.html',r['file']) or not isinstance(r.get('finalUrl'),str):raise ValueError('invalid capture metadata')
            row.update(final_url=r['finalUrl'],final_path=path_identity(r['finalUrl']),file=r['file'],title=r['title'])
        elif set(r)!={'url','status','error'} or not isinstance(r['error'],str):raise ValueError('invalid negative row schema')
        rows.append(row)
    return rows

def discover(raw,pin,query,*,product=None,version=None,limit=10,target_url=None):
    if not isinstance(query,str) or not query.strip() or len(query)>2000:raise ValueError('bounded query required')
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('bounded limit required')
    if product is not None and (not isinstance(product,str) or not re.fullmatch(r'[a-z0-9-]{1,64}',product)):raise ValueError('invalid product')
    if version is not None and (not product or not isinstance(version,str) or not re.fullmatch(r'\d+(?:\.\d+){1,4}',version)):raise ValueError('explicit product and dotted version required')
    target_path=path_identity(target_url) if target_url is not None else None
    if target_url is not None and not target_path:raise ValueError('invalid official target URL')
    rows=load_catalog(raw,pin)
    blocked={r['path'] for r in rows if r['state']=='POLICY_REFUSAL_STOP' and r['path']}
    raw_path_counts=Counter(r['path'] for r in rows if r['path'])
    file_counts=Counter(r['file'] for r in rows if r['file'])
    candidates=[];counts=Counter();excluded=[];scope_filtered=0
    def exclude(r,reason):
        counts[reason]+=1;excluded.append({'line_id':r['line_id'],'reason':reason})
    for r in rows:
        if r['state']!='CAPTURED_UNCLASSIFIED':
            exclude(r,r['state']);continue
        if not r['path'] or not r['final_path'] or r['path'] in blocked or r['final_path'] in blocked:
            exclude(r,'QUARANTINED_PATH');continue
        if r['path']!=r['final_path']:
            exclude(r,'REDIRECT_OR_DIFFERENT_PATH');continue
        if raw_path_counts[r['path']]>1 or file_counts[r['file']]>1:
            exclude(r,'AMBIGUOUS_IDENTITY');continue
        prod,edition,alias=scope(r['path'])
        if product and prod!=product:
            scope_filtered+=1;continue
        lane='EXACT_VERSION_DISCOVERY' if version and edition==version else 'LATEST_ALIAS_DISCOVERY' if alias else 'OTHER_OR_UNVERSIONED_DISCOVERY'
        candidates.append((r,lane,prod,edition))
    docs=[Counter(tokens(r['path']+' '+r['title'])) for r,*_ in candidates]
    df=Counter(t for d in docs for t in d)
    avg=sum(sum(d.values()) for d in docs)/len(docs) if docs else 1
    avg=max(avg,1)
    qs=set(tokens(query))
    def score(i):
        d=docs[i]
        return sum(math.log(1+(len(docs)-df[w]+.5)/(df[w]+.5))*(d[w]*2.2/(d[w]+1.2*(.25+.75*sum(d.values())/avg))) for w in sorted(qs) if d[w])
    lanes={k:[] for k in ('EXACT_VERSION_DISCOVERY','LATEST_ALIAS_DISCOVERY','OTHER_OR_UNVERSIONED_DISCOVERY')}
    for i,(r,lane,prod,edition) in enumerate(candidates):
        value=score(i)
        if value<=0:continue
        lanes[lane].append({'line_id':r['line_id'],'requested_url':r['requested_url'],'final_url':r['final_url'],'capture_path_metadata':r['file'],'title':r['title'],'product':prod,'path_edition':edition,'score':round(value,8),'status':'CAPTURE_BODY_UNVERIFIED','title_is_untrusted_metadata':True,'path_edition_verified':False,'source_eligible':False})
    lane_totals={key:len(v) for key,v in lanes.items()}
    for key,v in lanes.items():lanes[key]=sorted(v,key=lambda r:(-r['score'],r['requested_url']))[:limit]
    target=None
    if target_path:
        target_rows=[r for r in rows if target_path in (r['path'],r['final_path'])]
        reasons={e['line_id']:e['reason'] for e in excluded}
        row_views=[{'line_id':r['line_id'],'state':r['state'],'requested_match':r['path']==target_path,'final_match':r['final_path']==target_path,'exclusion_reason':reasons.get(r['line_id']),'source_eligible':False} for r in target_rows]
        target_status='NO_EXACT_URL_INDEX_MATCH' if not target_rows else 'TARGET_POLICY_REFUSAL_STOP' if target_path in blocked or any(r['state']=='POLICY_REFUSAL_STOP' for r in target_rows) else 'TARGET_CAPTURE_EXCLUDED' if all(r['exclusion_reason'] for r in row_views) else 'INDEX_METADATA_ONLY'
        target={'url':target_url,'index_matches':row_views,'status':target_status,'source_eligible':False}
    return {'schema':'techdocs-catalog-discovery/v1','catalog_sha256':pin,'query_sha256':hashlib.sha256(query.encode()).hexdigest(),'caller_product':product,'caller_version':version,'input_row_count':len(rows),'excluded_counts':dict(sorted(counts.items())),'excluded_rows':excluded,'lane_totals_before_limit':lane_totals,'scope_candidate_count':len(candidates),'scope_filtered_count':scope_filtered,'target_lookup':target,'candidates':lanes,'exact_version_status':'EXACT_METADATA_CANDIDATES_ONLY' if lanes['EXACT_VERSION_DISCOVERY'] else 'NO_LEXICAL_EXACT_EDITION_CANDIDATE' if version else 'VERSION_NOT_ASSERTED','source_body_read':False,'source_authenticity_verified':False,'source_eligible':False,'answer_approved':False,'publication_approved':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('catalog');p.add_argument('--sha256',required=True);p.add_argument('--query',required=True);p.add_argument('--product');p.add_argument('--version');p.add_argument('--limit',type=int,default=10);p.add_argument('--target-url')
    a=p.parse_args()
    f=Path(a.catalog)
    if f.stat().st_size>MAX_BYTES:raise ValueError('oversized catalog')
    with f.open('rb') as stream:raw=stream.read(MAX_BYTES+1)
    print(json.dumps(discover(raw,a.sha256,a.query,product=a.product,version=a.version,limit=a.limit,target_url=a.target_url),indent=2,ensure_ascii=False))
if __name__=='__main__':main()
