import unittest
from paired_adapter import compare,sha,read_arm
def arm(which,output):
    return dict(schema='adapter-ablation-arm/v1',run_id=which,arm=which,checkpoint_sha256='a'*64,prompt_sha256='b'*64,config_sha256='c'*64,adapter_sha256=None if which=='base' else 'd'*64,output_sha256=sha(output),elapsed_seconds=2,peak_vram_bytes=100,finish_reason='STOP',process_independent_asserted=True,training_base_verified=False)
class TestPair(unittest.TestCase):
    def test_pair(self):
        r=compare(arm('base',b'a'),arm('adapter',b'b'),b'a',b'b')
        self.assertFalse(r['domain_improvement_verified']);self.assertIsNone(r['semantic_score']);self.assertFalse(r['output_equal'])
    def test_mismatch(self):
        for k,v in [('checkpoint_sha256','e'*64),('prompt_sha256','e'*64),('config_sha256','e'*64),('run_id','base'),('peak_vram_bytes',True),('process_independent_asserted',False)]:
            a=arm('adapter',b'b');a[k]=v
            with self.assertRaises(ValueError):compare(arm('base',b'a'),a,b'a',b'b')
    def test_config_digest(self):
        import tempfile,json
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);r=arm('base',b'a');r['config_sha256']=sha(b'{}')
            (p/'COMPLETE.json').write_text(json.dumps(r));(p/'config.json').write_bytes(b'{}');(p/'output.txt').write_bytes(b'a')
            self.assertEqual(read_arm(p),(r,b'a',b'{}'))
            (p/'config.json').write_bytes(b'{ }')
            with self.assertRaises(ValueError):read_arm(p)
    def test_empty(self):
        self.assertEqual(compare(arm('base',b' '),arm('adapter',b'b'),b' ',b'b')['status'],'INCOMPLETE_RUN')
    def test_output_and_failure(self):
        a=arm('adapter',b'b');a['finish_reason']='ERROR'
        self.assertEqual(compare(arm('base',b'a'),a,b'a',b'b')['status'],'INCOMPLETE_RUN')
        with self.assertRaises(ValueError):compare(arm('base',b'a'),a,b'a',b'x')
if __name__=='__main__':unittest.main()
