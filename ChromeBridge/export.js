(()=>{
 if(location.origin!=='https://www.zhipin.com'||!/^\/web\/geek\/jobs?\/?$/.test(location.pathname))return;
 const jobs=new Map();
 for(const a of document.querySelectorAll('a[href*="/job_detail/"]')){
  const u=new URL(a.href),card=a.closest('li,.job-card-box,.job-card-wrapper,.job-card')||a;
  if(!card.getClientRects().length||u.origin!==location.origin||!/^\/job_detail\/[\w-]+\.html$/.test(u.pathname))continue;
  const read=sel=>card.querySelector(sel)?.innerText.trim().slice(0,120)||'';
  const title=read('.job-name,.job-title,.job-name-text')||a.innerText.split('\n')[0].trim(),company=read('.company-name,.company-text,.boss-name .name,.company-info .name');
  if(title&&company)jobs.set(u.pathname,{url:u.origin+u.pathname,title,company,salary:read('.salary,.job-salary'),city:read('.job-area,.job-location,.job-area-wrapper')});
  if(jobs.size>=200)break;
 }
 if(!jobs.size){alert('未找到带链接和公司名的职位卡片。请在 BOSS 职位列表加载完成后再试。');return}
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify([...jobs.values()])],{type:'application/json'}));link.download='投简-职位.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
})();