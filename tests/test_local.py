import unittest,pathlib
from playwright.sync_api import sync_playwright
class Offline(unittest.TestCase):
 def test_local(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.goto(pathlib.Path('index.html').resolve().as_uri());self.assertEqual(t.evaluate('db.model'),'Qwen3-4B-Instruct-2507');self.assertEqual(t.evaluate('db.base'),'http://127.0.0.1:18464/v1');self.assertIn('本机',t.inner_text('#status'));b.close()
 def test_generate(self):
  import server,shutil
  if not shutil.which('llama-server') or not (pathlib.Path.home()/'Library/Application Support/ApplyDesk/Models/Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf').is_file():self.skipTest('optional GGUF model not installed')
  self.assertTrue(hasattr(server,'local_chat'))
  r=server.chat(dict(base='http://127.0.0.1:18464/v1',model='Qwen3-4B-Instruct-2507',prompt='只回复中文两个字：收到'))
  self.assertIn('收到',r['text'])
