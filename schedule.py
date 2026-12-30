"""ApplyDesk local schedules. Wall-clock timestamps have minute precision."""
import json
import logging
import os
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path

FILE = Path.home() / 'Library/Application Support/ApplyDesk/schedule.json'
_lock = threading.Lock()


def _now():
    return datetime.now().isoformat(timespec='minutes')


def _load():
    try:
        return json.loads(FILE.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return dict(tasks=[], history=[], jobs=[], synced=None)


def _save(state):
    FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=FILE.parent, delete=False) as f:
        try:
            f.write(json.dumps(state, ensure_ascii=False).encode())
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, FILE)
        finally:
            Path(f.name).unlink(missing_ok=True)


def _valid(value):
    try:
        return (isinstance(value, str) and len(value) == 16 and value[:4] < '9999'
                and datetime.fromisoformat(value).isoformat(timespec='minutes') == value)
    except ValueError:
        return False


def _slot(at, repeat, after=None):
    dt = datetime.fromisoformat(at)
    if after:
        # Jump over all missed periods, preserving the local weekday and time.
        step = 7 if repeat == 'weekly' else 1
        elapsed = datetime.fromisoformat(after) - dt
        dt += timedelta(days=(elapsed.days // step + 1) * step)
    if repeat == 'weekdays' and dt.weekday() >= 5:
        dt += timedelta(days=7 - dt.weekday())
    return dt.isoformat(timespec='minutes')


def run(d):
    with _lock:
        state = _load()
        tasks = state['tasks']
        op = d.get('op', 'list')
        if op == 'create':
            if (d.get('kind') not in ('brief', 'follow') or not _valid(d.get('at'))
                    or d.get('repeat') not in ('once', 'daily', 'weekdays', 'weekly')):
                return {'error': '请检查任务、时间和频率'}
            tasks.append(dict(id=uuid.uuid4().hex, kind=d['kind'], repeat=d['repeat'],
                              notify=d.get('notify') is True, next=_slot(d['at'], d['repeat']), status='active'))
        elif op == 'sync':
            jobs = d.get('jobs')
            if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
                return {'error': '岗位摘要无效'}
            state['jobs'] = [dict(title=j['title'].strip()[:80], stage=j['stage'],
                                  due=j['due'] if _valid(j.get('due')) else '')
                             for j in jobs if isinstance(j.get('title'), str)
                             and j.get('stage') in ('待投递', '已投递', '面试中')]
            state['synced'] = _now()
        elif op in ('pause', 'resume', 'delete'):
            task = next((t for t in tasks if t['id'] == d.get('id')), None)
            if not task:
                return {'error': '找不到任务，请刷新'}
            if op == 'delete':
                tasks.remove(task)
            elif task['status'] == 'done':
                return {'error': '任务已经完成'}
            else:
                task['status'] = 'paused' if op == 'pause' else 'active'
        elif op != 'list':
            return {'error': '未知操作'}
        if op != 'list':
            _save(state)
        return dict(tasks=tasks, history=state['history'], count=len(state['jobs']), synced=state['synced'])


def _report(state, kind, now):
    jobs = sorted(state['jobs'], key=lambda j: j['due'] or '~')
    pending = [j for j in jobs if j['due'] and j['due'] <= now]
    brief = kind == 'brief'
    title = '求职早报' if brief else '跟进提醒'
    if not state['synced']:
        return title + ' · 尚未同步岗位'
    rows = jobs if brief else pending
    lines = [f"{title} · 在途 {len(jobs)} · 到期待跟进 {len(pending)}"]
    for j in rows[:30]:
        due = j['due'].replace('T', ' ')
        lines.append(f"{j['stage']} · {j['title']} {due}".rstrip())
    if len(rows) > 30:
        lines.append(f'另有 {len(rows)-30} 个岗位')
    return '\n'.join(lines)


def tick(now=None):
    notify = False
    with _lock:
        now = now or _now()
        state = _load()
        due = [t for t in state['tasks'] if t['status'] == 'active' and t['next'] <= now]
        for task in due:
            if task.get('notify') and (task['kind'] == 'brief' or any(
                    j['due'] and j['due'] <= now for j in state['jobs'])):
                notify = True
            row = dict(id=task['id'], scheduled=task['next'], ran=now,
                       text=_report(state, task['kind'], now))
            state['history'].insert(0, row)
            if task['repeat'] == 'once':
                task.update(status='done', next=None)
            else:
                task['next'] = _slot(task['next'], task['repeat'], now)
        if due:
            del state['history'][100:]
            _save(state)

    if notify:
        # Commit before sending; no user data on the lock screen.
        try:
            subprocess.run(['/usr/bin/osascript', '-e',
                            'display notification "请查看本机任务运行历史" with title "ApplyDesk"'],
                           timeout=5, check=True, capture_output=True)
        except (OSError, subprocess.SubprocessError):
            logging.warning('本机通知未发送，运行历史已保存')


_worker = None
_start_lock = threading.Lock()


def start(*, stop=None, interval=15):
    """Start a single daemon per service process, without waiting for disk I/O."""
    global _worker
    stop = stop or threading.Event()

    def loop():
        while not stop.is_set():
            try:
                tick()
            except Exception:
                logging.warning('本地调度失败，下轮重试')
            stop.wait(interval)

    with _start_lock:
        if not _worker or not _worker.is_alive():
            _worker = threading.Thread(target=loop, name='ApplyDeskSchedule', daemon=True)
            _worker.start()
        return _worker
