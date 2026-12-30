import unittest,pathlib
from playwright.sync_api import sync_playwright
class UI(unittest.TestCase):
 def test_flow(self):
  with sync_playwright() as p:
   b=p.chromium.launch(channel='chrome'); t=b.new_page(); t.set_default_timeout(1800)
   f=pathlib.Path('index.html'); self.assertTrue(f.exists(),'缺少工作台')
   t.goto(f.resolve().as_uri()); click=lambda s:t.get_by_text(s,exact=True).first.click()
   click('粘贴官网链接'); t.fill('#title','测试工程师'); t.fill('#url','https://example.org/jobs'); click('保存岗位'); t.reload(); self.assertIn('测试工程师',t.inner_text('main'))
   click('求职材料'); t.fill('#cv','自动化测试'); click('网申投递'); t.select_option('#stage',label='已投递'); t.reload(); click('网申投递'); self.assertEqual(t.input_value('#stage'),'已投递'); click('求职材料'); self.assertEqual(t.input_value('#cv'),'自动化测试'); click('模型设置'); t.fill('#key','test-only'); click('保存设置'); self.assertNotIn('test-only',t.evaluate('JSON.stringify(localStorage)')); b.close()
