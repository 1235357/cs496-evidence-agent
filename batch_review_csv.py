"""Export a recomputed offline batch queue, without implying approved advice."""
import csv, io, json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from batch_review import verify
from case_workbench import json_bytes

HEADERS = ('Ordinal','Case ID','Review status','Model plan','Review path','Publication approved')

def cell(value):
    s = str(value)
    # Spreadsheet consumers may ignore leading whitespace before formula prefixes.
    if s.lstrip().startswith(('=', '+', '-', '@')) or s.startswith(('\t','\r','\n')):
        return "'" + s
    return s

def export(batch, review):
    summary = verify(review, batch)
    buf = io.StringIO(newline='')
    writer = csv.writer(buf)
    writer.writerow(HEADERS)
    for row in summary['cases']:
        writer.writerow([row['ordinal'],cell(row['case_id'] or 'Unknown'),cell(row['status']),
                         'Candidate' if row['model_request_planned'] else 'Not planned',
                         cell(row.get('review_path','')), 'No'])
    raw = buf.getvalue().encode('utf-8-sig')
    counts = Counter(row['status'] for row in summary['cases'])
    receipt = {'schema':'private-batch-review-csv/v1','batch_manifest_sha256':summary['batch_manifest_sha256'],
               'verified_summary_sha256':sha256(json_bytes(summary)).hexdigest(),
               'csv_sha256':sha256(raw).hexdigest(),'case_count':summary['count'],
               'status_counts':dict(sorted(counts.items())),'provider_requests_attempted':0,
               'answer_approved':False,'publication_approved':False}
    return raw, receipt

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch',type=Path)
    p.add_argument('--review',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    raw,receipt=export(args.batch,args.review)
    if args.verify:
        from retrieval_cli import bounded_bytes
        if bounded_bytes(args.output,len(raw)) != raw:
            raise ValueError('CSV export mismatch')
    else:
        with args.output.open('xb') as f:
            f.write(raw)
    print(json.dumps(receipt,sort_keys=True))

if __name__=='__main__':
    main()
