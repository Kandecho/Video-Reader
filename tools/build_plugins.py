"""Build local host adapters without bundling the shared Video Reader installation."""
import argparse
import json
from pathlib import Path
import shlex
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from video_reader.reading_policy import READING_POLICY, common_reference
from reading_tasks.workflows import workflow_list

VERSION = '0.6.3-dev.2'
MARKETPLACE = 'video-reader-local'
CORE_NOTICE = ("For Reader operations use MCP when connected. For CLI access use `video-reader` or the installation's `run.ps1`. "
               "The source root is the parent directory of this `skill` directory.")
SCROLL_NOTICE = 'Use the Scroll Agent MCP for personal workflows. The shared installation is the parent of this skill directory.'
ENTRY_MARKER = '<!-- GENERATED_WORKFLOW_ENTRY -->'


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=2) + '\n' if isinstance(value, dict) else value
    path.write_text(text, encoding='utf-8')


def workflow_entry():
    """Generate bootstrap and routing metadata, never shared or method bodies."""
    index = workflow_list()
    entries = [*index['common_guides'], *(
        entry for entry in index['workflows'] if entry['kind'] == 'scenario')]
    lines = [READING_POLICY, '', '| Guide ID | Use when |', '|---|---|']
    lines += [f"| `{entry['id']}` | {entry['use_when']} |" for entry in entries]
    return '\n'.join(lines)


def build(root=ROOT, *, config=None):
    root = Path(root).resolve()
    windows = sys.platform == 'win32'
    python = '.venv/Scripts/python.exe' if windows else '.venv/bin/python'
    cli = 'run.ps1' if windows else 'launch.py'
    required = [python, 'launch_mcp.py', 'launch_scroll.py', cli, 'skill/SKILL.md', 'scroll-skill/SKILL.md']
    if not windows:
        required.append('launch_tasks.py')
    for relative in required:
        if not (root / relative).is_file():
            raise ValueError(f'Missing shared core file: {root / relative}')
    # A process override for one CLI call must never become a persistent host binding.
    config = (root / 'config.json' if config is None else Path(config).expanduser()).resolve()
    if config.is_dir():
        raise ValueError('Pass a configuration file, not a directory')
    source = (root / 'skill/SKILL.md').read_text(encoding='utf-8')
    if source.count(CORE_NOTICE) != 1:
        raise ValueError('Canonical skill core-location paragraph changed; update the adapter renderer')
    if source.count(ENTRY_MARKER) != 1:
        raise ValueError('Canonical skill workflow-entry marker changed; update the adapter renderer')
    if windows:
        def powershell_arg(path):
            return "'" + path.as_posix().replace("'", "''") + "'"

        config_arg = ' --config ' + powershell_arg(config)
        reader_cli = f"& {powershell_arg(root / 'run.ps1')}{config_arg} ..."
        scroll_command = f"& {powershell_arg(root / 'scroll.ps1')}{config_arg}"
        task_command = f"& {powershell_arg(root / 'tasks.ps1')}{config_arg}"
        shell = ' in PowerShell 7'
    else:
        config_arg = f' --config {shlex.quote(str(config))}'
        executable = shlex.quote(str(root / python))
        reader_cli = f"{executable} -I {shlex.quote(str(root / 'launch.py'))}{config_arg} ..."
        scroll_command = f"{executable} -I {shlex.quote(str(root / 'launch_scroll.py'))}{config_arg}"
        task_command = f"{executable} -I {shlex.quote(str(root / 'launch_tasks.py'))}{config_arg}"
        shell = ''
    location = (f"For Reader operations use MCP when connected. This thin plugin uses the shared core at `{root.as_posix()}`. "
                f"For CLI fallback run `{reader_cli}`{shell}. "
                "The plugin/cache directory is NOT the core. All relative CLI examples below refer to the shared core directory. "
                "Never copy its models, runtime, auth or cache into this plugin. "
                "When continuing another chat, reuse its video URL/BV or session_id; saved evidence is shared, chat memory is not. "
                "Keep optional Qwen GPU decoding sequential across chats on this machine.")
    skill = source.replace(CORE_NOTICE, location).replace(ENTRY_MARKER, workflow_entry())
    scroll_source = (root / 'scroll-skill/SKILL.md').read_text(encoding='utf-8')
    skill = skill.replace('tasks.ps1', task_command)
    scroll_source = scroll_source.replace('scroll.ps1', scroll_command).replace('tasks.ps1', task_command)
    scroll_skill = scroll_source.replace(SCROLL_NOTICE,
        f'Use the Scroll Agent MCP for personal workflows. Shared installation: `{root.as_posix()}`. '
        f'CLI fallback: `{scroll_command} ...`{shell}. Never infer the core from the plugin cache.')
    description = 'Use your own vision and hearing first. Get missing media or save and revisit work locally. Optional Scroll workflows.'
    write(root / 'docs/workflow-contract.md', common_reference())
    summary = {'version': VERSION, 'marketplace': MARKETPLACE, 'core_root': str(root),
               'config_path': str(config), 'hosts': {}}
    for host in ('codex', 'claude'):
        marketplace_root = root / 'integrations' / host
        catalog_root = marketplace_root / '.agents/plugins' if host == 'codex' else marketplace_root
        plugin = marketplace_root / 'video-reader'
        server = {'command': str(root / python),
                  'args': ['-I', str(root / 'launch_mcp.py')],
                  'env': {'VIDEO_READER_CONFIG': str(config), 'PYTHONIOENCODING': 'utf-8'}}
        server['tool_timeout_sec' if host == 'codex' else 'timeout'] = 3600 if host == 'codex' else 3600000
        manifest = {'name': 'video-reader', 'version': VERSION, 'description': description,
                    'author': {'name': 'Video Reader project'}}
        if host == 'codex':
            manifest.update(skills='./skills/', mcpServers='./.mcp.json',
                interface={'displayName': 'Video Reader / Scroll Agent', 'shortDescription': '本地视频资料库、视听工具与可选个人工作流'})
        write(plugin / f'.{host}-plugin/plugin.json', manifest)
        scroll_server = {**server, 'args': ['-I', str(root / 'launch_scroll.py'), '--mcp']}
        write(plugin / '.mcp.json', {'mcpServers': {'video-reader': server, 'scroll-agent': scroll_server}})
        write(plugin / 'skills/video-read/SKILL.md', skill)
        write(plugin / 'skills/scroll-agent/SKILL.md', scroll_skill)
        write(plugin / 'README.md', f'# Video Reader {host} adapter {VERSION}\n\n'
              f'Thin local adapter for `{root.as_posix()}`.\n\n'
              f'Both services use `{config.as_posix()}`.\n\n'
              'Two independent MCP servers and their scoped workflows are included: Video Reader and Scroll Agent. '
              'Models, Python environments, credentials and video/review caches remain in the shared core. '
              + ('This package is Windows-local, not a standalone portable application.\n\n' if windows else
                 'This package uses the Python environment under the shared core.\n\n')
              + (f"Register `{marketplace_root}` with `codex plugin marketplace add`, then run "
                 '`codex plugin add video-reader@video-reader-local`.\n' if host == 'codex' else
                 f"Register `{marketplace_root}` with `claude plugin marketplace add`, then run "
                 '`claude plugin install video-reader@video-reader-local`.\n'))
        if host == 'codex':
            catalog = catalog_root / 'marketplace.json'
            entry = {'name': 'video-reader', 'source': {'source': 'local', 'path': './video-reader'},
                     'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}, 'category': 'Productivity'}
            contents = {'name': MARKETPLACE, 'interface': {'displayName': 'Video Reader Local'}, 'plugins': [entry]}
        else:
            catalog = catalog_root / '.claude-plugin/marketplace.json'
            contents = {'name': MARKETPLACE, 'description': 'Local adapters for the shared Video Reader core',
                        'owner': {'name': 'Video Reader project'},
                        'plugins': [{'name': 'video-reader', 'source': './video-reader', 'description': description}]}
        write(catalog, contents)
        summary['hosts'][host] = {'marketplace_root': str(marketplace_root), 'catalog': str(catalog),
                                  'plugin_root': str(plugin), 'files': 5,
                                  'bytes': sum(path.stat().st_size for path in plugin.rglob('*') if path.is_file())}
    return summary


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core-root', type=Path, default=ROOT)
    parser.add_argument('--config', type=Path, help='Pin both servers to a file (default: CORE/config.json). Runtime environment overrides are ignored.')
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.core_root, config=arguments.config), ensure_ascii=False, indent=2))
