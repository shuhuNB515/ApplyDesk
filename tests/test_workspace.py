import unittest,threading,server,json,urllib.request
from playwright.sync_api import sync_playwright
class Desk(unittest.TestCase):
 def setUp(self):
  self.s=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  threading.Thread(target=self.s.serve_forever,daemon=True).start()
  self.url='http://127.0.0.1:'+str(self.s.server_port)
  self.addCleanup(self.s.server_close);self.addCleanup(self.s.shutdown)
 def test_commands(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.goto(self.url);self.assertTrue(t.evaluate('typeof window.deskCommand==="function"'));t.evaluate("db.jobs=[{title:'开发',stage:'已投递'}];void 0");t.fill('#ask','查看投递进展');t.click('#send');self.assertIn('已投递',t.inner_text('#log'));b.close()
 def test_list(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.goto(self.url);t.set_default_timeout(1500)
   self.assertTrue(t.locator('#bulk').count(),'缺少批量导入')
   t.click('#bulk');t.fill('#lines','开发 https://example.org/1\n设计 https://example.org/2\n开发 https://example.org/1');t.click('#ok');t.reload();self.assertEqual(t.locator('main article').count(),2)
   t.get_by_text('网申投递',exact=True).click();t.fill('#due','2026-01-01T10:00');t.reload();t.click('#agenda');self.assertIn('开发',t.inner_text('dialog'));b.close()
 def test_router(self):
  from unittest.mock import Mock,patch
  import sys
  schedule=Mock();schedule.run.return_value={'ok':True}
  req=urllib.request.Request(self.url+'/api',b'{"action":"schedule"}',{'Origin':self.url,'Content-Type':'application/json'})
  with patch.dict(sys.modules,schedule=schedule):
   with urllib.request.urlopen(req) as r:self.assertTrue(json.load(r)['ok'])
   schedule.run.assert_called_once()
 def test_guard(self):
  import forms,tempfile,pathlib
  self.assertTrue(hasattr(forms,'reserve'))
  with tempfile.TemporaryDirectory() as tmp:
   self.assertTrue(forms.reserve('job',pathlib.Path(tmp)))
   self.assertFalse(forms.reserve('job',pathlib.Path(tmp)))
  self.assertTrue(forms.run({'action':'boss_pause','batch':'test'})['ok'])
  self.assertIn('暂停',forms.run({'action':'boss_greet','batch':'test'})['message'])
 def test_proxy(self):
  import forms
  from unittest.mock import patch
  with patch('forms.socket.getaddrinfo',return_value=[(0,0,0,0,('198.18.4.213',443))]):
   self.assertTrue(forms._public('https://www.zhipin.com/web/geek/job'))
   for host in ['198.18.4.213','other.org','evilzhipin.com','www.zhipin.com:8443']:
    self.assertFalse(forms._public('https://'+host))
 def test_boss(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.goto(self.url)
   r=t.evaluate("api({action:'boss_list'}).catch(e=>({message:e.message}))")
   self.assertIn('先打开',r['message']);b.close()
