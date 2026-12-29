import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1] / 'tools_content'
sys.path.insert(0, str(TOOLS))
from source_health import update


FAILED = {'podcast_en': {'status': 'skipped', 'reason': 'Feed unavailable'}}


class SourceHealth(unittest.TestCase):
    def test_second_failed_check_exits_nonzero_and_reports_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            result_file = Path(directory) / 'result.json'
            state = Path(directory) / 'state.json'
            result_file.write_text(json.dumps({'sources': FAILED}), encoding='utf-8')
            command = [sys.executable, '-X', 'utf8', str(TOOLS / 'source_health.py'),
                       '--result', str(result_file), '--state', str(state), '--run-id']
            first = subprocess.run(command + ['101'], capture_output=True, encoding='utf-8')
            self.assertEqual(first.returncode, 0)
            second = subprocess.run(command + ['102'], capture_output=True, encoding='utf-8')
            self.assertEqual(second.returncode, 1)
            self.assertIn('::error::podcast_en 已连续 2 次失败：Feed unavailable', second.stdout)
            self.assertNotIn('天失败', second.stdout)
            retry = subprocess.run(command + ['102'], capture_output=True, encoding='utf-8')
            self.assertEqual(retry.returncode, 0)
            self.assertEqual(json.loads(state.read_text(encoding='utf-8'))['podcast_en']['failures'], 2)

    def test_skips_preserve_a_streak_and_success_resets_only_its_source(self):
        state = {'podcast_en': {'failures': 1, 'failed_day': '2026-12-29'}, 'podcast': {'failures': 1}}
        state, alerts = update({'podcast_en': {'status': 'not_due'}, 'podcast': {'status': 'unchanged'}}, state, 'x')
        self.assertEqual(alerts, [])
        self.assertEqual(state['podcast_en']['failures'], 1)
        self.assertEqual(state['podcast']['failures'], 0)
        state, alerts = update(FAILED, state, 'y')
        self.assertIn('已连续 2 次失败', alerts[0])
        state, alerts = update({'podcast_en': {'status': 'added'}}, state, 'z')
        self.assertEqual(state['podcast_en']['failures'], 0)
        self.assertEqual(alerts, [])

    def test_repeat_alert_follows_seven_additional_failures(self):
        state = {}
        notified = []
        for run in range(1, 11):
            state, alerts = update(FAILED, state, str(run))
            if alerts:
                notified.append(run)
        self.assertEqual(notified, [2, 9])
