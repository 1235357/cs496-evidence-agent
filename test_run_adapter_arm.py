import tempfile,unittest
from pathlib import Path
from run_adapter_arm import checkpoint_identity,file_sha
class Checkpoint(unittest.TestCase):
    def test_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'config.json').write_text('{}')
            (p/'model.safetensors').write_bytes(b'fixture')
            x=checkpoint_identity(p)
            self.assertEqual(x,checkpoint_identity(p))
            (p/'model.safetensors').write_bytes(b'changed')
            self.assertNotEqual(x,checkpoint_identity(p))
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'config.json').write_text('{}')
            other=p/'other';other.write_bytes(b'fixture')
            (p/'model.safetensors').symlink_to(other)
            with self.assertRaises(ValueError):checkpoint_identity(p)
    def test_no_safetensors(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'config.json').write_text('{}');(p/'model.bin').write_bytes(b'fixture')
            with self.assertRaises(ValueError):checkpoint_identity(p)
if __name__=='__main__':unittest.main()
