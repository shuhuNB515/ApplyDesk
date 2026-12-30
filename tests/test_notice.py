import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright


class Notice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(channel='chrome')
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        module = Path(__file__).resolve().parents[1].joinpath('notice.html')
        self.assertTrue(module.exists(), '缺少通知助手')
        p = self.p = self.browser.new_page(offline=True)
        self.addCleanup(p.close)
        p.set_default_timeout(2000)
        p.set_content("""<script>let saves=0,db={jobs:[{title:'青云 / 产品'},
          {title:'星河 / 开发',stage:'已投递'}]};function save(){saves++}</script>"""
                      + module.read_text(encoding='utf8'))
        p.evaluate('window.showNotice()')
        self.d = p.locator('dialog[open]')
        self.time = self.d.locator('input[type=datetime-local]')

    def parse(self, text):
        self.d.locator('textarea').fill(text)
        self.d.get_by_text('离线解析', exact=True).click()

    def test_review(self):
        self.parse('【星河】开发面试 2028年3月5日下午2点半')
        self.assertEqual(self.time.input_value(), '2028-03-05T14:30')
        self.assertEqual(self.d.locator('select option:checked').inner_text(), '星河 / 开发')
        self.assertEqual(self.p.evaluate('[saves,db.jobs[1].due]'), [0, None])
        self.time.fill('2028-03-05T15:30')
        self.d.get_by_text('确认更新', exact=True).click()
        self.assertEqual(self.p.evaluate('[saves,db.jobs[1]]'), [1, {
            'title':'星河 / 开发', 'stage':'已投递', 'due':'2028-03-05T15:30'}])

    def test_filter(self):
        self.parse('\n'.join(['普通促销','面试 验 证 码','面试登录','笔试动态口令','录用银行卡',
                              '面试 OTP','面试 123456','面试 https://example.org','面试 身份证',
                              '面试已取消','面试培训广告','special offer sale','星河笔试 明天9:00']))
        self.assertEqual(self.time.count(), 1)
        self.assertEqual(self.d.locator('textarea').input_value(), '')
        self.assertNotIn('123456', self.d.inner_text())

    def test_import(self):
        upload = self.d.locator('input[type=file]')
        self.assertEqual(upload.count(), 1)
        for name, text in [('通知.CSV','时间,内容\r\n2026-01-01,"星河,笔试 2028/3/7 10:30"\r\n"面试\n验证码"'),
                           ('通知.txt','星河笔试 2028-03-07 10:30')]:
            upload.set_input_files(dict(name=name, mimeType='text/plain', buffer=text.encode()))
            self.time.first.wait_for()
            self.assertEqual(self.time.count(), 1)
            self.assertEqual(self.time.input_value(), '2028-03-07T10:30')
            self.d.get_by_text('清空', exact=True).click()
            self.assertEqual(self.time.count(), 0)
        self.assertEqual(self.p.evaluate('saves'), 0)

    def test_duplicate(self):
        line = '青云录用 2028-06-02 10:00'
        self.parse(line+'\n'+line)
        self.assertEqual(self.time.count(), 1)
        self.d.get_by_text('确认更新').click()
        self.parse(line)
        self.assertEqual(self.time.count(), 0)
        self.assertEqual(self.p.evaluate('saves'), 1)

    def test_calendar(self):
        self.parse('星河面试 2029-04-01 09:30 仅供测试')
        export = self.d.get_by_text('导出日历 ICS', exact=True)
        self.assertEqual(export.count(), 1)
        self.assertTrue(export.is_disabled())
        self.d.get_by_text('确认更新').click()
        with self.p.expect_download() as download:
            export.click()
        data = download.value.path().read_bytes().decode()
        self.assertIn('DTSTART:20290401T093000\r\n', data)
        self.assertIn('星河 / 开发', data)
        self.assertNotIn('仅供测试', data)
        self.assertEqual(data.count('BEGIN:VEVENT'), 1)
        self.d.get_by_text('清空', exact=True).click()
        self.assertTrue(export.is_disabled())
        self.assertEqual(self.p.evaluate('db.jobs[1].due'), '2029-04-01T09:30')
