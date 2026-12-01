import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from scripts import sync_portfolio as s

class SyncTests(unittest.TestCase):
    def test_cache_and_validation(self):
        buf = io.BytesIO()
        Image.new('RGB',(2000,1000),'purple').save(buf,'PNG')
        p = {'id':1,'title':'EduElite','imageUrl':'https://akashdreamer.uk/cover.png','technologies':[], 'endDate':None}
        data = {'success':True,'statusCode':200,'data':[p]}
        text = 'Header\n'+s.START+'\nold\n'+s.END+'\nFooter'
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(s,'fetch',return_value=buf.getvalue()):
                result=s.update(text,data,root)
                self.assertEqual(result,s.update(result,data,root))
            path=next(root.rglob('*.webp'))
            with Image.open(path) as im:
                self.assertEqual(im.size,(1000,500))
            with patch.object(s,'fetch',side_effect=OSError):
                self.assertEqual(result,s.update(text,data,root))
                p['id']=2
                self.assertNotIn('<img',s.update(text,data,root))
            self.assertIn('No projects',s.update(text,dict(data,data=[]),root))
            with self.assertRaises(ValueError): s.update(text,dict(data,success=False),root)
            with self.assertRaises(ValueError): s.update(text,dict(data,data=[p,p]),root)
            self.assertFalse(s.allowed('https://example.org/a'))
            with self.assertRaises(Exception): s.optimize(b'not an image')
            p['title']='<script>'
            p['imageUrl']=None
            self.assertIn('&lt;script&gt;',s.update(text,data,root))
