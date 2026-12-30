import base64
import io
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse(name, raw):
    import materials
    return materials.run(dict(action='material', name=name,
                              data=base64.b64encode(raw).decode()))


class Imports(unittest.TestCase):
    def test_text(self):
        self.assertTrue((ROOT / 'materials.py').exists(), '缺少本地解析模块')
        for encoding in ('utf-8-sig', 'gb18030', 'utf-16'):
            self.assertEqual(parse('测试简历.TXT', '测试\r\n项目'.encode(encoding))['text'], '测试\n项目')

    def test_invalid(self):
        import materials
        for name, raw in [('空.txt', b' '), ('a.txt', b'\0abc'), ('a.jpg', b'abc'),
                          ('大.txt', b'x' * (5*1024**2+1))]:
            self.assertIn('error', parse(name, raw))
        self.assertIn('error', materials.run(dict(action='material', name='a.txt', data='!!')))

    def test_docx(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph('合成').add_run('简历')
        doc.add_table(rows=1, cols=1).cell(0, 0).text = '表格内容'
        out = io.BytesIO()
        doc.save(out)
        self.assertEqual(parse('测试.docx', out.getvalue()), {'text': '合成简历\n表格内容'})
        self.assertIn('error', parse('损坏.docx', b'not zip'))

    def test_pdf(self):
        import pymupdf as fitz
        with fitz.open() as doc:
            doc.new_page()
            self.assertIn('error', parse('扫描件.pdf', doc.tobytes()))
            doc[0].insert_text((50, 50), 'Synthetic CV')
            doc.new_page().insert_text((50, 50), 'Experience')
            result = parse('测试.pdf', doc.tobytes())
            self.assertEqual(result.get('text', '').split(), ['Synthetic', 'CV', 'Experience'])
        self.assertIn('error', parse('损坏.pdf', b'bad'))


class Workspace(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright
        import materials
        fragment = ROOT / 'materials.html'
        self.assertTrue(fragment.exists(), '缺少材料面板')
        html = (ROOT / 'index.html').read_text() + fragment.read_text()
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel='chrome')
        self.addCleanup(browser.close)
        p = self.p = browser.new_page()
        p.set_default_timeout(2500)
        origin = 'http://127.0.0.1:18463/'
        self.blocked = []

        def intercept(route):
            req = route.request
            if req.url == origin:
                return route.fulfill(content_type='text/html; charset=utf-8', body=html)
            if req.url == origin+'api' and req.post_data_json.get('action') == 'material':
                return route.fulfill(json=materials.run(req.post_data_json))
            self.blocked.append(req.url)
            route.abort()

        p.route('**/*', intercept)
        p.goto(origin)
        p.evaluate("db.cv='合成旧简历';save()")
        self.open_panel()

    def open_panel(self):
        self.p.evaluate('page=3;window.renderMaterials()')

    def click(self, label):
        self.p.locator('main').get_by_text(label, exact=True).first.click()

    def test_current(self):
        p = self.p
        self.assertEqual(p.input_value('#cv'), '合成旧简历')
        p.fill('#cv', '自动化测试')
        self.assertEqual(p.evaluate('JSON.parse(localStorage.applyDesk).cv'), '自动化测试')
        self.click('新建简历')
        p.fill('#cv', '<b>第二份</b>')
        p.get_by_label('简历名称').fill('合成版本')
        self.click('预览')
        self.assertEqual(p.locator('main pre').text_content(), '<b>第二份</b>')
        p.reload()
        self.open_panel()
        self.assertEqual(p.input_value('#cv'), '<b>第二份</b>')
        p.select_option('main select[aria-label="当前简历"]', index=0)
        self.assertEqual(p.evaluate('db.cv'), '自动化测试')
        p.once('dialog', lambda d: d.accept())
        self.click('删除')
        self.assertEqual(p.evaluate('db.cv'), '<b>第二份</b>')
        self.assertEqual(self.blocked, [])

    def test_local_import(self):
        p = self.p
        self.assertTrue(p.locator('main input[type=file]').count())
        p.set_input_files('main input[type=file]', dict(name='中文测试.txt', mimeType='text/plain', buffer='导入正文'.encode()))
        p.wait_for_function("db.cv==='导入正文'")
        self.assertEqual(p.get_by_label('简历名称').input_value(), '中文测试')
        p.select_option('main select[aria-label="当前简历"]', index=0)
        self.assertEqual(p.input_value('#cv'), '合成旧简历')
        self.assertFalse(self.blocked)

    def test_ai_local_only(self):
        p = self.p
        self.assertTrue(p.get_by_text('本机 AI 定制', exact=True).count())
        p.evaluate("window.aiCalls=[]; ai=async prompt=>{aiCalls.push(prompt);return '合成输出'};void 0")
        self.click('本机 AI 定制')
        self.assertEqual(p.evaluate('aiCalls.length'), 0)
        p.evaluate("db.base='http://127.0.0.1:9000/v1'")
        p.get_by_label('目标岗位').fill('测试岗位')
        self.click('本机 AI 定制')
        self.assertIn('测试岗位', p.evaluate('aiCalls[0]'))
        self.assertEqual(p.input_value('#cv'), '合成输出')
        self.assertFalse(self.blocked)


    def test_external_consent(self):
        p=self.p
        p.evaluate("db.base='https://example.org/v1';window.aiCalls=[];ai=async q=>{aiCalls.push(q);return '定制文本'};void 0")
        p.get_by_label('目标岗位').fill('开发')
        self.assertEqual(p.locator('#mat-remote').count(),1)
        p.once('dialog',lambda d:d.dismiss())
        p.click('#mat-remote')
        self.assertEqual(p.evaluate('aiCalls.length'),0)
        p.once('dialog',lambda d:d.accept())
        p.click('#mat-remote')
        self.assertEqual(p.input_value('#cv'),'定制文本')

    def test_variant(self):
        p = self.p
        self.assertTrue(p.get_by_label('目标岗位').count())
        p.get_by_label('目标岗位').fill('软件测试')
        p.get_by_label('期望城市').fill('合成城市')
        self.click('另存定制版')
        p.fill('#cv', '定制测试正文')
        p.reload()
        self.open_panel()
        self.assertEqual(p.get_by_label('期望城市').input_value(), '合成城市')
        with p.expect_download() as download:
            self.click('导出 TXT')
        self.assertIn('软件测试', download.value.suggested_filename)
        self.assertEqual(download.value.path().read_text(encoding='utf-8-sig'), '定制测试正文')
        p.select_option('main select[aria-label="当前简历"]', index=0)
        self.assertEqual(p.input_value('#cv'), '合成旧简历')
        self.assertEqual(self.blocked, [])





