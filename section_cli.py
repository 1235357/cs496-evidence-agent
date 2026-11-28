"""Extract an unapproved candidate section from an explicitly supplied offline capture."""
import argparse,json
from pathlib import Path
from archive_sections import candidate_section

def run(registry_path, capture_path, *, revision, url, anchor, container='mainContent'):
    if registry_path.stat().st_size>8_000_000 or capture_path.stat().st_size>8_000_000:
        raise ValueError('input exceeds size limit')
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    if not isinstance(registry,dict) or not isinstance(registry.get('rows'),list) or any(not isinstance(row,dict) for row in registry['rows']):
        raise ValueError('invalid registry')
    return candidate_section(capture_path.read_bytes(),url=url,anchor=anchor,registry=registry,revision=revision,container=container)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registry',type=Path)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--revision',required=True)
    parser.add_argument('--url',required=True)
    parser.add_argument('--anchor',required=True)
    parser.add_argument('--container',default='mainContent')
    args=parser.parse_args()
    try:
        result=run(args.registry,args.capture,revision=args.revision,url=args.url,anchor=args.anchor,container=args.container)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as e:
        raise SystemExit('invalid section input: '+str(e)) from None
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__':
    main()
