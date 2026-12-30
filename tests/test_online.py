import unittest, pathlib
from playwright.sync_api import sync_playwright
class Search(unittest.TestCase):
 def test_search(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.set_default_timeout(2500);t.goto(pathlib.Path('index.html').resolve().as_uri());self.assertTrue(t.locator('#onlineSearch').count());t.evaluate("window.api=async d=>({total:1,jobs:[{title:'开发',company:'甲',city:'成都',jd:'开发测试',url:'https://example.org/jobs/1'}]});void 0");t.click('#onlineSearch');t.click('[data-enqueue]');t.reload();self.assertTrue(t.evaluate('db.jobs[0].deskListed'));self.assertEqual(t.evaluate('db.jobs[0].stage'),'待投递');b.close()
