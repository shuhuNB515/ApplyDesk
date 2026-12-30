import asyncio
import json
import unittest
from unittest.mock import patch

from concurrent.futures import ThreadPoolExecutor
import forms

URL = 'https://jobs.test/apply'
HTML = """<meta charset=utf-8><title>Engineer</title><main>开发岗位要求</main>
<form onsubmit="window.sent=true;return false">
<label>姓名<input name=name></label><textarea placeholder="自我介绍"></textarea>
<input type=hidden><input placeholder=身份证号><label>验证码<input placeholder=验证码></label>
<input placeholder=邮箱 readonly><input placeholder=手机号码 style="display:none">
<button>提交</button></form>
<form><input placeholder=邮箱><input type=password></form>"""


async def local(route):
    if route.request.url == URL:
        await route.fulfill(content_type='text/html; charset=utf-8', body=HTML)
    else:
        await route.abort()


class FormsTest(unittest.TestCase):
    def call(self, action, **kwargs):
        self.assertTrue(callable(getattr(forms, 'run', None)))
        result = forms.run(dict(action=action, **kwargs))
        json.dumps(result)
        self.assertTrue(result['message'])
        return result

    def test_public_only(self):
        with patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('10.1.1.1', 443))]):
            for url in ['http://example.test', 'https://127.0.0.1', 'https://[::1]',
                        'file:///tmp/', 'https://user@example.test', 'https://private.test']:
                self.assertFalse(self.call('open', url=url)['ok'])
    def preview(self):
        for p in (patch.object(forms, '_route', local, create=True),
                  patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('8.8.8.8', 443))])):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.call, 'close')
        opened = self.call('open', url=URL)
        self.assertTrue(opened['ok'], opened)
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(self.call, 'inspect').result()
        self.assertTrue(result['ok'], result)
        return result

    def test_preview(self):
        r = self.preview()
        self.assertEqual((r['title'], r['url']), ('Engineer', URL))
        self.assertIn('开发岗位要求', r['jd'])
        self.assertEqual([x['label'] for x in r['fields']], ['姓名', '自我介绍'])
        self.assertTrue(all(isinstance(x['id'], str) for x in r['fields']))
        self.assertTrue(self.call('close')['ok'])
        self.assertFalse(self.call('inspect')['ok'])

    def evaluate(self, js):
        async def check():
            return await forms._session.context.pages[-1].evaluate(js)
        return asyncio.run_coroutine_threadsafe(check(), forms._loop).result(5)

    def test_confirm_once(self):
        fields = self.preview()['fields']
        values = {fields[0]['id']: '小林', fields[1]['id']: '开发'}
        self.assertEqual(self.evaluate('document.querySelector("input").value'), '')
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.call('fill', values=values), range(2)))
        self.assertEqual(sum(r['ok'] for r in results), 1, results)
        self.assertEqual(self.evaluate('[document.querySelector("input").value,document.querySelector("textarea").value,!!window.sent]'), ['小林','开发',False])

    def test_stale_page(self):
        r = self.preview()
        for script in ['history.pushState({},"","/other")',
                       'document.querySelector("main").textContent="new job"',
                       'const e=document.querySelector("input");e.replaceWith(e.cloneNode())',
                       'document.querySelector("input").autocomplete="one-time-code"']:
            self.evaluate(script)
            self.assertFalse(self.call('fill', values={r['fields'][0]['id']: '拒绝'})['ok'])
            self.assertEqual(self.evaluate('document.querySelector("input").value'), '')
            r = self.call('inspect')
