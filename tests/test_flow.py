import unittest,pathlib
from playwright.sync_api import sync_playwright
class Flow(unittest.TestCase):
 def setUp(self):
  p=sync_playwright().start();self.addCleanup(p.stop);b=p.chromium.launch(channel='chrome');self.addCleanup(b.close);t=self.t=b.new_page();t.set_default_timeout(1800);t.goto(pathlib.Path('index.html').resolve().as_uri());t.evaluate("db.jobs=['前端','后端'].map((title,i)=>({title,url:'https://example.org/'+i,jd:'开发',stage:'待投递',deskListed:true}));go(1)")
 def test_automatic(self):
  t=self.t;t.on('dialog',lambda d:d.accept());t.evaluate("db.cv='姓名：小白';window.log=[];api=async d=>{log.push(d.action);return d.action==='inspect'?{ok:true,url:'https://example.org/0',fields:[{id:'a',label:'姓名'}]}:d.action==='ai'?{text:JSON.stringify({a:'小白'})}:{ok:true,message:'ok'}};void 0")
  self.assertTrue(t.locator('#pilot').count());t.click('#pilot');t.wait_for_selector('#v0');t.wait_for_function("document.querySelector('#v0').value==='小白'");self.assertEqual(t.evaluate('log'),['open','inspect','ai']);t.click('#fill');self.assertEqual(t.evaluate('log.at(-1)'),'fill');self.assertEqual(t.evaluate('db.jobs[0].stage'),'待投递')
 def test_submit(self):
  t=self.t;self.assertTrue(t.locator('#submitReview').count());t.evaluate("window.calls=[];api=async d=>{calls.push(d.action);return {ok:true,token:'test',url:d.url,title:d.title,fields:[{label:'职位',value:'前端'}],message:'确认成功'}};void 0")
  t.click('#submitReview');t.wait_for_selector('#submitCheck');self.assertEqual(t.evaluate('calls'),['submit_preview']);self.assertTrue(t.is_disabled('#ok'));t.check('#submitCheck');t.click('#ok');self.assertEqual(t.evaluate('calls'),['submit_preview','submit_confirm']);self.assertEqual(t.evaluate('db.jobs[0].stage'),'已投递')
 def test_queue(self):
  t=self.t;self.assertTrue(t.locator('#applyQueue').count());t.on('dialog',lambda d:d.accept());t.click('#failJob');t.click('#failedJobs');self.assertIn('前端',t.inner_text('#queueRows'));t.click('[data-requeue]');t.click('#pendingJobs');self.assertEqual(t.locator('#queueRows article').count(),2);t.select_option('#stage','已投递');t.click('#progressJobs');self.assertIn('前端',t.inner_text('#queueRows'))
