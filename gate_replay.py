"""Replay development outputs without changing the frozen model receipt."""
import json,sys
from version_gate import CASES,disposition
for line in open(sys.argv[1],encoding='utf-8'):
 row=json.loads(line)
 if row['status']!='COMPLETE':
  print(json.dumps({'case_id':row['case_id'],'arm':row['arm'],'status':row['status'],'answer_approved':False}))
 else:
  print(json.dumps({'arm':row['arm'],**disposition(CASES[row['case_id']],row['answer'])}))
