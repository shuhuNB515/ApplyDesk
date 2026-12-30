import time, secrets, re
from playwright.async_api import Error
_pending=None
_attempts=set()
_SCAN=r"""([title,url])=>{
 const shown=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&e.getClientRects().length;
 const all=s=>Array.from(document.querySelectorAll(s)).filter(shown);
 if(location.href!==url||location.protocol!=='https:'||document.visibilityState!=='visible'||all('iframe, [contenteditable], input[type=password],input[type=file]').length)return;
 const text=document.body.innerText;
 if(/验证码|登录验证|支付|付款|银行卡|身份证|密码|口令|提交成功|投递成功|已申请|已投递|captcha|password|payment/i.test(text))return;
 const heads=all('h1');if(heads.length!==1||heads[0].innerText.trim()!==title)return;
 const company=text.split('\n').filter(s=>/^公司[：:]\s*\S/.test(s));if(company.length!==1)return;
 const buttons=all('button,input[type=submit]').filter(x=>/^(提交申请|提交简历|确认投递|投递简历)$/.test((x.innerText||x.value||'').trim()));
 if(buttons.length!==1)return;
 const button=buttons[0],form=button.form;
 if(!form||button.disabled||button.formNoValidate||form.noValidate||new URL(button.getAttribute('formaction')||form.action,location.href).origin!==location.origin)return;
 const fields=[{label:'公司',value:company[0]},{label:'岗位',value:title},{label:'操作',value:button.innerText||button.value}];
 for(const e of form.elements){
   if(e===button||e.type==='hidden'||e.tagName==='FIELDSET')continue;
   if(!shown(e)||!e.validity.valid||!['text','email','tel','textarea','select-one','checkbox','date','url','number'].includes(e.type))return;
   const label=e.labels?.[0]?.innerText.trim().split('\n')[0]||e.getAttribute('aria-label');
   if(!label||/密码|证件|身份证|验证码|银行卡|token|password|otp|secret|credit.card/i.test([label,e.name,e.autocomplete,e.id].join(' ')))return;
   if(e.type==='checkbox'&&!e.checked)return;
   fields.push({label,value:e.type==='checkbox'?'已勾选':e.type==='select-one'?e.selectedOptions[0]?.text||'':e.value})
 }
 if(fields.length<=3)return;
 return {button,fields,stamp:[performance.timeOrigin,form.action,form.method,button.outerHTML,fields,form.innerText]}
}"""
async def run(page,d):
 global _pending
 url,title=d.get('url'),d.get('title');key=(url,title)
 reject=dict(ok=False,uncertain=False,message='页面、岗位或表单无法核对，请在官网确认。')
 if not isinstance(url,str) or not isinstance(title,str) or not title.strip():return reject
 if key in _attempts:return dict(ok=False,uncertain=True,message='已尝试提交，请核对官网结果。')
 try:
  if d.get('action')=='submit_preview':
   _pending=None
   handle=await page.evaluate_handle(_SCAN,[title,url])
   fields=await handle.evaluate('s=>s?.fields')
   if not fields:return reject
   token=secrets.token_urlsafe(24);_pending=(page,key,token,time.monotonic()+60,handle)
   return dict(ok=True,title=title,url=url,token=token,fields=fields)
  if d.get('action')!='submit_confirm' or not _pending:return reject
  p,k,t,expires,h=_pending;_pending=None
  if p is not page or k!=key or t!=d.get('token') or time.monotonic()>expires:return reject
  compare='(previous,args)=>{const now=('+_SCAN+')(args);return !!now&&previous.button===now.button&&JSON.stringify(previous.stamp)===JSON.stringify(now.stamp)}'
  if not await h.evaluate(compare,[title,url]):return reject
  button=(await h.get_property('button')).as_element();await button.click(trial=True,timeout=1800)
  if time.monotonic()>expires or not await h.evaluate(compare,[title,url]):return reject
  _attempts.add(key)
  await button.click(timeout=2000)
  receipt=page.get_by_text(re.compile(r'^(申请提交成功|投递成功|简历提交成功|申请成功)[！!。]?$'),exact=True)
  await receipt.wait_for(state='visible',timeout=4000)
  if page.url==url and not await button.is_visible():return dict(ok=True,message='页面已显示提交成功。')
 except Error:pass
 if key in _attempts:return dict(ok=False,uncertain=True,message='未能核实回执，请手动核对，禁止重试。')
 return reject
