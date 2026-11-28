"""Apply a separately authored development context manifest to actual model outputs."""
import hashlib,json,sys
from pathlib import Path
from context_policy import PlatformContext,route
CONTEXTS={
 'dev-dw-trigger':PlatformContext('15.0','15.0'),
 'dev-unknown-version':PlatformContext(None,'15.0'),
 'dev-scanner-example':PlatformContext(None,'15.0'),
 'dev-emdk-manager':PlatformContext(None,'6.8',runtime_failure=True),
 'dev-stagenow-mx':PlatformContext('5.21','5.21',13,14),
}
def rows(path):
 for line in Path(path).read_text(encoding='utf-8').splitlines():
  row=json.loads(line); ctx=CONTEXTS.get(row['case_id']); draft=row.get('answer','')
  status='RUN_FAILED_OR_INCOMPLETE' if row.get('status')!='COMPLETE' else 'UNREVIEWED_CONTEXT' if ctx is None else route(ctx)
  yield {'case_id':row['case_id'],'arm':row['arm'],'draft_sha256':hashlib.sha256(draft.encode()).hexdigest(),'disposition':status,'answer_approved':False}
if __name__=='__main__':
 for p in sys.argv[1:]:
  for r in rows(p): print(json.dumps(r))
