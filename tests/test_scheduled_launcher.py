import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv
from unittest.mock import patch


@unittest.skipUnless(os.name == 'nt' and shutil.which('pwsh.exe'), 'Windows PowerShell 7 launcher')
class ScheduledLauncherTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('scheduled_launcher', Path(__file__).resolve().parents[1] / 'tools' / 'run_scheduled_hidden.py')
        self.launcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.launcher)
        parent = Path(__file__).resolve().parents[1] / '.test-work'
        parent.mkdir(exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(prefix='scheduled-launcher-', dir=parent)
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / 'tools').mkdir()
        self.launcher.__file__ = str(self.root / 'tools' / 'run_scheduled_hidden.py')

    def run_launcher(self, task, powershell=None):
        with patch.object(sys, 'argv', ['launcher', '--powershell', powershell or shutil.which('pwsh.exe'), '--task', task]):
            return self.launcher.main()

    def test_child_failure_and_mode_reach_scheduler_without_losing_output(self):
        (self.root / 'tools' / 'run_scroll_background.ps1').write_text(
            "param([string]$Mode)\nWrite-Output ('selected=' + $Mode)\nexit 7\n", encoding='utf-8')
        self.assertEqual(self.run_launcher('Queue'), 7)
        log = (self.root / 'data' / 'agent' / 'scheduler' / 'queue.log').read_text(encoding='utf-8')
        self.assertIn('selected=Queue', log)

    def test_unstartable_child_is_recorded_and_reports_failure(self):
        self.assertEqual(self.run_launcher('Queue', str(self.root / 'absent.exe')), 1)
        log = (self.root / 'data' / 'agent' / 'scheduler' / 'queue.log').read_text(encoding='utf-8')
        self.assertIn('FileNotFoundError', log)

    def test_daily_route_uses_existing_runner_without_background_mode(self):
        # A temporary harmless runner: never executes the real sending workflow.
        (self.root / 'tools' / 'run_scroll_daily.ps1').write_text(
            "if ($args.Count -ne 0) { exit 9 }; Write-Output 'daily-route'; exit 0\n", encoding='utf-8')
        self.assertEqual(self.run_launcher('Daily'), 0)
        log = (self.root / 'data' / 'agent' / 'scheduler' / 'daily.log').read_text(encoding='utf-8')
        self.assertIn('daily-route', log)

    def test_explicit_config_survives_plan_and_hidden_launch_without_contacting_a_platform(self):
        tools = Path(__file__).resolve().parents[1] / 'tools'
        for name in ('run_scroll_background.ps1', 'scheduled_task_action.ps1', 'manage_scroll_background.ps1',
                     'run_scheduled_hidden.py', 'run_scroll_daily.ps1'):
            shutil.copyfile(tools / name, self.root / 'tools' / name)
        venv.EnvBuilder(with_pip=False).create(self.root / '.venv')
        config = self.root / '外置 状态' / 'reader.json'
        config.parent.mkdir()
        config.write_text('{"agent":{"directory":"custom"}}', encoding='utf8')
        (self.root / 'config.json').write_text('{}')
        # Only the disposable observer below receives the command. No real Scroll import or scheduler.
        (self.root / 'launch_scroll.py').write_text(
            'import json,sys\nfrom pathlib import Path\n'
            'assert sys.argv[1]=="--config"\n'
            'Path(sys.argv[2]).with_suffix(".seen").write_text(json.dumps(sys.argv[1:]))\n'
            'print(json.dumps({"policy":{"window_start":"09:00","window_end":"21:00",'
            '"timezone_offset_minutes":480,"intake_interval_minutes":60,"queue_interval_minutes":5}}))\n')
        env = {**os.environ, 'VIDEO_READER_CONFIG': str(self.root / 'stale.json')}
        pwsh = shutil.which('pwsh.exe')
        plan = subprocess.check_output([pwsh, '-NoProfile', '-File', str(self.root / 'tools/manage_scroll_background.ps1'),
                                        '-Action', 'Plan', '-ConfigPath', str(config)],
                                       cwd=self.root.parent, env=env, timeout=30).decode('utf-8-sig')
        for task in json.loads(plan)['tasks']:
            self.assertIn(f'--config "{config}"', task['arguments'])
        for task, action in [('Queue', 'background-queue'), ('Intake', 'background-intake'), ('Daily', 'daily')]:
            subprocess.run([sys.executable, '-I', str(self.root / 'tools/run_scheduled_hidden.py'),
                            '--task', task, '--powershell', pwsh, '--config', str(config)],
                           env=env, check=True, timeout=30)
            self.assertEqual(json.loads(config.with_suffix('.seen').read_text())[:3],
                             ['--config', str(config), action])
            self.assertTrue((config.parent / 'custom/scheduler' / (task.lower()+'.log')).is_file())
        self.assertFalse((self.root / 'data').exists())
        self.assertFalse((self.root / 'stale.seen').exists())
