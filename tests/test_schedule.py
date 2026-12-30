import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import schedule


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'schedule.json'
        for key, value in [('FILE', self.path), ('_now', lambda: '2026-01-02T08:00')]:
            p = patch.object(schedule, key, value)
            p.start()
            self.addCleanup(p.stop)

    def call(self, op='list', **kw):
        return schedule.run(dict(action='schedule', op=op, **kw))

    def create(self, repeat='once', kind='brief', at='2026-01-02T09:00'):
        return self.call('create', repeat=repeat, kind=kind, at=at)['tasks'][-1]

    def test_once_persisted_and_not_replayed(self):
        self.create()
        self.assertTrue(self.path.exists())
        schedule.tick('2026-01-02T08:59')
        self.assertFalse(self.call()['history'])
        schedule.tick('2026-01-02T09:00')
        schedule.tick('2026-01-03T09:00')
        state = self.call()
        self.assertEqual(state['tasks'][0]['status'], 'done')
        self.assertEqual(len(state['history']), 1)
        self.assertIn('求职早报', state['history'][0]['text'])

    def test_skip_missed_intervals_and_anchor_weekly(self):
        for freq in ('daily', 'weekdays', 'weekly'):
            self.create(freq)
        schedule.tick('2026-01-17T10:00')
        schedule.tick('2026-01-17T10:01')
        state = self.call()
        self.assertEqual(len(state['history']), 3)
        self.assertEqual([x['next'] for x in state['tasks']],
                         ['2026-01-18T09:00', '2026-01-19T09:00', '2026-01-23T09:00'])
        self.assertEqual(self.create('weekdays', at='2026-01-03T08:00')['next'], '2026-01-05T08:00')
        for value in ('bad', '2026-02-30T09:00'):
            self.assertIn('error', self.call('create', at=value, repeat='daily', kind='brief'))
        self.assertIn('error', self.call('create', at='2026-01-02T09:00', repeat='bad', kind='brief'))

    def test_pause_resume_delete_retains_history(self):
        key = self.create()['id']
        self.call('pause', id=key)
        schedule.tick('2026-01-03T09:00')
        self.assertFalse(self.call()['history'])
        self.call('resume', id=key)
        schedule.tick('2026-01-03T09:01')
        self.assertIn('error', self.call('resume', id=key))
        self.call('delete', id=key)
        self.assertFalse(self.call()['tasks'])
        self.assertEqual(self.call()['history'][0]['id'], key)

    def test_offline_reports_only_use_explicit_summary(self):
        jobs = [dict(title='岗位甲', stage='面试中', due='2026-01-02T08:30',
                     memo='SECRET', url='SECRET', jd='SECRET', cv='SECRET'),
                dict(title='岗位乙', stage='待投递', due='2026-01-02T12:00'),
                dict(title='SECRET', stage='已结束', due='2026-01-01T10:00')]
        self.assertEqual(self.call(jobs=jobs)['count'], 0)
        self.call('sync', jobs=jobs, key='SECRET')
        self.create()
        self.create(kind='follow')
        schedule.tick('2026-01-02T09:00')
        follow, brief = self.call()['history']
        self.assertIn('岗位甲', follow['text'])
        self.assertNotIn('岗位乙', follow['text'])
        self.assertIn('岗位乙', brief['text'])
        self.assertIn('面试中', brief['text'])
        self.assertNotIn('SECRET', self.path.read_text())
        self.assertEqual(self.call('sync', jobs=[])['count'], 0)

    def test_daemon_runs_without_browser(self):
        self.create(at='2026-01-02T07:00')
        stop = threading.Event()
        with patch('subprocess.run') as send:
            worker = schedule.start(stop=stop, interval=0.01)
            try:
                self.assertIs(schedule.start(), worker)
                self.assertTrue(worker.daemon)
                for _ in range(100):
                    if self.call()['history']:
                        break
                    stop.wait(0.01)
                self.assertEqual(len(self.call()['history']), 1)
                send.assert_not_called()
            finally:
                stop.set()
                worker.join(2)

    def test_optional_local_notification_is_generic_and_once(self):
        self.call('sync', jobs=[dict(title='岗位甲', stage='面试中', due='2026-01-02T08:30')])
        self.call('create', kind='follow', repeat='once', at='2026-01-02T09:00', notify=True)
        with patch('subprocess.run') as send:
            schedule.tick('2026-01-02T09:01')
            schedule.tick('2026-01-02T09:02')
            send.assert_called_once()
            self.assertNotIn('岗位甲', str(send.call_args))
