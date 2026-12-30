import json, subprocess, re, time
from urllib.parse import urlencode, urlsplit
from functools import lru_cache

@lru_cache(maxsize=12)
def fetch(url,minute):
    data=subprocess.check_output(['/usr/bin/curl','-q','--fail','--silent','--max-time','14','--max-filesize','12000000',url],timeout=16)
    return json.loads(data)

def search(d):
    query=str(d.get('query','')).strip()[:70]
    source=d.get('source');page=min(200,max(1,int(d.get('page',1))))
    now=int(time.time()//180);jobs=[]
    if source=='tencent':
        args=urlencode(dict(keyword=query,pageIndex=page,pageSize=10,language='zh-cn'))
        data=fetch('https://careers.tencent.com/tencentcareer/api/post/Query?'+args,now)['Data']
        for p in data['Posts'] or []:
            pid=str(p['PostId'])
            if not pid.isdigit():continue
            jobs.append(dict(title=p['RecruitPostName'],company='腾讯',city=p.get('LocationName',''),jd=(p.get('Responsibility') or '')[:5000],date=p.get('LastUpdateTime',''),url='https://careers.tencent.com/jobdesc.html?postId='+pid))
        total=int(data['Count'])
    elif source in ('stripe','airbnb'):
        data=fetch('https://boards-api.greenhouse.io/v1/boards/'+source+'/jobs',now)
        for p in data['jobs']:
            city=(p.get('location') or {}).get('name','');title=p['title'];url=p['absolute_url'];u=urlsplit(url)
            if u.scheme!='https' or u.hostname not in ('stripe.com','www.stripe.com','careers.airbnb.com','boards.greenhouse.io','job-boards.greenhouse.io'):continue
            if all(k in (title+' '+city).casefold() for k in query.casefold().split()):
                jobs.append(dict(title=title,company=source.title(),city=city,url=url,jd=title+' · '+city,date=p.get('updated_at','')[:10]))
        jobs.sort(key=lambda j:j['date'],reverse=True);total=len(jobs);jobs=jobs[(page-1)*10:page*10]
    else:raise ValueError
    return dict(jobs=jobs,total=total,page=page)
