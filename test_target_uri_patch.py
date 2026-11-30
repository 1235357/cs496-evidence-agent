"""Synthetic locator controls independent of vendor captures."""
import unittest
from target_uri_patch import locate,OLD

class TargetPatchLocator(unittest.TestCase):
    def raw(self,content,heading='target-uri'):
        return b'<main id="mainContent"><h2 id="'+heading.encode()+b'">Heading</h2>'+content+b'</main>'
    def test_unique_visible_item(self):
        raw=self.raw(b'<ul>'+OLD+b'</ul>')
        self.assertEqual(raw[locate(raw):][:len(OLD)],OLD)
    def test_hidden_ancestry(self):
        for tag in (b'<div hidden>',b'<div aria-hidden="true">',b'<div style="display:none">'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                locate(self.raw(tag+b'<ul>'+OLD+b'</ul></div>'))
    def test_unrelated_heading(self):
        with self.assertRaises(ValueError):locate(self.raw(b'<ul>'+OLD+b'</ul>','other'))
    def test_duplicate(self):
        with self.assertRaises(ValueError):locate(self.raw(b'<ul>'+OLD+OLD+b'</ul>'))
    def test_same_text_in_other_section_preserved(self):
        raw=self.raw(b'<ul>'+OLD+b'</ul><h2 id="source-uri">Other</h2><ul>'+OLD+b'</ul>')
        pos=locate(raw)
        self.assertEqual(pos,raw.index(OLD))
        self.assertEqual(raw[pos+len(OLD):].count(OLD),1)
    def test_adjacent_container_outside_scope(self):
        raw=b'<main id="mainContent"><section><h2 id="target-uri">Target</h2></section><section><ul>'+OLD+b'</ul></section></main>'
        with self.assertRaises(ValueError):locate(raw)
    def test_target_wrapper_with_other_sibling(self):
        raw=b'<main id="mainContent"><div><h2 id="target-uri">Target</h2><ul>'+OLD+b'</ul></div><div><ul>'+OLD+b'</ul></div></main>'
        self.assertEqual(locate(raw),raw.index(OLD))
    def test_unclosed_heading(self):
        raw=b'<main id="mainContent"><h2 id="target-uri">Target<ul>'+OLD+b'</ul></h2></main>'
        with self.assertRaises(ValueError):locate(raw)
    def test_invalid_parent(self):
        with self.assertRaises(ValueError):locate(self.raw(OLD))
    def test_code(self):
        with self.assertRaises(ValueError):locate(self.raw(b'<pre><ul>'+OLD+b'</ul></pre>'))
    def test_duplicate_anchor(self):
        with self.assertRaises(ValueError):locate(self.raw(b'<ul>'+OLD+b'</ul>'+b'<h2 id="target-uri">Other</h2>'))
    def test_unclosed_root(self):
        with self.assertRaises(ValueError):locate(self.raw(b'<ul>'+OLD+b'</ul>')[:-7])

class TargetPatchWorkflow(unittest.TestCase):
    def test_synthetic_recomputed_workflow(self):
        from test_target_uri_route import TargetRoute
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from retrieval_cli import load_manifest,candidates
        from archive_discovery import git_blob
        from case_workbench import json_bytes
        from target_uri_patch import build,NEW,MARKED
        from legacy_patch import archive,verify
        import hashlib,json
        with TemporaryDirectory() as tmp:
            fixture=TargetRoute();fixture.root=Path(tmp)
            for version in ('2.5','5.4'):
                fixture.make_case(version,'Fixture')
                d=fixture.root/version
                raw=b'<main id="mainContent"><h2 id="target-uri">Target URI</h2><ul>'+OLD+b'</ul></main>'
                (d/'source.html').write_bytes(raw)
                manifest=json.loads((d/'manifest.json').read_text());revision='synthetic:'+hashlib.sha256(raw).hexdigest()
                manifest['search']['revision']=revision
                (d/'manifest.json').write_bytes(json_bytes(manifest))
                url=manifest['search']['captures'][0]['url']
                (d/'registry.json').write_bytes(json_bytes({'archive_commit':revision,'rows':[{'url':url,'blob':git_blob(raw)}]}))
                s,i=load_manifest(d/'manifest.json');c=candidates(s,i)
                j={'selection':dict(c['selection_template'],items=[dict(x['selection_item'],review='CALLER_REVIEW_ASSERTED') for x in c['candidate_excerpts']]),'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
                from reviewer_handoff import build as handoff
                h=handoff(s,i,judgment=j)
                known={version:{h['selected_passages'][0]['binding']['text_sha256']:'SOURCE'}}
                with patch('target_uri_handoff.KNOWN',known):
                    from batch_review import prepare,write
                    from batch_writer_export import export
                    (d/'judgment.json').write_bytes(json_bytes(j))
                    batch=d/'batch.json'
                    batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
                    batch_files,summary=prepare(batch)
                    reviewed=d/'reviewed';write(reviewed,batch_files)
                    if version=='2.5':
                        with self.assertRaises(ValueError):export(batch,reviewed,1)
                        with self.assertRaises(ValueError):build(s,i,j)
                        continue
                    files,r=build(s,i,j)
                    self.assertEqual(files['original.source.txt'],raw)
                    self.assertEqual(files['clean.source.txt'].replace(NEW,OLD),raw)
                    self.assertEqual(files['marked.source.txt'].replace(MARKED,OLD),raw)
                    self.assertFalse(r['model_called']);self.assertFalse(r['publication_approved'])
                    for name in (b'id="original"',b'id="target-uri-change"',b'id="clean"',b'Removed:',b'Added:'):
                        self.assertIn(name,files['review.html'])
                    blob=archive(files);verify(blob,files)
                    exported,receipt=export(batch,reviewed,1)
                    self.assertEqual(exported,blob)
                    self.assertEqual(receipt['handoff_trace_sha256'],r['handoff_trace_sha256'])
                    self.assertFalse(receipt['publication_approved'])
                    with self.assertRaises(ValueError):verify(blob+b'x',files)

if __name__=='__main__':unittest.main()

