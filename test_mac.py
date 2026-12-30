import unittest,plistlib,subprocess,pathlib
class Mac(unittest.TestCase):
 def test_layout(self):
  from playwright.sync_api import sync_playwright
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page(viewport={'width':1440,'height':900});t.goto(pathlib.Path('index.html').resolve().as_uri());self.assertTrue(t.locator('#sources').count());t.click('#abroad');t.click('#add');t.fill('#url','https://example.org/job');t.click('#ok');t.click('#domestic');self.assertNotIn('example.org',t.inner_text('main'));t.click('#abroad');self.assertIn('example.org',t.inner_text('main'));b.close()
 def test_app(self):
  app=pathlib.Path('out/ApplyDesk.app');p=app/'Contents';self.assertTrue((p/'MacOS/ApplyDesk').is_file());self.assertEqual(plistlib.loads((p/'Info.plist').read_bytes())['CFBundleIdentifier'],'io.github.applydesk.desktop');self.assertTrue((p/'MacOS/desk-service').exists());subprocess.run(['codesign','--verify','--strict',str(app)],check=True)
