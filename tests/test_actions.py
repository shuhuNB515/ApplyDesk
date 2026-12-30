"""Execute only the embedded command script with synthetic host data."""
import re
import subprocess
import unittest
from pathlib import Path

HOST = r"""
const assert=require('node:assert/strict'), window=globalThis;
const offline={base:'http://127.0.0.1:18464/v1',model:'Qwen3-4B-Instruct-2507'};
const db={...offline,cv:'合成原文',jobs:[
 {title:'甲 Java开发',jd:'上海',stage:'面试',due:'2000-01-01T12:00'},
 {title:'乙 Java开发',city:'北京',stage:'已结束',due:'2000-01-01T12:00'},
 {title:'丙 设计',city:'上海',stage:'待投递',due:'2999-01-01T12:00'},
 {title:'丁 JAVA',city:'上海',stage:'待投递'}]};
const messages=[],writes=[],calls=[];
let accept=true,opened=0;
function bubble(textContent){const el={textContent};messages.push(el);return el}
function last(){return messages.at(-1).textContent}
function save(){writes.push(structuredClone(db))}
function confirm(s){messages.push({textContent:s});return accept}
function showSchedule(){opened++}
function ai(prompt){calls.push(prompt);return '正文'+calls.length}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
globalThis.fetch=()=>{throw Error('禁止联网')};
"""


class Actions(unittest.TestCase):
    def check(self, case):
        path = Path(__file__).resolve().parents[1].joinpath('actions.html')
        self.assertTrue(path.exists(), 'missing actions.html')
        script = re.search(r'<script>(.*?)</script>', path.read_text(), re.S)[1]
        result = subprocess.run(['node', '-'], input=HOST + script +
            '\n(async()=>{const cmd=window.deskCommand;'+case+'})()',
            capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)
    def test_list(self):
        self.check(r"""
        assert.equal(await cmd('帮我写一段自我介绍'),false);
        assert.equal(messages.length,0);
        accept=false;
        const q='把上海的 Java 岗位批量加入投递清单';
        assert.equal(await cmd(q),true);
        assert.equal(writes.length,0);
        assert.ok(messages.some(x=>/甲.*丁/s.test(x.textContent)));
        accept=true;await cmd(q);await cmd(q);
        assert.deepEqual(db.jobs.filter(j=>j.deskListed).map(j=>j.title[0]),['甲','丁']);
        assert.equal(writes.length,1);assert.equal(calls.length,0);
        """)
    def test_queries(self):
        self.check(r"""
        assert.equal(await cmd('查看投递进展'),true);assert.match(last(),/面试/);
        assert.equal(await cmd('查到期'),true);assert.match(last(),/甲/);assert.doesNotMatch(last(),/乙|丙/);
        assert.equal(await cmd('打开定时任务'),true);assert.equal(opened,1);
        assert.equal(await cmd('筛选上海Java岗位'),true);assert.match(last(),/丁/);assert.doesNotMatch(last(),/乙|丙/);
        assert.equal(writes.length+calls.length,0);
        """)
    def test_batch(self):
        self.check(r"""
        db.jobs.slice(1).forEach(j=>j.deskListed=true);
        const q='按清单批量定制简历';
        db.base='https://example.invalid';assert.equal(await cmd(q),true);
        assert.equal(calls.length,0);assert.match(last(),/本机/);
        db.base=offline.base;accept=false;await cmd(q);assert.equal(calls.length,0);
        accept=true;ai=p=>{calls.push(p);if(calls.length===2)throw Error('合成错误');return '正文'+calls.length};
        await cmd(q);await tick();
        assert.equal(calls.length,3);assert.match(calls[0],/乙/);
        assert.deepEqual(writes.map(x=>x.materials.items.length),[2,3]);
        assert.deepEqual(db.materials.items.map(x=>x.text),['合成原文','正文1','正文3']);
        assert.equal(db.materials.current,0);assert.equal(db.cv,'合成原文');
        assert.match(db.materials.items[2].name,/丁/);
        await cmd('简历进度');assert.match(last(),/3\/3/);assert.match(last(),/丙.*合成错误/);
        """)
    def test_pause(self):
        self.check(r"""
        db.jobs.forEach(j=>j.deskListed=true);
        let release;ai=p=>{calls.push(p);return new Promise(r=>release=r)};
        await cmd('批量定制简历');await cmd('批量定制简历');
        assert.equal(await cmd('暂停'),true);release('第一份');await tick();
        assert.equal(calls.length,1);assert.equal(writes.length,1);
        await cmd('查看进度');assert.match(last(),/已暂停.*1\/4/);
        await cmd('继续定制');assert.equal(calls.length,2);
        db.base='https://example.invalid';release('第二份');await tick();
        assert.equal(calls.length,2);await cmd('查看失败原因');assert.match(last(),/本机/);
        """)
