import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('source_candidate', ROOT / 'tools/build_candidate.py')
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)


class SourceDistributionTests(unittest.TestCase):
    def test_repack_excludes_local_files_even_inside_source_and_docs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'source'
            candidate.build(root)
            probes = ('config.json', 'auth/private.txt', 'data/private.json', 'tests/config.json',
                      'docs/local.md', 'video_reader/local.json', 'reading_tasks/temp.py',
                      'scroll_agent/notes.txt', 'integrations/codex/video-reader/.mcp.json')
            for name in probes:
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text('private marker')
            result = Path(temp) / 'repacked'
            candidate.build(result, root=root)
            self.assertEqual((root / 'candidate-manifest.json').read_bytes(),
                             (result / 'candidate-manifest.json').read_bytes())
            self.assertFalse(any((result / p).exists() for p in probes))

    def test_public_package_includes_tracked_python_modules(self):
        if not (ROOT / '.git').exists():
            self.skipTest('Only a Git checkout can check new module coverage')
        # Windows can drop empty Git values from the native environment after patch.dict.
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', *candidate.MODULES],
                                        cwd=ROOT, env=os.environ.copy()).decode('utf8').split('\0')
        listed = {f'{folder}/{module}.py' for folder, modules in candidate.MODULES.items()
                  for module in modules.split()}
        self.assertEqual({n for n in names if n.endswith('.py')}, listed)

    def test_clean_candidate_builds_catalog_and_ships_link_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'candidate'
            candidate.build(output)
            manifest = json.loads((output / 'candidate-manifest.json').read_text(encoding='utf-8'))
            for name in ('reading_tasks/catalog_view.html', 'tests/catalog_links.cjs',
                         'docs/workflow-contract.md', 'docs/library.md', 'planning/roadmap-20261021-source.md',
                         'validation/dsh-community-20261105/report-source.md'):
                self.assertIn(name, manifest['files'])
            # Import only the candidate core, so the installed source tree cannot
            # hide a missing runtime template in the archive.
            exercise = '''
import sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from reading_tasks.catalog import Catalog
from reading_tasks.queue import Queue
from reading_tasks.store import Store
assert Path(sys.modules['reading_tasks.catalog'].__file__).is_relative_to(root)
catalog = Catalog(Queue(Store(Path(sys.argv[2]), 'distribution-test')))
catalog.build()
assert '<html' in catalog.index_path.read_text(encoding='utf-8')
'''
            result = subprocess.run([sys.executable, '-I', '-c', exercise,
                                     str(output), str(Path(temp) / 'task-state')],
                                    cwd=output, capture_output=True, text=True,
                                    encoding='utf-8', timeout=20)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_release_uses_current_readme_license_and_preserves_upstream_notice(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'candidate'
            candidate.build(output)
            self.assertEqual((output / 'README.md').read_bytes(), (ROOT / 'README.md').read_bytes())
            self.assertEqual((output / 'THIRD_PARTY_NOTICES.md').read_bytes(), (ROOT / 'THIRD_PARTY_NOTICES.md').read_bytes())
            self.assertEqual((output / 'licenses/upstream/watch-MIT.txt').read_bytes(), (ROOT / 'licenses/upstream/watch-MIT.txt').read_bytes())
            self.assertIn('MIT License', (output / 'LICENSE').read_text(encoding='utf-8'))
            self.assertTrue((output / 'docs/reader-reference.md').is_file())
            self.assertTrue((output / 'reading_tasks/cli.py').is_file())
            self.assertTrue((output / 'scroll_agent/mcp_server.py').is_file())
            self.assertTrue((output / 'tools/build_dsh_index.py').is_file())
            self.assertTrue((output / 'tools/build_mcpb.py').is_file())
            for script in ('install_scroll_task.ps1', 'run_scroll_daily.ps1', 'manage_scroll_background.ps1',
                           'run_scroll_background.ps1', 'scheduled_task_action.ps1', 'run_scheduled_hidden.py'):
                self.assertEqual((output / 'tools' / script).read_bytes(), (ROOT / 'tools' / script).read_bytes())
            self.assertEqual(json.loads((output / 'adapters/mcpb/scroll/manifest.json').read_text())['name'], 'scroll-agent')
            self.assertEqual(json.loads((output / 'discovery/dsh/index.json').read_text(encoding='utf-8'))['format'], 1)
            bundle = json.loads((output / 'adapters/dsh/package.json').read_text(encoding='utf-8'))
            self.assertEqual(bundle['dsh']['bundle']['patch'], './cordis.patch.yml')
            self.assertTrue((output / 'adapters/dsh/cordis.patch.yml').is_file())
            self.assertEqual((output / 'adapters/dsh/LICENSE').read_bytes(), (ROOT / 'LICENSE').read_bytes())
            manifest = json.loads((output / 'candidate-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['original_code_license'], 'MIT')
            forbidden = {'config.json', '.venv', 'data', 'auth', 'models', 'integrations', '.git'}
            self.assertFalse(any(p.name in forbidden for p in output.iterdir()))
            for name, sha in manifest['files'].items():
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), sha)


if __name__ == '__main__':
    unittest.main()
