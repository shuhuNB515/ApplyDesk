import unittest,pathlib,json
from playwright.sync_api import sync_playwright
class Bridge(unittest.TestCase):
 def test_export(self):
  d=pathlib.Path('ChromeBridge');self.assertTrue((d/'export.js').exists());self.assertEqual(json.loads((d/'manifest.json').read_text())['permissions'],['activeTab','scripting'])
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome');t=b.new_page();t.set_default_timeout(1800);t.route('**/*',lambda r:r.fulfill(content_type='text/html; charset=utf-8',body='<li class="job-card-box"><a href="/job_detail/abc.html?track=omit"><span class="job-name">Java开发</span></a><span class="company-name">甲公司</span><span class="salary">12-16K</span></li>'));t.goto('https://www.zhipin.com/web/geek/jobs')
   with t.expect_download() as dl:t.add_script_tag(path=str(d/'export.js'))
   data=json.loads(dl.value.path().read_text());self.assertEqual(data[0]['title'],'Java开发');self.assertEqual(data[0]['url'],'https://www.zhipin.com/job_detail/abc.html');b.close()
