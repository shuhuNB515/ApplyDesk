import unittest, pathlib
from playwright.sync_api import sync_playwright
class Panel(unittest.TestCase):
 def test_decline(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.goto(pathlib.Path('index.html').resolve().as_uri())
   t.evaluate("db.base='https://example.org/v1';key='offline';db.cv='private';window.requests=[];api=async d=>{requests.push(d);return {text:'abc'}};void 0")
   t.evaluate("chat('hi')");self.assertEqual(t.evaluate('requests.length'),0);b.close()
 def test_tools(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.set_default_timeout(1800);t.goto(pathlib.Path('index.html').resolve().as_uri())
   self.assertTrue(t.locator('#fold').count(),'缺侧栏开关');t.click('#fold');self.assertFalse(t.locator('aside').is_visible());t.reload();self.assertFalse(t.locator('aside').is_visible());t.click('#fold');t.click('#settings');t.fill('#base','http://127.0.0.1:2006/v1');t.click('#ok');t.click('#settings');self.assertTrue(t.locator('#probe').count());t.click('#cancel');t.click('#fast');t.click('[data-quick="0"]');self.assertIn('简历',t.input_value('#ask'));b.close()
