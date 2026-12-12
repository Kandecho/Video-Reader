import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from video_reader import common, processes


class RuntimeLocationTests(unittest.TestCase):
    def test_explicit_home_keeps_run_data_outside_source_and_config_takes_precedence(self):
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ):
            home = Path(work).resolve() / 'Separate runtime'
            os.environ['VIDEO_READER_HOME'] = str(home)
            os.environ.pop('VIDEO_READER_CONFIG', None)
            self.assertEqual(common.configuration_path(), home / 'config.json')
            settings = common.settings()
            self.assertEqual(settings['cache_dir'], str(home / 'data/cache'))
            self.assertEqual(settings['bilibili_auth']['directory'], str(home / 'auth/bilibili'))
            self.assertEqual(settings['asr']['model_path'], str(home / 'models/faster-whisper-medium'))
            self.assertEqual(os.environ['HF_HOME'], str(home / 'data/huggingface'))
            os.environ['VIDEO_READER_CONFIG'] = str(home / 'alternative.json')
            self.assertEqual(common.configuration_path(), home / 'alternative.json')
            self.assertEqual(common.configuration_path(home / 'selected.json'), home / 'selected.json')

    def test_source_default_and_linux_wheel_location(self):
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ):
            root = Path(work).resolve()
            os.environ.pop('VIDEO_READER_HOME', None)
            os.environ['XDG_DATA_HOME'] = str(root / 'XDG data')
            with patch.object(common, 'ROOT', root), patch.object(common.sys, 'platform', 'linux'):
                self.assertEqual(common.default_home(), root / 'XDG data/VideoReader')
                (root / 'pyproject.toml').touch()
                self.assertEqual(common.default_home(), root)

    def test_importing_common_does_not_override_hf_environment(self):
        environment = {**os.environ, 'HF_HOME': 'unchanged-home', 'HF_HUB_OFFLINE': '0'}
        result = subprocess.run([sys.executable, '-c',
            'import os; import video_reader.common; print(os.environ["HF_HOME"], os.environ["HF_HUB_OFFLINE"])'],
            env=environment, cwd=Path(common.__file__).resolve().parents[1], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), 'unchanged-home 0')


class OwnedProcessTests(unittest.TestCase):
    def test_pid_reuse_before_signal_is_checked_with_pidfd_held(self):
        prior = {'pid': 100, 'created': 10, 'executable': '/usr/bin/worker'}
        posix = Mock(name='posix_os')
        posix.name = 'posix'
        posix.pidfd_open.return_value = 9
        with patch.object(processes, 'os', posix), patch.object(processes, 'signal') as send, \
                patch.object(processes, 'identity', side_effect=[prior, {**prior, 'created': 11}]):
            outcome = processes.stop_owned(prior)
        self.assertEqual(outcome['cleanup'], 'not_the_recorded_host')
        send.pidfd_send_signal.assert_not_called()
        posix.close.assert_called_once_with(9)

    def test_running_host_without_identity_is_not_reported_as_stopped(self):
        prior = {'pid': 100, 'created': None, 'executable': None}
        with patch.object(processes, 'identity', return_value=prior):
            with self.assertRaisesRegex(common.ReaderError, 'Cannot verify'):
                processes.stop_owned(prior)

    def test_pidfd_signal_waits_on_same_process_and_closes_descriptor(self):
        record = {'pid': 100, 'created': 10, 'executable': '/usr/bin/worker'}
        posix = Mock(name='posix_os')
        posix.name = 'posix'
        posix.pidfd_open.return_value = 9
        with patch.object(processes, 'os', posix), patch.object(processes, 'signal') as send, \
                patch.object(processes, 'identity', return_value=record), \
                patch.object(processes.select, 'select', return_value=([9], [], [])) as wait:
            outcome = processes.stop_owned(record, timeout=2)
        self.assertEqual(outcome['cleanup'], 'verified_host_stopped')
        send.pidfd_send_signal.assert_called_once_with(9, send.SIGTERM)
        wait.assert_called_once_with([9], [], [], 2)
        posix.close.assert_called_once_with(9)

    @unittest.skipUnless(sys.platform.startswith('linux') and hasattr(os, 'pidfd_open'), 'Linux pidfd')
    def test_owned_linux_process_can_be_stopped(self):
        with subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']) as child:
            try:
                record = processes.identity(child.pid)
                self.assertIsInstance(record['created'], int)
                self.assertEqual(processes.stop_owned(record)['cleanup'], 'verified_host_stopped')
                self.assertEqual(child.wait(timeout=10), -signal.SIGTERM)
            finally:
                if child.poll() is None:
                    child.kill()


if __name__ == '__main__':
    unittest.main()
