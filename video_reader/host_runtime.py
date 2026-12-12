"""Shared bounded host invocation; no personal feed, account state or delivery."""
import base64
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time
import tomllib
import urllib.request

from video_reader.common import ReaderError, write_json


DEFAULT_BACKEND = 'codex_cli'
CLAUDE_BACKEND = 'claude_cli'


def backend_name(options):
    name = options.get('backend', DEFAULT_BACKEND)
    if name not in (DEFAULT_BACKEND, CLAUDE_BACKEND):
        raise ReaderError('agent.host.backend must be codex_cli or claude_cli')
    return name


def _claude_result(event):
    return isinstance(event, dict) and event.get('type') == 'result'


def diagnostics(path):
    """Extract error events from a bounded log tail, never the prompt or auth config."""
    path = Path(path)
    if not path.is_file():
        return {'log_path': str(path), 'message': None, 'events': []}
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size - 65536))
        lines = stream.read().decode('utf-8', errors='replace').splitlines()
    events = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if not isinstance(item, dict):
            continue
        if item.get('type') == 'turn.failed':
            message = (item.get('error') or {}).get('message')
        elif item.get('type') == 'error':
            message = item.get('message')
        elif _claude_result(item) and item.get('is_error'):
            errors = item.get('errors')
            message = next((error for error in errors if isinstance(error, str)), None) if isinstance(errors, list) else None
            message = message or item.get('result') or item.get('subtype')
        else:
            continue
        if isinstance(message, str):
            events.append({'type': item['type'], 'message': message[:2000]})
    return {'log_path': str(path), 'message': events[-1]['message'] if events else None, 'events': events[-8:]}


class HostError(ReaderError):
    def __init__(self, message, log_path, *, returncode=None, timeout=False):
        self.details = {**diagnostics(log_path), 'returncode': returncode, 'timed_out': timeout}
        cause = self.details['message']
        super().__init__(message + (f': {cause}' if cause else '') + f'; log: {log_path}')
        self.category = classify_failure(message,cause,timeout=timeout)


def classify_failure(message, cause=None, *, timeout=False):
    """Normalize host diagnostics once; callers retain their existing retry/pause policies."""
    detail = (message + (' '+cause if cause else '')).lower()
    if any(term in detail for term in ('usage limit','rate limit','rate_limit','quota','insufficient credits','429')):
        return 'host_quota'
    if timeout:
        return 'host_timeout'
    if cause and any(term in cause.lower() for term in (
            'timed out','connection','websocket','transport','dns','workspace routing')):
        return 'host_transport'
    return 'host_failed'


def model_options(options):
    if options.get('model'):
        return ['--model', options['model']]
    home = Path(os.environ.get('CODEX_HOME', Path.home() / '.codex'))
    path = home / 'config.toml'
    if not path.is_file():
        return []
    values = tomllib.loads(path.read_text(encoding='utf-8'))
    if values.get('model_provider') not in (None, 'openai'):
        raise ReaderError('Set agent.host.model or use a configured host adapter for a non-OpenAI provider')
    result = ['--model', values['model']] if values.get('model') else []
    if values.get('model_reasoning_effort'):
        result.extend(['-c', 'model_reasoning_effort=' + json.dumps(values['model_reasoning_effort'])])
    return result


def resolve_executable(options):
    backend = backend_name(options)
    if backend == CLAUDE_BACKEND:
        return _claude_executable(options.get('executable'))
    configured = options.get('executable')
    if configured:
        executable = str(Path(configured).resolve()) if Path(configured).is_file() else shutil.which(configured)
        if executable:
            return executable
        raise ReaderError(f'Configured Codex CLI not found: {configured}; set agent.host.executable to null for automatic discovery')
    executable = shutil.which('codex')
    if executable:
        return executable
    if os.name == 'nt':
        directory = Path.home() / 'AppData' / 'Local' / 'OpenAI' / 'Codex' / 'bin'
        candidates = [path for path in directory.glob('*/codex.exe') if path.is_file()]
        if candidates:
            return str(max(candidates, key=lambda path: path.stat().st_mtime_ns))
    raise ReaderError('Codex CLI not found; configure agent.host.executable or finish this round through the host tools')


def _claude_executable(configured):
    binary = 'claude.exe' if os.name == 'nt' else 'claude'
    if configured:
        path = Path(configured).expanduser()
        executable = str(path.resolve()) if path.is_file() else shutil.which(str(path))
    else:
        standard = Path.home() / '.local' / 'bin' / binary
        executable = shutil.which(binary) or (str(standard) if standard.is_file() else None)
    if not executable:
        raise ReaderError('Claude CLI not found; configure agent.host.executable with the native Claude Code binary')
    if os.name == 'nt' and Path(executable).suffix.lower() in ('.cmd', '.bat'):
        raise ReaderError('Use the native Claude Code executable for agent.host.executable instead of a batch wrapper')
    return executable


def host_environment():
    """Bridge the existing Windows system proxy to the CLI without changing user settings."""
    environment=os.environ.copy()
    # An explicitly configured (even empty) proxy wins. Do not mix two proxy setups.
    if os.name!='nt' or any(key.lower() in ('http_proxy','https_proxy','all_proxy') for key in environment):
        return environment
    registry_proxies=getattr(urllib.request,'getproxies_registry',lambda:{})()
    for scheme in ('http','https'):
        if registry_proxies.get(scheme):
            environment[scheme.upper()+'_PROXY']=registry_proxies[scheme]
    return environment


def _codex_command(executable, options, schema, output, images, model_args):
    command = [executable, 'exec', '--ephemeral', '--ignore-user-config',
        '--sandbox', 'read-only', '--skip-git-repo-check', '-c', 'approval_policy="never"',
        '-c', 'features.shell_tool=false', '--disable', 'apps', '--disable', 'plugins',
        '--enable', 'skip_host_skill_discovery', '-c', 'project_doc_max_bytes=0',
        '--output-schema', str(schema), '--output-last-message', str(output),
        '--color', 'never', '--json', *(model_options(options) if model_args is None else model_args)]
    for path in images:
        command.extend(['--image', str(path)])
    return [*command, '-']


def _claude_command(executable, options, schema_value):
    # StructuredOutput remains available as the CLI's own schema protocol.
    return [executable, '--print', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose',
            '--json-schema', json.dumps(schema_value, ensure_ascii=True, separators=(',', ':')),
            '--safe-mode', '--restricted', '--tools', '', '--strict-mcp-config', '--disallowedTools', 'mcp__*',
            '--permission-mode', 'dontAsk', '--permission-prompts', 'none', '--disable-slash-commands',
            '--no-chrome', '--no-session-persistence',
            *(['--model', options['model']] if options.get('model') else [])]


def _claude_input(prompt, images):
    media_types = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
                   '.gif': 'image/gif', '.webp': 'image/webp'}
    content = [{'type': 'text', 'text': prompt}]
    for image in images:
        path = Path(image)
        media_type = media_types.get(path.suffix.lower())
        if media_type is None:
            raise ReaderError(f'Unsupported Claude host attachment type: {path.suffix}')
        encoded = base64.b64encode(path.read_bytes()).decode('ascii')
        content.append({'type': 'image', 'source': {'type': 'base64', 'media_type': media_type, 'data': encoded}})
    return json.dumps({'type': 'user', 'message': {'role': 'user', 'content': content},
                       'parent_tool_use_id': None}, ensure_ascii=False) + '\n'


def _save_claude_output(log_path, output):
    result = None
    with log_path.open(encoding='utf-8', errors='replace') as log:
        for line in log:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if _claude_result(event):
                result = event
    if (result is None or result.get('subtype') != 'success' or result.get('is_error') is not False
            or not isinstance(result.get('structured_output'), dict)):
        raise HostError('Claude host did not return successful structured output', log_path, returncode=0)
    write_json(output, result['structured_output'])


def invoke(prompt, images, schema_value, directory, options, *, progress=None,
           executable=None, model_args=None, output_name='response.json', checkpoint=None):
    """One isolated attempt; callers own checkpoints and semantic validation."""
    backend = backend_name(options)
    work = Path(directory).resolve()
    work.mkdir(parents=True, exist_ok=True)
    schema, output, log_path = work/'schema.json', work/output_name, work/'host.log'
    if output.exists():
        raise ReaderError('Host attempt directory is already used; choose a new attempt ID')
    environment = host_environment()
    if backend == CLAUDE_BACKEND:
        if model_args is not None:
            raise ReaderError('model_args is a Codex CLI override; use agent.host.model for Claude CLI')
        executable = _claude_executable(executable or options.get('executable'))
        command = _claude_command(executable, options, schema_value)
        prompt = _claude_input(prompt, images)
        environment.pop('CLAUDECODE', None)
        environment['CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'] = '1'
    else:
        command = _codex_command(executable or resolve_executable(options), options, schema, output, images, model_args)
    write_json(schema, schema_value)
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=work, stdin=subprocess.PIPE, stdout=log, stderr=log,
            text=True, encoding='utf-8', creationflags=flags, env=environment, start_new_session=os.name == 'posix')
        try:
            from .processes import identity
            write_json(work/'host-process.json',identity(process.pid))
            if progress:
                progress(host_pid=process.pid, host_log=str(log_path))
            if checkpoint is None:
                process.communicate(prompt, timeout=options.get('timeout_seconds', 300))
            else:
                deadline=time.monotonic()+options.get('timeout_seconds',300)
                remaining_input=prompt
                while True:
                    checkpoint()
                    remaining=deadline-time.monotonic()
                    if remaining<=0:raise subprocess.TimeoutExpired(command,options.get('timeout_seconds',300))
                    try:
                        process.communicate(remaining_input,timeout=min(1,remaining))
                        break
                    except subprocess.TimeoutExpired:
                        remaining_input=None
                checkpoint()
        except BaseException as error:
            if process.returncode is None and os.name == 'nt':
                try:
                    subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'], capture_output=True,
                                   timeout=15, creationflags=flags, check=True)
                except (OSError, subprocess.SubprocessError):
                    # The original handle can still stop the spawned CLI when taskkill is denied.
                    process.kill()
            elif process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.wait(timeout=15)
            if isinstance(error, subprocess.TimeoutExpired):
                raise HostError('Task host timed out', log_path, timeout=True) from None
            raise
    if process.returncode:
        raise HostError('Task host failed', log_path, returncode=process.returncode)
    if backend == CLAUDE_BACKEND:
        _save_claude_output(log_path, output)
    if not output.is_file():
        raise HostError('Task host failed', log_path, returncode=process.returncode)
    try:
        return json.loads(output.read_text(encoding='utf-8'))
    except ValueError as error:
        raise HostError('Task host returned invalid JSON', log_path, returncode=process.returncode) from error


