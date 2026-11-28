"""Version-scoped offline candidate gathering. Never upgrades candidates to reviewed evidence."""
import hashlib
from archive_discovery import scope
from archive_sections import candidate_section
from run_agent import canonical

def gather(*, question, product, version, operation, revision, registry, captures):
    for value in (question,product,operation,revision):
        if not isinstance(value,str) or not value.strip():
            raise ValueError('required context is missing')
    if version is not None and (not isinstance(version,str) or not version.strip()):
        raise ValueError('invalid version')
    if not isinstance(captures,list) or len(captures)>32:
        raise ValueError('bounded capture list required')
    out={'schema':'archive-candidate-workflow/v1','question':question,'product':product,'version':version,
         'operation':operation,'archive_revision':revision,'sections':[],
         'answer_generated':False,'answer_approved':False,'operation_mapping_verified':False}
    if version is None:
        out['status']='CLARIFY_PRODUCT_VERSION'
    else:
        expected=(product,version.replace('.','-'))
        for row in captures:
            if not isinstance(row,dict) or set(row)!={'url','anchor','raw'}:
                raise ValueError('invalid capture spec')
            url,anchor,raw=row['url'],row['anchor'],row['raw']
            if not isinstance(url,str) or not isinstance(anchor,str) or not isinstance(raw,bytes):
                raise ValueError('invalid capture fields')
            if scope(url)!=expected:
                out['sections'].append({'url':url,'anchor':anchor,'status':'VERSION_OR_PRODUCT_MISMATCH'})
                continue
            out['sections'].append(candidate_section(raw,url=url,anchor=anchor,registry=registry,revision=revision))
        out['status']='CANDIDATE_REVIEW_REQUIRED' if any(x['status']=='CANDIDATE_SECTION' for x in out['sections']) else 'MISSING_VERSIONED_EVIDENCE'
    out['trace_sha256']=hashlib.sha256(canonical(out)).hexdigest()
    return out

def main():
    import argparse,json
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registry',type=Path)
    parser.add_argument('manifest',type=Path,help='JSON context and caller-selected relative capture files')
    args=parser.parse_args()
    try:
        if args.registry.stat().st_size>8_000_000 or args.manifest.stat().st_size>512_000:
            raise ValueError('input exceeds size limit')
        registry=json.loads(args.registry.read_text(encoding='utf-8'))
        manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
        if not isinstance(manifest,dict) or set(manifest)!={'question','product','version','operation','revision','captures'}:
            raise ValueError('invalid manifest')
        rows=manifest.pop('captures')
        if not isinstance(rows,list) or len(rows)>32: raise ValueError('bounded capture list required')
        base=args.manifest.resolve().parent
        captures=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={'url','anchor','path'}: raise ValueError('invalid capture spec')
            rel=Path(row['path'])
            if rel.is_absolute() or '..' in rel.parts: raise ValueError('capture must be inside manifest directory')
            path=(base/rel).resolve()
            if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size>8_000_000: raise ValueError('invalid capture file')
            captures.append({'url':row['url'],'anchor':row['anchor'],'raw':path.read_bytes()})
        result=gather(**manifest,registry=registry,captures=captures)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError,AttributeError) as e:
        raise SystemExit('invalid workflow input: '+str(e)) from None
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__':
    main()
