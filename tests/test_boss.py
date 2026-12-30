"""Isolated browser tests: no real network, profile, model or job application."""
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright


class Boss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(channel="chrome")
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        path = Path(__file__).resolve().parents[1].joinpath('boss.html')
        self.assertTrue(path.exists(), 'missing BOSS fragment')
        p = self.p = self.browser.new_page(offline=True)
        self.addCleanup(p.close)
        p.set_default_timeout(1600)
        p.on('dialog', lambda d: d.accept())
        p.set_content("""<main>parent</main><script>
        let page=0,db={},calls=[],answers=[],prompts=[],saved,notes=[],leaks=0;
        const main=document.querySelector('main'),save=()=>saved=JSON.stringify(db),
          note=x=>notes.push(x),esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
        main.onclick=()=>leaks++;
        const jobs=['Java','Java 实习','Java 平台','Java 后端','产品'].map((title,i)=>({title,
          company:'公司'+i,url:'https://www.zhipin.com/job_detail/'+i+'.html',salary:'10K',city:'北京'}));
        jobs.push({...jobs[0],url:jobs[0].url+'?track=123'},{...jobs[0],url:'https://example.org'});
        async function ai(q){prompts.push(q);return '您好 '+prompts.length}
        async function api(o){calls.push(o);if(o.action==='boss_greet')return answers.shift();return {jobs}}
        </script>""" + path.read_text())
        self.ev = p.evaluate
        self.ev('renderBoss()')
        self.assertEqual(p.inner_text('main'), 'parent')
        self.ev('page=2;renderBoss()')
        self.click = lambda name: p.get_by_role('button', name=name, exact=True).click()
        self.field = lambda name: p.get_by_label(name, exact=True)

    def collect(self):
        self.click('职位')
        self.field('关键词').fill('java')
        self.field('排除词').fill('实习')
        self.click('读取职位')

    def test_desk_transfer(self):
        self.ev('db.jobs=[]')
        self.collect()
        self.assertTrue(self.p.locator('[data-bd=transfer]').count())
        self.click('加入投递清单');self.click('加入投递清单')
        self.assertEqual(self.ev('db.jobs.length'),3)
        self.assertTrue(self.ev("db.jobs.every(j=>j.deskListed&&j.stage==='待投递')"))
        self.assertEqual(self.ev('calls.length'),1)

    def test_reply(self):
        self.collect();self.click('沟通');self.field('沟通内容').fill('周五面试吗');self.click('记录 HR 消息')
        self.assertTrue(self.p.locator('[data-bd=reply]').count())
        self.click('AI 回复草稿');self.assertIn('周五',self.ev('prompts[0]'));self.assertEqual(self.field('待核对文案').input_value(),'您好 1');self.assertEqual(self.ev('calls.length'),1)
        self.field('沟通内容').fill('不合适');self.click('记录拒绝');self.assertTrue(self.p.locator('[data-bd=reply]').is_disabled());self.assertFalse(self.field('待核对文案').count())

    def test_chrome(self):
        self.click('职位');self.assertTrue(self.p.locator('#chromeJobs').count())
        self.p.locator('#chromeJobs').set_input_files(dict(name='职位.json',mimeType='application/json',buffer=self.ev('JSON.stringify(jobs)').encode()))
        self.p.wait_for_function('db.boss.jobs.length===5');self.assertEqual(self.ev('calls.length'),0)
        self.assertTrue(self.ev('db.boss.jobs.every(j=>!j.url.includes("?"))'))

    def test_watch(self):
        self.collect();self.click('沟通');self.ev("window.offline={base:'local'};db.base='local';api=async d=>({ok:true,text:'何时到岗'})")
        self.assertTrue(self.p.locator('[data-bd=watch]').count());self.click('监听并起草');self.p.wait_for_selector('[data-answer]');self.assertEqual(self.ev('prompts.length'),1);self.click('停止监听');self.assertIn('何时到岗',self.p.inner_text('main'))

    def test_authorize(self):
        self.collect();self.click('沟通');self.assertTrue(self.p.locator('#peerName').count());self.assertTrue(self.p.locator('[data-bd=authorize]').is_disabled());self.field('仅草稿模式').uncheck();self.p.fill('#peerName','张经理');self.click('授权一次回复');self.assertEqual(self.ev('calls.at(-1).phase'),'arm');self.assertEqual(self.ev('calls.at(-1).limit'),1)
    def test_import(self):
        self.collect()
        self.click('读取职位')
        self.click('登录 / 搜索 ↗')
        self.assertEqual(self.ev('calls'), [{'action':'boss_list'}]*2 + [
            {'action':'open','url':'https://www.zhipin.com/web/geek/job?query=java'}])
        self.assertEqual(self.ev('JSON.parse(saved).boss.jobs.length'), 3)
        self.assertEqual(self.ev('leaks'), 0)
        self.assertTrue(self.field('仅草稿模式').is_checked())

    def prepare(self):
        self.collect()
        self.click('AI 批量生成')
        self.assertEqual(self.ev('prompts.length'), 3)
        self.assertIn('公司2', self.ev('prompts[1]'))
        self.assertEqual(self.ev('calls.length'), 1)
        self.review = self.field('已审核')
        self.execute = self.p.get_by_role('button', name='批量执行', exact=True)

    def test_review_and_stop(self):
        self.prepare()
        self.review.first.check()
        self.assertTrue(self.execute.is_disabled())
        self.field('招呼正文').first.fill('修改后')
        self.assertFalse(self.review.first.is_checked())
        self.field('仅草稿模式').uncheck()
        self.assertTrue(self.execute.is_disabled())
        for check in self.review.all():
            check.check()
        self.ev('answers=[{ok:true},{ok:1,message:"未知"},{ok:true}]')
        self.execute.click()
        self.assertEqual(self.ev('calls.length'), 3)
        self.assertEqual(self.ev('calls[1].text'), '修改后')
        self.ev('db=JSON.parse(saved);renderBoss()')
        self.assertTrue(self.field('仅草稿模式').is_checked())
        self.assertEqual(self.review.count(), 1)
        self.click('打招呼记录')
        self.assertIn('待核实', self.p.inner_text('main'))
        self.assertEqual(self.ev('db.boss.jobs.filter(j=>j.attempt?.ok===true).length'), 1)

    def test_pause(self):
        self.prepare()
        self.ev('answers=[new Promise(r=>window.finish=r),{ok:true}]')
        self.field('仅草稿模式').uncheck()
        for box in self.review.all():
            box.check()
        self.execute.click()
        self.assertFalse(self.ev('JSON.parse(saved).boss.jobs[0].attempt.ok'))
        self.click('暂停')
        self.ev('finish({ok:true})')
        self.assertEqual(self.ev('calls.map(x=>x.action)'), ['boss_list','boss_greet','boss_pause'])
        self.assertTrue(self.ev('!!calls[1].batch && calls[1].batch===calls[2].batch'))
        self.assertTrue(self.field('仅草稿模式').is_checked())

    def test_limit_and_takeover(self):
        self.prepare()
        self.field('每日上限').fill('1')
        self.field('面试时段').fill('周五下午')
        self.field('人工接管').check()
        self.assertTrue(self.field('仅草稿模式').is_disabled())
        self.field('人工接管').uncheck()
        self.field('仅草稿模式').uncheck()
        for box in self.review.all():
            box.check()
        self.ev('answers=[{ok:true},{ok:true}]')
        self.execute.click()
        self.assertEqual(self.ev('calls.length'), 2)
        self.assertTrue(self.execute.is_disabled())
        self.ev('renderBoss()')
        self.assertEqual(self.field('面试时段').input_value(), '周五下午')

    def test_conversation(self):
        self.prepare()
        self.field('仅草稿模式').uncheck()
        self.review.first.check()
        self.ev('answers=[{ok:true}]')
        self.execute.click()
        self.click('沟通')
        self.field('搜索').fill('公司0')
        self.field('沟通内容').fill('周五有空吗？')
        self.click('记录 HR 消息')
        self.field('沟通内容').fill('已确认时间')
        self.click('记录跟进')
        self.assertIn('100%', self.p.inner_text('main'))
        self.assertIn('已确认时间', self.p.inner_text('main'))
        self.field('搜索').fill('公司2')
        self.field('沟通内容').fill('不合适')
        self.click('记录拒绝')
        self.click('职位')
        self.assertEqual(self.review.count(), 1)
        self.assertIn('拒绝停止', self.p.inner_text('main'))
        self.assertEqual(self.ev('calls.length'), 2)
