"""One isolated browser. The caller sends fill only after explicit user approval."""
import asyncio
import atexit
import os
import threading
import uuid
import ipaddress
import socket
from urllib.parse import urlsplit


def _public(url):
    try:
        if not isinstance(url, str) or '\\' in url or any(ord(c) <= 32 for c in url):
            return False
        u = urlsplit(url)
        host = u.hostname
        if (u.scheme != 'https' or not host or u.username is not None or
                not host.isascii() or '%' in host or u.port == 0 or
                host.rstrip('.').endswith(('.local', '.localhost', '.internal')) or
                ('.' not in host and ':' not in host)):
            return False
        answers = socket.getaddrinfo(host, u.port or 443, type=socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(a[4][0]) for a in answers]
        # Local TUN DNS can synthesize benchmark addresses; keep TLS and exact hosts.
        if (host in {'careers.tencent.com','stripe.com','careers.airbnb.com','www.zhipin.com','static.zhipin.com','img.bosszhipin.com','img2.bosszhipin.com'}
                and u.port in (None,443) and ips and all(ip in ipaddress.ip_network('198.18.0.0/15') for ip in ips)):
            return True
        return bool(ips) and all(ip.is_global and not ip.is_multicast and
                                 not ip.is_reserved and not ip.is_site_local
                                 if ip.version == 6 else ip.is_global and not ip.is_multicast
                                 for ip in ips)
    except (ValueError, OSError, OverflowError):
        return False


def _result(ok, message, **data):
    return dict(ok=ok, message=message, **data)


async def _route(route):
    if await asyncio.to_thread(_public, route.request.url):
        await route.continue_()
    else:
        await route.abort()


_SCAN = r"""() => {
  const auth = /密码|登录|登陆|注册|验证|动态码|口令|login|sign[ _-]?in|password|passwd|captcha|otp|one.time|verify|verification|username|authenticat/i;
  const sensitive = /证件|身份证|护照|银行卡|信用卡|银行|社保|生日|出生|性别|民族|婚育|健康|宗教|政治|薪资|薪酬|住址|账号|帐号|密钥|安全码|支付|短信|ssn|passport|national.?id|id.?card|identity|bank|card|cvv|cc-|secret|token|pin\b|security|code\b|birth|gender|salary|account/i;
  const ordinary = /姓名|名字|邮箱|邮件|电话|手机|城市|学校|院校|学历|专业|毕业|公司|单位|职位|岗位|经历|经验|介绍|评价|技能|作品|链接|求职|备注|优势|理由|name|e.?mail|phone|mobile|telephone|city|school|university|degree|major|company|employer|position|experience|skills?|portfolio|website|linkedin|summary|cover.?letter|introduction|comments?/i;
  const scan = () => {
    const rows = [];
    if (auth.test(location.pathname+' '+document.title)) return rows;
    for (const e of document.querySelectorAll('input,textarea')) {
      if (!['text','email','tel','url','textarea'].includes(e.type) || e.readOnly ||
          e.matches(':disabled') || e.closest('[hidden],[inert],[aria-hidden=true]') ||
          !e.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
      const group = e.form || e.closest('[role=form],dialog') || document.body;
      if (group.querySelector('input[type=password],input[autocomplete="one-time-code"]') ||
          auth.test([group.id,group.className,group.getAttribute('action')].join(' ')) ||
          /登录|登陆|注册|sign[ -]?in|log[ -]?in|reset password/i.test(group.innerText)) continue;
      const parts = [e.labels?.[0]?.innerText, e.getAttribute('aria-label'), e.placeholder, e.name, e.id];
      const label = parts.find(x=>x?.trim())?.trim();
      const meta = [...parts,e.autocomplete,e.type].join(' ');
      if (!label || !ordinary.test(label) || auth.test(meta) || sensitive.test(meta)) continue;
      rows.push({e,label,meta});
    }
    return rows;
  };
  const rows = scan(), url = location.href, title = document.title;
  const description = () => {
    const root = document.querySelector('[itemprop=description],.job-description,.job-detail,article,main') || document.body;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let text = '', n;
    while ((n=walker.nextNode()) && text.length<30000) {
      const p = n.parentElement;
      if (!p.closest('script,style,form,textarea,select,button,[contenteditable],nav,[hidden]') &&
          p.getClientRects().length && n.data.trim()) text += n.data.trim()+'\n';
    }
    return text.trim().slice(0,30000);
  };
  const jd = description();
  const fill = pairs => {
    for (const [i,value] of pairs) {
      if (location.href !== url || document.title !== title || description() !== jd ||
          document.visibilityState !== 'visible') return false;
      const now = scan();
      if (now.length !== rows.length || now.some((r,j) =>
          r.e !== rows[j].e || r.label !== rows[j].label || r.meta !== rows[j].meta)) return false;
      const e = rows[i].e;
      const proto = e instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype;
      Object.getOwnPropertyDescriptor(proto,'value').set.call(e,value);
      e.dispatchEvent(new Event('input',{bubbles:true}));
    }
    return true;
  };
  return {title,url,jd,labels:rows.map(r=>r.label),fill};
}"""


class _Session:
    driver = browser = context = snapshot = None

    async def close(self):
        self.snapshot = self.context = None
        try:
            if self.browser:
                await self.browser.close()
        finally:
            self.browser = None
            if self.driver:
                driver, self.driver = self.driver, None
                await driver.stop()
        return _result(True, '浏览器已关闭。')

    async def open(self, url):
        if not await asyncio.to_thread(_public, url):
            return _result(False, '仅支持 HTTPS 公网地址。')
        from playwright.async_api import async_playwright
        if not self.browser or not self.browser.is_connected():
            await self.close()
            self.driver = await async_playwright().start()
            chromium = self.driver.chromium
            channel = None if os.path.isfile(chromium.executable_path) else 'chrome'
            self.browser = await chromium.launch(headless=False, channel=channel)
            self.context = await self.browser.new_context(service_workers='block', accept_downloads=False)
            await self.context.route('**/*', _route)
        self.snapshot = None
        page = await self.context.new_page()
        await page.goto(url, wait_until='domcontentloaded', timeout=30000)
        if not await asyncio.to_thread(_public, page.url):
            await page.close()
            return _result(False, '不支持该跳转地址。')
        return _result(True, '请在独立浏览器手动登录，进入岗位或申请页。')

    async def dispatch(self, d):
        action = d.get('action')
        if action == 'close':
            return await self.close()
        if action == 'open':
            return await self.open(d.get('url'))
        if not self.context or not self.context.pages:
            return _result(False, '请先打开岗位页。')
        for page in reversed(self.context.pages):
            if await page.evaluate('document.visibilityState === "visible"'):
                break
        else:
            return _result(False, '请切换到目标标签页。')
        if not await asyncio.to_thread(_public, page.url):
            return _result(False, '请切换到 HTTPS 公网页面。')
        if action in ('submit_preview','submit_confirm'):
            import submit
            return await submit.run(page,d)
        if action in ('boss_list','boss_greet','boss_watch','boss_reply'):
            import boss_browser
            return await boss_browser.run(page, d)
        if action == 'inspect':
            if self.snapshot:
                await self.snapshot[1].dispose()
            self.snapshot = None
            handle = await page.evaluate_handle(_SCAN)
            data = await handle.evaluate('s=>({title:s.title,url:s.url,jd:s.jd,labels:s.labels})')
            ids = {uuid.uuid4().hex:i for i in range(len(data['labels']))}
            data['fields'] = [dict(id=k, label=v) for k,v in zip(ids, data.pop('labels'))]
            self.snapshot = page, handle, ids
            return _result(True, '请确认要填入的字段和内容。', **data)
        if action == 'fill' and self.snapshot:
            original, handle, ids = self.snapshot
            self.snapshot = None
            try:
                values = d.get('values')
                if (original is not page or not isinstance(values, dict) or not values or
                        any(k not in ids or not isinstance(v, str) for k,v in values.items())):
                    return _result(False, '字段无效，请重新预览。')
                pairs = [[ids[k],v] for k,v in values.items()]
                if await handle.evaluate('(s,pairs)=>s.fill(pairs)', pairs):
                    return _result(True, '已填入，请手动核对，未提交。', filled=len(pairs))
                return _result(False, '页面已变化，请核对并重新预览。')
            finally:
                await handle.dispose()
        return _result(False, '请先预览并确认。')


# Keep Playwright events (including manual navigation) running between HTTP requests.
_session = _Session()
_lock = threading.Lock()
_loop = None


_paused=set()

def reserve(job, folder=None):
    import hashlib
    from pathlib import Path
    folder=folder or Path.home()/'Library/Application Support/ApplyDesk/attempts'
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    try:
        (folder/hashlib.sha256(job.encode()).hexdigest()).touch(exist_ok=False)
        return True
    except FileExistsError:
        return False

def run(d):
    """Serialize callers; all browser objects stay on the background event loop."""
    global _loop
    batch=d.get('batch')
    if d.get('action') in ('boss_pause','boss_greet','boss_reply'):
        if not isinstance(batch,str) or not batch:
            return _result(False,'请刷新页面后重试。',unsent=True)
        if d['action']=='boss_pause':
            _paused.add(batch)
            return _result(True,'已请求暂停。')
        if batch in _paused:
            return _result(False,'已暂停。',unsent=True)
        d=dict(d,_cancelled=lambda:batch in _paused,_reserve=lambda:reserve(d['url'].split('?')[0].split('#')[0]))
    with _lock:
        try:
            if _loop is None:
                if d.get('action') == 'close':
                    return _result(True, '浏览器已关闭。')
                _loop = asyncio.new_event_loop()
                threading.Thread(target=_loop.run_forever, daemon=True).start()
            return asyncio.run_coroutine_threadsafe(_session.dispatch(d), _loop).result()
        except ImportError:
            return _result(False, '请安装 playwright 和 Chromium。')
        except Exception:
            return _result(False, '操作失败，请检查浏览器安装、网络或页面变化，重新预览。')


atexit.register(run, {'action':'close'})
