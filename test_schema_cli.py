import unittest,sys
from unittest.mock import patch
import api_workbench,batch_api_workbench

class SchemaCLI(unittest.TestCase):
 def test_single_explicit_and_default(self):
  base=['api_workbench.py','manifest.json','--judgment','judgment.json','--output','out','--base-url','http://127.0.0.1:8000/v1','--model','test']
  for flag in ([],['--structured-json-schema']):
   with self.subTest(flag=flag),patch.object(sys,'argv',base+flag),patch.object(api_workbench,'load_manifest',return_value=(None,None)),patch.object(api_workbench,'read_json',return_value={}),patch.object(api_workbench,'record',return_value={}) as rec,patch('builtins.print'):
    api_workbench.main()
    self.assertEqual(rec.call_args.args[4].structured_json_schema,bool(flag))
 def test_batch_explicit_and_default(self):
  base=['batch_api_workbench.py','batch.json','--offline','offline','--output','out','--base-url','http://127.0.0.1:8000/v1','--model','test','--max-calls','1']
  for flag in ([],['--structured-json-schema']):
   with self.subTest(flag=flag),patch.object(sys,'argv',base+flag),patch.object(batch_api_workbench,'run',return_value={'status':'fixture','attempt_count':0,'selected_count':0}) as rec,patch('builtins.print'):
    batch_api_workbench.main()
    self.assertEqual(rec.call_args.args[2].structured_json_schema,bool(flag))
if __name__=='__main__':unittest.main()
