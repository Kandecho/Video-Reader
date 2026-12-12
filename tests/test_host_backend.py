import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from video_reader import host_runtime
from video_reader.common import ReaderError


SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['note'],
          'properties': {'note': {'type': 'string'}}}


class HostBackendTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.options = {'backend': 'claude_cli', 'executable': sys.executable, 'model': 'sonnet'}

    def test_claude_sends_image_bytes_and_accepts_only_structured_result(self):
        image = self.root / '图.png'
        image.write_bytes(b'fixture image bytes')
        script = '''
import base64, json, os, sys
assert 'CLAUDECODE' not in os.environ
assert os.environ['CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'] == '1'
request = json.loads(sys.stdin.buffer.read())
assert request['type'] == request['message']['role'] == 'user'
text, image = request['message']['content']
assert text == {'type': 'text', 'text': '\\u6d4b\\u8bd5'}
assert image['source']['media_type'] == 'image/png'
assert base64.b64decode(image['source']['data']) == b'fixture image bytes'
print(json.dumps({'type':'assistant','message':{'content':'not the result'}}))
print(json.dumps({'type':'result','subtype':'success','is_error':False,
                  'structured_output':{'note':'validated'}}))
'''
        popen = subprocess.Popen

        def launch(command, **kwargs):
            self.assertIn('--safe-mode', command)
            self.assertIn('--restricted', command)
            self.assertIn('--strict-mcp-config', command)
            self.assertIn('--no-session-persistence', command)
            self.assertEqual(command[command.index('--tools') + 1], '')
            self.assertEqual(command[command.index('--permission-prompts') + 1], 'none')
            self.assertEqual(command[command.index('--model') + 1], 'sonnet')
            self.assertEqual(json.loads(command[command.index('--json-schema') + 1]), SCHEMA)
            self.assertNotIn(str(image), command)
            self.assertFalse(kwargs.get('shell', False))
            return popen([sys.executable, '-I', '-c', script], **kwargs)

        attempt = self.root / 'attempt'
        with patch.dict(os.environ, {'CLAUDECODE': '1'}), patch.object(subprocess, 'Popen', side_effect=launch):
            result = host_runtime.invoke('测试', [image], SCHEMA, attempt, self.options)
            self.assertEqual(os.environ['CLAUDECODE'], '1')
        self.assertEqual(result, {'note': 'validated'})
        self.assertEqual(json.loads((attempt / 'response.json').read_text(encoding='utf-8')), result)

    def test_claude_refusal_in_success_envelope_is_reported_without_stale_output(self):
        script = "print('{\"type\":\"result\",\"subtype\":\"success\",\"is_error\":true,\"result\":\"rate_limit_error\"}')"
        attempt = self.root / 'attempt'
        with patch('video_reader.host_runtime._claude_command', return_value=[sys.executable, '-I', '-c', script]):
            with self.assertRaises(host_runtime.HostError) as raised:
                host_runtime.invoke('test', [], SCHEMA, attempt, self.options)
        self.assertEqual(raised.exception.category, 'host_quota')
        self.assertFalse((attempt / 'response.json').exists())

    def test_backend_errors_do_not_try_a_different_host(self):
        with patch('video_reader.host_runtime.shutil.which', return_value=None) as find:
            missing = str(self.root / 'missing.exe')
            with self.assertRaisesRegex(ReaderError, 'Claude CLI not found'):
                host_runtime.resolve_executable({**self.options, 'executable': missing})
            find.assert_called_once_with(missing)
        with self.assertRaisesRegex(ReaderError, 'agent.host.backend'):
            host_runtime.resolve_executable({'backend': 'unknown'})
        with self.assertRaisesRegex(ReaderError, 'Codex CLI override'):
            host_runtime.invoke('test', [], SCHEMA, self.root / 'override', self.options, model_args=['--tools', 'default'])

    @unittest.skipUnless(os.name == 'nt', 'Windows handle fallback')
    def test_windows_denied_taskkill_stops_the_original_handle(self):
        process = Mock(pid=424242, returncode=None)
        process.communicate.side_effect = subprocess.TimeoutExpired('claude', 1)
        with patch.object(subprocess, 'Popen', return_value=process), \
                patch.object(subprocess, 'run', side_effect=PermissionError('taskkill denied')), \
                patch('video_reader.processes.identity', return_value=None):
            with self.assertRaises(host_runtime.HostError) as raised:
                host_runtime.invoke('test', [], SCHEMA, self.root / 'timeout', self.options)
        process.kill.assert_called_once()
        process.wait.assert_called_once()
        self.assertEqual(raised.exception.category, 'host_timeout')
