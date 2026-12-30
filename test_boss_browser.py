import os
import unittest
from playwright.async_api import async_playwright

BASE = 'https://www.zhipin.com'
URL = BASE + '/job_detail/abc123.html'
JOB = dict(url=URL, title='开发', company='甲公司', salary='20K', city='上海')


class Boss(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        pw = await async_playwright().start()
        self.addAsyncCleanup(pw.stop)
        channel = None if os.path.isfile(pw.chromium.executable_path) else 'chrome'
        browser = await pw.chromium.launch(channel=channel, headless=True)
        self.addAsyncCleanup(browser.close)
        self.ctx = await browser.new_context(offline=True, service_workers='block')
        self.addAsyncCleanup(self.ctx.close)
        self.html = {}
        self.requests = []

        async def serve(route):
            url = route.request.url
            self.requests.append(url)
            if url in self.html:
                await route.fulfill(content_type='text/html; charset=utf-8', body=self.html[url])
            else:
                await route.abort()

        await self.ctx.route('**/*', serve)
        self.page = await self.ctx.new_page()
        self.html[BASE + '/web/geek/job'] = '<body>列表</body>'
        await self.page.goto(BASE + '/web/geek/job')

    async def run_action(self, **data):
        from boss_browser import run
        return await run(self.page, data)

    async def arm(self, **changes):
        chat = BASE + '/web/geek/chat'
        self.html[chat] = f"""<section class="chat-window">
        <a class="job-name" href="{URL}">开发</a><span class="company-name">甲公司</span>
        <span class="boss-name">张经理</span><div class="message-list" id="log">
        <div class="message-left"><span class="text">你好</span></div></div>
        <textarea id="draft"></textarea><button onclick="sent.push(draft.value);
        add(draft.value,'message-right',receipt);draft.value=''">发送</button></section>
        <script>let sent=[],receipt='已发送';function add(text,side='message-left',status=''){{
        const row=document.createElement('div');row.className=side;
        row.innerHTML='<span class=text>'+text+'</span>'+(status?'<span>'+status+'</span>':'');log.append(row)}}
        </script>"""
        await self.page.goto(chat)
        from uuid import uuid4
        self.data = dict(action='boss_reply', batch=uuid4().hex, peer='张经理', title='开发',
                         company='甲公司', url=URL, rules=['interest','time'], limit=1,
                         approved=True, _cancelled=lambda:False)
        self.data.update(changes)
        return await self.run_action(**self.data, phase='arm')

    async def poll(self, script=''):
        if script:
            await self.page.evaluate(script)
        return await self.run_action(**self.data, phase='poll')

    async def test_reply_guard(self):
        self.assertTrue((await self.arm())['ok'])
        self.assertFalse((await self.poll("document.querySelector('.boss-name').innerText='李经理';add('对岗位感兴趣吗？')"))['ok'])
        self.assertEqual(await self.page.evaluate('sent'),[])
    async def test_fixed_reply(self):
        self.assertTrue((await self.arm()).get('ok'))
        self.assertTrue((await self.poll())['waiting'])
        result = await self.poll("add('对岗位感兴趣吗？')")
        self.assertTrue(result['ok'] and result['sent'] and result['done'])
        self.assertFalse((await self.poll("add('什么时候方便面试？')"))['ok'])
        self.assertEqual(await self.page.evaluate('sent'), ['您好，我想进一步了解岗位职责和要求。'])

    async def test_watch(self):
        chat=BASE+'/web/geek/chat';self.html[chat]='<section class="chat-window"><span class="job-name">开发</span><span class="company-name">甲公司</span><div class="message-list"><div class="message-item friend"><span class="text">明天方便吗</span></div></div></section>'
        await self.page.goto(chat)
        d=dict(action='boss_watch',title='开发',company='甲公司');self.assertEqual((await self.run_action(**d)).get('text'),'明天方便吗')
        d['company']='另一公司';self.assertFalse((await self.run_action(**d)).get('ok'))
        d['company']='甲公司';await self.page.locator('.message-list').evaluate("e=>e.innerHTML+='<div class=message-right>已回复</div>'");self.assertTrue((await self.run_action(**d)).get('manual'))

    async def test_visible_list(self):
        card = '''<li class="job-card-wrapper"><a href="/job_detail/abc123.html?from=list">
        <span class="job-name">开发</span><span class="salary">20K</span></a>
        <span class="company-name">甲公司</span><span class="job-area">上海</span></li>'''
        await self.page.set_content(card * 2 + '<ul hidden>' + card.replace('abc','xyz') + '</ul>'
                                    + card.replace('/job_detail/', 'https://other.invalid/job_detail/'))
        result = await self.run_action(action='boss_list')
        self.assertEqual(result['jobs'], [JOB])
        self.assertTrue(result['message'])
        self.assertEqual(len(self.requests), 1)

    detail = """<main><h1>开发</h1><div class="company-name">甲公司</div>
        <button onclick="console.log('contact');chat.hidden=false">立即沟通</button></main>
        <section id="chat" class="chat-dialog" hidden>
        <span class="job-name">开发</span><span class="company-name">甲公司</span>
        <div class="message-list" style="min-height:20px"></div><textarea id="draft"></textarea>
        <button onclick="console.log(draft.value);out.innerText=draft.value;receipt.hidden=false">发送</button>
        <div class="message-item me" id="receipt" hidden><span class="text" id="out"></span>
        <span>已发送</span></div></section>"""

    async def greet(self, html, **changes):
        self.html[URL] = html
        self.events = []
        events = self.events
        self.ctx.on('console', lambda msg: events.append(msg.text))
        data = dict(action='boss_greet', url=URL, title='开发', company='甲公司', text='您好，想了解岗位。')
        data.update(changes)
        result = await self.run_action(**data)
        self.assertTrue(result['message'])
        self.assertEqual(self.ctx.pages, [self.page])
        self.assertEqual(await self.page.inner_text('body'), '列表')
        return result['ok']

    async def test_pause_boundary(self):
        checks=iter([False,True])
        self.assertFalse(await self.greet(self.detail, _cancelled=lambda:next(checks)))
        self.assertEqual(self.events,['contact'])

    async def test_confirmed_single_send(self):
        self.assertTrue(await self.greet(self.detail))
        self.assertEqual(self.events, ['contact', '您好，想了解岗位。'])

    async def test_stop_before_contact(self):
        for warning in ('请先登录', '安全验证', '今日沟通次数已达上限', '继续沟通'):
            with self.subTest(warning=warning):
                self.assertFalse(await self.greet(self.detail + '<p>' + warning + '</p>'))
                self.assertEqual(self.events, [])

    async def test_stop_before_send(self):
        for content in ('<div class="message-item">你好</div>', '操作频繁', '验证码'):
            with self.subTest(content=content):
                self.assertFalse(await self.greet(self.detail.replace('<textarea', content + '<textarea')))
                self.assertEqual(self.events, ['contact'])

    async def test_list_stops_on_verification(self):
        await self.page.set_content('安全验证')
        result = await self.run_action(action='boss_list')
        self.assertEqual(result['jobs'], [])
        self.assertIn('验证', result['message'])

    async def test_changed_or_existing_draft_not_sent(self):
        for html in (self.detail.replace('<textarea', '<textarea oninput="this.value=123"'),
                     self.detail.replace('</textarea>', '草稿</textarea>')):
            with self.subTest(page=html[:10]):
                self.assertFalse(await self.greet(html))
                self.assertEqual(self.events, ['contact'])

    async def test_unverified_receipt(self):
        self.assertFalse(await self.greet(self.detail.replace('已发送', '发送中')))
        self.assertEqual(self.events, ['contact', '您好，想了解岗位。'])

    async def test_wrong_target(self):
        self.assertFalse(await self.greet(self.detail, company='乙公司'))
        self.assertEqual(self.events, [])
        self.assertFalse(await self.greet(self.detail.replace('甲公司', '乙公司').replace('乙公司', '甲公司', 1)))
        self.assertEqual(self.events, ['contact'])
        before = list(self.requests)
        self.assertFalse(await self.greet(self.detail, url='https://other.invalid/job_detail/a.html'))
        self.assertEqual(self.requests, before)

    async def test_missing_history_panel(self):
        self.assertFalse(await self.greet(self.detail.replace('message-list', 'unknown')))
        self.assertEqual(self.events, ['contact'])

    async def test_recruiter_is_not_company(self):
        await self.page.set_content('<li><a href="/job_detail/a.html">开发</a><span class="boss-name">张经理</span></li>')
        self.assertEqual((await self.run_action(action='boss_list'))['jobs'], [])

    async def test_message_body_is_not_receipt(self):
        self.assertFalse(await self.greet(self.detail.replace('<span>已发送</span>', ''), text='已读'))
