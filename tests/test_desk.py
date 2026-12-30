import csv
import io
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Desk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(channel='chrome')
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        page = self.p = self.browser.new_page(offline=True)
        self.addCleanup(page.context.close)
        page.set_default_timeout(1500)
        desk = ROOT / 'desk.html'
        self.assertTrue(desk.exists(), '缺少 desk.html')
        css = (ROOT / 'index.html').read_text().split('</style>')[0]
        page.set_content(css + """</style><main>不变</main><script>
        let db={cv:'SQL 数据分析 Python',jobs:[
          {title:'模拟设计',stage:'面试中',url:'https://a.invalid/',jd:'设计'},
          {title:'模拟分析',stage:'待投递',url:'https://b.invalid/',jd:'Python SQL 数据分析'},
          {title:'模拟开发',stage:'待投递',url:'https://c.invalid/',jd:'SQL'}]},
          idx=0, saves=0, renders=0, dest=-1;
        const save=()=>saves++,render=()=>renders++,go=n=>dest=n,note=()=>{},
          esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
        </script>""" + desk.read_text())
        page.evaluate('showDesk()')
        self.box = page.locator('dialog[open]')

    def test_board(self):
        p = self.p
        self.assertEqual(self.box.locator('[data-job]').count(), 3)
        self.box.get_by_text('求职看板', exact=True).click()
        self.assertEqual(self.box.locator('.lane').count(), 5)
        self.assertIn('模拟设计', self.box.locator('.lane').nth(2).inner_text())
        self.assertEqual(p.inner_text('main'), '不变')
        self.box.locator('[data-job="2"] button').click()
        self.assertEqual(p.evaluate('[idx,dest]'), [2, 1])
        self.assertFalse(self.box.count())

    def test_bulk(self):
        p = self.p
        self.assertTrue(self.box.get_by_label('阶段筛选').count())
        self.box.get_by_label('阶段筛选').select_option('待投递')
        self.box.get_by_role('searchbox').fill('sql')
        self.box.get_by_label('全选').check()
        self.box.get_by_label('目标阶段').select_option('已投递')
        self.box.get_by_text('批量更新').click()
        self.assertEqual(p.evaluate('[saves, renders, ...db.jobs.map(j=>j.stage)]'),
                         [1, 1, '面试中', '已投递', '已投递'])
        self.assertEqual(self.box.locator('[data-job]').count(), 0)

    def test_match(self):
        sort = self.box.get_by_label('排序')
        self.assertTrue(sort.count())
        sort.select_option(label='本地匹配优先')
        self.assertEqual(self.box.locator('.info b').all_text_contents(),
                         ['模拟分析', '模拟开发', '模拟设计'])
        self.assertIn('python', self.box.inner_text().lower())
        self.assertEqual(self.p.evaluate('db.jobs[0].title'), '模拟设计')

    def test_csv(self):
        export = self.box.get_by_text('导出 CSV')
        self.assertTrue(export.count())
        self.p.evaluate(r"""db.jobs[1].memo='=1,"测试"\n第二行'""")
        self.box.get_by_label('选择 模拟分析').check()
        with self.p.expect_download() as result:
            export.click()
        data = result.value.path().read_text(encoding='utf-8-sig')
        rows = list(csv.DictReader(io.StringIO(data)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['跟进记录'], "'=1,\"测试\"\n第二行")

    def test_approval(self):
        p = self.p
        p.evaluate("""window.ai=async prompt=>{window.sent=prompt;return JSON.stringify([
          {id:1,reason:'<b>技能契合</b>'},{id:1,reason:'重复'},
          {id:99,reason:'未知岗位'},{id:2,reason:'可考虑'}])}""")
        button = self.box.get_by_text('批量 AI 推荐')
        self.assertTrue(button.count())
        self.box.get_by_label('阶段筛选').select_option('待投递')
        button.click()
        self.assertNotIn('模拟设计', p.evaluate('sent'))
        self.assertEqual(p.evaluate('saves'), 0)
        self.assertEqual(self.box.locator('.review label').count(), 2)
        self.assertIn('<b>技能契合</b>', self.box.inner_text())
        self.box.locator('.review input').first.check()
        self.box.get_by_text('审批加入清单').click()
        self.assertEqual(p.evaluate('[saves,db.jobs.length,db.jobs[1].stage,db.jobs[1].jd]'),
                         [1, 3, '待投递', 'Python SQL 数据分析'])
        self.box.get_by_label('清单筛选').select_option(label='已加入清单')
        self.assertEqual(self.box.locator('.info b').all_text_contents(), ['模拟分析'])
