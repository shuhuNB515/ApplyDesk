"""Async BOSS visible UI adapter. The caller owns single-job approval."""
import re
from contextlib import suppress

from playwright.async_api import Error


_DETAIL = re.compile(r'https://www\.zhipin\.com/job_detail/[A-Za-z0-9_-]+\.html')


def _url(value):
    clean = value.split('?', 1)[0].split('#', 1)[0]
    return clean if _DETAIL.fullmatch(clean) else ''


async def _jobs(page):
    rows = await page.locator('a[href*="/job_detail/"]:visible').evaluate_all("""links => {
        const visible = e => e.checkVisibility({opacityProperty:true, visibilityProperty:true})
            && e.getClientRects().length;
        return links.filter(visible).map(a => {
            const card = a.closest('.job-card-wrapper,.job-card-box,.job-card,li') || a;
            const text = sel => [...card.querySelectorAll(sel)].find(visible)?.innerText.trim() || '';
            return {url:a.href, title:text('.job-name,.job-title') || a.innerText.trim(),
                company:text('.company-name,.company-info .name'), salary:text('.salary,.job-salary'),
                city:text('.job-area,.job-area-wrapper,.job-city')};
        });
    }""")
    jobs = {}
    for row in rows:
        row['url'] = _url(row['url'])
        if row['url'] and row['title'] and row['company']:
            jobs.setdefault(row['url'], row)
    return dict(jobs=list(jobs.values()), message=f'当前页面识别到 {len(jobs)} 个职位。')


_BLOCK = re.compile(r'登录|登陆|验证|滑块|访问异常|异常访问|频繁|上限|受限|限制|封禁|次数已用完|明日再试|职位已关闭|发送失败')
_STOP = '遇到登录、验证、访问限制或页面异常，已停止，请人工核对。'


async def _blocked(page):
    if not page.url.startswith('https://www.zhipin.com/'):
        return True
    if await page.locator('iframe[src*="captcha"]:visible,.login-dialog:visible,.verify-wrap:visible').count():
        return True
    return bool(_BLOCK.search(await page.locator('body').inner_text(timeout=2000)))


async def _unsafe_chat(tab, chat, d):
    panel = chat.locator(':is(.message-list,.chat-history):visible')
    if await panel.count() != 1 or (await panel.inner_text()).strip():
        return True
    history = chat.locator(':is(.message-item,.message-left,.message-right,.chat-message,.message-list > *):visible')
    return (await _blocked(tab) or not await _matches(chat, d) or await history.count()
            or await chat.get_by_text(re.compile('继续沟通|已沟通|历史消息')).count())


_active=None
async def _reply(page,d):
    global _active
    import time
    previous=_active;_active=None
    stop=dict(ok=False,done=True,message='已停止：请核对会话或发送状态。')
    rules={'interest':('对岗位感兴趣吗？','您好，我想进一步了解岗位职责和要求。'),'time':('什么时候方便面试？','您好，请问有哪些可选的面试时段？')}
    selected=d.get('rules',[]);cancel=d.get('_cancelled',lambda:True)
    if not selected or not all(k in rules for k in selected) or cancel() or d.get('approved') is not True or d.get('limit')!=1:return stop
    url=_url(d['url']);peer=d['peer'].strip()
    if not peer or not url or not page.url.startswith('https://www.zhipin.com/web/geek/chat') or await _blocked(page):return stop
    panel=page.locator('.chat-window:visible')
    if await panel.count()!=1 or not await _matches(panel,d):return stop
    sig=(page,page.url,d['batch'],url,peer,d['title'],d['company'],tuple(selected))
    async def snapshot():
        return await panel.evaluate("e=>{const visible=s=>[...e.querySelectorAll(s)].filter(x=>x.checkVisibility()&&x.getClientRects().length);const row=visible('.message-list > *');return [visible('.boss-name').map(x=>x.innerText.trim()),visible('a.job-name').map(x=>x.href.split('?')[0]),row.map(x=>[x.matches('.message-left')?'in':x.matches('.message-right')?'out':'?',x.innerText.trim()])]}")
    names,links,rows=await snapshot()
    if names!=[peer] or links!=[url] or not rows or len(rows)>300:return stop
    if d['phase']=='arm':
        _active=(sig,rows,time.monotonic()+300)
        return dict(ok=True,message='已授权五分钟，仅一次。')
    if d['phase']!='poll' or not previous or previous[0]!=sig or previous[2]<time.monotonic():return stop
    if previous[1]==rows:
        _active=previous;return dict(ok=True,waiting=True)
    if previous[1]!=rows[:-1] or rows[-1][0]!='in':return stop
    msg=rows[-1][1];answer=next((rules[k][1] for k in selected if rules[k][0]==msg),None)
    if not answer or any(answer in x[1] for x in rows):return stop
    box=panel.locator('textarea:visible');button=panel.get_by_text('发送',exact=True).filter(visible=True)
    if await box.count()!=1 or await box.input_value() or await button.count()!=1 or cancel():return stop
    await box.fill(answer)
    if not await _matches(panel,d) or await box.input_value()!=answer or await snapshot()!=[names,links,rows] or cancel() or time.monotonic()>previous[2]:return stop
    await button.click(timeout=1500)
    await panel.locator('.message-right').last.get_by_text('已发送',exact=True).wait_for(timeout=3000)
    n,l,after=await snapshot()
    if n!=names or l!=links or after[:-1]!=rows or after[-1][0]!='out' or not after[-1][1].startswith(answer):return stop
    return dict(ok=True,sent=True,done=True,text=msg,answer=answer,message='已确认发送一次，授权结束。')

async def run(page, d):
    if d.get('action')=='boss_reply':
        try:return await _reply(page,d)
        except (Error, KeyError, TypeError, AttributeError):return dict(ok=False,done=True,message='状态未知，请核对，禁止重复发送。')
    if d.get('action') == 'boss_watch':
        stop=dict(ok=False,message='请在独立窗口选中同一公司和岗位的 BOSS 会话。')
        if not page.url.startswith('https://www.zhipin.com/web/geek/chat') or await _blocked(page):return stop
        panel=page.locator(':is(.chat-window,.chat-conversation,.chat-content):visible')
        if await panel.count()!=1 or not await _matches(panel,d):return stop
        msg=panel.locator(':is(.message-item,.message-left,.message-right):visible').last
        if not await msg.count():return stop
        if await msg.evaluate("e=>e.matches('.me,.self,.message-right')"):
            return dict(ok=True,manual=True,message='检测到本人回复，已停止监听')
        if not await msg.evaluate("e=>e.matches('.friend,.other,.message-left')"):return stop
        field=msg.locator(':is(.text,.text-content):visible')
        if await field.count()!=1:return stop
        text=(await field.inner_text()).strip()
        if not text or len(text)>1200 or re.search('验证码|密码|动态码|口令',text) or not await _matches(panel,d):return stop
        return dict(ok=True,text=text,message='已读取当前会话')
    if d.get('action') == 'boss_list':
        try:
            if not await _blocked(page):
                return await _jobs(page)
        except Error:
            pass
        return dict(jobs=[], message=_STOP)
    if d.get('action') != 'boss_greet':
        return dict(ok=False, message='不支持的操作。')
    if not all(isinstance(d.get(k), str) and d[k].strip() for k in ('url', 'title', 'company', 'text')) or not _url(d['url']):
        return dict(ok=False, message='请提供审批过的单个 BOSS 职位、公司和文案。')
    try:
        tab = await page.context.new_page()
        try:
            tab.set_default_timeout(3000)
            await tab.goto(_url(d['url']), wait_until='domcontentloaded', timeout=12000)
            return await _greet(tab, d)
        finally:
            with suppress(Error):
                await tab.close()
    except Error:
        return dict(ok=False, message='无法确认页面或发送结果，请人工核对，不要重复发送。')


async def _matches(scope, d):
    for key, selector in [('title', 'h1,.job-name,.job-title,.job-banner .name h2'),
                          ('company', '.company-name,.sider-company .company-info a[title]')]:
        field = scope.locator(f':is({selector}):visible')
        if await field.count() != 1 or (await field.inner_text()).strip() != d[key].strip():
            return False
    return True


async def _greet(tab, d):
    if _url(tab.url) != _url(d['url']) or not await _matches(tab, d):
        return dict(ok=False, message='无法核对职位地址、名称或公司。')
    contact = tab.get_by_text('立即沟通', exact=True).filter(visible=True)
    if await _blocked(tab):
        return dict(ok=False, message=_STOP)
    previous = tab.get_by_text(re.compile('继续沟通|已沟通|再次沟通|已打招呼')).filter(visible=True)
    if await previous.count():
        return dict(ok=False, message='已有沟通，已停止。')
    if await contact.count() != 1:
        return dict(ok=False, message='未找到唯一的立即沟通入口。')
    cancelled=d.get('_cancelled',lambda:False)
    if cancelled():
        return dict(ok=False, message='已暂停，尚未点击沟通。', unsent=True)
    if '_reserve' in d and not d['_reserve']():
        return dict(ok=False,message='此岗位已有操作记录，请先核实。')
    await contact.click()
    chat = tab.locator(':is(.chat-dialog,.chat-box,.chat-window,[role=dialog]):visible')
    await chat.wait_for()
    if await _unsafe_chat(tab, chat, d):
        return dict(ok=False, message='无法核对会话中的职位和公司。')
    editor = chat.locator(':is(textarea,[contenteditable=true]):visible')
    async def draft():
        return await editor.evaluate('e => e.value ?? e.innerText')

    if await draft():
        return dict(ok=False, message='已有草稿，已停止。')
    await editor.fill(d['text'])
    if await _unsafe_chat(tab, chat, d) or await draft() != d['text']:
        return dict(ok=False, message='会话状态变化，已停止。')
    if cancelled():
        return dict(ok=False,message='沟通窗口已打开，暂停发送，请核实。')
    await chat.get_by_text('发送', exact=True).filter(visible=True).click()
    outgoing = chat.locator(':is(.message-item.me,.message-item.self,.message-right):visible')
    status = outgoing.locator(':scope > :not(.text):visible').filter(has_text=re.compile(r'^(已发送|已送达|已读)$'))
    await status.wait_for()
    if not await _blocked(tab) and await _matches(chat, d) and await outgoing.locator('.text:visible').inner_text() == d['text']:
        return dict(ok=True, message='已在目标会话确认指定文案发送成功。')
    return dict(ok=False, message='发送结果不明确，请人工核对，不要重发。')
