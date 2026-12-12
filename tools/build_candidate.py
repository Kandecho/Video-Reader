"""Build a new allowlisted source candidate, never copy an installation wholesale."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tomllib

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    'AGENTS.md', 'README.md', 'docs/video-reader.svg', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'LICENSE_REVIEW.md', 'RELEASE_NOTES.md',
    'pyproject.toml', 'requirements-runtime-windows.txt', 'config.example.json',
    'bootstrap.ps1', 'run.ps1', 'scroll.ps1', 'tasks.ps1', 'launch.py', 'launch_mcp.py', 'launch_scroll.py', 'launch_tasks.py',
    'skill/SKILL.md', 'scroll-skill/SKILL.md',
    'docs/installation.md', 'docs/material-delivery.md', 'docs/material-reference.md', 'docs/reader-reference.md', 'docs/scroll-batch.md',
    'docs/tasks.md', 'docs/triage.md', 'docs/inbox-queue.md', 'docs/scroll-reference.md', 'docs/architecture.md',
    'docs/workflow-contract.md', 'docs/library.md', 'planning/roadmap-20261021-source.md',
    'reading_tasks/catalog_view.html', 'tests/catalog_links.cjs',
    'CONTRIBUTING.md', 'examples/create_fixture.py',
    'tools/build_plugins.py', 'tools/build_candidate.py',
    'tools/install_scroll_task.ps1', 'tools/run_scroll_daily.ps1',
    'tools/manage_scroll_background.ps1', 'tools/run_scroll_background.ps1',
    'tools/scheduled_task_action.ps1', 'tools/run_scheduled_hidden.py',
    'tools/build_dsh_index.py', 'discovery/dsh/index.json', 'discovery/dsh/README.md', 'discovery/dsh/submissions.md',
    'tools/build_mcpb.py', 'adapters/mcpb/README.md', 'adapters/mcpb/launch.py',
    'adapters/mcpb/reader/manifest.json', 'adapters/mcpb/scroll/manifest.json',
    'discovery/mcp/reader.server.json', 'discovery/mcp/scroll.server.json',
    'adapters/dsh/package.json', 'adapters/dsh/cordis.patch.yml',
    'adapters/dsh/locale/en.json', 'adapters/dsh/locale/zh.json',
    'adapters/dsh/README.md', 'adapters/dsh/LICENSE',
    'tools/check_models.py', 'docs/models/faster-whisper-medium.json',
    'licenses/upstream/watch-MIT.txt',
    'validation/release-20261104/report-source.md', 'validation/release-20261104/summary.json',
    'validation/mcp-registry-20261104/report-source.md', 'validation/mcp-registry-20261104/summary.json',
    'validation/prepush-20261116/README.md', 'validation/prepush-20261116/summary.json',
    'validation/dsh-community-20261105/report-source.md',
    'video_reader/defaults.json',
    'docs/README.md',
    'docs/architecture-20261104.md',
    'docs/background-consumption.md',
    'docs/capabilities.md',
    'docs/content-index.md',
    'docs/daily-trial.md',
    'docs/decisions.md',
    'docs/diagnosis-20261031-preview-videoshot.md',
    'docs/discovery.md',
    'docs/dsh.md',
    'docs/get-start-20261021.md',
    'docs/getting-started.md',
    'docs/handoff.md',
    'docs/history-index.md',
    'docs/master-catalog.md',
    'docs/mcp-registry.md',
    'docs/registry.md',
    'docs/related-projects.md',
    'docs/刷视频agent-idea.md',
]

# Explicit source membership works in both Git checkouts and extracted ZIPs.
MODULES = {
    'reading_tasks': """
        __init__ api batch catalog cli consume context control followups legacy metrics queue store triage
        visual workflows
    """,
    'scroll_agent': """
        __init__ agent background batch cli delivery host inbox mcp_server memory queue reports runtime
        schedule triage
    """,
    'tests': """
        test_agent test_agent_runtime test_aligned_danmaku test_architecture_fixes
        test_architecture_repairs test_background test_bilibili_auth test_bilibili_material test_catalog
        test_catalog_api test_catalog_links test_cloud test_community test_consume_context test_content
        test_correction test_delivery test_diagnosis_repairs test_discovery test_distribution
        test_dsh_index test_followups test_followups_api test_formal_catalog test_foundations
        test_host_backend test_host_transport test_jobs test_library test_material_catalog
        test_material_interfaces test_mcpb test_network_guard test_network_wait test_observation
        test_platform_boundaries test_plugins test_portable_runtime test_process_stdin test_qwen
        test_qwen_pipeline test_read_efficiency test_reader test_reading_tasks test_scheduled_launcher
        test_scroll_batch test_scroll_daily test_scroll_inbox test_scroll_runtime test_scroll_triage
        test_selected_reading test_source_frames test_stdio_encoding test_task_consume test_task_fields
        test_task_review test_task_workflows test_visual_observe
    """,
    'video_reader': """
        __init__ __main__ acquisition_budget aligned_danmaku audio bilibili_auth bilibili_material
        capability_identity catalog cli cloud common community content delivery discovery downloader_worker
        export frame_detail host_runtime job_worker jobs library mcp_content mcp_server media observation
        platform preview processes qwen qwen_pipeline qwen_worker reader reading_policy recognition
        relisten relisten_worker resources review sources speech uploader vision youtube_auth
    """,
    'video_reader/vendor': """
        __init__ frames gemini runtime transcribe
    """,
}


def build(destination, root=ROOT):
    root, destination = Path(root).resolve(), Path(destination).resolve()
    if destination.exists():
        raise ValueError('Candidate destination must not exist')
    if destination == root or root.is_relative_to(destination):
        raise ValueError('Candidate destination must not contain the source checkout')
    selected = [*FILES, *(f'{folder}/{module}.py' for folder, names in MODULES.items()
                           for module in names.split())]
    for name in selected:
        path = root / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f'Missing or redirected candidate file: {name}')
    destination.mkdir(parents=True)
    manifest = {}
    for target in sorted(selected):
        original = root / target
        output = destination / target
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, output)
        manifest[target] = hashlib.sha256(output.read_bytes()).hexdigest()
    (destination / '.gitignore').write_text('.venv/\n__pycache__/\n*.pyc\n*.egg-info/\nconfig.json\n.private/\ndata/\nauth/\nmodels/\nruntimes/\nresearch/\nintegrations/\n.test-work/\n', encoding='utf-8')
    manifest['.gitignore'] = hashlib.sha256((destination / '.gitignore').read_bytes()).hexdigest()
    version = tomllib.loads((destination / 'pyproject.toml').read_text(encoding='utf-8-sig'))['project']['version']
    report = {'version': version, 'files': manifest, 'publication': 'source_release_candidate',
              'original_code_license': 'MIT', 'credential_and_model_files_included': False}
    (destination / 'candidate-manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'candidate': str(destination), 'files': len(manifest), 'version': report['version']}


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    print(json.dumps(build(parser.parse_args().destination), ensure_ascii=False))
