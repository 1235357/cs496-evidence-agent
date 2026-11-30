import tempfile,unittest
from pathlib import Path
from run_adapter_arm import checkpoint_identity,file_sha,prompt_ids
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
class Prompt(unittest.TestCase):
    def test_render_then_tokenize(self):
        class Tokenizer:
            def apply_chat_template(self, messages, **kwargs):
                self.messages=messages; self.template_args=kwargs; return '<chat>example'
            def __call__(self,text,**kwargs):
                self.text=text; self.token_args=kwargs; return {'input_ids':[12,34]}
        t=Tokenizer(); self.assertEqual(prompt_ids(t,'example'),[12,34]); self.assertEqual(t.template_args,{'tokenize':False,'add_generation_prompt':True});self.assertEqual(t.token_args,{'add_special_tokens':False})
    def test_bad_ids(self):
        class Tokenizer:
            def apply_chat_template(self,*args,**kwargs):return 'rendered'
            def __call__(self,*args,**kwargs):return {'input_ids':[[1]]}
        with self.assertRaises(RuntimeError):prompt_ids(Tokenizer(),'example')
if __name__=='__main__':unittest.main()
