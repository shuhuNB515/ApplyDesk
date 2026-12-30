import asyncio
import unittest
from unittest.mock import patch
from playwright.async_api import async_playwright

try:
    import submit
except ModuleNotFoundError as exc:
    if exc.name != 'submit':
        raise
    submit = None

HTML = '''<meta charset=utf-8><h1>前端工程师</h1><p>公司：星云科技</p>
<form onsubmit="event.preventDefault(); clicks++; finish()">
<label>姓名<input id=person value=小白 required></label>
<label>城市<select><option>上海</option></select></label>
<label><input id=agree type=checkbox checked>同意隐私协议</label>
<button>提交申请</button></form>
<script>window.clicks=0; function finish(){document.querySelector('form').outerHTML='<h2>申请提交成功</h2>'}</script>'''


class Submit(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.assertTrue(callable(getattr(submit, 'run', None)), '缺少 submit.run')
        pw = await async_playwright().start()
        self.addAsyncCleanup(pw.stop)
        browser = await pw.chromium.launch(channel='chrome', headless=True)
        self.addAsyncCleanup(browser.close)
        self.page = await browser.new_page(offline=True)
        await self.page.context.route('**/*', lambda route: route.fulfill(content_type='text/html', body=HTML))
        self.job = dict(title='前端工程师', url='https://jobs.invalid/' + self._testMethodName)
        await self.page.goto(self.job['url'])

    async def preview(self, **changes):
        return await submit.run(self.page, dict(self.job, action='submit_preview', **changes))

    async def approval(self):
        result = await self.preview()
        self.assertTrue(result['ok'], result)
        self.assertTrue(result['token'])
        return dict(self.job, action='submit_confirm', token=result['token'])

    async def test_changed(self):
        d=await self.approval();await self.page.fill('#person','他人');self.assertFalse((await submit.run(self.page,d))['ok']);self.assertEqual(await self.page.evaluate('clicks'),0)
    async def test_once(self):
        d=await self.approval();self.assertTrue((await submit.run(self.page,d))['ok']);self.assertFalse((await submit.run(self.page,d))['ok']);self.assertEqual(await self.page.evaluate('clicks'),1)
    async def test_preview_only(self):
        result = await self.preview()
        self.assertTrue(result['ok'], result)
        self.assertTrue(result['token'])
        for key, value in self.job.items():
            self.assertEqual(result[key], value)
        for value in ('星云科技', '前端工程师', '提交申请', '同意隐私协议', '已勾选'):
            self.assertIn(value, str(result['fields']))
        for label, value in [('姓名', '小白'), ('城市', '上海')]:
            self.assertIn(dict(label=label, value=value), result['fields'])
        self.assertEqual(await self.page.evaluate('clicks'), 0)
