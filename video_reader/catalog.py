"""Public cache lookup. Manifests remain the authority for material ownership."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse

from .common import read_json


def account_scope(config,source):
    host=(urlparse(source).hostname or '').lower()
    if host=='b23.tv' or host=='bilibili.com' or host.endswith('.bilibili.com'):
        from .bilibili_auth import BilibiliAuth
        return BilibiliAuth(config).account_scope()
    if host=='youtube.com' or host.endswith('.youtube.com') or host=='youtu.be':
        from .youtube_auth import account_scope as youtube_scope
        return youtube_scope(config['platforms']['youtube'])
    return None


@dataclass(frozen=True)
class Material:
    source: str
    session_id: str
    account_scope: str | None
    media_path: str | None

    def hint(self):
        return {'session_id': self.session_id,
                'media_available': bool(self.media_path and Path(self.media_path).is_file()),
                'account_scope': self.account_scope, 'reading_completed': 'not_inferred'}


def _material(path):
    data = read_json(path)
    if not isinstance(data, dict) or data.get('native_only'):
        return None
    source = data.get('source')
    auth = data.get('authentication') or {}
    session_id = data.get('id', path.parent.name)
    if not isinstance(source, dict) or not isinstance(source.get('canonical'), str):
        return None
    if not isinstance(auth, dict) or session_id != path.parent.name:
        return None
    media_path = data.get('media_path')
    return Material(source['canonical'], session_id, auth.get('account_marker'),
                    media_path if isinstance(media_path, str) else None)


class _Catalog:
    def __init__(self, directory):
        self.directory = directory
        self.lock = Lock()
        self.entries = {}

    def find(self, sources, scopes):
        matches = {source: [] for source in sources}
        if not matches:
            return matches
        with self.lock:
            current = {}
            for path in self.directory.glob('v_*/manifest.json'):
                try:
                    stat = path.stat()
                    signature = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
                    previous = self.entries.get(path)
                    material = previous[1] if previous and previous[0] == signature else _material(path)
                except (OSError, ValueError):
                    continue
                current[path] = (signature, material)
                if material and material.source in matches and material.account_scope == scopes.get(material.source):
                    matches[material.source].append(material)
            self.entries = current
        return matches


@lru_cache(maxsize=8)
def _catalog(directory):
    return _Catalog(directory)


def find(cache_dir, sources, *, scopes):
    if not cache_dir:
        return {source: [] for source in sources}
    return _catalog(Path(cache_dir).resolve()).find(sources, scopes)


def lookup(cache_dir, sources, *, scopes):
    return {source: [material.hint() for material in materials]
            for source, materials in find(cache_dir, sources, scopes=scopes).items()}
