"""Attach a reviewer-asserted disposition to one verified offline editorial candidate."""
import argparse
import datetime
import json
from pathlib import Path
from writer_batch import verify, sha
from case_workbench import json_bytes
from retrieval_cli import bounded_bytes

DECISIONS = {'REVIEW_ACCEPTABLE', 'REQUEST_CHANGES', 'REJECTED'}

def build(batch, delivery, ordinal, decision, reviewer, rationale, reviewed_at):
    report = verify(batch, delivery)
    if type(ordinal) is not int:
        raise ValueError('invalid ordinal')
    rows = [r for r in report['cases'] if r['ordinal'] == ordinal]
    if len(rows) != 1 or rows[0]['candidate_status'] != 'EDITORIAL_REVIEW_REQUIRED':
        raise ValueError('no verified candidate at ordinal')
    row = rows[0]
    if decision not in DECISIONS:
        raise ValueError('invalid decision')
    for value, cap in ((reviewer,128),(rationale,2000)):
        if not isinstance(value,str) or not value.strip() or len(value)>cap:
            raise ValueError('invalid reviewer assertion')
    if not isinstance(reviewed_at,str) or len(reviewed_at)>32:
        raise ValueError('invalid review time')
    try:
        stamp=datetime.datetime.fromisoformat(reviewed_at.replace('Z','+00:00'))
    except ValueError:
        raise ValueError('invalid review time') from None
    if stamp.tzinfo is None:
        raise ValueError('review time requires timezone')
    stamp=stamp.astimezone(datetime.timezone.utc).isoformat()
    return {'schema':'writer-feedback/v1','batch_manifest_sha256':report['batch_manifest_sha256'],
            'delivery_summary_sha256':sha(json_bytes(report)),
            'ordinal':ordinal,'case_id':row['case_id'],'handoff_trace_sha256':row['handoff_trace_sha256'],
            'candidate_zip_sha256':row['zip_sha256'],'target_section':row['target_section'],
            'disposition':decision,'reviewer_asserted':reviewer,'rationale':rationale,'reviewed_at_asserted':stamp,
            'reviewer_identity_verified':False,'publication_approved':False,'device_verified':False}

def write(batch,delivery,output,**args):
    record=build(batch,delivery,**args)
    if output.resolve().is_relative_to(delivery.resolve()):
        raise ValueError('feedback must be separate from immutable delivery')
    data=json_bytes(record)
    with output.open('xb') as f:
        f.write(data)
    if bounded_bytes(output,len(data))!=data:
        raise ValueError('feedback readback differs')
    return record

def verify_feedback(batch,delivery,feedback):
    data=bounded_bytes(feedback,16_384)
    record=json.loads(data)
    expected=build(batch,delivery,record['ordinal'],record['disposition'],record['reviewer_asserted'],record['rationale'],record['reviewed_at_asserted'])
    if data!=json_bytes(expected):
        raise ValueError('feedback binding differs')
    return expected

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('batch',type=Path);p.add_argument('delivery',type=Path);p.add_argument('feedback',type=Path)
    p.add_argument('--ordinal',type=int);p.add_argument('--decision',choices=sorted(DECISIONS));p.add_argument('--reviewer');p.add_argument('--rationale');p.add_argument('--reviewed-at');p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    if a.verify:
        result=verify_feedback(a.batch,a.delivery,a.feedback)
    else:
        result=write(a.batch,a.delivery,a.feedback,ordinal=a.ordinal,decision=a.decision,reviewer=a.reviewer,rationale=a.rationale,reviewed_at=a.reviewed_at)
    print(result['disposition'],result['case_id'],'(asserted, not publication authorization)')
if __name__=='__main__':main()
