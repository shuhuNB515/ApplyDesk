import unittest,pathlib
from playwright.sync_api import sync_playwright
class Release(unittest.TestCase):
 def test_match(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.set_default_timeout(1500);t.goto(pathlib.Path('index.html').resolve().as_uri());t.evaluate("db.jobs=['Java','Python'].map(title=>({title,url:'https://example.org/'+title,jd:'开发',stage:'待投递'}));db.cv='Python';render()")
   t.click('#recommend');self.assertTrue(t.locator('#ranking').count());self.assertIn('Python',t.locator('#ranking article').first.inner_text());t.click('#ranking article:first-child button');t.reload();self.assertTrue(t.evaluate('db.jobs[1].deskListed'));b.close()
