import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from video_reader.reading_policy import COMMON_TOPICS, common_contract, common_reference

MODULE_PATH = Path(__file__).resolve().parents[1] / 'tools/build_plugins.py'
SPEC = importlib.util.spec_from_file_location('build_plugins', MODULE_PATH)
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


class PluginTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop('VIDEO_READER_CONFIG', None)
        os.environ.pop('VIDEO_READER_HOME', None)
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve() / 'Shared Core with spaces'
        self.python = '.venv/Scripts/python.exe' if sys.platform == 'win32' else '.venv/bin/python'
        for relative in (self.python, 'launch.py', 'launch_mcp.py', 'launch_scroll.py', 'launch_tasks.py', 'run.ps1', 'config.json'):
            builder.write(self.root / relative, 'fixture')
        builder.write(self.root / 'skill/SKILL.md', '---\nname: video-read\ndescription: Read videos.\n---\n\n'
                      + builder.CORE_NOTICE + '\n\nKeep original evidence. Use `tasks.ps1 workflow-show common`.\n\n' + builder.ENTRY_MARKER + '\n')
        self.before = (self.root / 'config.json').read_bytes()
        builder.write(self.root / 'scroll-skill/SKILL.md', builder.SCROLL_NOTICE + '\n\nCLI: `scroll.ps1 status`. Tasks: `tasks.ps1 queue-list`.\n')
        self.summary = builder.build(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_both_adapters_launch_same_external_core_and_configuration(self):
        for host in self.summary['hosts'].values():
            server = json.loads((Path(host['plugin_root']) / '.mcp.json').read_text())['mcpServers']['video-reader']
            self.assertEqual(server['command'], str(self.root / self.python))
            self.assertEqual(server['args'], ['-I', str(self.root / 'launch_mcp.py')])
            self.assertEqual(server['env']['VIDEO_READER_CONFIG'], str(self.root / 'config.json'))
        self.assertEqual((self.root / 'config.json').read_bytes(), self.before)

    def test_posix_adapters_share_separate_config_without_powershell(self):
        builder.write(self.root / '.venv/bin/python', 'fixture')
        (self.root / 'run.ps1').unlink()
        runtime = (self.root.parent / 'Independent runtime').resolve()
        with patch.object(builder.sys, 'platform', 'linux'), patch.dict(os.environ, {'VIDEO_READER_HOME': str(runtime)}):
            summary = builder.build(self.root, config=runtime / 'config.json')
            for host in summary['hosts'].values():
                plugin = Path(host['plugin_root'])
                servers = json.loads((plugin / '.mcp.json').read_text())['mcpServers']
                for server in servers.values():
                    self.assertEqual(server['command'], str(self.root / '.venv/bin/python'))
                    self.assertEqual(server['env']['VIDEO_READER_CONFIG'], str(runtime / 'config.json'))
                for relative in ('skills/video-read/SKILL.md', 'skills/scroll-agent/SKILL.md'):
                    skill = (plugin / relative).read_text(encoding='utf-8')
                    self.assertNotIn('PowerShell', skill)
                    self.assertNotIn('.ps1', skill)
                    self.assertIn('launch_tasks.py', skill)
                    self.assertIn('--config', skill)
        self.assertFalse(runtime.exists())

    def test_moved_install_rebinds_both_services_and_cli_without_inheriting_test_paths(self):
        old = self.root
        moved = old.rename(old.parent / "Moved Reader")
        for overrides in ({'VIDEO_READER_HOME': str(old)},
                          {'VIDEO_READER_CONFIG': str(old / 'test.json')}):
            with self.subTest(overrides=overrides), patch.dict(os.environ, overrides):
                summary = builder.build(moved)
                expected = moved / 'config.json'
                self.assertEqual(summary['config_path'], str(expected))
                for host in summary['hosts'].values():
                    plugin = Path(host['plugin_root'])
                    servers = json.loads((plugin / '.mcp.json').read_text(encoding='utf8'))['mcpServers']
                    for server in servers.values():
                        self.assertEqual(server['env']['VIDEO_READER_CONFIG'], str(expected))
                        self.assertEqual(server['command'], str(moved / self.python))
                    for skill in plugin.glob('skills/*/SKILL.md'):
                        text = skill.read_text(encoding='utf8')
                        self.assertNotIn(old.name, text)
                        self.assertIn('--config', text)
                        self.assertIn(expected.as_posix() if sys.platform == 'win32' else str(expected), text)

    def test_explicit_plugin_config_takes_precedence(self):
        runtime = (self.root.parent / 'External config.json').resolve()
        with patch.dict(os.environ, {'VIDEO_READER_CONFIG': str(self.root / 'config.json')}):
            summary = builder.build(self.root, config=runtime)
        for host in summary['hosts'].values():
            servers = json.loads((Path(host['plugin_root']) / '.mcp.json').read_text())['mcpServers']
            self.assertEqual({s['env']['VIDEO_READER_CONFIG'] for s in servers.values()}, {str(runtime)})

    def test_only_thin_files_are_packaged(self):
        for host in self.summary['hosts'].values():
            files = list(Path(host['plugin_root']).rglob('*'))
            self.assertEqual(len([path for path in files if path.is_file()]), 5)
            self.assertFalse(any(path.name in ('auth', 'models', 'data', '.venv') or path.is_symlink() for path in files))

    def test_skills_share_source_but_do_not_infer_core_from_plugin_cache(self):
        skills = [(Path(host['plugin_root']) / 'skills/video-read/SKILL.md').read_text(encoding='utf-8')
                  for host in self.summary['hosts'].values()]
        self.assertEqual(skills[0], skills[1])
        self.assertIn(self.root.as_posix(), skills[0])
        self.assertNotIn(builder.CORE_NOTICE, skills[0])
        self.assertIn('Keep original evidence.', skills[0])
        self.assertEqual(skills[0].count(builder.READING_POLICY), 1)
        self.assertNotIn(builder.ENTRY_MARKER, skills[0])

    def test_entry_discloses_only_routes_and_document_is_generated_from_shared_source(self):
        expected = builder.workflow_list()
        for host in self.summary['hosts'].values():
            skill = (Path(host['plugin_root']) / 'skills/video-read/SKILL.md').read_text(encoding='utf-8')
            for entry in expected['common_guides']:
                self.assertIn(f"| `{entry['id']}` | {entry['use_when']} |", skill)
            for entry in expected['workflows']:
                if entry['kind'] == 'scenario':
                    self.assertIn(f"| `{entry['id']}` | {entry['use_when']} |", skill)
                else:
                    self.assertNotIn(f"| `{entry['id']}` |", skill)
            for topic in common_contract(audience='host')['topics']:
                for rule in topic['rules']:
                    self.assertNotIn(rule, skill)
            self.assertNotIn('task_description', skill)
            self.assertNotIn('nullable', skill)
        self.assertEqual((self.root / 'docs/workflow-contract.md').read_text(encoding='utf-8'), common_reference())

    def test_source_changes_reach_the_appropriate_generated_view_without_method_expansion(self):
        sentinel_rule = 'SHARED_DELIVERY_RULE_SENTINEL'
        sentinel_method = 'UNSELECTED_METHOD_BODY_SENTINEL'
        index = builder.workflow_list()
        index['workflows'].append({'id': 'new-scene', 'kind': 'scenario', 'title': 'New scene',
                                  'use_when': 'New scene condition', 'method': [sentinel_method]})
        with patch.dict(COMMON_TOPICS['delivery'], {'rules': [*COMMON_TOPICS['delivery']['rules'], sentinel_rule]}), \
                patch.object(builder, 'workflow_list', return_value=index):
            output = builder.build(self.root)
            self.assertEqual((self.root / 'docs/workflow-contract.md').read_text(encoding='utf-8'), common_reference())
        self.assertIn(sentinel_rule, (self.root / 'docs/workflow-contract.md').read_text(encoding='utf-8'))
        for host in output['hosts'].values():
            skill = (Path(host['plugin_root']) / 'skills/video-read/SKILL.md').read_text(encoding='utf-8')
            self.assertIn('| `new-scene` | New scene condition |', skill)
            self.assertNotIn(sentinel_rule, skill)
            self.assertNotIn(sentinel_method, skill)

    def test_rebuild_is_idempotent_and_preserves_canonical_source(self):
        original = (self.root / 'skill/SKILL.md').read_bytes()
        self.assertEqual(builder.build(self.root), self.summary)
        self.assertEqual((self.root / 'skill/SKILL.md').read_bytes(), original)

    def test_catalog_paths_resolve_to_packages_without_parent_traversal(self):
        for name, host in self.summary['hosts'].items():
            catalog = Path(host['catalog'])
            entry = json.loads(catalog.read_text())['plugins'][0]
            relative = entry['source']['path'] if name == 'codex' else entry['source']
            base = Path(host['marketplace_root'])
            self.assertEqual((base / relative).resolve(), Path(host['plugin_root']))
            self.assertNotIn('..', Path(relative).parts)

    def test_missing_core_or_changed_skill_location_fails_without_copying_runtime(self):
        (self.root / 'launch_mcp.py').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing shared core'):
            builder.build(self.root)
        builder.write(self.root / 'launch_mcp.py', 'fixture')
        builder.write(self.root / 'skill/SKILL.md', 'changed')
        with self.assertRaisesRegex(ValueError, 'core-location paragraph changed'):
            builder.build(self.root)

    def test_missing_or_duplicate_workflow_marker_rejects_drifting_source(self):
        source = (self.root / 'skill/SKILL.md').read_text(encoding='utf-8')
        for replacement in ('', builder.ENTRY_MARKER + '\n' + builder.ENTRY_MARKER):
            with self.subTest(replacement=replacement):
                builder.write(self.root / 'skill/SKILL.md', source.replace(builder.ENTRY_MARKER, replacement))
                with self.assertRaisesRegex(ValueError, 'workflow-entry marker changed'):
                    builder.build(self.root)

    def test_host_timeouts_use_correct_units(self):
        for name, host in self.summary['hosts'].items():
            server = json.loads((Path(host['plugin_root']) / '.mcp.json').read_text())['mcpServers']['video-reader']
            key, expected = ('tool_timeout_sec', 3600) if name == 'codex' else ('timeout', 3600000)
            self.assertEqual(server[key], expected)


if __name__ == '__main__':
    unittest.main()
